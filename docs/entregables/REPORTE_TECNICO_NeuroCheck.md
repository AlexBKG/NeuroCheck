# NeuroCheck y el lenguaje NeuroLang

**Reporte técnico del proyecto final de Compiladores**

Universidad Nacional de Colombia · Semestre 2026-2

**Autor e integrante único** · Adrian Alexander Benavides Caguasango

**Versión evaluada** · 1.3.0 · 30 de noviembre de 2026

## 1. Problema

Una capa densa con dos neuronas que recibe cuatro valores requiere una matriz de pesos de dimensiones `[4,2]` en NeuroLang. Un programa que declare `[5,2]` puede cumplir la gramática y aun así describir una arquitectura incompatible. NeuroCheck detecta esa diferencia antes de ejecutar una red. Si la descripción es válida, genera su definición en Python para PyTorch.

## 2. Arquitectura y decisiones de diseño

El compilador se ejecuta en Python. El CLI y el servidor HTTP llaman a la misma función, `compile_source`. La interfaz muestra los resultados con HTML, CSS, JavaScript y SVG. La sección de gramática lee el mismo archivo `grammar.lark` que utiliza Lark.

- **Léxico.** El lexer entrega tokens con tipo, valor, línea y columna. Omite los espacios y los comentarios. Ante un carácter inválido conserva los tokens anteriores y emite E001.
- **Sintaxis.** El parser LALR interactivo recibe esos tokens y el fin de archivo. Antes de cada entrega, `accepts()` informa qué terminales admite. La traza registra la aceptación o el primer rechazo (E002). El árbol de Lark refleja sus reglas de construcción y puede omitir signos.
- **AST.** Un transformador extrae la red, la entrada y las capas. La vista gráfica vincula las declaraciones y los valores con el fuente. El árbol de Lark y el AST también pueden consultarse en texto y JSON, respectivamente.
- **Semántica.** Se comprueban la entrada única, la presencia de capas, sus nombres, el rango de 1 a 64 y la compatibilidad dimensional. La tabla de símbolos conserva por capa la forma declarada, la esperada, el origen y el estado.
- **Generación.** El módulo `codegen.py` recorre el modelo validado y emite un `nn.Sequential` con una capa `nn.Linear` sin sesgo por declaración. Los nombres conflictivos se adaptan, por ejemplo, `class` pasa a `class_`.

## 3. Aporte original y ejemplo

El aporte del proyecto es el diseño de NeuroLang y su regla de propagación dimensional. La salida de una capa determina la entrada de la siguiente. La misma regla comprueba los pesos declarados o infiere los que se omiten.

```text
red MiRed {
    entrada 3;
    capa oculta: densa(4, pesos=[3,4]);
    capa salida: densa(2);
}
```

La segunda capa espera `[4,2]` y genera `nn.Linear(4, 2, bias=False)`. PyTorch almacena su matriz como `(2, 4)`, una fila por neurona de salida, porque calcula `x · Wᵀ`. Si se declara `[5,2]`, E201 señala la discrepancia y el editor puede corregir únicamente el literal `5`.

## 4. Pruebas y resultados

En Windows, con Python 3.12.14, Lark 1.3.1 y Microsoft Edge 158, la ejecución completa de pytest aprobó **65 pruebas**, con cero fallos y cero omisiones. Se distribuyen en 23 del compilador, 9 de generación y CLI, 8 de árboles, diagnósticos, inferencia y traza, 6 del diagrama neuronal y 19 del servidor y la web. Las 46 ajenas a la web también pasaron con Python 3.14.5.

- **Compatibilidad.** Los seis ejemplos previos conservaron su resultado. Las redes explícita e inferida producen las mismas capas y el mismo Python. Un error léxico, sintáctico o semántico impide la generación.
- **Interfaz.** Playwright comprobó temas, teclado, navegación de árboles y diagnósticos, corrección de pesos con comentarios y varias declaraciones, pasos del parser, gramática, portapapeles y contenido del archivo descargado. A 390 píxeles, el árbol se desplaza dentro de su panel.
- **Ejecución del código generado.** Una comprobación adicional con PyTorch 2.15.0 para CPU ejecutó los tres ejemplos válidos con cinco muestras por lote. Los ejemplos explícito e inferido dieron salida `(5, 2)` y pesos `(4, 3)` y `(2, 4)`. El ejemplo `class_` dio salida `(5, 1)`. PyTorch se instaló solo para esta comprobación.

Para reproducir la suite completa con los extras de pruebas y Edge instalado, usa `python -m pytest --browser-channel msedge -q`. El README incluye las instrucciones para Chromium y un recorrido de la demostración.

## 5. Limitaciones y trabajo futuro

El lenguaje cubre capas densas secuenciales. El compilador comprueba dimensiones y genera la estructura de la red. Los valores de los pesos, las activaciones y el entrenamiento quedan fuera del alcance. La traza registra el consumo de tokens hasta el primer error sintáctico. Un trabajo futuro sería recuperar el parser en el punto y coma para diagnosticar varias sentencias en una sola pasada.

## 6. Contribución individual

Adrian Alexander Benavides Caguasango es el autor del diseño original del DSL y del verificador dimensional. El proyecto individual integra Lark con reglas semánticas propias. Se utilizó ChatGPT como apoyo en el desarrollo anterior y Codex para implementar, probar y documentar la versión 1.3.0. [Repositorio del proyecto](https://github.com/AlexBKG/NeuroCheck)

## 7. Referencias y herramientas

- Curso de Compiladores, proyecto final 2026-2. Enunciado y rúbrica suministrados por el docente.
- Parser interactivo y consulta de terminales admitidos. [API de Lark](https://lark-parser.readthedocs.io/en/stable/classes.html#lark.parsers.lalr_interactive_parser.InteractiveParser.accepts)
- Transformación lineal y forma de los pesos. [PyTorch Linear](https://docs.pytorch.org/docs/stable/generated/torch.nn.Linear.html)
- Lenguaje de implementación y herramientas de verificación. [Python](https://docs.python.org/3/), [pytest](https://docs.pytest.org/) y [Playwright](https://playwright.dev/python/)
- Interfaz con HTML, CSS, JavaScript y SVG. [MDN Web Docs](https://developer.mozilla.org/). Fotografía de fondo de Alina Grubnyak (Unsplash), proporcionada para el proyecto.
