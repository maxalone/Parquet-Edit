"""Copia nel plugin i moduli di Parquet Edit che non usano Qt, licenza compresa. Uso: python vscode/build.py

Le copie non stanno nel repository: i controlli si modificano solo in pqedit/, nella cartella principale.
"""
import pathlib
import re
import shutil

MODULES = ("__init__", "core", "chatcheck", "audit", "guide", "jsonl", "quality", "safety", "fmt", "i18n", "lang_es", "lang_ru")

here = pathlib.Path(__file__).resolve().parent
src = here.parent
dst = here / "engine" / "pqedit"
shutil.rmtree(dst, ignore_errors=True)
dst.mkdir(parents=True)
for m in MODULES:
    text = (src / "pqedit" / f"{m}.py").read_text("utf-8")
    assert not re.search(r"^\s*(from|import) PySide6", text, re.M), m
    (dst / f"{m}.py").write_text(text, "utf-8")
for name in ("LICENSE", "NOTICE"):
    shutil.copy(src / name, here / name)
