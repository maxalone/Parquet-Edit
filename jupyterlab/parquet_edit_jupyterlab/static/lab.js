'use strict';
// Fa credere a view.js di essere in VS Code: stessi messaggi, su WebSocket; stessi colori, presi dal tema di JupyterLab.
// Finestre di dialogo, menu e segno di modifica stanno nella pagina di JupyterLab (labextension/remoteEntry.js), che parla con window.parquetEdit.
(() => {
  const q = new URLSearchParams(location.search), up = window.parent, root = document.documentElement, host = up.parquetEditHost;
  const MAP = { foreground: 'ui-font-color1', 'font-family': 'ui-font-family', 'font-size': 'ui-font-size1', 'editor-font-family': 'code-font-family', 'editor-font-size': 'code-font-size',
    descriptionForeground: 'ui-font-color2', 'panel-border': 'border-color2', 'input-background': 'layout-color1', 'input-foreground': 'ui-font-color1', 'input-border': 'border-color1',
    'button-background': 'brand-color1', 'button-foreground': 'ui-inverse-font-color1', 'button-hoverBackground': 'brand-color0', 'button-secondaryBackground': 'layout-color2',
    'button-secondaryForeground': 'ui-font-color1', 'button-secondaryHoverBackground': 'layout-color3', 'button-border': 'border-color1', focusBorder: 'brand-color1',
    'list-hoverBackground': 'layout-color2', 'list-activeSelectionBackground': 'layout-color3', 'list-activeSelectionForeground': 'ui-font-color0', errorForeground: 'error-color1' };
  const theme = () => {
    const from = up.getComputedStyle(up.document.body), dark = up.document.body.dataset.jpThemeLight === 'false';
    for (const [k, v] of Object.entries(MAP)) root.style.setProperty('--vscode-' + k, from.getPropertyValue('--jp-' + v));
    document.body.classList.toggle('vscode-dark', dark);
    document.body.style.background = from.getPropertyValue('--jp-layout-color1');
    root.style.colorScheme = dark ? 'dark' : 'light';
  };
  theme();
  const watch = new up.MutationObserver(() => { theme(); setTimeout(theme, 500); });     // il foglio di stile del tema arriva poco dopo il suo nome
  watch.observe(up.document.body, { attributes: true, attributeFilter: ['data-jp-theme-name', 'data-jp-theme-light'] });

  const url = new URL('../channel', location.href);
  url.protocol = url.protocol.replace('http', 'ws'); url.search = q;
  const waiting = new Map(), post = m => window.postMessage(m, location.origin);
  let ws, first = true, lost = null, queue = [], seq = 0, over = false, tries = 0, applying = null;
  const raw = m => { const s = JSON.stringify(m); if (ws && ws.readyState === 1) ws.send(s); else queue.push(s); };
  const connect = () => {
    ws = new WebSocket(url);
    ws.onopen = () => { tries = 0; if (!first) raw({ type: 'hello' }); first = false; queue.splice(0).forEach(s => ws.send(s)); };
    ws.onmessage = e => {
      const m = JSON.parse(e.data);
      if (m.type === 'host') return host.dirty(q.get('id'), m.dirty);
      if (m.type === 'reply' && waiting.has(m.id)) {
        const w = waiting.get(m.id);
        waiting.delete(m.id);
        return m.error === undefined ? w.ok(m.result) : w.no(Object.assign(new Error(m.error), { code: m.code }));
      }
      if (m.type === 'reply' && m.id === applying) { applying = null; if (m.error !== undefined) host.draft(q.get('id'), true); }
      if (m.type === 'ready') { keepDraft(); host.draft(q.get('id'), false); post(m); restore(); } else post(m);
    };
    ws.onclose = () => {
      if (over) return;
      keepDraft();
      for (const w of waiting.values()) w.no(new Error(host.text('no_server')));
      waiting.clear();
      if (++tries === 4) post({ type: 'failure', message: host.text('no_server'), code: '', texts: { retry: host.text('retry') } });
      setTimeout(connect, Math.min(1000 * tries, 10000));
    };
  };
  const ask = m => new Promise((ok, no) => { const id = 'h' + (++seq); waiting.set(id, { ok, no }); raw({ ...m, id }); });

  // Una correzione aperta e non ancora confermata: spostando la scheda il browser ricarica questa pagina, e non deve andare persa.
  // «draft», «at», «load»... sono di view.js.
  function keepDraft() { if (typeof draft !== 'undefined' && draft && issue()) lost = { issue: ident(issue()), draft: JSON.stringify(draft) }; if (lost) host.keep(q.get('id'), lost); }
  async function restore() {
    const saved = host.kept(q.get('id'));
    if (!saved) return;
    const pause = () => new Promise(ok => setTimeout(ok, 50));
    for (let n = 0; (busy || !state) && n < 1200; n++) await pause();
    await pause();
    const n = state ? state.issues.findIndex(i => ident(i) === saved.issue) : -1;
    lost = null; host.keep(q.get('id'), null);
    if (n < 0 || draft) return;
    at = n; page = null;
    await guarded(load);
    setDraft(JSON.parse(saved.draft)); render();
  }
  window.addEventListener('pagehide', () => { over = true; watch.disconnect(); keepDraft(); });
  window.parquetEdit = { ask, close: () => { over = true; raw({ type: 'close' }); }, forgetDraft: () => { lost = null; } };
  window.acquireVsCodeApi = () => ({ postMessage: m => {
    if (m.type === 'draft') return host.draft(q.get('id'), m.open);
    if (['save', 'compare', 'report', 'choosePython', 'copyInstall'].includes(m.type)) {
      host[m.type](q.get('id')).then(r => ({ result: r }), e => ({ error: e.message })).then(r => { if (m.id) post({ type: 'reply', id: m.id, ...r }); });
    } else {
      if (m.type === 'call' && m.method === 'apply') { applying = m.id; host.draft(q.get('id'), false); }     // view.js non lo annuncia
      raw(m);
    }
  } });
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && e.key.toLowerCase() === 's') { e.preventDefault(); host.save(q.get('id')); }
  });
  document.addEventListener('pointerdown', () => host.activate(q.get('id')));
  connect();
})();
