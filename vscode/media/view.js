'use strict';
// Il contenuto del dataset non e' fidato: entra nella pagina solo come testo, mai come HTML.
const vs = acquireVsCodeApi(), app = document.getElementById('app');
const ROLES = [['system', 'user', 'assistant', 'tool'], ['system', 'human', 'gpt', 'function_call', 'observation']];
const NEXT = { user: 'assistant', human: 'gpt', assistant: 'user', gpt: 'human', tool: 'assistant', observation: 'gpt' };
let S = {}, state = null, auto = false, kind = '', limit = 300, at = 0, view = null, draft = null, error = '', note = '', seq = 0, busy = false;
let page = null;        // al posto del problema scelto: { dups } la ricerca dei doppioni, { guide } la guida
const waiting = new Map();

function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'aria-label' || k === 'aria-current') e.setAttribute(k, v); else e[k] = v;
  }
  e.append(...kids.flat(Infinity).filter(x => x !== null && x !== undefined && x !== false));
  return e;
}
const button = (text, onclick, disabled = false, className = '') => h('button', { onclick, disabled, className }, text);
const send = m => new Promise((ok, no) => { const id = ++seq; waiting.set(id, { ok, no }); vs.postMessage({ ...m, id }); });
const call = (method, params = {}) => send({ type: 'call', method, params });
const issue = () => state && state.issues[at];
const ident = i => JSON.stringify([i.row, i.key, i.kind, i.detail, i.find]);
const about = i => ({ row: i.row, key: i.key, code: i.code, detail: i.detail, find: i.find, message: i.message });

function setDraft(d) {
  if (!!d !== !!draft) vs.postMessage({ type: 'draft', open: !!d });
  draft = d;
}
async function guarded(work) {
  if (busy) return;
  busy = true; error = '';
  try { await work(); } catch (e) { error = e.message; }
  busy = false;
  render();
}

async function refresh() {
  const old = issue();
  state = await call('state', { kind, limit });
  if (old) {
    const same = state.issues.findIndex(i => ident(i) === ident(old));
    at = same >= 0 ? same : Math.max(0, Math.min(at, state.issues.length - 1));
  }
  await load();
}
async function load() {
  const i = issue();
  note = '';
  view = i ? await call('conversation', about(i)) : null;
}
function choose(n) {
  if (draft) { error = S.draft; render(); return; }
  at = n; page = null;
  guarded(load).then(() => { const b = document.querySelector('.msg.bad'); if (b) b.scrollIntoView({ block: 'nearest' }); });
}

// ---------------------------------------------------------------- correzione

const wrap = m => ({ ...m, was: { role: m.role, content: m.content, rest: m.rest } });
// JavaScript cambia i fine riga di una textarea: un campo non toccato non viene rispedito
const out = m => {
  const d = { raw: m.raw, sharegpt: m.sharegpt };
  if (m.role !== m.was.role || !m.raw) d.role = m.role;
  if (m.plain && (m.content !== m.was.content || !m.raw)) d.content = m.content || '';
  if (m.rest !== m.was.rest) d.rest = m.rest;
  return d;
};
function startFix() {
  if (view.messages) setDraft({ messages: view.messages.map(wrap) });
  else if (view.text) setDraft({ text: view.raw, was: view.raw });
  else if (view.starter) setDraft({ messages: view.starter.map(wrap) });
  else setDraft({ text: view.raw, was: view.raw });
  render();
  const first = document.querySelector('.msg.bad textarea, .msg textarea, .raw');
  if (first) first.focus();
}
const propose = () => guarded(async () => {
  if (view.text) {              // un testo fuori dalle conversazioni: la correzione arriva gia' pronta
    setDraft({ text: view.text, was: view.raw }); note = S.proposed;
    return;
  }
  if (!draft) setDraft({ messages: view.messages.map(wrap) });
  const i = issue(), r = await call('propose', { key: i.key, draft: draft.messages.map(out), code: i.code, detail: i.detail, find: i.find, message: i.message });
  note = r.note || S.proposed;
  if (r.messages) { draft.messages = r.messages.map(wrap); draft.bad = r.index; }
});
const accept = () => guarded(async () => {
  const i = issue();
  if (draft.messages) await call('apply', { row: i.row, key: i.key, draft: draft.messages.map(out) });
  else await call('apply', { row: i.row, key: i.key, text: draft.text === draft.was ? view.raw : draft.text });
  draft = null;
  await refresh();
});
function cancel() { setDraft(null); error = note = ''; render(); }

