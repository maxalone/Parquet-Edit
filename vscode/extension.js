'use strict';
// Il plugin gira dove stanno i file (extensionKind: workspace): in code-server e in Remote-SSH, sul server.
// Un processo Python per ogni file aperto fa tutto il lavoro sui dati; qui ci sono solo l'editor di VS Code e i messaggi.
const vscode = require('vscode');
const cp = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const crypto = require('crypto');

// l'ambiente che il comando crea e che findPython cerca da solo
const WIN = process.platform === 'win32';
const VENV = path.join(os.homedir(), 'venvs', 'parquet-edit', ...(WIN ? ['Scripts', 'python.exe'] : ['bin', 'python']));
const INSTALL = WIN ? 'py -m venv $HOME\\venvs\\parquet-edit; & $HOME\\venvs\\parquet-edit\\Scripts\\pip install pyarrow numpy'
  : 'python3 -m venv ~/venvs/parquet-edit && ~/venvs/parquet-edit/bin/pip install pyarrow numpy';
const FROM_VIEW = new Set(['state', 'conversation', 'propose', 'apply', 'delete', 'ignore', 'check', 'duplicates', 'delete_duplicates', 'guide']);
const CHANGES = new Set(['apply', 'delete', 'delete_duplicates']);
const T = {     // solo cio' che serve quando Python non risponde; il resto arriva da engine/texts.py
  it: { missing: 'Sulla macchina dove sta il file serve un Python con PyArrow e NumPy. Non l\'ho trovato in: ', choose: 'Scegli Python…', copy: 'Copia il comando per installarlo',
    prompt: 'Percorso di Python sul server (nel terminale: which python)', bad: 'Questo Python non riesce a importare PyArrow e NumPy: ',
    crashed: 'Il motore si è fermato, forse per mancanza di memoria. Il file sul server non è stato toccato.',
    restart: 'Riavvia e recupera le modifiche', anyway: 'Apri lo stesso', asis: 'Apri il file com\'è ora sul server', retry: 'Riprova',
    overwrite: 'Sovrascrivi e tieni una copia dell\'altro', edit: 'Correzione', del: 'Eliminazione riga', dups: 'Eliminazione doppioni', old: 'È installata anche una vecchia versione di questo plugin, che si apre sugli stessi file. Salva le modifiche aperte, poi rimuovila.', remove: 'Rimuovi la vecchia versione',
    recover: 'Le ultime modifiche a questo file non erano state salvate, forse perché la sessione si è interrotta. Vuoi recuperarle?', yes: 'Recupera le modifiche', no: 'Scarta le modifiche',
    untrusted: 'VS Code ha aperto questa cartella in modalità limitata. Per leggere e correggere il file devi dichiararla attendibile.', trust: 'Apri le impostazioni di attendibilità', copied: 'Comando copiato: incollalo nel terminale.' },
  en: { missing: 'The machine that holds the file needs a Python with PyArrow and NumPy. Not found in: ', choose: 'Choose Python…', copy: 'Copy the install command',
    prompt: 'Path of Python on the server (in the terminal: which python)', bad: 'This Python cannot import PyArrow and NumPy: ',
    crashed: 'The engine stopped, perhaps because memory ran out. The file on the server was not touched.',
    restart: 'Restart and recover the changes', anyway: 'Open anyway', asis: 'Open the file as it is on the server now', retry: 'Try again',
    overwrite: 'Overwrite and keep a copy of the other one', edit: 'Fix', del: 'Row deletion', dups: 'Duplicate deletion', old: 'An old version of this extension is also installed and opens the same files. Save any open changes, then remove it.', remove: 'Remove the old version',
    recover: 'Your last changes to this file were not saved, perhaps because the session was cut off. Do you want to recover them?', yes: 'Recover the changes', no: 'Discard the changes',
    untrusted: 'VS Code opened this folder in Restricted Mode. To read and fix the file you need to trust the folder.', trust: 'Open the trust settings', copied: 'Command copied: paste it in the terminal.' },
  es: { missing: 'La máquina donde está el archivo necesita un Python con PyArrow y NumPy. No lo he encontrado en: ', choose: 'Elegir Python…', copy: 'Copiar el comando de instalación',
    prompt: 'Ruta de Python en el servidor (en el terminal: which python)', bad: 'Este Python no puede importar PyArrow y NumPy: ',
    crashed: 'El motor se ha detenido, quizá por falta de memoria. El archivo del servidor no se ha modificado.',
    restart: 'Reiniciar y recuperar los cambios', anyway: 'Abrir de todos modos', asis: 'Abrir el archivo como está ahora en el servidor', retry: 'Reintentar',
    overwrite: 'Sobrescribir y guardar una copia del otro', edit: 'Corrección', del: 'Eliminación de fila', dups: 'Eliminación de duplicados', old: 'También está instalada una versión antigua de esta extensión, que abre los mismos archivos. Guarda los cambios abiertos y luego elimínala.', remove: 'Eliminar la versión antigua',
    recover: 'Los últimos cambios de este archivo no se guardaron, quizá porque la sesión se interrumpió. ¿Quieres recuperarlos?', yes: 'Recuperar los cambios', no: 'Descartar los cambios',
    untrusted: 'VS Code ha abierto esta carpeta en modo restringido. Para leer y corregir el archivo tienes que confiar en la carpeta.', trust: 'Abrir la configuración de confianza', copied: 'Comando copiado: pégalo en el terminal.' },
  ru: { missing: 'На машине, где находится файл, нужен Python с PyArrow и NumPy. Не найден в: ', choose: 'Выбрать Python…', copy: 'Скопировать команду установки',
    prompt: 'Путь к Python на сервере (в терминале: which python)', bad: 'Этот Python не может импортировать PyArrow и NumPy: ',
    crashed: 'Модуль обработки остановился, возможно, из-за нехватки памяти. Файл на сервере не изменён.',
    restart: 'Перезапустить и восстановить изменения', anyway: 'Всё равно открыть', asis: 'Открыть файл в том виде, в каком он сейчас на сервере', retry: 'Повторить',
    overwrite: 'Перезаписать и сохранить копию другого файла', edit: 'Исправление', del: 'Удаление строки', dups: 'Удаление повторов', old: 'Установлена также старая версия этого расширения, которая открывает те же файлы. Сохраните открытые изменения и удалите её.', remove: 'Удалить старую версию',
    recover: 'Последние изменения этого файла не были сохранены, возможно, из-за прерванного сеанса. Восстановить их?', yes: 'Восстановить изменения', no: 'Отбросить изменения',
    untrusted: 'VS Code открыл эту папку в ограниченном режиме. Чтобы читать и исправлять файл, нужно доверять папке.', trust: 'Открыть настройки доверия', copied: 'Команда скопирована: вставьте её в терминал.' },
};

