"""Importazione ed esportazione JSONL (un oggetto JSON per riga). Nessuna dipendenza da Qt.

I valori non vengono mai reinterpretati: un testo che sembra una data resta testo. Se una colonna mescola
tipi incompatibili (es. numeri e oggetti) diventa testo JSON, e il riepilogo lo dice.
"""
from __future__ import annotations

import json
import math
import os
import re
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from . import core, safety
from .core import EditorError, _ARROW_ERRORS, _short, is_nested, is_string, is_vector_type
from .fmt import fmt_int
from .i18n import tr

EXTENSIONS = (".jsonl", ".ndjson", ".json")


class InvalidLines(EditorError):
    """Alcune righe non sono oggetti JSON; si puo' riprovare con skip_invalid=True."""

    def __init__(self, msg: str, count: int):
        super().__init__(msg)
        self.count = count


@dataclass
class JsonlReport:
    rows: int = 0
    skipped: int = 0
    as_text: list = field(default_factory=list)       # colonne con tipi misti, importate come testo JSON
    ignored: list = field(default_factory=list)       # campi senza colonna corrispondente (aggiunta)
    not_finite: int = 0
    source: Optional["Source"] = None                 # righe originali, per riesportarle senza cambiare altro

    def notes(self) -> list:
        out = []
        if self.skipped:
            out.append(tr("{0} righe non valide saltate.", fmt_int(self.skipped)))
        if self.as_text:
            out.append(tr("Colonne con tipi misti o senza un tipo Parquet, importate come testo JSON: {0}.", ", ".join(self.as_text)))
        if self.ignored:
            out.append(tr("Campi senza una colonna corrispondente, ignorati: {0}.", ", ".join(self.ignored)))
        return out


# ------------------------------------------------------------------ lettura

def read_objects(path: str, skip_invalid: bool = False,
                 progress: Optional[Callable[[int, int], None]] = None, keep: Optional[list] = None) -> tuple:
    """Ritorna ([oggetti], [numero di riga di ciascuno], righe saltate). Accetta anche un array JSON in un .json.

    keep: lista a cui aggiungere il testo (in byte) di ogni oggetto letto."""
    size = max(os.path.getsize(path), 1)
    objs, lines, bad = [], [], []
    with open(path, "rb") as f:
        head = f.read(4096)
        f.seek(0)
        if head.startswith((b"\xff\xfe", b"\xfe\xff")):
            raise EditorError(tr("Il file è in UTF-16: i file JSONL devono essere in UTF-8."))
        if head.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"["):
            try:
                data = json.loads(f.read().decode("utf-8-sig"))
            except ValueError as e:
                raise EditorError(tr("JSON non valido: {0}", e)) from None
            bad = [(i + 1, tr("non è un oggetto JSON {...}")) for i, o in enumerate(data) if not isinstance(o, dict)]
            good = [(i + 1, o) for i, o in enumerate(data) if isinstance(o, dict)]
            lines, objs = [i for i, _ in good], [o for _, o in good]
            if keep is not None:
                keep.extend(json.dumps(o, ensure_ascii=False).encode("utf-8", "surrogatepass") for o in objs)
        else:
            done = 0
            for n, raw in enumerate(f, 1):
                done += len(raw)
                if progress and n % 20_000 == 0:
                    progress(int(done * 100 / size), 100)
                if n == 1 and raw.startswith(b"\xef\xbb\xbf"):
                    raw = raw[3:]
                if not raw.strip():
                    continue
                try:
                    o = json.loads(raw.decode("utf-8"))
                    if not isinstance(o, dict):
                        raise ValueError(tr("non è un oggetto JSON {...}"))
                except (ValueError, RecursionError) as e:
                    bad.append((n, str(e)))
                    continue
                objs.append(o)
                if keep is not None:
                    keep.append(raw)
                lines.append(n)
    if bad and not (skip_invalid and objs):
        shown = "\n".join(tr("  riga {0}: {1}", fmt_int(n), m) for n, m in bad[:8]) + ("\n  ..." if len(bad) > 8 else "")
        msg = tr("{0} righe non sono oggetti JSON validi:\n{1}", fmt_int(len(bad)), shown)
        raise InvalidLines(msg, len(bad)) if objs else EditorError(msg)
    if not objs:
        raise EditorError(tr("Il file non contiene righe da importare."))
    return objs, lines, len(bad)


def _field_names(objs: list) -> list:
    names: dict = {}
    for o in objs:
        for k in o:
            names.setdefault(k)
    return list(names)


