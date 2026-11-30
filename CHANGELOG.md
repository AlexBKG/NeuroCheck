# Historial de cambios

## v1.3.0 — 30 de noviembre de 2026

### Compilador e interfaz

- El generador traduce cada capa del modelo validado a `nn.Linear` sin sesgo. La web permite ver, copiar y descargar Python. El CLI incorpora `--python`.
- NeuroLang acepta omitir los pesos de una capa densa. La tabla distingue dimensiones declaradas e inferidas, muestra las esperadas y señala el estado de cada capa.
- Los árboles de Lark y del AST se pueden recorrer en SVG y conservan sus vistas de texto y JSON. Seleccionar un nodo señala su línea en el editor.
- El parser LALR registra cada token, su posición, los terminales admitidos y el resultado. La interfaz permite avanzar y retroceder y consultar la gramática utilizada por Lark.
- El editor incorpora numeración de líneas, resaltado de sintaxis y navegación a los diagnósticos. En E201 se pueden corregir los literales discrepantes de una sola declaración.
- Se añadieron dos ejemplos, pruebas de compilador y navegador, capturas de ambos temas y una actualización del reporte técnico. Las 65 pruebas pasaron en Windows con Edge.

### Correcciones previas

- Se corrigieron el descubrimiento del paquete para la instalación editable y las cadenas del visualizador SVG que impedían arrancar la web con Python 3.10 y 3.11.
- El parser recibe los tokens de la tabla léxica. Los identificadores con prefijo de palabra clave se reconocen completos y los tokens anteriores a un error léxico siguen disponibles.
- La tabla de símbolos y los diagnósticos de pesos aprovechan las dimensiones conocidas de las capas posteriores cuando falta la entrada.
- El editor da prioridad a la selección o edición más reciente cuando las respuestas de ejemplos llegan fuera de orden.
- El editor muestra sus atajos de teclado. `Esc` lleva el foco a la descarga y `Mayús+Tab` permite retroceder.
- Se incorporaron pruebas de regresión del lenguaje y pruebas del editor en navegador para ambos temas.

## v1.2.0 — 11 de noviembre de 2026

### Interfaz

- Se sustituyó la interfaz Streamlit por HTML, CSS y JavaScript servidos desde Python estándar, manteniendo el mismo motor de compilación de NeuroLang.
- La barra lateral izquierda es fija y ocupa toda la altura de la ventana en escritorio; ya no se oculta ni necesita pestañas desplegables.
- Se revisaron la distribución, los márgenes, la jerarquía tipográfica y la separación entre bloques.
- Se incorporaron temas claro y oscuro con controles de sol y luna, selección guardada en el navegador y paletas completas para tablas, editor, botones y estados.
- Se mantuvo la fotografía de redes como fondo y se añadió una versión invertida para el tema oscuro.
- Se ajustó el efecto translúcido / liquid glass y el diagrama SVG para ambos temas.
- Se añadió un diseño adaptable a pantallas estrechas.

### Comportamiento y calidad

- La compilación se consulta mediante `POST /api/compile`, con ejemplos servidos por la misma aplicación.
- Se conserva `compile_source` y el conjunto de reglas del lenguaje.
- Se añadieron seis pruebas de API y de estructura del frontend: **30 pruebas aprobadas**.
- Se verificaron aspectos de presentación e interacciones en Chromium con una carga local de los archivos y respuestas de ejemplo; los endpoints se comprobaron de forma independiente.

## v1.1.0 — 10 de noviembre de 2026

- Se corrigió la geometría y el recorte del diagrama SVG.
- Se modernizó la primera interfaz Streamlit.
- Se separó `neurocheck/visualization.py` de la lógica de compilación.
- Se incorporaron pruebas de regresión visual estructural y automatización de CI.

## v1.0.0 — Versión inicial simplificada

- Se implementaron lexer, parser LALR, AST y verificación semántica de NeuroLang.
- Se añadieron diagnósticos, tabla de símbolos, interfaz y CLI.
- Se limitaron las redes a capas densas y comprobaciones de dimensiones.