// identificativi precedenti, distribuiti solo da GitHub: 0.1.x e 0.2.0
const OLD = ['tangram.parquet-edit-checks', 'tangram-page.chat-dataset-checks'];
const config = () => vscode.workspace.getConfiguration('datasetChecks');
function language() {
  const own = l => Object.keys(T).find(k => k === l);
  return own(config().get('language')) || own(vscode.env.language.toLowerCase().split('-')[0]) || 'en';
}
const autosave = () => vscode.workspace.getConfiguration('files').get('autoSave') !== 'off';

// ---------------------------------------------------------------- Python

function probe(python) {
  return new Promise(done => cp.execFile(python, ['-c', 'import sys; assert sys.version_info >= (3, 9), "Python 3.9+"; import numpy, pyarrow.parquet'],
    { timeout: 60000, cwd: path.join(__dirname, 'engine') }, (e, _, err) => done(e ? (err.trim().split('\n').pop() || e.message) : '')));
}

/** Il Python scelto dall'utente. Quello scelto con la 0.1.x vale ancora; dalle impostazioni della cartella non si legge mai. */
function pythonSetting() {
  const old = vscode.workspace.getConfiguration('parquetEditChecks').inspect('pythonPath');
  return config().get('pythonPath').trim() || String((old && old.globalValue) || '').trim();
}

