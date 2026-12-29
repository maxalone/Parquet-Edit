"""Controllo di un dataset: righe duplicate, valori vuoti, lunghezze. Nessuna dipendenza da Qt."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from .core import DataStore, format_array, is_list_like, is_nested, is_string, is_vector_type, storage


@dataclass
class ColumnReport:
    key: int
    name: str
    nulls: int
    blanks: int                       # testi vuoti o di soli spazi
    distinct: int
    lengths: Optional[tuple]          # (min, mediana, 95° percentile, max): caratteri o elementi
    missing_ids: np.ndarray           # righe NULL o vuote


@dataclass
class Report:
    rows: int = 0
    columns: list = field(default_factory=list)
    duplicate_ids: np.ndarray = None      # tutte le righe dei gruppi ripetuti
    extra_ids: np.ndarray = None          # le ripetizioni, esclusa la prima di ogni gruppo
    first_ids: np.ndarray = None          # per ogni riga di extra_ids, la prima del suo gruppo
    groups: int = 0


def row_codes(vals: pa.Array) -> np.ndarray:
    """Un intero per riga: valori uguali = stesso intero, 0 = NULL."""
    if is_vector_type(vals.type):
        vals = _hash_vectors(vals)
    elif is_nested(storage(vals.type)):
        vals = _hash_nested(vals)
    elif isinstance(vals.type, pa.ExtensionType):
        vals = vals.storage
    enc = pc.dictionary_encode(vals)
    return enc.indices.cast(pa.int64()).fill_null(-1).to_numpy(zero_copy_only=False) + 1


def _hash_nested(vals: pa.Array, batch: int = 10_000) -> pa.Array:
    """Un'impronta per valore, a pezzi: i testi di una colonna di conversazioni occuperebbero quanto il file."""
    out = []
    for a in range(0, len(vals), batch):
        out += [None if x is None else hashlib.blake2b(x.encode("utf-8", "surrogatepass"), digest_size=16).digest()
                for x in format_array(vals.slice(a, batch))]
    return pa.array(out, pa.binary())


def _hash_vectors(vals: pa.Array) -> pa.Array:
    if isinstance(vals.type, pa.ExtensionType):
        vals = vals.storage
    sizes = pc.list_value_length(vals).fill_null(0).to_numpy(zero_copy_only=False)
    flat = vals.flatten().to_numpy(zero_copy_only=False)
    ends = np.cumsum(sizes)
    valid = vals.is_valid().to_numpy(zero_copy_only=False)
    return pa.array([hashlib.blake2b(flat[e - n:e].tobytes(), digest_size=16).digest() if ok else None
                     for e, n, ok in zip(ends, sizes, valid)], pa.binary())


def analyze(store: DataStore, keys: Optional[list] = None,
            progress: Optional[Callable[[int, int], None]] = None,
            skip: Optional[Callable[[ColumnReport, int], bool]] = None) -> Report:
    """keys: colonne che definiscono una riga duplicata (tutte se None). skip(colonna, righe): vera se non va confrontata."""
    ids = store.valid_rows()
    rep = Report(rows=len(ids))
    combined = np.zeros(len(ids), dtype=np.int64)
    for i, col in enumerate(store.columns):
        vals = store.values(col, ids)
        codes = row_codes(vals)
        missing = codes == 0
        nulls = int(missing.sum())
        lengths = None
        t = storage(col.type)
        if is_string(t):
            blank = pc.equal(pc.utf8_trim_whitespace(vals), "").fill_null(False).to_numpy(zero_copy_only=False)
            missing = missing | blank
            lengths = pc.utf8_length(vals)
        elif is_list_like(t) or pa.types.is_map(t):
            sizes = vals.storage if isinstance(vals.type, pa.ExtensionType) else vals
            if not pa.types.is_map(t):
                lengths = pc.list_value_length(sizes)
        if lengths is not None:
            n = lengths.drop_null().to_numpy(zero_copy_only=False)
            lengths = tuple(int(x) for x in (n.min(), np.median(n), np.percentile(n, 95), n.max())) if len(n) else None
        rep.columns.append(ColumnReport(col.key, col.name, nulls, int(missing.sum()) - nulls,
                                        len(np.unique(codes[codes > 0])), lengths, ids[missing]))
        if (keys is None or col.key in keys) and not (skip and skip(rep.columns[-1], len(ids))):
            _, combined = np.unique(combined * (int(codes.max(initial=0)) + 1) + codes, return_inverse=True)
        if progress:
            progress(i + 1, len(store.columns))
    _, first, inverse, counts = np.unique(combined, return_index=True, return_inverse=True, return_counts=True)
    if len(ids) and (keys is None or keys):
        repeated = counts[inverse] > 1
        rep.duplicate_ids = ids[repeated]
        extra = repeated & (first[inverse] != np.arange(len(ids)))
        rep.extra_ids, rep.first_ids = ids[extra], ids[first[inverse][extra]]
        rep.groups = int((counts > 1).sum())
    else:
        rep.duplicate_ids = rep.extra_ids = rep.first_ids = ids[:0]
    return rep
