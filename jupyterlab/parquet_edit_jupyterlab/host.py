"""Fa in JupyterLab cio' che extension.js fa in VS Code: un processo del motore per ogni file aperto, salvataggio, recupero.

Il server di Jupyter non legge mai i dati: passa solo i messaggi tra il pannello e il motore.
"""
import asyncio
import hashlib
import json
import os
import pathlib
import queue
import subprocess
import sys
import threading

from jupyter_core.paths import jupyter_data_dir
from jupyter_server.base.handlers import AuthenticatedFileHandler, JupyterHandler
from jupyter_server.utils import url_path_join
from tornado import web, websocket
try:
    from jupyter_server.base.websocket import WebSocketMixin
except ImportError:                     # jupyter_server fino alla 2.5
    from jupyter_server.base.zmqhandlers import WebSocketMixin

from ._version import __version__
from .texts import LANGS, strings

HERE = pathlib.Path(__file__).resolve().parent
KNOWN = pathlib.Path("/etc/parquet-edit/python-path")       # scritto da install.sh, lo stesso del plugin per code-server
VENV = pathlib.Path.home() / "venvs" / "parquet-edit" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
INSTALL = f'"{sys.executable}" -m venv --clear "{VENV.parent.parent}" && "{VENV}" -m pip install pyarrow numpy'
# fino alla 14.0.0 PyArrow puo' eseguire codice nascosto in un file Parquet solo aprendolo (CVE-2023-47248)
PROBE = ('import sys; assert sys.version_info >= (3, 9), "Python 3.9+"; import numpy, pyarrow.parquet, pyarrow as pa; '
         'assert tuple(map(int, pa.__version__.split(".")[:3])) >= (14, 0, 1), "PyArrow " + pa.__version__ + " < 14.0.1 (CVE-2023-47248)"')
KINDS = (".parquet", ".pq", ".jsonl", ".ndjson")
FROM_VIEW = {"state", "conversation", "propose", "apply", "delete", "ignore", "check", "duplicates", "delete_duplicates", "guide"}
CHANGES = {"apply", "delete", "delete_duplicates"}
KEEP = 600          # secondi in cui il motore resta acceso se la connessione cade: chi torna ritrova tutto com'era
SESSIONS = {}


class Failure(Exception):
    def __init__(self, message, code=""):
        super().__init__(message)
        self.code = code


def folder():
    return pathlib.Path(jupyter_data_dir()) / "parquet-edit"


def write(path, text):
    """Senza mai lasciare un file a meta', leggibile solo dal proprietario: puo' contenere pezzi del dataset."""
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def setting(name):
    try:
        return (folder() / name).read_text("utf-8").strip()
    except OSError:
        return ""


def language(wanted=""):
    return next((x for x in (setting("language"), wanted[:2].lower()) if x in LANGS), "en")


def probe(python):
    try:
        r = subprocess.run([python, "-c", PROBE], capture_output=True, text=True, timeout=60, cwd=HERE / "engine")
    except (OSError, subprocess.SubprocessError, ValueError) as e:
        return str(e)
    return "" if r.returncode == 0 else (r.stderr.strip().splitlines() or ["?"])[-1]


def find_python(lang):
    known = ""
    try:
        known = KNOWN.read_text("utf-8").strip()
    except OSError:
        pass
    own, tried = setting("python-path"), []
    for p in dict.fromkeys([own] if own else [known, sys.executable, str(VENV) if VENV.exists() else ""]):
        if not p:
            continue
        why = probe(p)
        if not why:
            return p
        tried.append(f"{p} ({why})")
    raise Failure(strings(lang)["missing"] + "; ".join(tried), "python")