def _storable(t: pa.DataType) -> bool:
    """Parquet non ammette strutture senza campi; un tipo nullo annidato perderebbe i valori futuri."""
    if pa.types.is_struct(t):
        return t.num_fields > 0 and all(_storable(t.field(i).type) for i in range(t.num_fields))
    if core.is_list_like(t):
        return _storable(t.value_type)
    return not pa.types.is_null(t)


def _infer(vals: list) -> tuple:
    """(array, vero se la colonna e' stata convertita in testo JSON)."""
    if all(v is None for v in vals):
        return pa.nulls(len(vals), pa.string()), False
    if not any(isinstance(v, bool) for v in vals) or all(v is None or isinstance(v, bool) for v in vals):
        try:
            arr = pa.array(vals)
            if core.is_list_like(arr.type) and pa.types.is_null(arr.type.value_type):
                arr = pa.array(vals, pa.list_(pa.string()))        # solo liste vuote
            if _storable(arr.type) and _faithful(vals, arr):
                return arr, False
        except (*_ARROW_ERRORS, OverflowError, TypeError, ValueError):
            pass
    return pa.array([v if v is None or isinstance(v, str) else json.dumps(v, ensure_ascii=False) for v in vals],
                    pa.string()), True


def _faithful(vals: list, arr: pa.Array) -> bool:
    """Interi oltre 2^53 mescolati a decimali perderebbero cifre."""
    if pa.types.is_floating(arr.type):
        return all(not isinstance(v, int) or abs(v) <= 2 ** 53 for v in vals)
    return True


def import_new(path: str, skip_invalid: bool = False, progress=None) -> tuple:
    """Nuova tabella con i tipi dedotti. Ritorna (pa.Table, JsonlReport)."""
    raw: list = []
    objs, _, skipped = read_objects(path, skip_invalid, progress, raw)
    rep = JsonlReport(rows=len(objs), skipped=skipped)
    names = _field_names(objs)
    if not names:
        raise EditorError(tr("Il file non contiene righe da importare."))
    cols = []
    for name in names:
        arr, text = _infer([o.get(name) for o in objs])
        cols.append(arr)
        if text:
            rep.as_text.append(name)
    table = pa.table(cols, names=[n.strip() or tr("colonna_{0}", i + 1) for i, n in enumerate(names)])
    rep.source = Source(raw, names, table.column_names)
    return table, rep


def _plain(vals: list, t: pa.DataType) -> bool:
    """Valori gia' del tipo giusto: conversione diretta e veloce."""
    ok = (str,) if is_string(t) else (bool,) if pa.types.is_boolean(t) else (int,) if pa.types.is_integer(t) \
        else (int, float) if pa.types.is_floating(t) else ()
    return bool(ok) and all(v is None or (isinstance(v, ok) and (bool in ok or not isinstance(v, bool))) for v in vals)


def _to_type(vals: list, col: core.Column, lines: list, problems: list) -> Optional[pa.Array]:
    if not col.nullable:
        for v, n in zip(vals, lines):
            if v is None:
                problems.append(tr("riga {0}, «{1}»: valore mancante in colonna obbligatoria", fmt_int(n), col.name))
                if len(problems) >= 10:
                    return None
    t = core.storage(col.type)
    try:
        if _plain(vals, t) or (is_vector_type(t) and all(
                v is None or (isinstance(v, list) and _plain(v, t.value_type)) for v in vals)):
            return pa.array(vals, t)
    except (*_ARROW_ERRORS, OverflowError, TypeError, ValueError):
        pass
    out = []
    for v, n in zip(vals, lines):
        try:
            x = core._from_jsonable(v, t)
            pa.array([x], t)
            out.append(x)
        except (EditorError, *_ARROW_ERRORS, OverflowError, TypeError, ValueError) as e:
            problems.append(tr("riga {0}, «{1}»: {2}", fmt_int(n), col.name, _short(str(e).splitlines()[0], 160)))
            out.append(None)
            if len(problems) >= 10:
                return None
    return pa.array(out, t)


def import_into(path: str, store: core.DataStore, skip_invalid: bool = False, progress=None) -> tuple:
    """Valori convertiti nei tipi delle colonne aperte. Ritorna ({chiave colonna: array}, JsonlReport)."""
    objs, lines, skipped = read_objects(path, skip_invalid, progress)
    rep = JsonlReport(rows=len(objs), skipped=skipped)
    by_exact = {c.name: c for c in store.columns}
    by_fold = {c.name.strip().casefold(): c for c in store.columns}
    target: dict = {}
    for name in _field_names(objs):
        col = by_exact.get(name) or by_fold.get(name.strip().casefold())
        if col is None or col.key in target:
            rep.ignored.append(name)
        else:
            target[col.key] = name
    if not target:
        raise EditorError(tr("Nessun campo del file corrisponde a una colonna aperta."))
    missing = [c.name for c in store.columns if not c.nullable and c.key not in target]
    if missing:
        raise EditorError(tr("Colonne obbligatorie (NOT NULL) assenti nel file: {0}", ", ".join(missing)))
    out, problems = {}, []
    for key, name in target.items():
        col = store.col(key)
        arr = _to_type([o.get(name) for o in objs], col, lines, problems)
        if len(problems) >= 10:
            break
        out[key] = pa.ExtensionArray.from_storage(col.type, arr) if isinstance(col.type, pa.ExtensionType) else arr
    if problems:
        raise EditorError(tr("Importazione annullata: alcuni valori non sono convertibili nel tipo della colonna.\n\n• ")
                          + "\n• ".join(problems[:10]))
    return out, rep


