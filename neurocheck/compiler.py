"""Análisis léxico, parsing LALR, AST, validación dimensional y generación de Python."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

from lark import Lark, Token, Transformer, UnexpectedCharacters, UnexpectedInput, v_args

from .codegen import generate_python
from .syntax_views import abstract_tree, parser_tree


@dataclass(frozen=True)
class SourceEdit:
    line: int
    column: int
    original: str
    replacement: str


@dataclass(frozen=True)
class Diagnostic:
    code: str
    message: str
    line: int = 0
    column: int = 0
    suggestion: str = ""
    declared: str | None = None
    expected: str | None = None
    edits: tuple[SourceEdit, ...] = ()

    @property
    def category(self) -> str:
        return {"E001": "Léxico", "E002": "Sintáctico"}.get(self.code, "Semántico")


@dataclass(frozen=True)
class Layer:
    name: str
    units: int
    weight_rows: int
    weight_cols: int
    line: int


@dataclass(frozen=True)
class Model:
    name: str
    input_dim: int
    layers: list[Layer]


@dataclass
class CompilationResult:
    tokens: list[dict[str, Any]] = field(default_factory=list)
    parse_tree: str = ""
    ast: dict[str, Any] = field(default_factory=dict)
    symbols: list[dict[str, Any]] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)
    model: Model | None = None
    python_code: str | None = None
    syntax_graph: dict | None = None
    ast_graph: dict | None = None
    parser_steps: list[dict] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.model is not None and not self.diagnostics

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "tokens": self.tokens,
            "parse_tree": self.parse_tree,
            "ast": self.ast,
            "symbols": self.symbols,
            "diagnostics": [dict(asdict(d), category=d.category) for d in self.diagnostics],
            "model": asdict(self.model) if self.model is not None else None,
            "python_code": self.python_code,
            "syntax_graph": self.syntax_graph,
            "ast_graph": self.ast_graph,
            "parser_steps": self.parser_steps,
        }


@lru_cache(maxsize=1)
def grammar_source() -> str:
    return Path(__file__).with_name("grammar.lark").read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def _parser() -> Lark:
    return Lark(grammar_source(), parser="lalr", lexer="basic", propagate_positions=True)


def _integer(token: Token) -> int | str:
    digits = token.lstrip("0") or "0"
    try:
        return int(digits)
    except ValueError:
        # Si supera el límite de conversión de Python, conservamos el literal para el diagnóstico.
        return digits


def _valid_dimension(value) -> bool:
    return isinstance(value, int) and 1 <= value <= 64


class _ToAst(Transformer):
    """Transforma un árbol de Lark en sentencias sencillas para la semántica."""
    def __init__(self):
        super().__init__()
        self.statement_tokens = []

    @v_args(meta=True)
    def input_statement(self, meta, children):
        number = children[0]
        self.statement_tokens.append({"size": number})
        return {"kind": "entrada", "size": _integer(number), "line": meta.line}

    @v_args(meta=True)
    def layer_statement(self, meta, children):
        name, count, *weights = children
        self.statement_tokens.append(dict(zip(("name", "units", "rows", "cols"), children)))
        rows, cols = (_integer(n) for n in weights) if weights else (None, None)
        return {"kind": "capa", "name": str(name), "units": _integer(count),
                "rows": rows, "cols": cols, "line": meta.line}

    def start(self, children):
        return {"kind": "red", "name": str(children[0]), "statements": children[1:]}


def _terminal_label(name):
    labels = {"$END": "fin de archivo", "INT": "entero", "NAME": "identificador"}
    if name in labels:
        return labels[name]
    return f"«{_parser().get_terminal(name).pattern.value}»"


def _diagnostic_for_exception(exc: UnexpectedInput, source: str, expected=()) -> Diagnostic:
    if isinstance(exc, UnexpectedCharacters):
        char = source[exc.pos_in_stream]
        return Diagnostic("E001", f"El carácter «{char}» no pertenece a NeuroLang.", exc.line, exc.column,
                          "Elimina el carácter o sustitúyelo por un símbolo de la gramática.", char)
    token = exc.token
    line, column = token.line, token.column
    value = str(token)
    if token.type == "$END":
        line, column = source.count("\n") + 1, len(source.rsplit("\n", 1)[-1]) + 1
        value = "fin de archivo"
    required = ", ".join(_terminal_label(name) for name in sorted(expected or exc.expected))
    return Diagnostic("E002", f"Se encontró «{value}» en una posición inesperada.", line, column,
                      f"Revisa esta posición. El parser admite {required}.", value, required)


def compile_source(source: str) -> CompilationResult:
    """Analiza una cadena y devuelve datos para CLI, pruebas e interfaz."""
    result = CompilationResult()
    parser = _parser()

    # El parser recibe los mismos tokens que se muestran en la tabla léxica.
    tokens: list[Token] = []
    try:
        for token in parser.lex(source):
            tokens.append(token)
            result.tokens.append({
                "tipo": token.type, "valor": str(token), "linea": token.line, "columna": token.column,
            })

    except UnexpectedInput as exc:
        result.diagnostics.append(_diagnostic_for_exception(exc, source))
        return result

    # El fin de archivo también es una entrada real del parser LALR.
    tokens.append(Token("$END", "", line=source.count("\n") + 1, column=len(source.rsplit("\n", 1)[-1]) + 1))
    analysis = parser.parse_interactive("")
    for token in tokens:
        expected = sorted(analysis.accepts())
        step = {"type": token.type, "value": str(token), "line": token.line, "column": token.column,
                "expected": expected, "accepted": False}
        result.parser_steps.append(step)
        try:
            tree = analysis.feed_token(token)
        except UnexpectedInput as exc:
            result.diagnostics.append(_diagnostic_for_exception(exc, source, expected))
            return result
        step["accepted"] = True
    result.parse_tree = tree.pretty()
    transformer = _ToAst()
    result.ast = transformer.transform(tree)
    result.syntax_graph = parser_tree(tree)
    result.ast_graph = abstract_tree(result.ast, tree, transformer.statement_tokens)

    _validate(result, transformer.statement_tokens)
    if result.ok:
        result.python_code = generate_python(result.model)
    return result


def _validate(result, statement_tokens):
    statements = list(zip(result.ast["statements"], statement_tokens))
    inputs = [(item, fields) for item, fields in statements if item["kind"] == "entrada"]
    layers_raw = [(item, fields) for item, fields in statements if item["kind"] == "capa"]

    def error(code, message, token=None, suggestion="", declared=None, expected=None, edits=()):
        line, column = (token.line, token.column) if token is not None else (0, 0)
        result.diagnostics.append(Diagnostic(code, message, line, column, suggestion, declared, expected, edits))

    if not inputs:
        error("E101", "La red debe declarar una entrada.", suggestion="Añada: entrada 2;")
    for _, fields in inputs[1:]:
        error("E103", "La entrada está declarada más de una vez.", fields["size"],
              "Deje una única instrucción entrada.")
    if not layers_raw:
        error("E102", "La red debe contener al menos una capa densa.",
              suggestion="Añada: capa salida: densa(1, pesos=[2,1]);")

    input_dim = inputs[0][0]["size"] if inputs else None
    if input_dim is not None and not _valid_dimension(input_dim):
        error("E105", "El tamaño de entrada está fuera del intervalo permitido.", inputs[0][1]["size"],
              "Elige una dimensión de entrada de 1 a 64.", str(input_dim), "1 a 64")

    names: set[str] = set()
    layers: list[Layer] = []
    previous = input_dim
    for item, fields in layers_raw:
        name, units = item["name"], item["units"]
        explicit = item["rows"] is not None
        declared = f"[{item['rows']},{item['cols']}]" if explicit else None
        expected = f"[{previous},{units}]" if previous is not None else "?"
        prior_errors = len(result.diagnostics)
        if name in names:
            error("E104", f"Nombre de capa repetido: '{name}'.", fields["name"],
                  "Use un identificador diferente para cada capa.")
        names.add(name)
        if not _valid_dimension(units):
            error("E106", f"La cantidad de neuronas de '{name}' está fuera de rango.", fields["units"],
                  "Elige entre 1 y 64 neuronas.", str(units), "1 a 64")
        if explicit and previous is not None and (item["rows"], item["cols"]) != (previous, units):
            edits = []
            if _valid_dimension(previous) and _valid_dimension(units):
                for key, dimension in [("rows", previous), ("cols", units)]:
                    if item[key] != dimension:
                        token = fields[key]
                        edits.append(SourceEdit(token.line, token.column, str(token), str(dimension)))
            error("E201", f"Pesos incompatibles en '{name}'.", fields["rows"],
                  f"Cambie a pesos={expected}." if edits else "Corrige primero las dimensiones de las capas.",
                  declared, expected, tuple(edits))
        status = "Pendiente" if previous is None else "Válida"
        if len(result.diagnostics) > prior_errors or (previous is not None and not _valid_dimension(previous)):
            status = "Inválida"
        result.symbols.append({
            "capa": name, "entradas": previous if previous is not None else "?",
            "neuronas": units, "pesos declarados": declared, "pesos esperados": expected,
            "origen": "Declaradas" if explicit else "Inferidas", "estado": status,
        })
        if previous is not None:
            layers.append(Layer(name, units, previous, units, item["line"]))
        previous = units

    if input_dim is not None and not result.diagnostics:
        result.model = Model(result.ast["name"], input_dim, layers)
