"""Prove della parte server, con un Jupyter Server vero. Uso: python jupyterlab/build.py, poi python -m pytest jupyterlab/tests/test_host.py

Servono jupyter_server, pyarrow, numpy e pytest.
"""
import asyncio
import hashlib
import http.cookiejar
import json
import os
import pathlib
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest
from tornado.httpclient import HTTPClientError, HTTPRequest
from tornado.websocket import websocket_connect

HERE = pathlib.Path(__file__).parents[1]
DATA = HERE.parent / "vscode" / "tests" / "data"


class Lab:
    def __init__(self, tmp):
        self.root, self.tmp = tmp / "dati", tmp
        self.root.mkdir()
        self.file = pathlib.Path(shutil.copy(DATA / "prova-parquet-edit.parquet", self.root / "a.parquet"))
        self.start()

    def start(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = {**os.environ, "PYTHONPATH": str(HERE), "JUPYTER_DATA_DIR": str(self.tmp / "jupyter"), "JUPYTER_CONFIG_DIR": str(self.tmp / "conf"), "HOME": str(self.tmp)}
        self.proc = subprocess.Popen([sys.executable, "-m", "jupyter_server", "--allow-root", "--no-browser", f"--port={self.port}", "--ServerApp.port_retries=0",
                                      "--ServerApp.base_url=/node/n1/", "--IdentityProvider.token=segreto", f"--ServerApp.root_dir={self.root}",
                                      "--ServerApp.jpserver_extensions={'parquet_edit_jupyterlab': True}"], env=env, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                self.get("api")
                return
            except (urllib.error.URLError, ConnectionError):
                time.sleep(.1)
        raise RuntimeError("server non partito")

    def get(self, path):
        return urllib.request.urlopen(f"http://127.0.0.1:{self.port}/node/n1/{path}")

    def sha(self):
        return hashlib.sha256(self.file.read_bytes()).hexdigest()

    async def open(self, path="a.parquet", token="?token=segreto&", **headers):
        ws = await websocket_connect(HTTPRequest(f"ws://127.0.0.1:{self.port}/node/n1/parquet-edit/channel{token}path={path}&lang=it", headers=headers))
        return View(ws)


class View:
    def __init__(self, ws):
        self.ws, self.n = ws, 0

    def send(self, **m):
        self.ws.write_message(json.dumps(m))

    async def until(self, *kinds):
        while True:
            m = await asyncio.wait_for(self.ws.read_message(), 20)
            assert m is not None, "connessione chiusa"
            m = json.loads(m)
            if m["type"] in kinds:
                return m

    async def start(self):
        self.send(type="hello")
        return await self.until("ready", "failure")

    async def ask(self, **m):
        self.n += 1
        self.send(id=self.n, **m)
        r = await self.until("reply")
        assert r["id"] == self.n
        return r

    async def call(self, method, **params):
        return (await self.ask(type="call", method=method, params=params))["result"]

    async def fix(self):
        i = next(iter((await self.call("state"))["issues"]))
        r = await self.call("delete", row=i["row"])
        assert r["dirty"]


@pytest.fixture
def lab(tmp_path):
    x = Lab(tmp_path)
    yield x
    x.proc.kill()
    x.proc.wait()


def run(work):
    return asyncio.run(asyncio.wait_for(work, 60))


def test_senza_token_non_si_entra(lab):
    async def go():
        with pytest.raises(HTTPClientError) as e:
            await lab.open(token="?")
        assert e.value.code == 403
        # con il cookie di chi e' gia' entrato: la pagina di un altro sito non si puo' collegare
        jar = http.cookiejar.CookieJar()
        urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar)).open(f"http://127.0.0.1:{lab.port}/node/n1/parquet-edit/texts?token=segreto")
        cookie = "; ".join(f"{c.name}={c.value}" for c in jar)
        assert (await (await lab.open(token="?", Cookie=cookie, Origin=f"http://127.0.0.1:{lab.port}")).start())["type"] == "ready"
        with pytest.raises(HTTPClientError) as e:
            await lab.open(token="?", Cookie=cookie, Origin="https://altro.example")
        assert e.value.code == 403
    run(go())
    for page in ("parquet-edit/view/view.js", "parquet-edit/texts"):
        assert "login" in lab.get(page).url


