'use strict';

const byId = id => document.getElementById(id);
const example = byId('example');
const editor = byId('editor');
const fields = ['reference', 'answer', 'facts'].map(byId);
const [reference, answer, facts] = fields;
const results = byId('results');
const copy = byId('copy');
const narrow = matchMedia('(max-width: 880px)');
const labels = { supported: 'Supported', contradicted: 'Contradicted', unsupported: 'Unsupported' };
let examples, report, draft, cleared, filter, copyTimer;
let revision = 0;

function element(tag, value, className = '') {
  const node = document.createElement(tag);
  node.textContent = value;
  node.className = className;
  return node;
}

function icon(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  const use = document.createElementNS(ns, 'use');
  svg.setAttribute('aria-hidden', 'true');
  use.setAttribute('href', '#' + name + '-icon');
  svg.append(use);
  return svg;
}

function showView(name) {
  document.querySelector('.workspace').dataset.view = name;
  for (const view of ['editor', 'review']) {
    byId('show-' + view).setAttribute('aria-pressed', String(name === view));
  }
  if (narrow.matches) document.querySelector('.switcher').scrollIntoView({block: 'nearest'});
}

function locate(quote) {
  const index = reference.value.indexOf(quote);
  if (index < 0) return;
  showView('editor');
  reference.focus({preventScroll: true});
  reference.setSelectionRange(index, index + quote.length);
  // Measure wrapped lines in a hidden copy to center the quoted passage.
  const mirror = reference.cloneNode();
  mirror.removeAttribute('id');
  mirror.style.cssText = 'position:fixed;visibility:hidden;height:0;min-height:0;overflow:hidden';
  mirror.style.width = reference.clientWidth + 2 + 'px';
  document.body.append(mirror);
  mirror.value = reference.value.slice(0, index) + '|';
  reference.scrollTop = mirror.scrollHeight - reference.clientHeight / 2 - 20;
  mirror.remove();
  reference.scrollIntoView({block: 'nearest'});
}

// Highlighting explains a verdict already returned by Python.
function appendText(node, text, highlight) {
  if (!highlight) {
    node.append(text);
    return;
  }
  const tokens = /[$€£₹]?\d+(?:[.,]\d+)*(?:[-–—]\d+)?%?|\b(?:not|no|never|cannot|non-refundable|[\w]+n['’]t)\b/gi;
  let start = 0;
  for (const match of text.matchAll(tokens)) {
    node.append(text.slice(start, match.index), element('mark', match[0]));
    start = match.index + match[0].length;
  }
  node.append(text.slice(start));
}

function claimRow(item, index) {
  const row = element('article', '', item.verdict);
  const header = element('div', '', 'row');
  const status = element('span', labels[item.verdict], 'verdict');
  status.prepend(icon(item.verdict));
  header.append(status, element('span', 'Claim ' + (index + 1), 'number'));
  const claim = element('h3', '');
  const conflict = item.verdict === 'contradicted';
  appendText(claim, item.claim, conflict);
  row.append(header, claim);
  for (const quote of item.evidence) {
    const link = element('button', '', 'quote');
    link.type = 'button';
    link.title = 'Find in reference policy';
    link.setAttribute('aria-label', 'Find in reference policy — ' + quote);
    const passage = element('span', '');
    appendText(passage, quote, conflict);
    link.append(element('span', 'Policy', 'source'), passage, icon('locate'));
    link.addEventListener('click', () => locate(quote));
    row.append(link);
  }
  if (item.reason !== 'The wording matches after normalization.') {
    row.append(element('p', item.reason));
  }
  return row;
}

function applyFilter(verdict) {
  filter = filter === verdict ? null : verdict;
  for (const button of byId('filters').children) {
    button.setAttribute('aria-pressed', String(button.value === filter));
  }
  for (const row of results.children) {
    row.hidden = Boolean(filter && !row.classList.contains(filter));
  }
  byId('notice').textContent = filter ? 'Showing ' + labels[filter] + ' claims' : 'Showing all claims';
}

function render(data) {
  report = data;
  filter = null;
  byId('overview').hidden = false;
  byId('total').textContent = data.results.length;
  copy.disabled = false;
  results.replaceChildren(...data.results.map(claimRow));
  const summary = [];
  for (const [key, label] of Object.entries(labels)) {
    const n = data.results.filter(item => item.verdict === key).length;
    if (n) {
      const segment = element('span', '', key);
      segment.style.flex = n;
      byId('bar').append(segment);
    }
    const button = element('button', label, key);
    button.prepend(element('span', n));
    button.value = key;
    button.disabled = n === 0;
    button.title = 'Filter by ' + label.toLowerCase() + ' claims';
    button.setAttribute('aria-pressed', 'false');
    button.addEventListener('click', () => applyFilter(key));
    byId('filters').append(button);
    summary.push(n + ' ' + label.toLowerCase());
  }
  const notes = byId('notes');
  for (const value of data.missing) notes.append(element('p', 'Missing required fact — ' + value));
  for (const value of data.unverified) notes.append(element('p', 'Not verified in policy — ' + value));
  if (facts.value.trim() && !notes.childElementCount) {
    notes.append(element('p', 'All required facts are covered', 'covered'));
  }
  byId('notice').textContent = summary.join(', ') + '. ' + notes.textContent;
}

function resetReview(message) {
  revision++;
  report = null;
  copy.disabled = true;
  clearTimeout(copyTimer);
  copy.querySelector('span').textContent = 'Copy review';
  byId('submit').disabled = false;
  byId('submit-label').textContent = 'Check answer';
  byId('overview').hidden = true;
  for (const id of ['total', 'bar', 'filters', 'notes']) byId(id).replaceChildren();
  results.replaceChildren(element('p', message, 'empty'));
  byId('notice').textContent = message;
}

async function review() {
  resetReview('Checking the policy…');
  const current = revision;
  byId('submit').disabled = true;
  byId('submit-label').textContent = 'Checking…';
  try {
    const response = await fetch('/check', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({reference: reference.value, answer: answer.value, required: facts.value}),
    });
    const data = await response.json();
    if (current !== revision) return;
    if (response.ok) render(data);
    else resetReview(data.error);
  } catch {
    if (current === revision) resetReview('Unable to reach Python. Restart the local server and try again.');
  } finally {
    if (current === revision) {
      byId('submit').disabled = false;
      byId('submit-label').textContent = 'Check answer';
    }
  }
}

function refreshFields() {
  const words = answer.value.match(/\S+/g)?.length || 0;
  byId('words').textContent = words + (words === 1 ? ' word' : ' words');
  const n = facts.value.split('\n').filter(line => line.trim()).length;
  byId('fact-count').textContent = n || 'Optional';
  byId('clear').textContent = cleared ? 'Undo clear' : 'Clear all';
  byId('file-error').textContent = '';
}

function readFields() {
  return {reference: reference.value, answer: answer.value, required: facts.value};
}

function loadFields(sample) {
  reference.value = sample.reference;
  answer.value = sample.answer;
  facts.value = Array.isArray(sample.required) ? sample.required.join('\n') : sample.required || '';
  byId('requirements').open = Boolean(facts.value);
  refreshFields();
  if (reference.value.trim() && answer.value.trim()) review();
  else resetReview('Add a policy and an answer to see the claims here');
}

function edited() {
  cleared = null;
  draft = readFields();
  example.querySelector('[value=custom]').disabled = false;
  example.value = 'custom';
  refreshFields();
  resetReview('Text changed. Check the answer to update the review.');
}

example.addEventListener('change', () => {
  cleared = null;
  loadFields(example.value === 'custom' ? draft : examples[example.value]);
});

for (const field of fields) field.addEventListener('input', edited);
editor.addEventListener('submit', event => {
  event.preventDefault();
  review();
  showView('review');
  if (narrow.matches) byId('heading').focus({preventScroll: true});
});
editor.addEventListener('keydown', event => {
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter' && !byId('submit').disabled) {
    event.preventDefault();
    editor.requestSubmit();
  }
});
byId('show-review').onclick = () => showView('review');
byId('show-editor').onclick = () => showView('editor');
byId('help').onclick = () => byId('guide').showModal();
byId('clear').onclick = () => {
  if (cleared) {
    example.value = cleared.key;
    const previous = cleared.fields;
    cleared = null;
    loadFields(previous);
  } else {
    cleared = {key: example.value, fields: readFields()};
    example.value = 'custom';
    loadFields({reference: '', answer: ''});
  }
  reference.focus();
};

