"""Interfaz de consola para NeuroCheck. Ejecutar: python -m neurocheck.cli ..."""
import argparse
import json
import sys
from pathlib import Path

from .compiler import compile_source


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="NeuroCheck: análisis de redes NeuroLang")
    parser.add_argument("archivo", type=Path, help="Archivo .neuro que se va a analizar")
    parser.add_argument("--tokens", action="store_true", help="Mostrar tokens")
    parser.add_argument("--arbol", action="store_true", help="Mostrar árbol sintáctico")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="Mostrar resultado completo como JSON")
    output.add_argument("--python", action="store_true", help="Mostrar el código PyTorch de la red válida")
    args = parser.parse_args(argv)
    try:
        source = args.archivo.read_text(encoding="utf-8")
    except OSError as exc:
        parser.error(str(exc))
    result = compile_source(source)
    if args.json:
        print(json.dumps(result.as_dict(), indent=2, ensure_ascii=False))
    elif args.python and result.ok:
        print(result.python_code, end="")
    else:
        stream = sys.stderr if args.python else sys.stdout
        print(f"NeuroCheck · {args.archivo}", file=stream)
        print(f"Tokens: {len(result.tokens)} · Capas: {len(result.symbols)}", file=stream)
        if args.tokens:
            for token in result.tokens:
                print(f"  [{token['tipo']}] {token['valor']!r} ({token['linea']}:{token['columna']})", file=stream)
        if args.arbol:
            print("\nÁrbol sintáctico:\n" + (result.parse_tree or "No disponible"), file=stream)
        if result.ok:
            print(f"ANÁLISIS CORRECTO: red '{result.model.name}' · dimensiones compatibles")
        else:
            for diagnostic in result.diagnostics:
                where = f"línea {diagnostic.line}, columna {diagnostic.column}" if diagnostic.line else "configuración"
                print(f"[{diagnostic.code}] {diagnostic.category} · {where} · {diagnostic.message}", file=stream)
                if diagnostic.expected:
                    print(f"  Encontrado: {diagnostic.declared} · Esperado: {diagnostic.expected}", file=stream)
                if diagnostic.suggestion:
                    print(f"  Sugerencia: {diagnostic.suggestion}", file=stream)
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
