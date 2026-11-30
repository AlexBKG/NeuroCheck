/* Interfaz de NeuroCheck. El servidor ejecuta las fases del compilador. */
'use strict';

const $ = (selector) => document.querySelector(selector);
const editor = $('#source-editor');
const exampleSelect = $('#example-select');
const lightButton = $('#light-theme');
const darkButton = $('#dark-theme');
const resultStatus = $('#compile-status');
const phaseContent = $('#phase-content');
const diagramContainer = $('#diagram-container');

let currentResult = null;
let compiledSource = null;
let currentPhase = 'tokens';
let traceIndex = 0;
let editorRevision = 0;
let loadingExample = false;
let typingTimer;

const phaseDescriptions = {
  tokens: 'El editor aporta el código fuente. El lexer lo separa en tokens con tipo, valor, línea y columna.',
  trace: 'El parser LALR recibe los tokens en orden. Cada paso muestra los terminales que admitía y el resultado de procesar el token. $END representa el fin del archivo.',
  tree: 'El parser reconoce las producciones y construye este árbol de Lark. Algunas reglas se simplifican y parte de la puntuación se omite.',
  ast: 'El transformador toma el árbol de Lark y conserva en el árbol de sintaxis abstracta (AST) la red, las declaraciones y sus valores para el análisis semántico.',
  symbols: 'La semántica recorre el AST. Cada capa recibe tantas entradas como neuronas tenga la anterior. Se comprueban los pesos declarados o se infiere su forma. El estado se refiere a esa capa.',
  python: 'En la generación de código, NeuroCheck actúa como transpilador de NeuroLang a Python. El generador recibe el modelo validado y emite una capa lineal de PyTorch por cada capa densa.'
};

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>"']/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[character]);
}

function setTheme(mode) {
  const theme = mode === 'dark' ? 'dark' : 'light';
  document.documentElement.dataset.theme = theme;
  lightButton.setAttribute('aria-pressed', String(theme === 'light'));
  darkButton.setAttribute('aria-pressed', String(theme === 'dark'));
  document.querySelector('meta[name="theme-color"]').content = theme === 'dark' ? '#0d161b' : '#e9eae7';
  try { localStorage.setItem('neurocheck-theme', theme); } catch (_) { /* storage optional */ }
  if (editor.value) compileNow();
}

function showBusy() {
  $('#status-title').textContent = 'Analizando el código...';
  $('#status-description').textContent = 'Comprobando tokens, gramática y dimensiones.';
  $('#status-icon').textContent = '··';
  resultStatus.className = 'result-status';
}

function renderResult(result) {
  if (compiledSource !== editor.value) {
    const steps = result.parser_steps;
    traceIndex = steps.length && !steps[steps.length - 1].accepted ? steps.length - 1 : 0;
  }
  currentResult = result;
  compiledSource = editor.value;
  $('#token-count').textContent = result.tokens?.length ?? 0;
  $('#error-count').textContent = result.diagnostics?.length ?? 0;
  $('#layer-count').textContent = result.model?.layers?.length ??
    (result.ast?.statements ?? []).filter(item => item.kind === 'capa').length;

  const good = Boolean(result.ok);
  resultStatus.className = 'result-status ' + (good ? 'success' : 'error');
  $('#status-icon').textContent = good ? '✓' : '!';
  $('#status-title').textContent = good ? 'Configuración válida' : 'Se encontraron errores';
  $('#status-description').textContent = good
    ? 'La gramática y las dimensiones de cada capa fueron verificadas.'
    : 'Consulta los diagnósticos y sus sugerencias.';

  $('#model-summary').innerHTML = good
    ? `Red <strong>${escapeHtml(result.model.name)}</strong> · ${result.model.layers.length} capa(s) densa(s).`
    : '';

  const diagnostics = result.diagnostics || [];
  paintSource(editor.value, diagnostics);
  const list = $('#diagnostics');
  list.replaceChildren();
  for (const d of diagnostics) {
    const card = document.createElement('div');
    card.className = 'diagnostic';
    const title = d.line ? document.createElement('button') : document.createElement('strong');
    title.textContent = d.code + ' · ' + d.category + (d.line ? ' · Línea ' + d.line + ', columna ' + d.column : ' · Configuración');
    if (d.line) {
      title.className = 'diagnostic-link';
      title.onclick = () => markSource(d.line, d.column, true);
    }
    card.append(title, document.createTextNode(d.message));
    if (d.expected) {
      const values = document.createElement('small');
      values.textContent = 'Encontrado: ' + d.declared + ' · Esperado: ' + d.expected;
      card.append(values);
    }
    const hint = document.createElement('small');
    hint.textContent = d.suggestion;
    card.append(hint);
    if (d.edits.length) {
      const fix = document.createElement('button');
      fix.className = 'secondary-button';
      fix.textContent = 'Corregir pesos';
      fix.onclick = () => {
        if (result === currentResult && editor.value === compiledSource) applyWeightEdits(editor, d.edits);
      };
      card.append(fix);
    }
    list.append(card);
  }
  renderPhase();
  renderArchitecture();
}