class Engine:
    """Un processo Python con il motore. Due thread per i due versi: funziona anche su Windows e non ferma mai il server."""

    def __init__(self, python, on_progress, on_exit):
        self.loop, self.on_progress, self.on_exit = asyncio.get_running_loop(), on_progress, on_exit
        self.waiting, self.seq, self.closed, self.wanted, self.out = {}, 0, False, False, queue.Queue()
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTHONHOME")}
        self.proc = subprocess.Popen([python, str(HERE / "engine" / "server.py")], cwd=HERE / "engine", stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env)
        for job in (self._write, self._read):
            threading.Thread(target=job, daemon=True).start()

    def _write(self):
        try:
            for data in iter(self.out.get, None):
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
        except OSError:
            pass            # processo finito: se ne accorge _read

    def _tell(self, call, *args):
        try:
            self.loop.call_soon_threadsafe(call, *args)
        except RuntimeError:
            pass            # il server si sta chiudendo

    def _read(self):
        for line in self.proc.stdout:
            self._tell(self._got, json.loads(line))
        self.proc.wait()
        self.out.put(None)
        self._tell(self._end)

    def _got(self, m):
        if "progress" in m:
            return self.on_progress(m["progress"])
        w = self.waiting.pop(m["id"])
        if w.done():
            return
        if "error" in m:
            w.set_exception(Failure(m["error"], m.get("code", "")))
        else:
            w.set_result(m["result"])

    def _end(self):
        self.closed = True
        for w in self.waiting.values():
            if not w.done():
                w.set_exception(Failure("", "crashed"))
        self.waiting.clear()
        if not self.wanted:
            self.on_exit()

    async def call(self, method, params=None):
        if self.closed:
            raise Failure("", "crashed")
        self.seq += 1
        w = self.waiting[self.seq] = self.loop.create_future()
        self.out.put((json.dumps({"id": self.seq, "method": method, "params": params or {}}) + "\n").encode())
        return await w

    def stop(self):
        self.wanted = True
        self.proc.kill()


