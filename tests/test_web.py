"""Pruebas del servidor HTTP local y del contrato con la interfaz web."""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

import pytest

from app import make_server


@contextmanager
def server_running():
    server = make_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def request(port: int, method: str, path: str, data=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    headers = {}
    if data is not None:
        data = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    conn.request(method, path, data, headers)
    result = conn.getresponse()
    body = result.read()
    info = result.status, dict(result.getheaders()), body
    conn.close()
    return info


def test_server_hace_cargar_web_y_recursos():
    with server_running() as port:
        for path, content in [
            ("/", b'NeuroCheck'),
            ("/styles.css", b'html[data-theme="dark"]'),
            ("/app.js", b'compileNow'),
            ("/assets/network-background.jpg", b'\xff\xd8'),
            ("/assets/network-background-inverted.jpg", b'\xff\xd8'),
        ]:
            status, headers, body = request(port, "GET", path)
            assert status == 200
            assert content in body
            assert headers["X-Content-Type-Options"] == "nosniff"


def test_api_devuelve_ejemplo_y_red_valida():
    with server_running() as port:
        status, _, body = request(port, "GET", "/api/examples")
        assert status == 200
        assert "Red correcta" in json.loads(body)["examples"]
        status, _, body = request(port, "GET", "/api/example?name=Red%20correcta")
        example = json.loads(body)
        assert status == 200 and "entrada" in example["source"]
        status, _, body = request(port, "POST", "/api/compile", {"source": example["source"], "theme": "dark"})
        result = json.loads(body)
        assert status == 200
        assert result["ok"] is True
        assert len(result["model"]["layers"]) == 2
        assert "#17282E" in result["diagram_svg"]  # fondo SVG oscuro
        assert "Cada círculo" in result["diagram_note"]


def test_api_reporta_error_semantico_y_no_dibuja_red():
    with server_running() as port:
        _, _, body = request(port, "GET", "/api/example?name=Error%20de%20pesos")
        source = json.loads(body)["source"]
        status, _, body = request(port, "POST", "/api/compile", {"source": source, "theme": "light"})
        result = json.loads(body)
        assert status == 200
        assert not result["ok"]
        assert any(d["code"] == "E201" for d in result["diagnostics"])
        assert result["diagram_svg"] is None


def test_no_exponer_codigo_fuente_ni_archivos_arbitrarios():
    with server_running() as port:
        for path in ["/neurocheck/compiler.py", "/app.py", "/assets/../app.py", "/api/example?name=../../README.md"]:
            status, _, _ = request(port, "GET", path)
            assert status == 404


def test_api_rechaza_datos_invalidos():
    with server_running() as port:
        for payload in [{"source": 4}, {"source": "red x {}", "theme": "incorrecto"}, {}]:
            status, _, body = request(port, "POST", "/api/compile", payload)
            assert status == 400
            assert "error" in json.loads(body)


def test_interfaz_tiene_sidebar_siempre_visible_y_tema_por_iconos():
    root = Path(__file__).resolve().parents[1]
    html = (root / "web" / "index.html").read_text(encoding="utf-8")
    css = (root / "web" / "styles.css").read_text(encoding="utf-8")
    assert '<aside class="sidebar"' in html
    assert 'id="light-theme"' in html and 'id="dark-theme"' in html
    assert "sidebar-toggle" not in html
    assert "position: fixed; inset: 0 auto 0 0;" in css
    assert 'html[data-theme="dark"]' in css
    assert "--table-head" in css and "--code" in css


@pytest.fixture(scope="session")
def base_url():
    with server_running() as port:
        yield f"http://127.0.0.1:{port}"


@pytest.fixture
def editor_page(request):
    pytest.importorskip("pytest_playwright", reason="Requiere el extra de pruebas browser")
    page = request.getfixturevalue("page")
    page.goto("/")
    page.locator("#compile-status.success").wait_for()
    return page


@pytest.fixture
def finish_old_example(editor_page):
    held = []
    path = "**/api/example?name=Error%20de%20pesos"
    editor_page.route(path, lambda route: held.append(route))
    with editor_page.expect_request(path):
        first = editor_page.evaluate_handle("() => ({ done: loadExample('Error de pesos') })")

    def finish(status=200):
        held[0].fulfill(status=status, json={"source": "red Anterior {}"})
        first.evaluate("operation => operation.done")

    return finish


@pytest.mark.parametrize("status", [200, 503])
def test_respuesta_antigua_respeta_el_ultimo_ejemplo(editor_page, finish_old_example, status):
    selector = editor_page.locator("#example-select")
    selector.select_option(label="Nombre duplicado")
    diagnostic = editor_page.locator("#diagnostics").get_by_text("E104", exact=False)
    diagnostic.wait_for()
    source = editor_page.locator("#source-editor").input_value()

    finish_old_example(status)
    assert selector.input_value() == "Nombre duplicado"
    assert editor_page.locator("#source-editor").input_value() == source
    assert diagnostic.is_visible()


def test_editar_durante_la_carga_conserva_el_texto(editor_page, finish_old_example):
    editor = editor_page.locator("#source-editor")
    source = "red Propia { entrada 1; capa salida: densa(1,pesos=[1,1]); }"
    editor.fill(source)
    editor_page.locator("#model-summary").get_by_text("Propia").wait_for()
    finish_old_example()
    assert editor.input_value() == source
    assert editor_page.locator("#compile-status.success").is_visible()


def test_teclado_aplica_sangria_y_permite_salir_del_editor(editor_page):
    editor = editor_page.locator("#source-editor")
    editor.fill("red R {}")
    editor.press("End")
    editor.press("Tab")
    assert editor.input_value() == "red R {}    "
    editor.press("Shift+Tab")
    assert editor_page.locator("#dark-theme:focus").count() == 1
    editor.focus()
    editor.press("Escape")
    assert editor_page.locator("#download-btn:focus").count() == 1
    assert editor.input_value() == "red R {}    "


def test_cambio_de_tema_actualiza_el_diagrama(editor_page):
    editor_page.get_by_role("tab", name="Arquitectura neuronal").click()
    for theme, color in [("dark", "#17282E"), ("light", "#FCFDFB")]:
        button = editor_page.locator(f"#{theme}-theme")
        button.click()
        editor_page.locator(f'#diagram-container stop[stop-color="{color}"]').wait_for(state="attached")
        assert editor_page.locator("html").get_attribute("data-theme") == theme
        assert button.get_attribute("aria-pressed") == "true"
        assert editor_page.locator("#diagram-container circle").count() == 9