function renderFailure(message) {
  $('#token-count').textContent = '—';
  $('#error-count').textContent = '—';
  $('#layer-count').textContent = '—';
  resultStatus.className = 'result-status error';
  $('#status-icon').textContent = '!';
  $('#status-title').textContent = 'No se pudo analizar el código';
  $('#status-description').textContent = message;
  $('#model-summary').textContent = '';
  $('#diagnostics').textContent = '';
  currentResult = null;
  compiledSource = null;
  paintSource(editor.value);
  renderPhase();
  renderArchitecture();
}

async function compileNow() {
  if (loadingExample) return;
  clearTimeout(typingTimer);
  const revision = ++editorRevision;
  showBusy();
  try {
    const response = await fetch('/api/compile', {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({source: editor.value, theme: document.documentElement.dataset.theme})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Solicitud inválida');
    if (revision !== editorRevision) return;
    renderResult(data);
  } catch (error) {
    if (revision !== editorRevision) return;
    renderFailure(`Comprueba que el servidor esté activo. Detalle: ${error.message}`);
  }
}

function scheduleCompile() {
  ++editorRevision;
  loadingExample = false;
  clearSourceResults();
  clearTimeout(typingTimer);
  typingTimer = setTimeout(compileNow, 240);
}

function clearSourceResults() {
  currentResult = null;
  compiledSource = null;
  paintSource(editor.value);
  $('#model-summary').textContent = '';
  $('#diagnostics').textContent = '';
  for (const id of ['#token-count', '#error-count', '#layer-count']) $(id).textContent = '—';
  showBusy();
  renderPhase();
  renderArchitecture();
}

function renderTable(rows, columns) {
  if (!rows.length) return '<p class="empty-state">No hay datos disponibles para esta fase.</p>';
  return `<div class="table-wrap"><table class="data-table"><thead><tr>${columns.map(
    col => `<th scope="col">${escapeHtml(col.label)}</th>`).join('')}</tr></thead><tbody>${rows.map(
    row => `<tr>${columns.map(col => `<td>${escapeHtml(row[col.key])}</td>`).join('')}</tr>`
  ).join('')}</tbody></table></div>`;
}

function markSource(line, column, focus = false) {
  if (!line || editor.value !== compiledSource) return;
  const offset = sourceOffset(editor.value, line, column);
  if (offset < 0) return;
  if (focus) {
    const end = editor.value.indexOf('\n', offset);
    editor.focus();
    editor.setSelectionRange(offset, end < 0 ? editor.value.length : end);
  }
  if (focus || document.activeElement !== editor) {
    editor.scrollTop = Math.max(0, (line - 2) * parseFloat(getComputedStyle(editor).lineHeight));
  }
  paintSource(editor.value, currentResult.diagnostics, line);
}

function renderTrace(data) {
  const steps = data.parser_steps;
  if (!steps.length) {
    phaseContent.innerHTML = '<p class="empty-state">El análisis se detuvo en la fase léxica, antes de alimentar el parser.</p>';
    return;
  }
  phaseContent.innerHTML = '<div class="trace-panel"><div class="phase-actions">' +
    '<button class="secondary-button" id="trace-back">Anterior</button><button class="secondary-button" id="trace-next">Siguiente</button>' +
    '<span id="trace-count"></span></div><progress id="trace-progress" aria-label="Progreso sobre los tokens y el fin de archivo"></progress>' +
    '<div id="trace-current" aria-live="polite"></div></div>';
  const back = $('#trace-back'), next = $('#trace-next');
  function show() {
    const step = steps[traceIndex];
    back.disabled = traceIndex === 0;
    next.disabled = traceIndex === steps.length - 1;
    $('#trace-count').textContent = 'Paso ' + (traceIndex + 1) + ' de ' + steps.length + ' registrados';
    const progress = $('#trace-progress');
    progress.max = data.tokens.length + 1;
    progress.value = traceIndex + 1;
    $('#trace-current').innerHTML = '<strong class="trace-outcome ' + (step.accepted ? 'accepted' : 'rejected') + '">' +
      (step.accepted ? 'Aceptado' : 'Rechazado') + '</strong> <code>' + escapeHtml(step.value || 'fin de archivo') +
      '</code> · ' + escapeHtml(step.type) + ' · Línea ' + step.line + ', columna ' + step.column +
      '<p>Terminales admitidos antes de este paso</p><div class="terminal-list">' +
      step.expected.map(t => '<code>' + escapeHtml(t) + '</code>').join('') + '</div>';
    markSource(step.line, step.column);
  }
  back.onclick = () => { traceIndex--; show(); };
  next.onclick = () => { traceIndex++; show(); };
  show();
}

function renderPhase() {
  $('#phase-description').textContent = phaseDescriptions[currentPhase];
  const data = currentResult;
  if (currentPhase === 'python') {
    phaseContent.replaceChildren();
    if (!data?.python_code) {
      phaseContent.insertAdjacentHTML('beforeend', '<p class="empty-state">Compila una red válida para obtener su código Python.</p>');
      return;
    }
    phaseContent.insertAdjacentHTML('beforeend',
      '<div class="phase-actions"><button class="secondary-button" id="copy-python">Copiar código</button>' +
      '<button class="secondary-button" id="download-python">Descargar .py</button><span id="copy-status" role="status"></span></div>' +
      '<pre class="code-output" id="python-output"></pre><p class="phase-note">NeuroLang usa [entradas, neuronas]. PyTorch guarda una fila por neurona de salida y calcula x · Wᵀ. Por eso el peso interno tiene forma [neuronas, entradas].</p>');
    $('#python-output').textContent = data.python_code;
    $('#download-python').onclick = () => downloadText(data.python_code, 'modelo.py');
    $('#copy-python').onclick = async () => {
      const status = $('#copy-status');
      try {
        await navigator.clipboard.writeText(data.python_code);
        status.textContent = 'Código copiado.';
      } catch {
        const output = $('#python-output');
        if (!output) return;
        const range = document.createRange();
        range.selectNodeContents(output);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        status.textContent = 'Código seleccionado. Usa el atajo de copiar.';
      }
    };
    return;
  }
  if (!data) { phaseContent.innerHTML = '<p class="empty-state">El resultado aparecerá aquí cuando se compile el programa.</p>'; return; }
  if (currentPhase === 'tokens') {
    phaseContent.innerHTML = renderTable(data.tokens || [], [
      {key:'tipo',label:'Tipo'}, {key:'valor',label:'Valor'},
      {key:'linea',label:'Línea'}, {key:'columna',label:'Columna'}
    ]);
  } else if (currentPhase === 'trace') {
    renderTrace(data);
  } else if (currentPhase === 'tree' || currentPhase === 'ast') {
    const syntax = currentPhase === 'tree';
    const graph = syntax ? data.syntax_graph : data.ast_graph;
    if (!graph) {
      phaseContent.innerHTML = '<p class="empty-state">El árbol estará disponible al completar el análisis sintáctico.</p>';
      return;
    }
    phaseContent.innerHTML = '<div class="tree-view"></div><details class="tree-raw"><summary>' +
      (syntax ? 'Ver árbol en texto' : 'Ver AST en JSON') + '</summary><pre class="code-output"></pre></details>';
    renderTree(phaseContent.querySelector('.tree-view'), graph, markSource);
    phaseContent.querySelector('pre').textContent = syntax ? data.parse_tree : JSON.stringify(data.ast, null, 2);
  } else if (currentPhase === 'symbols') {
    phaseContent.innerHTML = renderTable((data.symbols || []).map(row => ({
      ...row, 'pesos declarados': row['pesos declarados'] ?? '—'
    })), [
      {key:'capa',label:'Capa'}, {key:'entradas',label:'Entradas'},
      {key:'neuronas',label:'Neuronas'}, {key:'pesos declarados',label:'Pesos declarados'},
      {key:'pesos esperados',label:'Pesos esperados'}, {key:'origen',label:'Origen'}, {key:'estado',label:'Estado'}
    ]);
  }
}

function renderArchitecture() {
  const data = currentResult;
  if (!data?.ok || !data.diagram_svg) {
    diagramContainer.innerHTML = '<p class="empty-state">Corrige los errores de compilación para ver la arquitectura.</p>';
    $('#diagram-note').textContent = '';
    $('#layer-table').innerHTML = '';
    return;
  }
  // SVG se construye en Python a partir de datos validados y etiquetas escapadas.
  diagramContainer.innerHTML = data.diagram_svg;
  $('#diagram-note').textContent = data.diagram_note;
  const rows = [{name:'Entrada', units:data.model.input_dim},
    ...data.model.layers.map(layer => ({name:layer.name, units:layer.units}))];
  $('#layer-table').innerHTML = renderTable(rows, [
    {key:'name',label:'Capa'}, {key:'units',label:'Neuronas'}
  ]);
}

async function loadExample(name) {
  const revision = ++editorRevision;
  clearTimeout(typingTimer);
  loadingExample = true;
  clearSourceResults();
  try {
    const response = await fetch('/api/example?name=' + encodeURIComponent(name));
    if (!response.ok) throw new Error('No se pudo cargar el ejemplo.');
    const data = await response.json();
    if (revision !== editorRevision) return;
    editor.value = data.source;
    paintSource(editor.value);
  } catch (error) {
    if (revision === editorRevision) {
      loadingExample = false;
      renderFailure(error.message);
    }
    return;
  }
  loadingExample = false;
  await compileNow();
}

function downloadText(text, filename) {
  const blob = new Blob([text], {type:'text/plain;charset=utf-8'});
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

async function initialize() {
  const initialRevision = editorRevision;
  const saved = (() => { try { return localStorage.getItem('neurocheck-theme'); } catch (_) { return null; } })();
  document.documentElement.dataset.theme = saved === 'dark' ? 'dark' : 'light';
  lightButton.setAttribute('aria-pressed', String(saved !== 'dark'));
  darkButton.setAttribute('aria-pressed', String(saved === 'dark'));
  document.querySelector('meta[name="theme-color"]').content = saved === 'dark' ? '#0d161b' : '#e9eae7';
  try {
    const response = await fetch('/api/examples');
    if (!response.ok) throw new Error('No se encontró la lista de ejemplos.');
    const {examples} = await response.json();
    exampleSelect.innerHTML = examples.map(name => `<option value="${escapeHtml(name)}">${escapeHtml(name)}</option>`).join('');
    if (initialRevision === editorRevision) await loadExample(examples[0]);
  } catch (error) {
    if (initialRevision === editorRevision) renderFailure(error.message);
  }
}

editor.addEventListener('input', scheduleCompile);
editor.addEventListener('scroll', syncSourceScroll);
editor.addEventListener('keydown', event => {
  if (event.isComposing) return;
  if (event.key === 'Escape') {
    $('#download-btn').focus();
  } else if (event.key === 'Tab' && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey) {
    event.preventDefault();
    const start = editor.selectionStart;
    editor.setRangeText('    ', start, editor.selectionEnd, 'end');
    scheduleCompile();
  } else if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
    event.preventDefault();
    compileNow();
  }
});
exampleSelect.addEventListener('change', event => loadExample(event.target.value));
$('#download-btn').addEventListener('click', () => downloadText(editor.value, 'mi_red.neuro'));
$('#grammar-panel').addEventListener('toggle', async event => {
  const code = $('#grammar-source');
  if (!event.target.open || code.dataset.loaded) return;
  code.textContent = 'Cargando la gramática…';
  try {
    const response = await fetch('/api/grammar');
    if (!response.ok) throw new Error();
    code.textContent = (await response.json()).grammar;
    code.dataset.loaded = 'true';
  } catch {
    code.textContent = 'No se pudo cargar la gramática. Vuelve a abrir este panel para reintentar.';
  }
});
lightButton.addEventListener('click', () => setTheme('light'));
darkButton.addEventListener('click', () => setTheme('dark'));

for (const tab of document.querySelectorAll('[data-tab]')) {
  tab.addEventListener('click', () => {
    const selected = tab.dataset.tab;
    for (const button of document.querySelectorAll('[data-tab]')) {
      const active = button.dataset.tab === selected;
      button.classList.toggle('active', active);
      button.setAttribute('aria-selected', String(active));
    }
    $('#panel-phases').hidden = selected !== 'phases';
    $('#panel-architecture').hidden = selected !== 'architecture';
  });
}
for (const tab of document.querySelectorAll('[data-phase]')) {
  tab.addEventListener('click', () => {
    currentPhase = tab.dataset.phase;
    for (const button of document.querySelectorAll('[data-phase]')) {
      const active = button.dataset.phase === currentPhase;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', String(active));
    }
    renderPhase();
  });
}
initialize();
