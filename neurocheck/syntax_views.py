"""Nodos con ubicación para las dos vistas educativas del compilador."""
from lark import Token, Tree


def _node(label, kind, detail, position, children=()):
    return {"label": str(label), "kind": kind, "detail": detail,
            "line": position.line, "column": position.column, "children": list(children)}


def parser_tree(item: Tree | Token) -> dict:
    if isinstance(item, Token):
        kind = "value" if item.type == "INT" else "identifier"
        return _node(item, kind, f"Token {item.type}", item)
    return _node(item.data, "rule", "Regla del árbol de Lark", item.meta,
                 (parser_tree(child) for child in item.children))


def abstract_tree(ast, tree, statement_tokens):
    name = tree.children[0]
    children = [_node(ast["name"], "identifier", "Nombre de la red", name)]
    for statement, tokens, branch in zip(ast["statements"], statement_tokens, tree.children[1:]):
        if statement["kind"] == "entrada":
            size = _node(statement["size"], "value", "Dimensión de entrada", tokens["size"])
            children.append(_node("entrada", "rule", "Declaración de entrada", branch.meta, [size]))
        else:
            fields = [_node(statement["name"], "identifier", "Nombre de la capa", tokens["name"]),
                      _node(statement["units"], "value", "Número de neuronas", tokens["units"])]
            if "rows" in tokens:
                dims = [_node(statement["rows"], "value", "Filas declaradas", tokens["rows"]),
                        _node(statement["cols"], "value", "Columnas declaradas", tokens["cols"])]
                fields.append(_node("pesos", "rule", "Dimensiones declaradas", tokens["rows"], dims))
            children.append(_node("capa", "rule", "Declaración de capa densa", branch.meta, fields))
    return _node("red", "rule", "Programa NeuroLang", tree.meta, children)
