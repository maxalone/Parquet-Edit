"""Crea l'AppImage a partire dalla cartella prodotta da PyInstaller.

  1. toglie cio' che l'app non usa e le librerie che ogni desktop Linux ha gia' (vedi HOST)
  2. controlla che non manchi nessuna libreria e che la glibc richiesta non superi MAX_GLIBC
  3. prepara AppDir (menu, icona, tipo di file, licenze) e lancia appimagetool

Uso: python linux/make_appimage.py --app CARTELLA --work CARTELLA --tool appimagetool --runtime runtime --out FILE
"""
import argparse
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(ROOT / "msix")]
from make_msix import copy_licenses  # noqa: E402
from pqedit.desktop import APP_ID, PARQUET_MIME  # noqa: E402

MAX_GLIBC = (2, 35)         # Ubuntu 22.04, Mint 21, Debian 12, Fedora 36 e successivi

# Librerie del sistema: portarsele dietro crea conflitti con driver grafici e temi.
# Base: https://github.com/AppImageCommunity/pkg2appimage/blob/master/excludelist
HOST = re.compile(r"""^(
    ld-linux.* | lib(c|m|dl|rt|pthread|util|resolv|mvec|stdc\+\+|gcc_s|z|expat|uuid|com_err|gpg-error)\.so.*
  | lib(GL|EGL|GLX|GLdispatch|OpenGL|glapi|gbm|drm)\.so.* | libvulkan\.so.*
  | libX11(-xcb)?\.so.* | libxcb\.so.* | libxcb-(render|shape|shm|randr|sync|xfixes|glx|dri2|dri3)\.so.*
  | libwayland-(client|cursor|egl|server)\.so.*
  | lib(fontconfig|freetype|harfbuzz|fribidi)\.so.*
  | lib(glib|gobject|gio|gmodule|gthread)-2\.0\.so.* | libdbus-1\.so.*
)$""", re.X)

# Parti di Qt e PyArrow che Parquet Edit non usa
DROP = ["PySide6/Qt/plugins/" + p for p in (
            "platforminputcontexts/libqtvirtualkeyboardplugin.so", "platformthemes/libqgtk3.so",
            "imageformats/libqpdf.so", "egldeviceintegrations", "networkinformation", "tls", "generic",
            "platforms/libqeglfs.so", "platforms/libqlinuxfb.so", "platforms/libqvnc.so",
            "platforms/libqvkkhrdisplay.so", "platforms/libqminimalegl.so",
            "wayland-graphics-integration-client")] + [
        "PySide6/QtNetwork.abi3.so", "pyarrow/include", "pyarrow/tests", "pyarrow/src"] + [
        f"pyarrow/_{m}.cpython-*" for m in ("flight", "substrait", "s3fs", "gcsfs", "azurefs", "hdfs", "cuda", "orc",
                                            "feather")]


def objdump(flag: str, f: Path) -> str:
    return subprocess.run(["objdump", flag, str(f)], capture_output=True, text=True, check=True).stdout


def is_elf(f: Path) -> bool:
    if f.is_symlink() or not f.is_file():
        return False
    with open(f, "rb") as fh:
        return fh.read(4) == b"\x7fELF"


def needed(f: Path) -> set:
    return set(re.findall(r"^\s*NEEDED\s+(\S+)", objdump("-p", f), re.M))


def is_library(internal: Path, f: Path) -> bool:
    """Libreria condivisa (serve solo se qualcuno la usa), non un modulo Python ne' un plugin."""
    if f.name.startswith("libpython"):      # caricata dall'avviatore con dlopen
        return False
    if "plugins" in f.parts or re.search(r"\.(cpython-|abi3)[^/]*so$", f.name) and "libpyside" not in f.name \
            and "libshiboken" not in f.name:
        return False
    return ".so" in f.name and f.parent != internal / "lib-dynload"