/** Gli ambienti Python nelle cartelle usuali dell'utente che contengono gia' PyArrow e NumPy: si guarda il disco, senza avviarli. */
function userEnvironments() {
  const home = os.homedir(), ls = d => { try { return fs.readdirSync(d).sort().map(n => path.join(d, n)); } catch { return []; } };
  const conda = ['miniconda3', 'anaconda3', 'miniforge3', 'mambaforge', 'micromamba', '.conda'].map(n => path.join(home, n)).concat(WIN ? [] : ['/opt/conda']);
  let listed = [];
  try { listed = fs.readFileSync(path.join(home, '.conda', 'environments.txt'), 'utf8').split(/\r?\n/); } catch { /* niente conda */ }
  const dirs = [process.env.VIRTUAL_ENV, process.env.CONDA_PREFIX,
    ...['venvs', '.venvs', '.virtualenvs', 'virtualenvs', 'envs', '.pyenv/versions'].flatMap(n => ls(path.join(home, n))),
    path.join(home, '.venv'), path.join(home, 'venv'), ...conda, ...conda.flatMap(d => ls(path.join(d, 'envs'))), ...listed];
  const has = site => ['pyarrow', 'numpy'].every(m => fs.existsSync(path.join(site, m)));
  return [...new Set(dirs)].filter(d => d && path.isAbsolute(d) && (WIN ? [path.join(d, 'Lib', 'site-packages')]
    : ls(path.join(d, 'lib')).filter(l => /python3/.test(path.basename(l))).map(l => path.join(l, 'site-packages'))).some(has))
    .map(d => WIN ? [path.join(d, 'Scripts', 'python.exe'), path.join(d, 'python.exe')].find(p => fs.existsSync(p)) : path.join(d, 'bin', 'python'))
    .filter(p => p && fs.existsSync(p));
}

async function findPython(log) {
  const own = pythonSetting();
  const list = own ? [own] : [];
  if (!own) {
    // scritto da install.sh: il Python preparato da chi amministra il server, valido anche se il plugin arriva da un catalogo
    for (const f of [path.join(__dirname, 'python-path'), '/etc/parquet-edit/python-path']) {
      try { list.push(fs.readFileSync(f, 'utf8').trim()); } catch { /* plugin installato dall'utente */ }
    }
    try {
      const ext = vscode.extensions.getExtension('ms-python.python');
      const api = ext && await ext.activate();
      const p = api && api.environments && api.environments.getActiveEnvironmentPath();
      if (p && path.isAbsolute(p.path)) list.push(p.path);
    } catch { /* l'estensione Python e' facoltativa */ }
    if (fs.existsSync(VENV)) list.push(VENV);
    list.push('python3', 'python', ...userEnvironments());
  }
  const tried = [];
  for (const p of new Set(list)) {
    const why = await probe(p);
    if (!why) { log.appendLine(`Python: ${p}`); return p; }
    tried.push(`${p} (${why})`);
  }
  throw Object.assign(new Error(T[language()].missing + tried.join('; ')), { code: 'python' });
}

async function choosePython() {
  const t = T[language()];
  const p = await vscode.window.showInputBox({ prompt: t.prompt, value: pythonSetting(), ignoreFocusOut: true });
  if (p === undefined) return false;
  if (p.trim()) {
    const why = await probe(p.trim());
    if (why) { vscode.window.showErrorMessage(t.bad + why); return false; }
  }
  await config().update('pythonPath', p.trim(), vscode.ConfigurationTarget.Global);
  return true;
}

class Engine {
  constructor(python, log, onProgress, onExit) {
    this.next = 1; this.waiting = new Map(); this.closed = false;
    this.proc = cp.spawn(python, [path.join(__dirname, 'engine', 'server.py')], { cwd: path.join(__dirname, 'engine'), stdio: 'pipe' });
    let rest = '';
    this.proc.stdout.setEncoding('utf8');
    this.proc.stdout.on('data', d => {
      const lines = (rest + d).split('\n');
      rest = lines.pop();
      for (const line of lines) {
        const m = JSON.parse(line);
        if (m.progress !== undefined) { onProgress(m.progress); continue; }
        const w = this.waiting.get(m.id);
        this.waiting.delete(m.id);
        if (m.error !== undefined) w.reject(Object.assign(new Error(m.error), { code: m.code })); else w.resolve(m.result);
      }
    });
    this.proc.stderr.on('data', d => log.append(String(d)));
    this.proc.stdin.on('error', () => { });
    const end = why => {
      if (this.closed) return;
      this.closed = true;
      log.appendLine(`engine: ${why}`);
      for (const w of this.waiting.values()) w.reject(Object.assign(new Error(T[language()].crashed), { code: 'crashed' }));
      this.waiting.clear();
      if (!this.wanted) onExit();
    };
    this.proc.on('error', e => end(e.message));
    this.proc.on('close', (c, s) => end(`exit ${c} ${s || ''}`));
  }
  call(method, params = {}) {
    if (this.closed) return Promise.reject(Object.assign(new Error(T[language()].crashed), { code: 'crashed' }));
    return new Promise((resolve, reject) => {
      const id = this.next++;
      this.waiting.set(id, { resolve, reject });
      this.proc.stdin.write(JSON.stringify({ id, method, params }) + '\n');
    });
  }
  stop() { this.wanted = true; this.proc.kill(); }
}

