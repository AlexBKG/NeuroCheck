/* Cada hoja ocupa una fila y cada nivel una columna. El lienzo conserva la escala al desplazarse. */
'use strict';

function renderTree(container, root, markLocation) {
  const types = {rule: 'Regla / estructura', identifier: 'Identificador', value: 'Valor'};
  container.innerHTML = '<div class="tree-key"><span class="rule">Regla / estructura</span><span class="identifier">Identificador</span><span class="value">Valor</span></div>' +
    '<div class="tree-viewport" tabindex="0" aria-label="Árbol desplazable"></div>' +
    '<p class="node-detail" role="status">Desplaza el árbol para recorrerlo. Selecciona un nodo para ver su ubicación en el código.</p>';
  const namespace = 'http://www.w3.org/2000/svg';
  function element(tag, attrs = {}) {
    const item = document.createElementNS(namespace, tag);
    for (const [key, value] of Object.entries(attrs)) item.setAttribute(key, value);
    return item;
  }
  const svg = element('svg', {role: 'group', 'aria-label': 'Árbol interactivo'});
  const edges = element('g', {'aria-hidden': 'true'});
  const nodes = element('g');
  svg.append(edges, nodes);
  let leaves = 0;
  let deepest = 0;
  let selected;
  function draw(node, depth) {
    const x = 10 + depth * 166;
    const y = 10 + leaves * 45;
    deepest = Math.max(deepest, depth);
    if (!node.children.length) leaves++;
    for (const child of node.children) {
      const childY = draw(child, depth + 1);
      edges.append(element('path', {d: 'M' + (x + 138) + ' ' + (y + 16) + 'h14V' + (childY + 16) + 'h14'}));
    }
    const group = element('g', {class: 'tree-node ' + node.kind, tabindex: 0, role: 'button',
      'aria-label': types[node.kind] + ' · ' + node.label, 'aria-pressed': 'false',
      transform: 'translate(' + x + ',' + y + ')'});
    const title = element('title');
    title.textContent = node.label + ' · ' + node.detail;
    const label = element('text', {x: 69, y: 20, 'text-anchor': 'middle'});
    label.textContent = node.label.length > 16 ? node.label.slice(0, 15) + '…' : node.label;
    group.append(title, element('rect', {width: 138, height: 32, rx: 9}), label);
    function select() {
      if (selected) selected.setAttribute('aria-pressed', 'false');
      selected = group;
      group.setAttribute('aria-pressed', 'true');
      container.querySelector('.node-detail').textContent = node.detail + ' · ' + node.label +
        ' · Línea ' + node.line + ', columna ' + node.column;
      markLocation(node.line, node.column);
    }
    group.addEventListener('click', select);
    group.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); select(); }
    });
    nodes.append(group);
    return y;
  }
  draw(root, 0);
  const width = deepest * 166 + 158;
  const height = leaves * 45 + 12;
  svg.setAttribute('width', width);
  svg.setAttribute('height', height);
  svg.setAttribute('viewBox', '0 0 ' + width + ' ' + height);
  container.querySelector('.tree-viewport').append(svg);
}