def prune(app: Path) -> list:
    """Alleggerisce la cartella e restituisce le librerie attese dal sistema."""
    internal = app / "_internal"
    for pattern in DROP:
        for p in internal.glob(pattern):
            shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
    for p in list(internal.rglob("*.so*")):
        if HOST.match(p.name):
            p.unlink()
    while True:         # via le librerie che nessuno usa piu'
        elf = [p for p in app.rglob("*") if is_elf(p)]
        used = set().union(*(needed(p) for p in elf))
        extra = [p for p in internal.rglob("*.so*") if is_library(internal, p) and p.name not in used]
        if not extra:
            break
        for p in extra:
            p.unlink()
    for p in internal.rglob("*"):
        if p.is_symlink() and not p.exists():
            p.unlink()
    have = {p.name for p in internal.rglob("*.so*")}
    host = sorted(used - have)
    missing = [n for n in host if not HOST.match(n)]
    if missing:
        raise SystemExit("Librerie mancanti nel pacchetto: " + ", ".join(missing))
    worst = {}
    for p in elf:
        for v in re.findall(r"GLIBC_(\d+)\.(\d+)", objdump("-T", p)):
            worst.setdefault(tuple(map(int, v)), set()).add(p.name)
    top = max(worst)
    if top > MAX_GLIBC:
        raise SystemExit(f"Serve glibc {top[0]}.{top[1]} per {', '.join(sorted(worst[top])[:8])}: "
                         "crea il pacchetto su Ubuntu 22.04.")
    print(f"glibc minima: {top[0]}.{top[1]}")
    return host


def appdir(app: Path, dest: Path, version: str):
    lib = dest / "usr" / "lib" / "parquet-edit"
    shutil.copytree(app, lib, symlinks=True)
    (dest / "AppRun").write_text('#!/bin/sh\nexec "${APPDIR:-$(dirname "$(readlink -f "$0")")}'
                                 '/usr/lib/parquet-edit/ParquetEditor" "$@"\n')
    (dest / "AppRun").chmod(0o755)
    share = dest / "usr" / "share"
    icon, entry, mime = (APP_ID + ext for ext in (".png", ".desktop", ".xml"))
    for src, targets in ((ROOT / "assets" / "icon.png",
                          [dest / icon, dest / ".DirIcon", share / "icons/hicolor/256x256/apps" / icon]),
                         (HERE / entry, [dest / entry, share / "applications" / entry]),
                         (HERE / mime, [dest / mime, share / "mime/packages" / mime])):
        for t in targets:
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, t)
    info = (HERE / (APP_ID + ".metainfo.xml")).read_text(encoding="utf-8")
    assert PARQUET_MIME in info
    (share / "metainfo").mkdir()
    (share / "metainfo" / (APP_ID + ".metainfo.xml")).write_text(
        info.replace("@VERSION@", version).replace("@DATE@", dt.date.today().isoformat()), encoding="utf-8")
    docs = share / "doc" / "parquet-edit"
    copy_licenses(docs / "licenze")
    for f in ("LICENSE", "NOTICE"):
        shutil.copyfile(ROOT / f, docs / f)


def main() -> int:
    ap = argparse.ArgumentParser()
    for a in ("app", "work", "tool", "runtime", "out"):
        ap.add_argument("--" + a, type=Path, required=True)
    o = ap.parse_args()
    version = re.search(r'^APP_VERSION = "([\d.]+)"', (ROOT / "pqedit/ui.py").read_text(encoding="utf-8"), re.M)[1]
    shutil.rmtree(o.work, ignore_errors=True)
    o.work.mkdir(parents=True)
    slim = o.work / "app"
    shutil.copytree(o.app, slim, symlinks=True)
    print("Dal sistema:", " ".join(prune(slim)))
    dest = o.work / "AppDir"
    appdir(slim, dest, version)
    o.out.parent.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "ARCH": "x86_64", "VERSION": version, "APPIMAGE_EXTRACT_AND_RUN": "1"}
    subprocess.run([str(o.tool), "--no-appstream", "--runtime-file", str(o.runtime), str(dest), str(o.out)],
                   check=True, env=env)
    o.out.chmod(0o755)
    return 0


if __name__ == "__main__":
    sys.exit(main())