// ---------------------------------------------------------------- documento

class Doc {
  constructor(uri, backup, log, folder) {
    this.uri = uri; this.backup = backup; this.log = log;
    // le copie di VS Code non sopravvivono a una sessione chiusa dal server: ne teniamo una nostra
    this.rescue = path.join(folder, crypto.createHash('sha256').update(uri.fsPath).digest('hex') + '.json');
    this.views = new Set(); this.draft = false; this.engine = null; this.failure = null; this.queue = Promise.resolve();
  }
  post(m) { for (const v of this.views) v.webview.postMessage(m); }
  start(allowLarge = false) {
    if (this.engine) this.engine.stop();
    this.failure = null; this.draft = false;
    this.post({ type: 'loading' });
    this.ready = (async () => {
      if (!vscode.workspace.isTrusted) throw Object.assign(new Error(T[language()].untrusted), { code: 'untrusted' });
      const python = await findPython(this.log);
      this.engine = new Engine(python, this.log, n => this.post({ type: 'progress', n }), () => this.fail({ message: T[language()].crashed, code: 'crashed' }));
      this.strings = await this.engine.call('language', { language: language() });
      await this.engine.call('open', { path: this.uri.fsPath, backup: this.backup, allow_large: allowLarge });
      this.post({ type: 'ready', strings: this.strings, autosave: autosave() });
    })();
    this.ready.catch(e => this.fail(e));
    return this.ready;
  }
  fail(e) {
    this.failure = { message: e.message, code: e.code || '' };
    this.post({ type: 'failure', ...this.failure, texts: T[language()] });
  }
  async call(method, params) { await this.ready; return this.engine.call(method, params); }
  // una alla volta: cosi' lo stato da recuperare corrisponde sempre all'ultima modifica
  change(method, params) {
    const run = async () => {
      const r = await this.call(method, params);
      await this.remember();
      this.post({ type: 'changed' });
      return r;
    };
    const p = this.queue.then(run, run);
    this.queue = p.catch(() => { });
    return p;
  }
  async remember() {
    const s = await this.engine.call('snapshot');
    if (!s) return;
    this.backup = s.cells.length || s.deleted.length ? s : undefined;
    if (!this.backup) return this.forget();
    await fs.promises.mkdir(path.dirname(this.rescue), { recursive: true, mode: 0o700 });
    await fs.promises.writeFile(this.rescue + '.tmp', JSON.stringify(s), { mode: 0o600 });
    await fs.promises.rename(this.rescue + '.tmp', this.rescue);
  }
  forget() { return fs.promises.rm(this.rescue, { force: true }); }
  waitForChoice() {
    this.ready = Promise.reject(new Error(T[language()].recover));
    this.ready.catch(() => { });
    this.fail({ message: T[language()].recover, code: 'recover' });
  }
  dispose() { if (this.engine) this.engine.stop(); }
}

// ---------------------------------------------------------------- editor

