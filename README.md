# NeuroCheck

Compilador educativo de NeuroLang para describir redes neuronales densas. Proyecto individual de Compiladores de la Universidad Nacional de Colombia, semestre 2026-2. **NeuroCheck v1.3.0** valida las dimensiones, permite recorrer el análisis y traduce una red válida a Python para PyTorch.

| Tema claro | Tema oscuro |
|---|---|
| ![Editor de NeuroLang en tema claro](assets/preview-claro.jpg) | ![Editor de NeuroLang en tema oscuro](assets/preview-oscuro.jpg) |

## Ejecutar en Windows

Desde la carpeta que contiene `app.py`, inicia el servidor con el entorno del proyecto.

```powershell
.\.venv\Scripts\python.exe app.py
```

Abre [NeuroCheck en el navegador](http://127.0.0.1:8501). Para detener el servidor usa `Ctrl+C`. Si el puerto está ocupado puedes elegir otro con `--port 8502`.

Para una instalación nueva se requiere Python 3.10 o posterior. Puedes usar `INICIAR_WINDOWS.bat` o ejecutar estos comandos.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

## Recorrido para la sustentación

1. Elige **Dimensiones inferidas** en la barra lateral. La entrada tiene tres valores, la capa oculta tiene cuatro neuronas y la salida tiene dos.
2. Abre **Pasos del parser**. Avanza desde `red` hasta el marcador de fin de archivo `$END`. Cambia al ejemplo **Error de sintaxis** para ver el rechazo de `capa` cuando se esperaba el punto y coma de la instrucción anterior.
3. En **Árbol sintáctico** o **AST**, selecciona un identificador para ver su posición y señalar su línea en el editor. Los desplegables conservan el árbol en texto y el AST en JSON. **Gramática de NeuroLang** muestra el mismo archivo que carga Lark.
4. Vuelve a **Dimensiones inferidas**. En **Tabla de símbolos** verás los pesos esperados `[3,4]` y `[4,2]`. En **Código Python** puedes ver, copiar y descargar `modelo.py`.
5. Elige **Error de pesos**. Selecciona **E201** para ir a la línea incorrecta. **Corregir pesos** modifica únicamente los literales discrepantes y vuelve a analizar el texto.

La compilación se actualiza al editar. `Tab` inserta cuatro espacios, `Mayús+Tab` retrocede al control anterior, `Esc` lleva el foco a la descarga del fuente y `Ctrl+Intro` recompila. La pestaña **Arquitectura neuronal** muestra el modelo validado. Los controles de sol y luna conservan el tema elegido en el navegador.

## NeuroLang y Python generado

```text
red MiRed {
    entrada 3;
    capa oculta: densa(4, pesos=[3,4]);
    capa salida: densa(2);
}
```

NeuroLang usa `pesos=[entradas,neuronas]`. En el ejemplo se declaran los pesos de la capa oculta. Al omitir los de salida, el compilador toma las cuatro neuronas anteriores y las dos actuales para inferir `[4,2]`. Declarar otra forma produce **E201**.

```python
import torch.nn as nn

MiRed = nn.Sequential(
    nn.Linear(3, 4, bias=False),
    nn.Linear(4, 2, bias=False),
)
```

PyTorch calcula la transformación lineal como `x · Wᵀ`. Almacena una fila de pesos por neurona de salida, por lo que el segundo `Linear` guarda un peso de forma `(2, 4)`. Solo necesitas instalar PyTorch para ejecutar el archivo generado. Un nombre de red como `class` se emite como `class_` para formar un identificador Python válido. [Referencia de torch.nn.Linear](https://docs.pytorch.org/docs/stable/generated/torch.nn.Linear.html)

## Del código fuente al código generado

| Fase y archivo | Qué hace con la entrada | Resultado visible |
|---|---|---|
| Léxico · `grammar.lark`, `compiler.py` | Lark lee el texto y reconoce palabras, nombres, enteros y signos. Omite espacios y comentarios desde `#`. | Tokens con valor, tipo, línea y columna. Un carácter inválido produce E001 y conserva los tokens anteriores. |
| Sintáctico · `compiler.py` | El parser LALR recibe esos mismos tokens. Se consultan los terminales admitidos antes de entregar cada token y el fin de archivo. | Traza hasta la aceptación o el primer rechazo (E002) y árbol de Lark si la estructura es válida. Algunas reglas y signos se omiten en ese árbol. |
| AST · `compiler.py`, `syntax_views.py` | Un `Transformer` extrae la red, la entrada y las capas, y conserva la ubicación de sus campos. | Árbol abstracto seleccionable y JSON de las declaraciones. |
| Semántico · `compiler.py` | Comprueba entrada única, presencia de capas, nombres únicos entre capas, tamaños de 1 a 64 y compatibilidad dimensional. | Tabla con entrada, neuronas, pesos declarados y esperados, origen y estado por capa. Los errores incluyen sugerencias. |
| Generación · `codegen.py` | El transpilador recorre las capas del modelo validado. | Una definición `nn.Sequential` con un `nn.Linear` sin sesgo por capa. |

Los nombres admiten letras ASCII, dígitos y guion bajo, y comienzan por letra o guion bajo. Las palabras se leen completas. Por ejemplo, `entrada3` es un solo identificador. Las palabras de NeuroLang también se admiten en posición de nombre. Si falta la entrada, la primera capa queda pendiente y las posteriores aún pueden comprobarse con las dimensiones conocidas.

Los ocho archivos de `examples/` cubren una red con pesos explícitos, una con pesos inferidos, generación con nombre Python reservado y cinco errores de carácter, sintaxis, pesos, nombre duplicado o entrada duplicada.

## Consola y pruebas

```powershell
.\.venv\Scripts\python.exe -m neurocheck.cli examples/red_inferida.neuro --python
.\.venv\Scripts\python.exe -m neurocheck.cli examples/error_sintaxis.neuro --tokens
.\.venv\Scripts\python.exe -m neurocheck.cli examples/red_correcta.neuro --arbol
.\.venv\Scripts\python.exe -m neurocheck.cli examples/red_python.neuro --json
.\.venv\Scripts\python.exe -m pytest -q
```

El CLI devuelve código de salida 1 cuando encuentra errores. Con `--python`, los diagnósticos van a la salida de error. El extra de navegador permite ejecutar también las pruebas de interacción.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[test,browser]"
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pytest -q
```

En Windows con Edge instalado, el comando equivalente es `python -m pytest --browser-channel msedge -q` dentro del entorno virtual. La configuración de GitHub Actions ejecuta Chromium en Python 3.10 y 3.12. Los resultados de la verificación local se detallan en el [reporte técnico](docs/entregables/REPORTE_TECNICO_NeuroCheck.md).

## Organización y alcance

- `neurocheck/` contiene el compilador, los árboles, el generador de Python, el CLI y el diagrama SVG de la arquitectura neuronal.
- `app.py` sirve los ejemplos, la gramática y el resultado JSON de `POST /api/compile`. Escucha en `127.0.0.1` por defecto.
- `web/` contiene la página y los temas. `app.js` presenta los resultados, `editor.js` aplica colores y correcciones por posición, y `trees.js` dibuja los árboles SVG.
- `tests/` cubre compilación, generación, visualización, API e interacciones en navegador. `assets/` conserva el fondo, el icono y las capturas.
- `docs/entregables/` contiene el [reporte técnico en PDF](docs/entregables/Reporte_Tecnico_NeuroCheck.pdf) y la presentación de v1.2.0.

El lenguaje describe la estructura y las dimensiones de capas densas secuenciales. Los valores numéricos de las matrices, las activaciones y el entrenamiento quedan fuera de su alcance. El diagrama neuronal resume las redes grandes para conservar la legibilidad. La traza registra aceptación por token. Las operaciones internas de desplazamiento y reducción quedan a cargo de Lark.

## Referencias y créditos

- Gramática, transformación del árbol y API interactiva. [Documentación de Lark](https://lark-parser.readthedocs.io/en/stable/classes.html#lark.parsers.lalr_interactive_parser.InteractiveParser.accepts)
- Constructor lineal y convención de pesos. [Documentación de PyTorch](https://docs.pytorch.org/docs/stable/generated/torch.nn.Linear.html)
- Pruebas de interfaz en navegador. [Playwright para Python](https://playwright.dev/python/)
- Fotografía de fondo de Alina Grubnyak, proporcionada para el proyecto. Archivo de origen `alina-grubnyak-ZiQkhI7417A-unsplash.jpg` (Unsplash).

## Video de demostración

[Ver video del proyecto]((https://youtu.be/pu_h7OPTy3E))

## Reporte técnico

- [Reporte técnico en PDF](docs/entregables/Reporte_Tecnico_NeuroCheck.pdf)
- [Reporte técnico en Markdown](docs/entregables/REPORTE_TECNICO_NeuroCheck.md)
