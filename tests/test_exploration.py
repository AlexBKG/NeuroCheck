from neurocheck import compile_source


def test_arboles_conservan_valores_y_ubicaciones():
    result = compile_source("red R {\nentrada 2;\ncapa salida: densa(\n3, pesos=[2,3]); }")
    syntax = result.syntax_graph
    assert syntax["label"] == "start"
    layer = syntax["children"][2]
    assert layer["label"] == "layer_statement"
    assert [(n["kind"], n["line"]) for n in layer["children"]] == [
        ("identifier", 3), ("value", 4), ("value", 4), ("value", 4)]
    abstract = result.ast_graph["children"][2]
    assert abstract["label"] == "capa"
    assert abstract["children"][2]["label"] == "pesos"
    assert abstract["children"][2]["children"][1]["label"] == "3"
    assert compile_source("red R {").syntax_graph is None
    multiline = compile_source("red R {\nentrada\n2;\ncapa\nsalida: densa(1); }")
    assert [s["line"] for s in multiline.ast["statements"]] == [2, 4]
    assert [n["line"] for n in multiline.ast_graph["children"][1:]] == [2, 4]
    assert multiline.ast_graph["children"][2]["children"][0]["line"] == 5


def test_error_lexico_y_sintactico_explican_ubicacion_y_valor():
    lex = compile_source("red @").diagnostics[0]
    assert (lex.category, lex.declared, lex.line, lex.column) == ("Léxico", "@", 1, 5)
    syntax = compile_source("red R {\nentrada 2\n}").diagnostics[0]
    assert (syntax.category, syntax.declared, syntax.line) == ("Sintáctico", "}", 3)
    assert ";" in syntax.expected
    eof = compile_source("red R {\n").diagnostics[0]
    assert (eof.line, eof.column, eof.declared) == (2, 1, "fin de archivo")


def test_edicion_de_pesos_identifica_solo_los_literales_incorrectos():
    result = compile_source("red R { entrada 3; capa a: densa(2,pesos=[9,\n 01]); }")
    error = result.diagnostics[0]
    assert (error.category, error.declared, error.expected) == ("Semántico", "[9,1]", "[3,2]")
    assert [(e.line, e.original, e.replacement) for e in error.edits] == [(1, "9", "3"), (2, "01", "2")]


def test_pesos_inferidos_y_explicitos_producen_el_mismo_modelo():
    explicit = compile_source("red R { entrada 3; capa a: densa(4,pesos=[3,4]); capa b: densa(2,pesos=[4,2]); }")
    inferred = compile_source("red R { entrada 3; capa a: densa(4); capa b: densa(2); }")
    assert inferred.ok and inferred.model == explicit.model
    assert inferred.python_code == explicit.python_code
    assert [(r["origen"], r["pesos declarados"], r["pesos esperados"], r["estado"]) for r in inferred.symbols] == [
        ("Inferidas", None, "[3,4]", "Válida"), ("Inferidas", None, "[4,2]", "Válida")]
    assert all(r["origen"] == "Declaradas" for r in explicit.symbols)
    assert inferred.ast["statements"][1]["rows"] is None


def test_inferencia_con_entrada_ausente_y_error_explicito():
    result = compile_source("red R { capa a: densa(4); capa b: densa(2,pesos=[5,2]); }")
    assert [r["estado"] for r in result.symbols] == ["Pendiente", "Inválida"]
    assert [d.code for d in result.diagnostics] == ["E101", "E201"]
    assert result.python_code is None


def test_traza_real_abarca_tokens_y_fin_de_archivo():
    result = compile_source("red R { entrada 2; capa a: densa(1); }\n")
    steps = result.parser_steps
    assert [(s["type"], s["value"]) for s in steps[:-1]] == [(t["tipo"], t["valor"]) for t in result.tokens]
    assert steps[0]["expected"] == ["RED"]
    assert all(s["accepted"] and s["type"] in s["expected"] for s in steps)
    assert (steps[-1]["type"], steps[-1]["line"], steps[-1]["column"]) == ("$END", 2, 1)
    assert compile_source("red @").parser_steps == []


def test_rechazo_muestra_el_terminal_esperado_y_detiene_el_parser():
    result = compile_source("red R { entrada 2 capa a: densa(1); }")
    last = result.parser_steps[-1]
    assert (last["type"], last["expected"], last["accepted"]) == ("CAPA", ["SEMICOLON"], False)
    assert last["column"] == result.diagnostics[0].column
    assert not result.syntax_graph
    assert compile_source("").parser_steps[0]["accepted"] is False


def test_literales_largos_conservan_valor_y_diagnostico():
    zeros = "0" * 5000
    assert compile_source(f"red R {{ entrada {zeros}2; capa a: densa(1); }}").ok
    large = "8" * 5000
    result = compile_source(f"red R {{ entrada 2; capa a: densa(1,pesos=[{large},1]); }}")
    assert [d.code for d in result.diagnostics] == ["E201"]
    assert result.diagnostics[0].edits[0].original == large