class Provider {
  constructor(context, log) {
    this.context = context; this.log = log;
    this.changed = new vscode.EventEmitter();
    this.onDidChangeCustomDocument = this.changed.event;
    this.docs = new Set();
  }
  async openCustomDocument(uri, { backupId }) {
    let backup;
    if (backupId) backup = JSON.parse(fs.readFileSync(vscode.Uri.parse(backupId).fsPath, 'utf8'));
    const doc = new Doc(uri, backup, this.log, path.join(this.context.globalStorageUri.fsPath, 'recovery'));
    this.docs.add(doc);
    const dispose = doc.dispose.bind(doc);
    doc.dispose = () => { this.docs.delete(doc); dispose(); };
    if (!backup && fs.existsSync(doc.rescue)) doc.waitForChoice();
    else doc.start().catch(() => { });       // l'errore si vede nel pannello
    return doc;
  }
  resolveCustomEditor(doc, panel) {
    const web = panel.webview, media = vscode.Uri.joinPath(this.context.extensionUri, 'media');
    web.options = { enableScripts: true, localResourceRoots: [media] };
    const nonce = crypto.randomBytes(16).toString('hex');
    const file = n => web.asWebviewUri(vscode.Uri.joinPath(media, n));
    web.html = `<!DOCTYPE html><html lang="${language()}"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${web.cspSource}; script-src 'nonce-${nonce}'">
<link rel="stylesheet" href="${file('view.css')}"></head><body><div id="app"></div><script nonce="${nonce}" src="${file('view.js')}"></script></body></html>`;
    doc.views.add(panel);
    panel.onDidDispose(() => doc.views.delete(panel));
    web.onDidReceiveMessage(m => this.receive(doc, panel, m));
  }
  async receive(doc, panel, m) {
    const reply = async work => {
      try { web.postMessage({ type: 'reply', id: m.id, result: await work() }); }
      catch (e) { web.postMessage({ type: 'reply', id: m.id, error: e.message, code: e.code || '' }); }
    };
    const web = panel.webview, t = T[language()];
    if (m.type === 'hello') {
      if (doc.failure) web.postMessage({ type: 'failure', ...doc.failure, texts: t });
      else doc.ready.then(() => web.postMessage({ type: 'ready', strings: doc.strings, autosave: autosave() }), () => { });
    } else if (m.type === 'draft') doc.draft = m.open;
    else if (m.type === 'call' && FROM_VIEW.has(m.method)) {
      await reply(async () => {
        if (!CHANGES.has(m.method)) return doc.call(m.method, m.params);
        if (m.method === 'apply') doc.draft = false;
        let r;
        try { r = await doc.change(m.method, m.params); } catch (e) { if (m.method === 'apply') doc.draft = true; throw e; }
        if (r.changed) this.changed.fire({ document: doc, label: { apply: t.edit, delete: t.del, delete_duplicates: t.dups }[m.method],
          undo: () => doc.change('undo'), redo: () => doc.change('redo') });
        return r;
      });
    } else if (m.type === 'save') vscode.commands.executeCommand('workbench.action.files.save');
    else if (m.type === 'undo') vscode.commands.executeCommand('undo');
    else if (m.type === 'compare') {
      await reply(async () => {
        const got = await vscode.window.showOpenDialog({ defaultUri: vscode.Uri.file(path.dirname(doc.uri.fsPath)), filters: { Dataset: ['parquet', 'pq', 'jsonl', 'ndjson'] } });
        if (got && got[0]) await doc.call('compare', { path: got[0].fsPath });
        return !!(got && got[0]);
      });
    } else if (m.type === 'report') {
      await reply(async () => {
        const own = doc.uri.fsPath, base = path.join(path.dirname(own), path.parse(own).name + '-report.html');
        const to = await vscode.window.showSaveDialog({ defaultUri: vscode.Uri.file(base), filters: { HTML: ['html'], JSON: ['json'] } });
        if (!to || to.fsPath === own) return false;
        const { displayName, version } = this.context.extension.packageJSON;
        const r = await doc.call('report', { format: /\.json$/i.test(to.fsPath) ? 'json' : 'html', program: `${displayName} ${version}` });
        await fs.promises.writeFile(to.fsPath, r.text);
        // solo sul computer dell'utente: da un server il file si apre dopo averlo scaricato
        const here = !vscode.env.remoteName && vscode.env.uiKind === vscode.UIKind.Desktop, say = doc.strings.report_done.replace('{0}', path.basename(to.fsPath));
        vscode.window.showInformationMessage(say, ...(here ? [doc.strings.open_report] : [])).then(x => { if (x) vscode.env.openExternal(to); });
        return true;
      });
    } else if (m.type === 'language') {
      await config().update('language', m.language, vscode.ConfigurationTarget.Global);
    } else if (m.type === 'choosePython') { if (await choosePython()) doc.start().catch(() => { }); }
    else if (m.type === 'trust') vscode.commands.executeCommand('workbench.trust.manage');
    else if (m.type === 'copyInstall') { await vscode.env.clipboard.writeText(INSTALL); vscode.window.showInformationMessage(t.copied + ' ' + INSTALL); }
    else if (m.type === 'recover') await this.recover(doc);
    else if (m.type === 'discard') { await doc.forget(); doc.start().catch(() => { }); }
    else if (m.type === 'start') {
      if (m.asIs) vscode.commands.executeCommand('workbench.action.files.revert');     // toglie anche il segno di modifica
      else doc.start(!!m.allowLarge).catch(() => { });
    }
  }
  async recover(doc) {
    const saved = JSON.parse(await fs.promises.readFile(doc.rescue, 'utf8'));
    const again = () => { doc.backup = saved; return doc.start(); };
    try { await again(); } catch { return; }        // il motivo e' nel pannello
    this.changed.fire({ document: doc, label: T[language()].yes, undo: () => { doc.backup = undefined; return doc.start(); }, redo: again });
  }
  async languageChanged() {
    for (const doc of this.docs) {
      if (doc.failure) { doc.fail(doc.failure); continue; }
      try { doc.strings = await doc.call('language', { language: language() }); doc.post({ type: 'ready', strings: doc.strings, autosave: autosave() }); }
      catch { /* il guasto e' gia' mostrato nel pannello */ }
    }
  }
  async saveCustomDocument(doc) {
    if (doc.draft && !autosave()) throw new Error(doc.strings.draft);
    try { await doc.change('save', {}); }
    catch (e) {
      if (e.code !== 'changed') throw e;
      const t = T[language()];
      if (await vscode.window.showWarningMessage(e.message, { modal: true }, t.overwrite) !== t.overwrite) throw e;
      await doc.change('save', { overwrite: true });
    }
  }
  async saveCustomDocumentAs(doc, destination) {
    if (doc.draft) throw new Error(doc.strings.draft);
    await doc.call('save_as', { path: destination.fsPath });
    await doc.forget();
  }
  async revertCustomDocument(doc) { doc.backup = undefined; await doc.forget(); await doc.start(true); }
  async backupCustomDocument(doc, { destination }) {
    const file = destination.fsPath, copy = file + path.extname(doc.uri.fsPath);
    await fs.promises.mkdir(path.dirname(file), { recursive: true });
    let data = doc.engine && !doc.engine.closed ? await doc.call('snapshot') : doc.backup;
    if (!data) {        // caso raro: le differenze non bastano, si tiene una copia intera
      const { stamp } = await doc.call('state');
      await doc.call('save_as', { path: copy });
      data = { copy, stamp };
    }
    await fs.promises.writeFile(file, JSON.stringify(data), { mode: 0o600 });
    return { id: destination.toString(), delete: () => { for (const f of [file, copy, copy + '.bak']) fs.rm(f, { force: true }, () => { }); } };
  }
}

