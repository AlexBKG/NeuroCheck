"""Pruebas del servidor HTTP local y del contrato con la interfaz web."""
from __future__ import annotations

import json
import threading
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

import pytest

from app import make_server
from neurocheck import __version__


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
            ("/editor.js", b'paintSource'),
            ("/trees.js", b'renderTree'),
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
        assert result["syntax_graph"]["label"] == "start" and result["ast_graph"]["label"] == "red"
        assert result["parser_steps"][-1]["type"] == "$END"
        assert "nn.Linear(4, 2, bias=False)" in result["python_code"]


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
        assert result["python_code"] is None


def test_api_sirve_la_gramatica_del_compilador_y_la_version():
    grammar = Path(__file__).resolve().parents[1] / "neurocheck" / "grammar.lark"
    with server_running() as port:
        status, headers, body = request(port, "GET", "/api/grammar")
        assert status == 200 and "application/json" in headers["Content-Type"]
        assert json.loads(body)["grammar"] == grammar.read_text(encoding="utf-8")
        status, _, body = request(port, "GET", "/api/health")
        assert status == 200 and json.loads(body) == {"status": "ok", "version": __version__}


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


def test_python_copiar_descargar_e_invalidar(editor_page):
    page = editor_page
    page.get_by_role("button", name="Código Python").click()
    code = page.locator("#python-output").text_content()
    assert "nn.Linear(4, 2, bias=False)" in code
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page.get_by_role("button", name="Copiar código").click()
    page.get_by_text("Código copiado.").wait_for()
    assert page.evaluate("navigator.clipboard.readText()").replace("\r\n", "\n") == code
    with page.expect_download() as event:
        page.get_by_role("button", name="Descargar .py").click()
    assert event.value.suggested_filename == "modelo.py"
    assert Path(event.value.path()).read_text(encoding="utf-8") == code
    page.locator("#source-editor").fill("red Incorrecta {}")
    page.locator("#compile-status.error").wait_for()
    assert page.locator("#download-python, #copy-python, #python-output").count() == 0


@pytest.mark.parametrize(("phase", "raw", "text"), [
    ("Árbol sintáctico", "Ver árbol en texto", "layer_statement"),
    ("AST", "Ver AST en JSON", '"statements"'),
])
def test_arbol_interactivo_y_formato_original(editor_page, phase, raw, text):
    page = editor_page
    page.get_by_role("button", name=phase, exact=True).click()
    page.get_by_role("button", name="Identificador · salida", exact=True).press("Enter")
    assert "Línea 5" in page.locator(".node-detail").text_content()
    assert page.locator("#line-numbers .selected-line").text_content() == "5"
    page.get_by_text(raw, exact=True).click()
    assert text in page.locator(".tree-raw pre").text_content()


def test_editor_diagnostico_y_correccion_local(editor_page):
    page = editor_page
    source = "# 🧠 [9,1]\nred R { entrada 3; capa a: densa(2,pesos=[9,\n 01]); capa b: densa(1,pesos=[9,1]); }"
    page.locator("#source-editor").fill(source)
    cards = page.locator(".diagnostic")
    cards.nth(1).wait_for()
    cards.first.locator(".diagnostic-link").click()
    assert page.locator("#source-editor:focus").count() == 1
    assert page.locator("#line-numbers .selected-line").text_content() == "2"
    cards.first.get_by_role("button", name="Corregir pesos").click()
    assert page.locator("#source-editor").input_value() == source.replace("[9,\n 01]", "[3,\n 2]")
    page.get_by_role("button", name="Corregir pesos").wait_for()
    assert cards.count() == 1
    assert page.locator(".hl-comment").first.text_content() == "# 🧠 [9,1]"


def test_pasos_del_parser_aceptacion_retroceso_y_rechazo(editor_page):
    page = editor_page
    page.get_by_role("button", name="Pasos del parser").click()
    current = page.locator("#trace-current")
    back, forward = page.locator("#trace-back"), page.locator("#trace-next")
    assert back.is_disabled() and current.locator(".terminal-list").inner_text() == "RED"
    forward.click()
    assert current.locator("code").first.inner_text() == "MiRed"
    back.click()
    assert current.locator("code").first.inner_text() == "red"
    page.locator("#source-editor").fill("red R {}")
    page.locator("#diagnostics").get_by_text("E101", exact=False).wait_for()
    for _ in range(4):
        forward.click()
    assert "$END" in current.inner_text() and current.locator(".accepted").is_visible()
    assert forward.is_disabled() and page.locator("#trace-progress").evaluate("p => p.value === p.max")
    page.locator("#example-select").select_option(label="Error de sintaxis")
    current.locator(".rejected").wait_for()
    assert current.locator(".terminal-list").inner_text() == "SEMICOLON"
    assert current.locator("code").first.inner_text() == "capa" and "Línea 4" in current.inner_text()
    page.locator("#example-select").select_option(label="Error léxico")
    page.get_by_text("El análisis se detuvo en la fase léxica", exact=False).wait_for()


def test_traza_activa_respeta_el_cursor_al_editar(editor_page):
    page = editor_page
    page.get_by_role("button", name="Pasos del parser").click()
    editor = page.locator("#source-editor")
    editor.fill("red R { entrada 1; capa a: densa(1); }")
    page.locator("#model-summary").get_by_text("R", exact=True).wait_for()
    assert editor.evaluate("e => e.selectionStart === e.value.length && e.selectionEnd === e.value.length")


def test_gramatica_y_ejemplos_inferidos_en_la_interfaz(editor_page):
    page = editor_page
    page.locator("#example-select").select_option(label="Dimensiones inferidas")
    page.get_by_role("button", name="Tabla de símbolos").click()
    rows = page.locator("#phase-content tbody tr")
    rows.first.get_by_text("Inferidas", exact=True).wait_for()
    assert rows.first.locator("td").all_text_contents() == ["oculta", "3", "4", "—", "[3,4]", "Inferidas", "Válida"]
    assert rows.nth(1).get_by_text("[4,2]", exact=True).is_visible()
    page.locator("#example-select").select_option(label="Python con nombre reservado")
    page.get_by_role("button", name="Código Python").click()
    page.locator("#python-output").get_by_text("class_ = nn.Sequential", exact=False).wait_for()
    page.get_by_text("Gramática de NeuroLang", exact=True).click()
    source = page.locator("#grammar-source[data-loaded]")
    source.wait_for()
    grammar = Path(__file__).resolve().parents[1] / "neurocheck" / "grammar.lark"
    assert source.text_content() == grammar.read_text(encoding="utf-8")
