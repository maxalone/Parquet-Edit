"""Recupero delle modifiche non salvate dopo un crash o un'interruzione di corrente.

Mentre ci sono modifiche in sospeso, una copia completa viene scritta periodicamente nella cartella dati
dell'utente. La copia viene eliminata al salvataggio o quando si scelgono di scartare le modifiche.
Un file .lock tiene fuori le copie delle finestre ancora aperte.
"""
from __future__ import annotations

import glob
import json
import os
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Optional

import pyarrow as pa
import pyarrow.parquet as pq
from PySide6.QtCore import QLockFile, QStandardPaths

from . import core, jsonl, safety


def default_folder() -> str:
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    return os.path.join(base, "ParquetEditor", "recovery")


@dataclass
class Orphan:
    """Copia lasciata da una sessione che non si e' chiusa."""
    ident: str
    meta: dict
    lock: QLockFile


class Recovery:
    def __init__(self, folder: Optional[str] = None):
        self.folder = folder or default_folder()
        self.ident: Optional[str] = None
        self.lock: Optional[QLockFile] = None
        self.thread: Optional[threading.Thread] = None
        self.error: Optional[str] = None

    def _file(self, ext: str, ident: Optional[str] = None) -> str:
        return os.path.join(self.folder, (ident or self.ident) + ext)

    @staticmethod
    def _make_lock(path: str) -> QLockFile:
        lock = QLockFile(path)
        lock.setStaleLockTime(0)        # mai scaduto per eta': conta solo se il processo esiste ancora
        return lock

    def busy(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    # ---- scrittura
    def snapshot(self, store: core.DataStore, path: Optional[str], suggested: Optional[str]):
        """Fotografa i dati subito (tabella immutabile) e li scrive in un thread."""
        if self.busy() or not store.columns:
            return
        os.makedirs(self.folder, mode=0o700, exist_ok=True)       # contiene dati in chiaro
        if self.ident is None:
            self.ident = uuid.uuid4().hex
            self.lock = self._make_lock(self._file(".lock"))
            self.lock.tryLock(0)
        schema = store.output_schema()
        # le righe nuove possono avere NULL in colonne obbligatorie: qui e' ammesso, si controlla al salvataggio
        loose = pa.schema([f.with_nullable(True) for f in schema], metadata=schema.metadata)
        table = store._batch(store.rows, loose)
        key = store.key_column()
        src = store.source if store.source and store.source.path else None
        if src:             # le righe del file: senza, il recupero non potrebbe riscriverle uguali
            table = table.append_column("jsonl", pa.array([src.raw(int(r)) for r in store.rows], pa.large_binary()))
        meta = {"version": 1, "path": path, "suggested": suggested, "time": time.time(),
                "stamp": store.disk_stamp, "required": [i for i, f in enumerate(schema) if not f.nullable],
                "key": store.columns.index(key) if key else None,
                "backed_up": sorted(store.backed_up), "rows": table.num_rows,
                "jsonl": jsonl.describe(store) if src else None}
        self.thread = threading.Thread(target=self._write, args=(self.ident, table, meta), daemon=True)
        self.thread.start()

    def _write(self, ident: str, table: pa.Table, meta: dict):
        tmp = self._file(".tmp", ident)
        try:
            pq.write_table(table, tmp, compression="snappy", version="2.6")
            os.replace(tmp, self._file(".parquet", ident))
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(meta, f)
            os.replace(tmp, self._file(".json", ident))
            self.error = None
        except Exception as e:      # noqa: BLE001 - il recupero non deve mai disturbare il lavoro
            self.error = str(e)
            try:
                os.remove(tmp)
            except OSError:
                pass

    def wait(self):
        if self.thread is not None:
            self.thread.join()
            self.thread = None

    def clear(self):
        """Elimina la copia: modifiche salvate o scartate."""
        self.wait()
        if self.ident is None:
            return
        self._remove(self.ident)
        self.lock.unlock()
        self.ident = self.lock = None

    def _remove(self, ident: str):
        for ext in (".json", ".parquet", ".tmp"):
            try:
                os.remove(self._file(ext, ident))
            except OSError:
                pass

    # ---- recupero
    def orphans(self) -> list:
        out = []
        for p in glob.glob(os.path.join(glob.escape(self.folder), "*.json")):
            ident = os.path.splitext(os.path.basename(p))[0]
            if ident == self.ident or not os.path.exists(self._file(".parquet", ident)):
                continue
            lock = self._make_lock(self._file(".lock", ident))
            if not lock.tryLock(0):
                continue                # appartiene a una finestra ancora aperta
            try:
                with open(p, encoding="utf-8") as f:
                    meta = json.load(f)
                out.append(Orphan(ident, meta, lock))
            except (OSError, ValueError):
                lock.unlock()
        return sorted(out, key=lambda o: -o.meta.get("time", 0))

    def discard(self, o: Orphan):
        self._remove(o.ident)
        o.lock.unlock()

    def load(self, o: Orphan, progress=None) -> core.DataStore:
        st = core.DataStore.load(self._file(".parquet", o.ident), progress)
        if o.meta.get("jsonl"):
            jsonl.revive(st, o.meta["jsonl"])
        for i in o.meta.get("required", []):
            st.columns[i].nullable = False
        st.original_signature = st.signature()      # i metadati pandas erano gia' coerenti con la copia
        st.read_only = None
        path = o.meta.get("path")
        st.info, st.disk_stamp = None, None
        if path and os.path.exists(path):
            try:
                if st.source:
                    st.source.path = path
                else:
                    st.info = core.inspect(path)
                st.disk_stamp = tuple(o.meta["stamp"]) if o.meta.get("stamp") else safety.stamp(path)
            except Exception:       # noqa: BLE001 - originale illeggibile: si salva con nome
                pass
        if o.meta.get("key") is not None:
            st.key_col = st.columns[o.meta["key"]].key
        st.backed_up = set(o.meta.get("backed_up", []))
        st.mark_saved()
        return st

    def adopt(self, o: Orphan):
        """La copia recuperata resta valida finche' non viene sostituita o salvata."""
        self.clear()
        self.ident, self.lock = o.ident, o.lock