// ---------------------------------------------------------------- disegno

function marked(text, find) {
  if (!find || !text.includes(find)) return [text];
  return text.split(find).flatMap((p, n) => n ? [h('mark', {}, find), p] : [p]);
}
function area(value, label, oninput, rows) {
  const e = h('textarea', { value, rows: rows || Math.min(16, Math.max(2, value.split('\n').length + Math.floor(value.length / 90))), 'aria-label': label });
  e.addEventListener('input', () => oninput(e.value));
  return e;
}
function shown(m, n, bad, find) {
  return h('div', { className: 'msg' + (bad ? ' bad' : '') },
    h('div', { className: 'head' }, h('span', { className: 'role' }, `${n + 1}. ${m.role || '—'}`)),
    m.content ? h('pre', {}, marked(m.content, find)) : null,
    m.rest ? [h('div', { className: 'muted' }, S.rest), h('pre', {}, marked(m.rest, find))] : null);
}
function edited(m, n, bad) {
  const list = draft.messages;
  const move = d => { [list[n], list[n + d]] = [list[n + d], list[n]]; draft.bad = n + d; render(); };
  return h('div', { className: 'msg' + (bad ? ' bad' : '') },
    h('div', { className: 'head' },
      h('label', {}, `${n + 1}. ${S.role} `, roleInput(m)),
      button(S.add, () => { list.splice(n + 1, 0, wrap({ raw: null, sharegpt: m.sharegpt, role: NEXT[m.role] || (m.sharegpt ? 'human' : 'user'), content: '', plain: true, rest: '' })); draft.bad = n + 1; render(); }),
      button(S.delete, () => { list.splice(n, 1); draft.bad = Math.min(n, list.length - 1); render(); }, list.length < 2),
      button(S.up, () => move(-1), n === 0), button(S.down, () => move(1), n === list.length - 1)),
    m.plain ? area(m.content || '', S.message, v => { m.content = v; }) : h('div', { className: 'muted' }, S.parts),
    m.rest || m.was.rest ? h('div', {}, h('div', { className: 'muted' }, S.rest), area(m.rest, S.rest, v => { m.rest = v; }))
      : button('{ } ' + S.rest.replace(/:$/, ''), () => { m.rest = '{\n  \n}'; render(); }));
}
function roleInput(m) {
  const names = [...new Set([m.role, ...ROLES[m.sharegpt ? 1 : 0]])];
  const e = h('select', { onchange: () => { m.role = e.value; } }, names.map(v => h('option', { value: v }, v || '—')));
  e.value = m.role;
  return e;
}

// ---------------------------------------------------------------- doppioni e guida

const fill = (text, ...args) => text.replace(/\{(\d)\}/g, (_, n) => args[n]);
const ticked = () => page.dups.columns.filter(c => c[2]).map(c => c[0]);
async function findDuplicates(keys) {
  page = { dups: await call('duplicates', keys ? { keys } : {}) };
}
function duplicates() {
  const d = page.dups;
  return [h('div', { className: 'help' }, h('h2', {}, S.duplicates), h('p', {}, S.ticks),
    h('div', { className: 'ticks' }, d.columns.map(c => h('label', {},
      h('input', { type: 'checkbox', checked: c[2], disabled: busy, onchange: e => { c[2] = e.target.checked; d.stale = true; render(); } }), c[1]))),
    h('p', { className: d.stale ? 'muted' : 'unsaved' }, d.summary),
    d.hint && !d.stale ? h('p', {}, d.hint) : null,
    d.extra && !d.stale && !state.read_only ? h('p', { className: 'muted' }, S.delete_note) : null,
    error ? h('div', { className: 'error' }, error) : null,
    h('div', { className: 'do' },
      button(S.again, () => guarded(() => findDuplicates(ticked())), busy || !ticked().length, d.stale || !d.extra ? 'main' : ''),
      // se le spunte sono cambiate si eliminerebbero righe diverse da quelle mostrate: prima si ricalcola
      button(`${S.delete_dups}: ${d.extra.toLocaleString(S.lang)}`, () => guarded(async () => {
        const keys = ticked();
        await call('delete_duplicates', { keys, expected: d.extra });
        await refresh();
        await findDuplicates(keys);
      }), busy || d.stale || !d.extra || !!state.read_only, d.stale ? '' : 'main'),
      button(S.close, () => { page = null; error = ''; render(); }))),
  d.stale ? null : d.groups.map(g => h('div', { className: 'msg' },
    h('div', { className: 'role' }, fill(S.same_as, g.number, g.copies.join(' · ')) + (g.more ? ' ' + fill(S.and_more, g.more) : '')),
    g.preview ? h('pre', {}, g.preview) : null)),
  !d.stale && d.more_groups ? h('p', { className: 'muted' }, fill(S.more_groups, d.more_groups)) : null];
}
function guide() {
  return [h('div', { className: 'do' }, h('h2', { className: 'grow' }, S.guide), button(S.close, () => { page = null; render(); })),
    h('p', {}, page.guide.intro),
    page.guide.topics.map(([title, why, how, example]) => h('details', { className: 'msg' }, h('summary', {}, title),
      h('p', {}, h('b', {}, S.why + ' '), why), h('p', {}, h('b', {}, S.how + ' '), how), h('pre', {}, example)))];
}