byId('upload').onclick = () => byId('file').click();
byId('file').onchange = async event => {
  const file = event.target.files[0];
  event.target.value = '';
  if (!file) return;
  if (!/\.txt$/i.test(file.name) || file.size >= 100000) {
    byId('file-error').textContent = 'Choose a .txt file smaller than 100 KB';
    return;
  }
  const current = revision;
  try {
    const text = await file.text();
    if (current !== revision) return;
    reference.value = text;
    edited();
    answer.focus();
  } catch {
    byId('file-error').textContent = 'Could not open this file. Paste the policy instead.';
  }
};

copy.onclick = async () => {
  if (!report) return;
  const current = revision;
  const lines = report.results.map((item, i) => [
    (i + 1) + '. ' + labels[item.verdict] + ' — ' + item.claim,
    ...item.evidence.map(quote => 'Policy — ' + quote), item.reason,
  ].join('\n'));
  for (const note of byId('notes').children) lines.push(note.textContent);
  let message;
  try {
    await navigator.clipboard.writeText(lines.join('\n\n'));
    message = 'Copied';
  } catch {
    message = 'Copy failed';
  }
  if (revision !== current) return;
  byId('notice').textContent = copy.querySelector('span').textContent = message;
  clearTimeout(copyTimer);
  copyTimer = setTimeout(() => { copy.querySelector('span').textContent = 'Copy review'; }, 2200);
};

async function start() {
  if (/Mac|iPhone|iPad/.test(navigator.platform)) byId('shortcut').textContent = '⌘ ↵';
  try {
    const data = await (await fetch('/examples')).json();
    examples = data.examples;
    byId('mode').textContent = data.semantic ? 'Python + local model' : 'Local Python';
    byId('mode').hidden = false;
    example.disabled = false;
    if (!revision) {
      example.value = 'mixed';
      loadFields(examples.mixed);
    }
  } catch {
    resetReview('Run “python groundcheck.py --web” and open http://127.0.0.1:8765/ to check an answer.');
    showView('review');
  }
}

start();
