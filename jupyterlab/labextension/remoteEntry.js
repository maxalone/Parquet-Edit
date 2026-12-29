'use strict';
// La parte che gira nella pagina di JupyterLab 4. E' scritta nel formato delle estensioni precompilate («federate»): niente Node per costruirla.
(() => {
  let scope;
  const shared = async name => {
    const all = scope[name];
    if (!all) throw new Error(`Parquet Edit: ${name}?`);
    const v = Object.keys(all).sort((a, b) => a.localeCompare(b, undefined, { numeric: true })).pop();
    return (await all[v].get())();
  };
  const load = async () => {
    const [reg, ui, widgets, coreutils, services, files, manager, application, translation] = await Promise.all(['@jupyterlab/docregistry', '@jupyterlab/apputils', '@lumino/widgets',
      '@jupyterlab/coreutils', '@jupyterlab/services', '@jupyterlab/filebrowser', '@jupyterlab/docmanager', '@jupyterlab/application', '@jupyterlab/translation'].map(shared));
    const { showDialog, Dialog, InputDialog, Notification, showErrorMessage } = ui, base = coreutils.PageConfig.getBaseUrl();
    const FACTORY = 'Parquet Edit', KINDS = /\.(parquet|pq|jsonl|ndjson)$/i, dirname = p => p.split('/').slice(0, -1).join('/'), basename = p => p.split('/').pop();
    let T = { open: 'Parquet Edit: check and fix' }, seq = 0;
    const open = new Map();

    // Il salvataggio automatico di JupyterLab, fino alla 4.3, chiama context.save() come un salvataggio normale: si accettano solo il pannello,
    // i comandi di salvataggio e il pulsante della finestra «salvare prima di chiudere?». Tutto il resto e' rifiutato e non scrive.
    let asked = 0;
    const answered = e => {
      const box = e.target.closest && e.target.closest('.jp-Dialog');
      if (!box || (e.type === 'keydown' && !['Enter', 'Escape'].includes(e.key))) return;
      const b = e.target.closest('button'), yes = e.type === 'click' ? b && b.classList.contains('jp-mod-accept') && !b.classList.contains('jp-mod-warn')
        : e.key === 'Enter' && !(b && b.matches('.jp-mod-reject, .jp-mod-warn'));
      if (e.type === 'click' && !b) return;
      // vale solo per la scheda che si sta chiudendo, e una volta sola
      for (const d of open.values()) { d.agreed = d.closing && yes ? Date.now() : 0; d.closing = false; }
    };
    document.addEventListener('click', answered, true);
    document.addEventListener('keydown', answered, true);
    const canceled = () => Object.assign(new Error('Cancel'), { name: 'ModalCancelError' });

    // Una sola domanda; se il file esiste gia', la conferma prima di sostituirlo
    const text = async (title, label, value = '') => { const r = await InputDialog.getText({ title, label, text: value, cancelLabel: T.cancel }); return r.button.accept ? (r.value || '').trim() : ''; };
    const create = async (d, title, label, value, message) => {
      const name = await text(title, label, value);
      if (!name) return null;
      try { return { name, result: await d.ask({ ...message, name }) }; } catch (e) {
        if (e.code !== 'exists') throw e;
        const r = await showDialog({ title, body: e.message, buttons: [Dialog.cancelButton({ label: T.cancel }), Dialog.warnButton({ label: T.replace })] });
        return r.button.accept ? { name, result: await d.ask({ ...message, name, overwrite: true }) } : null;
      }
    };

    class Doc {
      constructor(context, docs) {
        this.id = 'd' + (++seq); this.context = context; this.docs = docs; this.engineDirty = this.isDraft = false; this.kept = null; this.closing = false; this.agreed = 0;
        this.node = document.createElement('iframe');
        this.node.style.cssText = 'width:100%;height:100%;border:0;display:block';
        open.set(this.id, this);
        this.show();
      }
      show() { this.node.src = `${base}parquet-edit/view/lab.html?${new URLSearchParams({ path: this.context.localPath, id: this.id, lang: T.lang || '' })}`; }
      get page() { const p = this.node.contentWindow && this.node.contentWindow.parquetEdit; if (!p) throw new Error(T.no_server || 'Parquet Edit'); return p; }
      ask(m) { return this.page.ask(m); }
      mark() { this.context.model.dirty = this.engineDirty || this.isDraft; }
      async save() {
        const words = await this.ask({ type: 'words' });
        if (this.isDraft) throw new Error(words.draft);
        try { await this.ask({ type: 'save' }); } catch (e) {
          if (e.code !== 'changed') throw e;
          const r = await showDialog({ title: FACTORY, body: e.message, buttons: [Dialog.cancelButton({ label: T.cancel }), Dialog.warnButton({ label: T.overwrite })] });
          if (!r.button.accept) throw canceled();
          await this.ask({ type: 'save', overwrite: true });
        }
        this.engineDirty = false; this.mark();
      }
    }

    // chiamato da static/lab.js, dentro il riquadro
    const host = window.parquetEditHost = {
      text: k => T[k] || k,
      dirty: (id, on) => { const d = open.get(id); if (d) { d.engineDirty = on; d.mark(); } },
      draft: (id, on) => { const d = open.get(id); if (d) { d.isDraft = on; d.mark(); } },
      keep: (id, x) => { const d = open.get(id); if (d) d.kept = x; },
      kept: id => { const d = open.get(id); return d ? d.kept : null; },
      activate: id => { const d = open.get(id); if (d && host.app.shell.currentWidget !== d.widget) host.app.shell.activateById(d.widget.id); },
      save: async id => {
        const d = open.get(id);
        asked++;
        try { await d.context.save(); } catch { /* gia' detto */ } finally { asked--; }
      },
      compare: async id => {
        const d = open.get(id), words = await d.ask({ type: 'words' });
        const r = await files.FileDialog.getOpenFiles({ manager: d.docs, title: words.compare, defaultPath: dirname(d.context.localPath),
          filter: m => m.type === 'directory' || KINDS.test(m.name) ? { score: 0 } : null });
        const got = r.button.accept && (r.value || []).find(m => m.type !== 'directory');
        return got ? d.ask({ type: 'compare', path: d.docs.services.contents.localPath(got.path) }) : false;
      },
      report: async id => {
        const d = open.get(id), words = await d.ask({ type: 'words' }), own = basename(d.context.localPath);
        const r = await create(d, words.make_report, T.report_name, own.replace(/\.[^.]*$/, '') + '-report.html', { type: 'report' });
        if (r) Notification.success(words.report_done.replace('{0}', r.name), { autoClose: 15000, actions: [{ label: words.open_report, callback: () => d.docs.openOrReveal(coreutils.PathExt.join(coreutils.PathExt.dirname(d.context.path), r.name)) }] });
        return !!r;
      },
      choosePython: async id => {
        const path = await text(T.choose, T.prompt);
        if (path) await open.get(id).ask({ type: 'python', path }).catch(e => showErrorMessage(FACTORY, e.message));
      },
      copyInstall: async id => { ui.Clipboard.copyToSystem(await open.get(id).ask({ type: 'install' })); Notification.info(T.copied, { autoClose: 15000 }); },
    };

    // fileFormat nullo: JupyterLab chiede solo nome e date, non il contenuto, qualunque sia la grandezza del file
    class Models extends reg.TextModelFactory {
      get name() { return 'parquet-edit'; }
      get contentType() { return 'file'; }
      get fileFormat() { return null; }
    }
    class Factory extends reg.ABCWidgetFactory {
      constructor(options, docs) { super(options); this.docs = docs; }
      createNewWidget(context) {
        const d = new Doc(context, this.docs), content = new widgets.Widget({ node: document.createElement('div') });
        content.node.appendChild(d.node);
        const w = d.widget = new reg.DocumentWidget({ content, context });
        w.toolbar.hide();
        // Qui scrive solo il motore. JupyterLab non ha il contenuto: ogni sua scrittura o copia va sostituita.
        context.save = async () => {
          if (!asked && Date.now() > d.agreed + 1500) throw canceled();
          d.agreed = 0;
          // l'errore si mostra qui: i comandi di JupyterLab non lo farebbero, e la scheda resta aperta
          try { await d.save(); } catch (e) { if (e.name !== 'ModalCancelError') await showErrorMessage(FACTORY, e.message); throw canceled(); }
        };
        context.saveAs = async () => {
          const r = await create(d, FACTORY, T.saveas_name, basename(context.localPath), { type: 'save_as' }).catch(e => showErrorMessage(FACTORY, e.message));
          if (r) Notification.success(T.saveas_done.replace('{0}', r.name), { autoClose: 15000 });
          return !!r;
        };
        context.revert = async () => { d.kept = null; d.page.forgetDraft(); d.isDraft = false; await d.ask({ type: 'start', asIs: true }); };
        const none = { id: 'none', last_modified: new Date(0).toISOString() };
        context.createCheckpoint = async () => none;        // sarebbe una copia intera del dataset in .ipynb_checkpoints; c'e' gia' il .bak
        context.listCheckpoints = async () => [];
        context.restoreCheckpoint = context.deleteCheckpoint = async () => { };
        Object.defineProperty(context, 'canSave', { get: () => false });      // dalla 4.4 basta a fermare il salvataggio automatico
        context.pathChanged.connect(async () => {
          try { await d.ask({ type: 'move', path: context.localPath }); } catch { /* lo dice il pannello */ }
          d.show();
        });
        w.disposed.connect(() => open.delete(d.id));
        // la chiusura si dice prima che il riquadro sparisca
        const close = w.close.bind(w), dispose = w.dispose.bind(w);
        w.close = () => { d.closing = d.context.model.dirty; close(); };
        w.dispose = () => { if (!w.isDisposed) { try { d.page.close(); } catch { /* mai partito */ } } dispose(); };
        return w;
      }
    }

    return { __esModule: true, default: {
      id: 'parquet-edit-jupyterlab:plugin', autoStart: true, requires: [manager.IDocumentManager, files.IFileBrowserFactory], optional: [application.ILayoutRestorer, translation.ITranslator],
      activate: (app, docs, browsers, restorer, translator) => {
        // installata per tutta la macchina, puo' trovarsi in un JupyterLab 3, che non sa aprire un file senza leggerlo: li' non fa niente
        if (+app.version.split('.')[0] < 4) return;
        host.app = app;
        const r = app.docRegistry, run = app.commands.execute.bind(app.commands);
        app.commands.execute = (id, args) => {
          if (!id.startsWith('docmanager:save')) return run(id, args);
          asked++;
          const p = run(id, args), end = () => { asked--; };
          p.then(end, end);
          return p;
        };
        const labLang = (translator && translator.languageCode || 'en').slice(0, 2), wanted = labLang !== 'en' ? labLang : (navigator.language || 'en').slice(0, 2);
        const settings = app.serviceManager.serverSettings;
        services.ServerConnection.makeRequest(`${base}parquet-edit/texts?lang=${wanted}`, {}, settings).then(async x => {
          if (x.ok) { const m = await x.json(); T = { ...m.strings, lang: m.language }; app.commands.notifyCommandChanged('parquet-edit:open'); }
        }).catch(() => { });
        r.addModelFactory(new Models());
        const type = (ext, own) => {
          const has = r.getFileTypesForPath('x' + ext).find(t => t.extensions.includes(ext));
          if (!has) r.addFileType(own);
          return (has || own).name;
        };
        const parquet = type('.parquet', { name: 'parquet', displayName: 'Parquet', extensions: ['.parquet', '.pq'], mimeTypes: ['application/vnd.apache.parquet'], contentType: 'file', fileFormat: 'base64' });
        const jsonl = type('.jsonl', { name: 'jsonl', displayName: 'JSONL', extensions: ['.jsonl', '.ndjson'], mimeTypes: ['application/jsonl', 'application/x-ndjson'], contentType: 'file', fileFormat: 'text' });
        const factory = new Factory({ name: FACTORY, modelName: 'parquet-edit', fileTypes: [...new Set([parquet, jsonl])], defaultFor: [parquet] }, docs);
        const tracker = new ui.WidgetTracker({ namespace: 'parquet-edit' });
        factory.widgetCreated.connect((_, w) => { w.context.pathChanged.connect(() => tracker.save(w)); void tracker.add(w); });
        r.addWidgetFactory(factory);
        if (restorer) void restorer.restore(tracker, { command: 'docmanager:open', args: w => ({ path: w.context.path, factory: FACTORY }), name: w => w.context.path });
        const chosen = () => { const b = browsers.tracker.currentWidget; return b ? [...b.selectedItems()].filter(i => i.type !== 'directory' && KINDS.test(i.path)) : []; };
        app.commands.addCommand('parquet-edit:open', { label: () => T.open, isVisible: () => chosen().length > 0,
          execute: async () => { for (const i of chosen()) await run('docmanager:open', { path: i.path, factory: FACTORY }); } });
        app.contextMenu.addItem({ command: 'parquet-edit:open', selector: '.jp-DirListing-item[data-isdir="false"]', rank: 0 });
      } } };
  };
  window._JUPYTERLAB = window._JUPYTERLAB || {};
  window._JUPYTERLAB['parquet-edit-jupyterlab'] = { init: s => { scope = s; }, get: async () => { const m = await load(); return () => m; } };
})();