# ------------------------------------------------------------------ scrittura

def _floats(texts: list, rep: JsonlReport) -> list:
    out = []
    for s in texts:
        if s is None:
            out.append("null")
        elif not math.isfinite(float(s)):       # NaN e infinito non esistono in JSON
            rep.not_finite += 1
            out.append("null")
        else:
            out.append(s if any(c in s for c in ".eE") else s + ".0")
    return out


def _fragments(arr: pa.Array, rep: JsonlReport) -> list:
    """Il JSON di ogni valore, gia' scritto come testo."""
    t = core.storage(arr.type)
    if isinstance(arr.type, pa.ExtensionType):
        arr = arr.storage
    if is_vector_type(t):
        flat = _floats(core.format_array(arr.flatten()), rep)
        sizes = pc.list_value_length(arr).to_pylist()
        out, pos = [], 0
        for n in sizes:
            out.append("null" if n is None else "[" + ", ".join(flat[pos:pos + n]) + "]")
            pos += n or 0
        return out
    texts = core.format_array(arr)
    if pa.types.is_floating(t):
        return _floats(texts, rep)
    if pa.types.is_boolean(t) or pa.types.is_integer(t) or is_nested(t):
        return ["null" if s is None else s for s in texts]
    return ["null" if s is None else json.dumps(s, ensure_ascii=False) for s in texts]


_WS = re.compile(r"[ \t\r\n]*")


def field_span(line: str, name: str) -> Optional[tuple]:
    """Inizio e fine del valore di un campo di primo livello. Se il nome e' ripetuto conta l'ultimo, come in json.loads."""
    dec, out = json.JSONDecoder(), None
    i = _WS.match(line, 0).end() + 1        # dopo {
    while True:
        i = _WS.match(line, i).end()
        if line[i] == "}":
            return out
        key, i = dec.raw_decode(line, i)
        i = _WS.match(line, _WS.match(line, i).end() + 1).end()       # dopo i due punti
        _, end = dec.raw_decode(line, i)
        if key == name:
            out = i, end
        i = _WS.match(line, end).end()
        if line[i] == ",":
            i += 1


def _bare(v):
    """Il valore senza i campi NULL, che una colonna Parquet aggiunge a ogni struttura."""
    if isinstance(v, dict):
        return {k: _bare(x) for k, x in v.items() if x is not None}
    return [_bare(x) for x in v] if isinstance(v, list) else v


def _same(a, b) -> bool:
    """Uguali anche nel tipo: per Python 1 == True."""
    return json.dumps(_bare(a), sort_keys=True) == json.dumps(_bare(b), sort_keys=True)


def _like(new, old):
    """Il valore modificato con la forma dell'originale: stesso ordine dei campi, niente NULL che non c'erano."""
    if _same(new, old):
        return old
    if isinstance(new, dict):
        old = old if isinstance(old, dict) else {}
        out = {k: _like(new[k], old[k]) for k in old if k in new and (new[k] is not None or old[k] is None)}
        out.update((k, _like(v, None)) for k, v in new.items() if k not in old and v is not None)
        return out
    if isinstance(new, list):
        old = old if isinstance(old, list) else []
        pool: dict = {}
        for x in old:
            pool.setdefault(json.dumps(_bare(x), sort_keys=True), []).append(x)
        out = []
        for i, x in enumerate(new):
            found = pool.get(json.dumps(_bare(x), sort_keys=True))
            out.append(found.pop(0) if found else _like(x, old[i] if i < len(old) else None))
        return out
    return new


def _dump_as(value, old, raw: str) -> str:
    """JSON scritto nello stile del testo originale."""
    for ascii_ in (False, True):
        for sep in (None, (",", ":")):
            if json.dumps(old, ensure_ascii=ascii_, separators=sep) == raw:
                return json.dumps(value, ensure_ascii=ascii_, separators=sep)
    return json.dumps(value, ensure_ascii=False)