// ---------------------------------------------------------------- conteggi e controlli

function tiles() {
  return h('div', { className: 'tiles' }, ['found', 'fixed', 'deleted', 'ignored', 'left'].map((k, n) =>
    h('span', { className: 'tile t-' + k }, h('b', {}, state.counts[n]), ' ' + S[k].toLowerCase())));
}
function checks(stop) {
  return h('div', { className: 'checks' }, h('div', { className: 'check head' }, h('span', {}, S.check), h('span', {}, S.found), h('span', {}, S.left)),
    state.kinds.map(([k, name, found, left, some, why]) => h('button', { className: 'check' + (k === kind ? ' on' : some ? '' : ' muted'), title: why,
      disabled: stop, 'aria-current': k === kind, onclick: () => { if (k !== 'empty_cells') { kind = k; at = 0; limit = 300; page = null; guarded(refresh); } } },
    h('span', {}, name), h('span', {}, found), h('span', {}, left))));
}

function details() {
  if (page) return page.dups ? duplicates() : guide();
  const i = issue();
  if (!i || !view) return h('p', { className: 'muted' }, state.issues.length ? S.choose : S.none_left);
  const [title, why, how] = draft ? view.inside : view.explain;
  const bad = draft && draft.bad !== undefined ? draft.bad : i.message;
  const can = view.editable;
  const help = h('div', { className: 'help' }, h('h2', {}, i.detail || title), i.same && !draft ? h('p', { className: 'unsaved' }, i.same) : null,
    h('p', {}, h('b', {}, S.why + ' '), why), h('p', {}, h('b', {}, S.how + ' '), how),
    h('details', {}, h('summary', {}, S.example), h('pre', {}, view.example)),
    note ? h('p', { className: 'unsaved' }, note) : null,
    error ? h('div', { className: 'error' }, error) : null,
    h('div', { className: 'do' }, draft
      ? [button('OK', accept, busy, 'main'), button(S.cancel, cancel), view.propose && !note ? button(view.propose, propose, busy) : null]
      : [can && view.propose ? button(view.propose, propose, busy, 'main') : null, can ? button(S.fix, startFix, busy, view.propose ? '' : 'main') : null]));
  let body;
  if (draft && draft.messages) body = draft.messages.map((m, n) => edited(m, n, n === bad));
  else if (draft) body = [h('div', { className: 'muted' }, S.raw), Object.assign(area(draft.text, S.raw, v => { draft.text = v; }, 14), { className: 'raw' })];
  else if (view.messages) body = view.messages.map((m, n) => shown(m, n, n === bad, i.find));
  else body = [h('pre', {}, marked(view.vector || view.raw || '', i.find))];
  return [help, body];
}

