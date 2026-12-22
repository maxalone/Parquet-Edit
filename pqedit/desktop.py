"""Integrazione con il desktop Linux: voce di menu, icona e tipo di file per l'AppImage. Nessuna dipendenza da Qt."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

APP_ID = "page.tangram.ParquetEdit"
PARQUET_MIME = "application/vnd.apache.parquet"


def restore_env(env=None):
    """Toglie le librerie dell'app dall'ambiente: il browser e gli altri programmi avviati usano le proprie."""
    env = os.environ if env is None else env
    env.pop("LD_LIBRARY_PATH", None)
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original:
        env["LD_LIBRARY_PATH"] = original


def data_dir() -> str:
    base = os.environ.get("XDG_DATA_HOME", "")
    return base if os.path.isabs(base) else os.path.expanduser("~/.local/share")


def available() -> bool:
    """Vero se l'app gira da un AppImage, quindi non e' installata da un pacchetto."""
    return sys.platform.startswith("linux") and bool(os.environ.get("APPIMAGE") and os.environ.get("APPDIR"))


def _targets() -> dict:
    d = data_dir()
    return {".desktop": os.path.join(d, "applications", APP_ID + ".desktop"),
            ".png": os.path.join(d, "icons", "hicolor", "256x256", "apps", APP_ID + ".png"),
            ".xml": os.path.join(d, "mime", "packages", APP_ID + ".xml")}


def installed() -> bool:
    return os.path.exists(_targets()[".desktop"])


def _exec_line(path: str) -> str:
    """Virgolette della Desktop Entry Specification: prima quelle di Exec, poi quelle delle stringhe."""
    for ch in '\\"`$':
        path = path.replace(ch, "\\" + ch)
    return 'Exec="' + path.replace("\\", "\\\\").replace("%", "%%") + '" %f'


def _run(*cmd):
    if shutil.which(cmd[0]):
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60, check=False)


def _refresh():
    _run("update-mime-database", os.path.join(data_dir(), "mime"))
    _run("update-desktop-database", os.path.join(data_dir(), "applications"))


def install():
    """Aggiunge la voce al menu dell'utente e apre i .parquet con questo AppImage."""
    src, to = os.environ["APPDIR"], _targets()
    for p in to.values():
        os.makedirs(os.path.dirname(p), exist_ok=True)
    shutil.copyfile(os.path.join(src, APP_ID + ".png"), to[".png"])
    shutil.copyfile(os.path.join(src, APP_ID + ".xml"), to[".xml"])
    with open(os.path.join(src, APP_ID + ".desktop"), encoding="utf-8") as f:
        lines = [_exec_line(os.environ["APPIMAGE"]) if x.startswith("Exec=") else x for x in f.read().splitlines()]
    with open(to[".desktop"], "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    _refresh()
    _run("xdg-mime", "default", APP_ID + ".desktop", PARQUET_MIME)


def uninstall():
    for p in _targets().values():
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
    _refresh()
