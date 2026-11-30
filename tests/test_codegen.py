import ast

import pytest

from neurocheck import compile_source
from neurocheck.cli import main


@pytest.mark.parametrize(("name", "target"), [
    ("MiRed", "MiRed"), ("class", "class_"), ("None", "None_"),
    ("nn", "nn_"), ("__debug__", "__debug___"),
])
def test_genera_secuencial_python_valido(name, target):
    source = f"red {name} {{ entrada 3; capa a: densa(4,pesos=[3,4]); capa b: densa(2,pesos=[4,2]); }}"
    code = compile_source(source).python_code
    compile(code, "<NeuroLang>", "exec")
    assignment = ast.parse(code).body[1]
    assert assignment.targets[0].id == target
    assert ast.unparse(assignment.value.func) == "nn.Sequential"
    assert [ast.unparse(call) for call in assignment.value.args] == [
        "nn.Linear(3, 4, bias=False)", "nn.Linear(4, 2, bias=False)",
    ]


@pytest.mark.parametrize("source", ["red @", "red R {", "red R {}"])
def test_error_de_cualquier_fase_impide_generar(source):
    assert compile_source(source).as_dict()["python_code"] is None


def test_cli_separa_programa_python_de_diagnosticos(tmp_path, capsys):
    program = tmp_path / "red.neuro"
    program.write_text("red class { entrada 3; capa salida: densa(2); }", encoding="utf-8")
    assert main([str(program), "--python"]) == 0
    output = capsys.readouterr()
    assert "class_ = nn.Sequential(" in output.out and output.err == ""
    compile(output.out, str(program), "exec")
    program.write_text("red R { entrada 3; capa salida: densa(2,pesos=[9,2]); }", encoding="utf-8")
    assert main([str(program), "--python"]) == 1
    output = capsys.readouterr()
    assert output.out == "" and "E201" in output.err and "[3,2]" in output.err