class Session:
    """Un file aperto. Resta viva quando la pagina si ricarica o la connessione cade."""

    def __init__(self, path, lang, backup=None):
        self.path, self.lang, self.views, self.timer, self.engine = path, lang, set(), None, None
        self.failure, self.strings, self.is_ready, self.lock, self.run = None, None, False, asyncio.Lock(), 0
        self.rescue = folder() / "recovery" / (hashlib.sha256(path.encode("utf-8", "surrogatepass")).hexdigest() + ".json")
        if backup is None and self.rescue.exists():
            self.fail("recover", strings(lang)["recover"])
        else:
            self.start(backup)

    def post(self, m):
        for v in list(self.views):
            v.send_json(m)

    def hello(self):
        if self.failure:
            return {"type": "failure", **self.failure, "texts": strings(self.lang)}
        return {"type": "ready", "strings": self.strings, "autosave": False}

    def fail(self, code, message):
        self.is_ready, self.failure = False, {"message": message or strings(self.lang).get(code, code), "code": code}
        self.post(self.hello())

    def start(self, backup=None, large=False):
        if self.engine:
            self.engine.stop()
        self.engine, self.failure, self.is_ready = None, None, False
        self.run += 1
        self.post({"type": "loading"})
        self.task = asyncio.ensure_future(self._start(self.run, backup, large))

    async def _start(self, run, backup, large):
        try:
            python = await asyncio.get_running_loop().run_in_executor(None, find_python, self.lang)
            if run != self.run:
                return
            engine = self.engine = Engine(python, lambda n: self.post({"type": "progress", "n": n}), lambda: self.run == run and self.fail("crashed", ""))
            self.strings = await engine.call("language", {"language": self.lang})
            await engine.call("open", {"path": self.path, "backup": backup, "allow_large": large})
            if run != self.run:
                return
            self.is_ready = True
            self.post(self.hello())
            await self.tell_dirty()
        except Failure as e:
            if run == self.run and not self.failure:
                self.fail(e.code, str(e))
        except Exception as e:              # per esempio Python sparito tra la prova e l'avvio
            if run == self.run:
                self.fail("", f"{type(e).__name__}: {e}")

    async def call(self, method, params=None):
        if not self.is_ready:
            raise Failure(strings(self.lang)["crashed"] if self.failure else "…", "crashed")
        try:
            return await self.engine.call(method, params)
        except Failure as e:
            raise Failure(str(e) or strings(self.lang)["crashed"], e.code) from None

    async def tell_dirty(self):
        self.post({"type": "host", "dirty": (await self.call("state"))["dirty"]})

    async def change(self, method, params=None):
        """Una alla volta: cosi' lo stato da recuperare corrisponde sempre all'ultima modifica."""
        async with self.lock:
            r = await self.call(method, params)
            s = await self.call("snapshot")
            if s and (s["cells"] or s["deleted"]):
                write(self.rescue, json.dumps(s))
            elif s:
                self.forget()
            self.post({"type": "changed"})
            await self.tell_dirty()
            return r

    def forget(self):
        self.rescue.unlink(missing_ok=True)

    def saved(self):
        return json.loads(self.rescue.read_text("utf-8")) if self.rescue.exists() else None

    def target(self, name, kinds, overwrite):
        """Un file nuovo nella cartella del dataset; mai il dataset stesso."""
        path, t = pathlib.Path(self.path).parent / name, strings(self.lang)
        if not name or name != os.path.basename(name) or "\\" in name or "\0" in name or not name.lower().endswith(kinds) or name.startswith("."):
            raise Failure(t["bad_name"].format(", ".join(kinds)), "name")
        if path.exists():
            if path.samefile(self.path) or path.is_dir():
                raise Failure(t["bad_name"].format(", ".join(kinds)), "name")
            if not overwrite:
                raise Failure(t["exists"].format(name), "exists")
        return path

    async def receive(self, view, m):
        kind = m["type"]
        if kind == "hello":
            if self.failure or self.is_ready:
                view.send_json(self.hello())
                if self.is_ready:
                    await self.tell_dirty()
            else:
                view.send_json({"type": "loading"})
        elif kind == "call" and m["method"] in FROM_VIEW:
            return await (self.change if m["method"] in CHANGES else self.call)(m["method"], m.get("params") or {})
        elif kind == "words":
            return self.strings or {}
        elif kind == "undo":
            await self.change("undo")
        elif kind == "save":
            await self.change("save", {"overwrite": bool(m.get("overwrite"))})
        elif kind == "save_as":
            same = (".parquet", ".pq") if self.path.lower().endswith(KINDS[:2]) else (".jsonl", ".ndjson")
            await self.call("save_as", {"path": str(self.target(m["name"], same, m.get("overwrite")))})
        elif kind == "compare":
            await self.call("compare", {"path": inside(view, m["path"], self.lang)})
        elif kind == "report":
            to = self.target(m["name"], (".html", ".json"), m.get("overwrite"))
            r = await self.call("report", {"format": to.suffix.lower()[1:], "program": f"Parquet Edit for JupyterLab {__version__}"})
            publish(to, r["text"])
        elif kind == "recover":
            self.start(self.saved())
        elif kind == "discard":
            self.forget()
            self.start()
        elif kind == "start":
            if m.get("asIs"):
                self.forget()
            self.start(self.saved(), bool(m.get("allowLarge")))
        elif kind == "language" and m["language"] in LANGS:
            write(folder() / "language", m["language"])
            for s in list(SESSIONS.values()):
                await s.speak(m["language"])
        elif kind == "python":
            python = m["path"].strip()
            why = await asyncio.get_running_loop().run_in_executor(None, probe, python) if python else ""
            if why:
                raise Failure(f"{python}: {why}")
            write(folder() / "python-path", python)
            self.start(self.saved())
        elif kind == "install":
            return INSTALL
        elif kind == "move":
            await self.move(inside(view, m["path"], self.lang))
        elif kind == "close":
            view.leave()
            if not self.views:
                self.forget()               # scheda chiusa dall'utente: ha salvato oppure ha scelto di scartare
                self.close()

    async def speak(self, lang):
        self.lang = lang
        if self.is_ready:
            self.strings = await self.call("language", {"language": lang})
            self.post(self.hello())
        elif self.failure:
            self.post(self.hello())

    async def move(self, path):
        """Il file e' stato rinominato in JupyterLab: le modifiche non salvate lo seguono."""
        backup = None
        async with self.lock:
            if self.is_ready:
                s = await self.call("snapshot")
                backup = s if s and (s["cells"] or s["deleted"]) else None
            self.close()
            s = SESSIONS[path] = Session(path, self.lang, backup or self.saved() or {})
            if s.failure is None and backup:
                write(s.rescue, json.dumps(backup))
            self.forget()

    def left(self):
        if not self.views and SESSIONS.get(self.path) is self:
            self.timer = asyncio.get_running_loop().call_later(KEEP, self.close)

    def close(self):
        self.run += 1
        if self.engine:
            self.engine.stop()
        if SESSIONS.get(self.path) is self:
            del SESSIONS[self.path]