class Source:
    """Le righe del JSONL importato. In esportazione cambia solo cio' che e' stato modificato."""

    def __init__(self, lines: list, fields: list, names: list):
        self.lines, self.fields, self.names = lines, fields, names      # la chiave di colonna e' la posizione del campo

    def whole(self, store: core.DataStore) -> bool:
        """Vero se le colonne sono ancora quelle del file."""
        return [(c.key, c.name) for c in store.columns] == list(enumerate(self.names))

    def _piece(self, arr: pa.Array, line: str, obj: dict, name: str, rep: JsonlReport) -> Optional[str]:
        """Il JSON del valore modificato; None se il campo non c'era e non c'e'."""
        span, old = field_span(line, name), obj.get(name)
        if arr.null_count:
            return "null" if span else None
        text = _fragments(arr, rep)[0]
        try:
            new = json.loads(text)
        except (ValueError, RecursionError):
            return text
        if isinstance(new, str) and not isinstance(old, str) and is_string(arr.type):
            try:            # colonna di tipi misti: la cella mostra il testo JSON del valore
                inner = json.loads(new)
                if old is not None or isinstance(inner, (dict, list)):
                    new = inner
            except (ValueError, RecursionError):
                pass
        elif not isinstance(new, (dict, list, str)):
            return text             # numeri: le cifre esatte della cella
        return _dump_as(_like(new, old), old, line[span[0]:span[1]]) if span else json.dumps(_like(new, None), ensure_ascii=False)

    def row(self, rid: int, store: core.DataStore, whole: bool, others: dict, rep: JsonlReport) -> str:
        """La riga da scrivere. others: {chiave: JSON} delle colonne che non vengono dal file."""
        line = self.lines[rid].decode("utf-8", "surrogatepass").strip(" \t\r\n")
        edited = [c for c in store.columns if c.key < len(self.fields) and rid in store.edits.get(c.key, ())]
        if whole and not edited:
            return line
        obj = json.loads(line)
        new = {c.key: self._piece(store.edits[c.key][rid], line, obj, self.fields[c.key], rep) for c in edited}
        if not whole:
            out = []
            for c in store.columns:
                span = field_span(line, self.fields[c.key]) if c.key < len(self.fields) else None
                piece = others[c.key] if c.key in others else new[c.key] if c.key in new else line[span[0]:span[1]] if span else None
                if piece is not None:
                    out.append(json.dumps(c.name, ensure_ascii=False) + ": " + piece)
            return "{" + ", ".join(out) + "}"
        for key, piece in new.items():
            name, span = self.fields[key], field_span(line, self.fields[key])
            if piece is None:
                continue
            if span:
                line = line[:span[0]] + piece + line[span[1]:]
            else:
                body = line[:line.rindex("}")].rstrip()
                line = body + (", " if body != "{" else "") + json.dumps(name, ensure_ascii=False) + ": " + piece + "}"
        return line


def export(store: core.DataStore, path: str, progress=None, source: Optional[Source] = None, backup: bool = False) -> JsonlReport:
    """Scrive le righe visibili. Decimali esatti, date e binari diventano testo; NaN e infinito null.

    source: le righe del JSONL da cui vengono i dati, se restano uguali dove non sono state modificate.
    backup: se il file esiste gia', la prima volta ne resta una copia .bak."""
    rep = JsonlReport()
    ids = np.asarray(store.view)
    names = [json.dumps(c.name, ensure_ascii=False) + ": " for c in store.columns]
    path = safety.real_target(path)
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            for start in range(0, len(ids), 10_000):
                chunk = ids[start:start + 10_000]
                own = chunk < len(source.lines) if source else np.zeros(len(chunk), dtype=bool)
                rest = chunk[~own]
                cols = [[n + s for s in _fragments(store.values(c, rest), rep)] for n, c in zip(names, store.columns)] if len(rest) else []
                fresh = ("{" + ", ".join(row) + "}\n" for row in zip(*cols))
                if source:
                    mine, whole = chunk[own], source.whole(store)
                    added = {c.key: _fragments(store.values(c, mine), rep) for c in store.columns if c.key >= len(source.fields)}
                    kept = (source.row(int(r), store, whole, {k: v[i] for k, v in added.items()}, rep) + "\n" for i, r in enumerate(mine))
                    f.writelines(next(kept) if o else next(fresh) for o in own)
                else:
                    f.writelines(fresh)
                rep.rows += len(chunk)
                if progress:
                    progress(rep.rows, len(ids))
        if os.path.exists(path):
            if backup and path not in store.backed_up:
                safety.copy_atomic(path, path + ".bak")
                store.backed_up.add(path)
            safety.copy_owner(path, tmp)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return rep