function render() {
  if (!state) return;
  const keep = ['.list', '.right'].map(s => { const e = document.querySelector(s); return e ? e.scrollTop : 0; });
  const i = issue(), stop = !!draft || busy;
  const lang = h('select', { 'aria-label': S.language, disabled: stop, onchange: () => vs.postMessage({ type: 'language', language: lang.value }) },
    Object.entries(S.languages).map(([v, name]) => h('option', { value: v }, name)));
  lang.value = document.documentElement.lang;
  const report = button(S.make_report, () => guarded(async () => { if (await send({ type: 'report' })) await refresh(); }), stop || state.dirty);
  report.title = state.dirty ? S.save_first : S.hidden_values;
  const elsewhere = stop || !i || !!page;       // «Ignora» ed «Elimina la riga» valgono per il problema che si sta guardando
  const status = state.read_only || (auto ? S.autosave : state.dirty ? S.unsaved : S.saved);
  app.replaceChildren(
    h('div', { className: 'bar' }, tiles(), h('span', { className: 'muted' }, state.summary), h('span', { className: 'grow' }),
      h('span', { className: state.dirty && !auto ? 'unsaved' : 'muted' }, status),
      state.read_only ? null : [button(S.undo, () => vs.postMessage({ type: 'undo' }), stop || !state.can_undo),
        auto ? null : button(S.save, () => vs.postMessage({ type: 'save' }), stop || !state.dirty, state.dirty ? 'main' : '')], lang),
    h('div', { className: 'split' },
      h('div', { className: 'left' },
        h('div', { className: 'tools' },
          button(S.audit, () => guarded(async () => { await call('check'); await refresh(); }), stop, 'main'), report,
          button(S.ignore, () => guarded(async () => { await call('ignore', { row: i.row, key: i.key, kind: i.kind, detail: i.detail, find: i.find }); await refresh(); }), elsewhere),
          button(S.delete_row, () => guarded(async () => { await call('delete', { row: i.row }); await refresh(); }), elsewhere || !!state.read_only),
          button(S.compare, () => guarded(async () => { if (await send({ type: 'compare' })) await refresh(); }), stop || !state.compare),
          button(S.duplicates, () => guarded(() => findDuplicates()), stop),
          button(S.guide, () => guarded(async () => { page = { guide: await call('guide') }; }), stop)),
        checks(stop),
        h('div', { className: 'list' },
          state.issues.map((x, n) => h('button', { className: 'issue' + (n === at && !page ? ' on' : ''), onclick: () => choose(n), 'aria-current': n === at && !page },
            h('div', {}, h('b', {}, `${S.row} ${x.number}`), ` · ${x.label}`),
            h('div', {}, h('small', {}, x.detail, x.message === null ? ` · ${x.column}` : ` · ${x.column}, ${S.message.toLowerCase()} ${x.message + 1}`)),
            x.same ? h('div', { className: 'unsaved' }, h('small', {}, x.same)) : null)),
          state.total > state.issues.length ? button(S.more, () => { limit += 300; guarded(refresh); }) : null)),
      h('div', { className: 'right' }, details())));
  ['.list', '.right'].forEach((s, n) => { document.querySelector(s).scrollTop = keep[n]; });
}

function failure(m) {
  const t = m.texts, go = p => () => vs.postMessage({ type: 'start', ...p });
  state = null; draft = page = null;
  app.replaceChildren(h('div', { className: 'center' }, h('p', {}, m.message),
    m.code === 'python' ? [button(t.choose, () => vs.postMessage({ type: 'choosePython' }), false, 'main'), button(t.copy, () => vs.postMessage({ type: 'copyInstall' })), button(t.retry, go({}))]
      : m.code === 'recover' ? [button(t.yes, () => vs.postMessage({ type: 'recover' }), false, 'main'), button(t.no, () => vs.postMessage({ type: 'discard' }))]
      : m.code === 'untrusted' ? button(t.trust, () => vs.postMessage({ type: 'trust' }), false, 'main')
      : m.code === 'large' ? button(t.anyway, go({ allowLarge: true }))
        : m.code === 'crashed' ? button(t.restart, go({}), false, 'main')
          : m.code === 'stale' ? button(t.asis, go({ asIs: true })) : button(t.retry, go({}))));
}

document.addEventListener('keydown', e => {
  if (draft && e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); accept(); }
});
window.addEventListener('message', ({ data: m }) => {
  if (m.type === 'reply') {
    const w = waiting.get(m.id);
    waiting.delete(m.id);
    if (m.error === undefined) w.ok(m.result); else w.no(new Error(m.error));
  } else if (m.type === 'ready') {
    S = m.strings; auto = m.autosave; draft = page = null; note = ''; document.documentElement.lang = S.lang;
    guarded(refresh);
  } else if (m.type === 'changed') { if (!busy && !draft) guarded(async () => { await refresh(); if (page && page.dups) await findDuplicates(ticked()); }); else if (draft) call('state', { kind, limit }).then(s => { state.dirty = s.dirty; }); }
  else if (m.type === 'autosave') { auto = m.on; render(); }
  else if (m.type === 'failure') failure(m);
  else if (m.type === 'loading' || (m.type === 'progress' && !state)) {
    state = null;
    app.replaceChildren(h('div', { className: 'center' }, h('p', {}, '⏳ ' + (m.n === undefined ? '' : m.n + '%'))));
  }
});
vs.postMessage({ type: 'hello' });
