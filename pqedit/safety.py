"""Protezione dei file: modifiche esterne e tabelle Delta, Iceberg, Hudi. Nessuna dipendenza da Qt."""
from __future__ import annotations

import glob
import os
import shutil
from typing import Optional

_TABLE_KEYS = ("iceberg.schema", "hoodie_", "org.apache.hudi")


def stamp(path: str) -> Optional[tuple]:
    """Dimensione e data di modifica: se cambiano, il file e' stato riscritto da qualcun altro."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_size, st.st_mtime_ns


def same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def table_format(path: str, kv_metadata=None, columns=()) -> Optional[str]:
    """Nome del formato se il file appartiene a una tabella Delta, Iceberg o Hudi.

    Guarda le cartelle che lo contengono e, se forniti, metadati e colonne del file.
    """
    folder = os.path.dirname(os.path.abspath(path))
    for _ in range(12):
        if os.path.basename(folder) == "_delta_log" or os.path.isdir(os.path.join(folder, "_delta_log")):
            return "Delta"
        if os.path.isdir(os.path.join(folder, ".hoodie")):
            return "Hudi"
        meta = os.path.join(glob.escape(folder), "metadata")
        if glob.glob(os.path.join(meta, "*.metadata.json")) or glob.glob(os.path.join(meta, "*.metadata.json.gz")):
            return "Iceberg"
        parent = os.path.dirname(folder)
        if parent == folder:
            break
        folder = parent
    keys = list(kv_metadata or ())
    if any(k.startswith("iceberg.schema") for k in keys):
        return "Iceberg"
    if any(k.startswith(("hoodie_", "org.apache.hudi")) for k in keys) or "_hoodie_record_key" in columns:
        return "Hudi"
    return None


def is_table_key(key: str) -> bool:
    return key.startswith(_TABLE_KEYS)


def copy_atomic(src: str, dst: str):
    """Copia che non lascia mai una destinazione a meta'."""
    tmp = f"{dst}.{os.getpid()}.tmp"
    try:
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