async function removeOld() {
  const found = OLD.filter(id => vscode.extensions.getExtension(id));
  if (!found.length) return;
  const t = T[language()];
  if (await vscode.window.showWarningMessage(t.old, t.remove) !== t.remove) return;
  for (const id of found) await vscode.commands.executeCommand('workbench.extensions.uninstallExtension', id);
  await vscode.commands.executeCommand('workbench.action.reloadWindow');
}

exports.activate = context => {
  const log = vscode.window.createOutputChannel('Parquet Edit');
  // prima di registrare: la 0.2.0 usa gli stessi comandi e, se e' attiva, la registrazione qui sotto fallisce
  removeOld().catch(e => log.appendLine(String(e)));
  const provider = new Provider(context, log);
  const options = { webviewOptions: { retainContextWhenHidden: true }, supportsMultipleEditorsPerDocument: false };
  context.subscriptions.push(log,
    vscode.window.registerCustomEditorProvider('datasetChecks.parquet', provider, options),
    vscode.window.registerCustomEditorProvider('datasetChecks.jsonl', provider, options),
    vscode.commands.registerCommand('datasetChecks.python', choosePython),
    vscode.commands.registerCommand('datasetChecks.check', uri => {
      uri = uri || (vscode.window.activeTextEditor && vscode.window.activeTextEditor.document.uri);
      if (uri) return vscode.commands.executeCommand('vscode.openWith', uri, /\.(jsonl|ndjson)$/i.test(uri.path) ? 'datasetChecks.jsonl' : 'datasetChecks.parquet');
    }),
    vscode.workspace.onDidGrantWorkspaceTrust(() => { for (const d of provider.docs) if (d.failure && d.failure.code === 'untrusted') d.start().catch(() => { }); }),
    vscode.workspace.onDidChangeConfiguration(e => {
      if (e.affectsConfiguration('datasetChecks.language')) provider.languageChanged();
      if (e.affectsConfiguration('files.autoSave')) for (const d of provider.docs) d.post({ type: 'autosave', on: autosave() });
    }));
};