def publish(path, text):
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(text, "utf-8")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def inside(handler, api_path, lang):
    """Il file vero di un percorso di JupyterLab. Come per JupyterLab, si resta nella cartella aperta; i collegamenti si seguono."""
    root = getattr(handler.contents_manager, "root_dir", "")
    parts = [p for p in api_path.split("/") if p]
    path = os.path.join(os.path.abspath(root or os.sep), *parts)
    hidden = any(p.startswith(".") for p in parts) and not handler.contents_manager.allow_hidden
    if not root or ".." in parts or hidden or any("\\" in p or "\0" in p for p in parts) or not path.lower().endswith(KINDS) or not os.path.isfile(path):
        raise Failure(strings(lang)["outside"], "outside")
    return path


class Channel(WebSocketMixin, websocket.WebSocketHandler, JupyterHandler):
    session = None

    async def get(self, *args, **kwargs):
        if not self.current_user:
            raise web.HTTPError(403)
        await super().get(*args, **kwargs)

    def set_default_headers(self):
        pass                        # le intestazioni delle pagine non servono a un WebSocket

    def open(self):
        super().open()
        lang = language(self.get_argument("lang", ""))
        try:
            path = inside(self, self.get_argument("path"), lang)
        except Failure as e:
            self.refused = {"type": "failure", "message": str(e), "code": e.code, "texts": strings(lang)}
            return
        s = SESSIONS.get(path)
        if not s:
            s = SESSIONS[path] = Session(path, lang)
        if s.timer:
            s.timer.cancel()
            s.timer = None
        self.session = s
        s.views.add(self)

    def send_json(self, m):
        try:
            self.write_message(json.dumps(m))
        except websocket.WebSocketClosedError:
            pass

    def on_message(self, text):
        # il motore risponde in ordine; qui non si aspetta, cosi' un controllo lungo non ferma gli altri messaggi
        asyncio.ensure_future(self.answer(json.loads(text)))

    async def answer(self, m):
        if not self.session:
            return self.send_json(self.refused)
        reply = {"type": "reply", "id": m.get("id")}
        try:
            r = await self.session.receive(self, m)
            reply["result"] = True if r is None else r
        except Failure as e:
            reply.update(error=str(e), code=e.code)
        except Exception as e:
            self.log.exception("parquet_edit_jupyterlab")
            reply.update(error=f"{type(e).__name__}: {e}", code="")
        if "id" in m:
            self.send_json(reply)

    def leave(self):
        s, self.session = self.session, None
        if s:
            s.views.discard(self)
        return s

    def on_close(self):
        super().on_close()
        s = self.leave()
        if s:
            s.left()


class Texts(JupyterHandler):
    @web.authenticated
    def get(self):
        lang = language(self.get_query_argument("lang", ""))
        self.finish({"language": lang, "strings": strings(lang)})


class View(AuthenticatedFileHandler):
    """Le pagine del pannello. JupyterLab chiude i file degli utenti in una «sandbox» senza cookie: questi sono i nostri."""
    @property
    def content_security_policy(self):
        return JupyterHandler.content_security_policy.fget(self) + "; default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; font-src 'self'"


def handlers(base):
    at = url_path_join(base, "parquet-edit")
    return [(url_path_join(at, "channel"), Channel), (url_path_join(at, "texts"), Texts),
            (url_path_join(at, "view", "(.*)"), View, {"path": str(HERE / "static")})]
