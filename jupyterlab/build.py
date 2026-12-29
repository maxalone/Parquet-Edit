"""Prepara l'estensione per JupyterLab. Uso: python jupyterlab/build.py, poi python -m pip wheel --no-deps -w jupyterlab/dist ./jupyterlab

Motore e pannello sono quelli del plugin per VS Code (vscode/), copiati senza modifiche. Il numero di versione e' di questa estensione:
su PyPI un numero non si riusa, quindi si alza a ogni pubblicazione, anche se il motore non cambia.
"""
import hashlib
import json
import pathlib
import runpy
import shutil

here = pathlib.Path(__file__).resolve().parent
plugin = here.parent / "vscode"
package = here / "parquet_edit_jupyterlab"
runpy.run_path(str(plugin / "build.py"))
version = "0.4.1"

shutil.rmtree(package / "engine", ignore_errors=True)
shutil.copytree(plugin / "engine", package / "engine", ignore=shutil.ignore_patterns("__pycache__"))
for name in ("view.js", "view.css"):
    shutil.copy(plugin / "media" / name, package / "static" / name)
for name in ("LICENSE", "NOTICE"):
    shutil.copy(here.parent / name, here / name)
(package / "_version.py").write_text(f'__version__ = "{version}"\n', "utf-8")


def tag(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


# il nome o l'indirizzo cambia con il contenuto: dopo un aggiornamento il browser non riusa i file vecchi
page = (here / "lab.html").read_text("utf-8")
for name in ("view.css", "lab.js", "view.js"):
    page = page.replace(f'"{name}"', f'"{name}?v={tag(package / "static" / name)}"')
(package / "static" / "lab.html").write_text(page, "utf-8")
out = here / "out" / "labextension"
shutil.rmtree(out, ignore_errors=True)
(out / "static").mkdir(parents=True)
entry = f"static/remoteEntry.{tag(here / 'labextension' / 'remoteEntry.js')}.js"
shutil.copy(here / "labextension" / "remoteEntry.js", out / entry)
(out / "package.json").write_text(json.dumps({
    "name": "parquet-edit-jupyterlab", "version": version, "description": "Check and fix chat datasets (JSONL, Parquet)", "license": "Apache-2.0",
    "author": "Massimo Camplone", "homepage": "https://parquetedit.tangram.page",
    "jupyterlab": {"extension": True, "_build": {"load": entry, "extension": "./extension"}}}, indent=2) + "\n", "utf-8")