def test_fuori_dalla_cartella(lab):
    shutil.copy(lab.file, lab.tmp / "fuori.parquet")
    shutil.copy(lab.file, lab.root / ".nascosto.parquet")
    (lab.root / "note.txt").write_text("x")

    async def go():
        for path in ("../fuori.parquet", "%2e%2e/fuori.parquet", str(lab.tmp / "fuori.parquet"), ".nascosto.parquet", "note.txt", "manca.parquet"):
            r = await (await lab.open(path)).start()
            assert (r["type"], r["code"]) == ("failure", "outside"), path
        v = await lab.open()
        await v.start()
        assert (await v.ask(type="compare", path="../fuori.parquet"))["code"] == "outside"
        for name in ("../x.html", "/tmp/x.html", "x.parquet", ".x.html", ""):
            assert (await v.ask(type="report", name=name))["code"] == "name", name
        assert (await v.ask(type="save_as", name="a.parquet", overwrite=True))["code"] == "name"      # mai il file aperto
    run(go())


def test_metodi_del_motore_non_ammessi(lab):
    async def go():
        v = await lab.open()
        await v.start()
        await v.ask(type="call", method="save_as", params={"path": str(lab.tmp / "x.parquet")})
        await v.ask(type="call", method="save", params={})
        assert not (lab.tmp / "x.parquet").exists()
    run(go())


def test_recupero_dopo_la_caduta_del_server(lab):
    before = lab.sha()

    async def one():
        v = await lab.open()
        assert (await v.start())["type"] == "ready"
        await v.fix()

    async def two():
        v = await lab.open()
        r = await v.start()
        assert r["code"] == "recover" and "recuperarle" in r["message"]
        v.send(type="recover")
        assert (await v.until("ready", "failure"))["type"] == "ready"
        s = await v.call("state")
        assert s["dirty"] and s["counts"][2] == "1"
        assert (await v.ask(type="save"))["result"] is True
    run(one())
    lab.proc.send_signal(signal.SIGKILL)
    lab.proc.wait()
    assert lab.sha() == before
    kept = list((lab.tmp / "jupyter" / "parquet-edit" / "recovery").iterdir())
    assert len(kept) == 1 and kept[0].stat().st_mode & 0o77 == 0
    lab.start()
    run(two())
    assert lab.sha() != before and hashlib.sha256((lab.root / "a.parquet.bak").read_bytes()).hexdigest() == before
    assert not list((lab.tmp / "jupyter" / "parquet-edit" / "recovery").iterdir())


def test_connessione_caduta_e_due_finestre(lab):
    async def go():
        v = await lab.open()
        await v.start()
        await v.fix()
        v.ws.close()
        a, b = await lab.open(), await lab.open()
        assert (await a.start())["type"] == (await b.start())["type"] == "ready"
        assert (await a.call("state"))["dirty"]
        a.send(type="undo")
        await b.until("changed")
        assert not (await b.call("state"))["dirty"]
        a.send(type="close")                # l'altra finestra continua
        assert (await b.call("state"))["total"] > 0
    run(go())


def test_chiudere_scarta_e_ferma_il_motore(lab):
    before = lab.sha()

    async def go():
        v = await lab.open()
        await v.start()
        await v.fix()
        v.send(type="close")
        await asyncio.sleep(.5)
        assert (await (await lab.open()).start())["type"] == "ready"
        s = await (await lab.open()).call("state")
        assert not s["dirty"]
    run(go())
    assert lab.sha() == before


def test_file_cambiato_da_altri(lab):
    async def go():
        v = await lab.open()
        await v.start()
        await v.fix()
        with open(lab.file, "ab") as f:
            f.write(b" ")
        other = lab.sha()
        assert (await v.ask(type="save"))["code"] == "changed" and lab.sha() == other
        assert (await v.ask(type="save", overwrite=True))["result"] is True
        assert hashlib.sha256((lab.root / "a.parquet.external.bak").read_bytes()).hexdigest() == other
    run(go())


def test_motore_fermato(lab):
    async def go():
        v = await lab.open()
        await v.start()
        await v.fix()
        subprocess.run(["pkill", "-9", "-P", str(lab.proc.pid)], check=True)
        r = await v.until("failure")
        assert r["code"] == "crashed" and "restart" in r["texts"]
        v.send(type="start")
        assert (await v.until("ready", "failure"))["type"] == "ready"
        assert (await v.call("state"))["dirty"]
    run(go())


def test_quattro_lingue():
    sys.path.insert(0, str(HERE))
    from parquet_edit_jupyterlab.texts import LANGS, T
    for k, v in T.items():
        assert len(v) == len(LANGS) and all(v) and len({x.count("{0}") for x in v}) == 1, k
