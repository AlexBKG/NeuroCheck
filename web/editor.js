/* El resaltado es una ayuda de lectura. El compilador Python produce los diagnósticos. */
'use strict';

function sourceOffset(text, line, column) {
  const lines = text.split('\n');
  if (line < 1 || line > lines.length) return -1;
  const start = lines.slice(0, line - 1).reduce((n, row) => n + row.length + 1, 0);
  // Lark cuenta caracteres Unicode y el textarea utiliza índices UTF-16.
  return start + Array.from(lines[line - 1]).slice(0, Math.max(0, column - 1)).join('').length;
}

function syncSourceScroll() {
  const field = document.querySelector('#source-editor');
  document.querySelector('#source-colors').style.transform = 'translate(' + -field.scrollLeft + 'px,' + -field.scrollTop + 'px)';
  document.querySelector('#line-numbers').style.transform = 'translateY(' + -field.scrollTop + 'px)';
}

function paintSource(text, diagnostics = [], selectedLine = 0) {
  const field = document.querySelector('.source-frame');
  const lines = text.split('\n');
  const errors = new Set(diagnostics.map(d => d.line));
  const colors = document.createDocumentFragment();
  const numbers = document.createDocumentFragment();
  const keywords = new Set(['red', 'entrada', 'capa', 'densa', 'pesos']);
  lines.forEach((line, index) => {
    const number = document.createElement('span');
    const row = document.createElement('span');
    number.textContent = index + 1;
    const style = errors.has(index + 1) ? ' error-line' : '';
    number.className = row.className = 'source-line' + style + (selectedLine === index + 1 ? ' selected-line' : '');
    let end = 0;
    for (const match of line.matchAll(/#[^\n]*|[A-Za-z_][A-Za-z0-9_]*|[0-9]+/g)) {
      row.append(line.slice(end, match.index));
      const word = match[0];
      const span = document.createElement('span');
      span.className = word[0] === '#' ? 'hl-comment' : keywords.has(word) ? 'hl-keyword' :
        /^[0-9]/.test(word) ? 'hl-int' : 'hl-name';
      span.textContent = word;
      row.append(span);
      end = match.index + word.length;
    }
    row.append(line.slice(end));
    colors.append(row);
    numbers.append(number);
  });
  document.querySelector('#source-colors').replaceChildren(colors);
  document.querySelector('#line-numbers').replaceChildren(numbers);
  field.style.setProperty('--gutter-width', (String(lines.length).length + 2) + 'ch');
  field.classList.add('colored');
  syncSourceScroll();
}

function applyWeightEdits(field, edits) {
  const text = field.value;
  const ranges = edits.map(edit => ({...edit, start: sourceOffset(text, edit.line, edit.column)}));
  if (!ranges.length || ranges.some(r => r.start < 0 || !text.startsWith(r.original, r.start))) return;
  // Los rangos son tokens del mismo análisis. Se editan desde el final para conservar los índices.
  for (const r of ranges.sort((a, b) => b.start - a.start)) {
    field.setRangeText(r.replacement, r.start, r.start + r.original.length, 'preserve');
  }
  field.dispatchEvent(new Event('input', {bubbles: true}));
}
