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
LINE = -1           # "colonna" dei problemi che riguardano la riga intera
BOM = b"\xef\xbb\xbf"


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
    broken: int = 0                                   # righe non valide scritte cosi' come sono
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
                 progress: Optional[Callable[[int, int], None]] = None, src: Optional["Source"] = None) -> tuple:
    """Ritorna ([oggetti], [numero di riga di ciascuno], righe saltate). Accetta anche un array JSON in un .json.

    src: dove conservare i byte del file. Con keep_broken le righe non valide restano, come oggetti senza campi."""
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
                raise EditorError(tr("JSON non valido: {0}", core.json_error(e))) from None
            bad = [(i + 1, tr("non è un oggetto JSON {...}")) for i, o in enumerate(data) if not isinstance(o, dict)]
            good = [(i + 1, o) for i, o in enumerate(data) if isinstance(o, dict)]
            lines, objs = [i for i, _ in good], [o for _, o in good]
            if src is not None:
                src.array = True
                src.lines.extend(json.dumps(o, ensure_ascii=False).encode("utf-8", "surrogatepass") for o in objs)
        else:
            done = 0
            for n, raw in enumerate(f, 1):
                done += len(raw)
                if progress and n % 20_000 == 0:
                    progress(int(done * 100 / size), 100)
                if n == 1 and raw.startswith(BOM):
                    raw = raw[3:]
                    if src is not None:
                        src.bom = BOM
                if not raw.strip():
                    if src is not None:
                        src.gaps[len(src.lines)] = src.gaps.get(len(src.lines), b"") + raw
                    continue
                try:
                    o = json.loads(raw.decode("utf-8"))
                    if not isinstance(o, dict):
                        raise ValueError(tr("non è un oggetto JSON {...}"))
                except (ValueError, RecursionError) as e:
                    bad.append((n, core.json_error(e)))
                    if src is None or not src.keep_broken:
                        continue
                    src.broken.add(len(src.lines))
                    o = {}
                objs.append(o)
                if src is not None:
                    src.lines.append(raw)
                lines.append(n)
    kept = len(src.broken) if src is not None else 0
    if bad and (len(bad) > kept or kept == len(objs)) and not (skip_invalid and objs):
        shown = "\n".join(tr("  riga {0}: {1}", fmt_int(n), m) for n, m in bad[:8]) + ("\n  ..." if len(bad) > 8 else "")
        msg = tr("{0} righe non sono oggetti JSON validi:\n{1}", fmt_int(len(bad)), shown)
        raise InvalidLines(msg, len(bad)) if len(objs) > kept else EditorError(msg)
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


def import_new(path: str, skip_invalid: bool = False, progress=None, keep_broken: bool = False) -> tuple:
    """Nuova tabella con i tipi dedotti. Ritorna (pa.Table, JsonlReport). keep_broken: le righe non valide restano, vuote."""
    src = Source([], [], [])
    src.keep_broken = keep_broken
    objs, _, skipped = read_objects(path, skip_invalid, progress, src)
    rep = JsonlReport(rows=len(objs), skipped=skipped - len(src.broken))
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
    src.set_fields(names, table.column_names, [i for i, c in enumerate(cols) if is_string(c.type)])
    rep.source = src
    return table, rep


def load(path: str, progress=None) -> tuple:
    """Apre un JSONL come documento: si salva nello stesso file. Ritorna (DataStore, JsonlReport)."""
    before = safety.stamp(path)
    table, rep = import_new(path, progress=progress, keep_broken=True)
    if safety.stamp(path) != before:
        raise EditorError(tr("Il file è cambiato durante la lettura: un altro programma lo sta scrivendo. Riprova."))
    st = core.DataStore.from_table(table)
    st.source = rep.source
    if not rep.source.array:            # un array JSON non ha righe da riscrivere una per una
        rep.source.path = os.path.abspath(path)
        st.disk_stamp = before
        st.read_only = safety.table_format(path)
    return st, rep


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
    """Il valore senza i campi NULL, che una colonna Parquet aggiunge a ogni struttura. NaN e infinito valgono NULL."""
    if isinstance(v, dict):
        return {k: x for k, x in ((k, _bare(x)) for k, x in v.items()) if x is not None}
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return [_bare(x) for x in v] if isinstance(v, list) else v


def _whole_numbers(v):
    """2.0 come 2: una colonna di decimali mostra cosi' anche gli interi del file."""
    if isinstance(v, dict):
        return {k: _whole_numbers(x) for k, x in v.items()}
    if isinstance(v, float) and v.is_integer() and 0 < abs(v) <= 2 ** 53 or v == 0 and isinstance(v, float) and str(v) == "0.0":
        return int(v)
    return [_whole_numbers(x) for x in v] if isinstance(v, list) else v


def _shape(v) -> str:
    """Testo uguale per valori uguali, anche nel tipo: per Python 1 == True."""
    return json.dumps(_whole_numbers(_bare(v)), sort_keys=True)


def _same(a, b) -> bool:
    return _shape(a) == _shape(b)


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
            pool.setdefault(_shape(x), []).append(x)
        out = []
        for i, x in enumerate(new):
            found = pool.get(_shape(x))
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
    """Le righe del file JSONL. Quando si riscrive, cambia solo cio' che e' stato modificato."""

    def __init__(self, lines: list, fields: list, names: list, texts=()):
        self.lines = lines              # i byte di ogni riga, fine riga compreso; l'indice e' l'id di riga. None = riga nuova
        self.over: dict = {}            # id -> byte: righe corrette per intero e copie di altre righe
        self.broken: set = set()        # id delle righe che non sono oggetti JSON
        self.gaps: dict = {}            # id -> righe vuote che la precedono
        self.bom = b""
        self.array = False              # il file era un array JSON
        self.keep_broken = False
        self.path: Optional[str] = None  # il file da riscrivere con Salva; None se il documento e' un Parquet
        self.loose: set = set()         # righe corrette o recuperate: le celle vanno confrontate con il testo
        self.set_fields(fields, names, texts)

    def set_fields(self, fields: list, names: list, texts=()):
        """texts: campi la cui colonna e' testo, e puo' quindi mostrare il JSON di valori di tipo diverso."""
        self.fields, self.names, self.texts = list(fields), list(names), set(texts)
        self.keys: dict = {i: i for i in range(len(self.fields))}       # chiave di colonna -> campo

    def field(self, c: core.Column) -> Optional[int]:
        """Il campo da cui viene la colonna. Una colonna convertita o riscritta in blocco cambia chiave ma non origine."""
        if c.key in self.keys:
            return self.keys[c.key]
        return self.names.index(c.origin) if self.names.count(c.origin) == 1 else None

    def whole(self, store: core.DataStore) -> bool:
        """Vero se le colonne sono ancora quelle del file."""
        return [(self.field(c), c.name) for c in store.columns] == list(enumerate(self.names))

    def raw(self, rid: int) -> Optional[bytes]:
        """I byte della riga; None se e' nuova."""
        return self.over.get(rid) or (self.lines[rid] if rid < len(self.lines) else None)

    def number(self, rid: int) -> int:
        """Il numero di riga che si vede aprendo il file con un editor di testo, righe vuote comprese."""
        return rid + 1 + sum(g.count(b"\n") for r, g in self.gaps.items() if r <= rid)

    def copy_row(self, src: int, new: int):
        """La riga new nasce come copia di src: in scrittura ne tiene la forma."""
        raw = self.raw(src)
        if raw is not None:
            self.over[new] = raw
            if src in self.broken:
                self.broken.add(new)

    def error(self, rid: int) -> str:
        """Perche' la riga non e' un oggetto JSON."""
        try:
            return "" if isinstance(json.loads(self.raw(rid).decode("utf-8").rstrip("\r\n")), dict) \
                else tr("non è un oggetto JSON {...}")
        except (ValueError, RecursionError) as e:
            return core.json_error(e)

    def text(self, rid: int) -> Optional[str]:
        """La riga come testo; None se non e' UTF-8."""
        try:
            return self.raw(rid).decode("utf-8").rstrip("\r\n")
        except UnicodeDecodeError:
            return None

    @property
    def eol(self) -> bytes:
        return b"\r\n" if self.lines and (self.lines[0] or b"").endswith(b"\r\n") else b"\n"

    def value(self, rid: int, store: core.DataStore, c: core.Column, i: int):
        """Il valore della cella come verrebbe scritto nel file."""
        arr = store.cell(rid, c)
        if rid in self.broken or self.raw(rid) is None:
            return _bare(arr.to_pylist()[0])
        line = self.raw(rid).decode("utf-8", "surrogatepass").strip(" \t\r\n")
        piece = self._piece(arr, _fragments(arr, JsonlReport())[0], line, json.loads(line), i, JsonlReport())
        return None if piece is None else json.loads(piece)

    # ---- scrittura
    def _piece(self, arr: pa.Array, text: str, line: str, obj: dict, i: int, rep: JsonlReport) -> Optional[str]:
        """Il JSON da scrivere per una cella; None se il campo non c'era e non c'e'. text: il JSON della cella."""
        name = self.fields[i]
        span, old = field_span(line, name), obj.get(name)
        same = line[span[0]:span[1]] if span else None
        if arr.null_count:
            return ("null" if old is not None else same) if span else None
        try:
            new = json.loads(text)
        except (ValueError, RecursionError):
            return text
        if isinstance(new, str) and not isinstance(old, str) and i in self.texts:
            # colonna di tipi misti: la cella mostra il testo JSON del valore, tale e quale
            if old is not None and new == json.dumps(old, ensure_ascii=False):
                return same
            try:
                inner = json.loads(new)
                if old is not None or isinstance(inner, (dict, list)):
                    new = inner
            except (ValueError, RecursionError):
                pass
            return _dump_as(new, old, same or "")
        if span and _same(new, old):
            return same
        elif not isinstance(new, (dict, list, str)):
            return _fragments(arr, rep)[0]              # numeri: le cifre esatte della cella
        if "null" in text:
            _fragments(arr, rep)                        # conta i valori non finiti
        return _dump_as(_like(new, old), old, same) if span else json.dumps(_like(new, None), ensure_ascii=False)

    def rows(self, ids: np.ndarray, store: core.DataStore, whole: bool, rep: JsonlReport):
        """Per ogni riga che viene dal file: (byte originali, testo nuovo o None se non e' cambiata)."""
        places = [(c, self.field(c)) for c in store.columns]
        # senza modifiche registrate cella per cella si confronta il valore di ogni riga
        blocks = {c.key: store.values(c, ids) for c, i in places
                  if i is None or c.key not in self.keys}
        texts = {k: _fragments(v, JsonlReport()) for k, v in blocks.items()}
        for n, rid in enumerate(map(int, ids)):
            raw = self.raw(rid)
            if rid in self.broken:
                rep.broken += 1
                yield raw, None
                continue
            copied, new, line, obj = rid >= len(self.lines) or rid in self.loose, {}, None, None
            for c, i in places:
                if i is None:
                    new[c.key] = texts[c.key][n]
                    continue
                if c.key in blocks:
                    arr, text = blocks[c.key].slice(n, 1), texts[c.key][n]
                elif copied or rid in store.edits.get(c.key, ()):
                    arr = store.cell(rid, c)
                    text = _fragments(arr, JsonlReport())[0]
                else:
                    continue
                if line is None:
                    line = raw.decode("utf-8", "surrogatepass").strip(" \t\r\n")
                    obj = json.loads(line)
                new[c.key] = self._piece(arr, text, line, obj, i, rep)
            if whole and not new:
                yield raw, None
                continue
            if line is None:
                line = raw.decode("utf-8", "surrogatepass").strip(" \t\r\n")
                obj = json.loads(line)
            if whole:
                out = self._patch(line, obj, {i: new[c.key] for c, i in places if c.key in new})
                yield raw, None if out == line else out
                continue
            parts = []
            for c, i in places:
                span = field_span(line, self.fields[i]) if i is not None and c.key not in new else None
                piece = new[c.key] if c.key in new else line[span[0]:span[1]] if span else None
                if piece is not None:
                    parts.append(json.dumps(c.name, ensure_ascii=False) + ": " + piece)
            yield raw, "{" + ", ".join(parts) + "}"

    def _patch(self, line: str, obj: dict, new: dict) -> str:
        """La riga con i soli campi modificati al loro posto."""
        for i, piece in new.items():
            name, span = self.fields[i], field_span(line, self.fields[i])
            if piece is None:
                continue
            if span:
                line = line[:span[0]] + piece + line[span[1]:]
            else:
                body = line[:line.rindex("}")].rstrip()
                line = body + (", " if body != "{" else "") + json.dumps(name, ensure_ascii=False) + ": " + piece + "}"
        changed = {self.fields[i] for i in new}
        before, after = ({k: v for k, v in o.items() if k not in changed} for o in (obj, json.loads(line)))
        if json.dumps(before) != json.dumps(after):         # nessun altro campo deve essere cambiato
            raise EditorError(tr("Verifica fallita: il file originale non è stato toccato."))
        return line


def _records(store: core.DataStore, ids: np.ndarray, source: Optional[Source], rep: JsonlReport, progress=None):
    """Per ogni riga (id, byte originali o None, testo nuovo o None se non e' cambiata)."""
    names = [json.dumps(c.name, ensure_ascii=False) + ": " for c in store.columns]
    whole = source.whole(store) if source else False
    for start in range(0, len(ids), 10_000):
        chunk = ids[start:start + 10_000]
        own = np.fromiter((source is not None and source.raw(int(r)) is not None for r in chunk), dtype=bool, count=len(chunk))
        rest = chunk[~own]
        cols = [[n + s for s in _fragments(store.values(c, rest), rep)] for n, c in zip(names, store.columns)] if len(rest) else []
        fresh = zip(*cols)
        kept = source.rows(chunk[own], store, whole, rep) if source else iter(())
        for rid, o in zip(chunk, own):
            yield (int(rid), *next(kept)) if o else (int(rid), None, "{" + ", ".join(next(fresh)) + "}")
        rep.rows += len(chunk)
        if progress:
            progress(rep.rows, len(ids))


def export(store: core.DataStore, path: str, progress=None, source: Optional[Source] = None, backup: bool = False) -> JsonlReport:
    """Scrive le righe visibili. Decimali esatti, date e binari diventano testo; NaN e infinito null.

    source: le righe del JSONL da cui vengono i dati, se restano uguali dove non sono state modificate.
    backup: se il file esiste gia', la prima volta ne resta una copia .bak."""
    rep = JsonlReport()
    path = safety.real_target(path)
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "wb") as f:
            f.writelines((raw.strip(b" \t\r\n") if new is None else new.encode("utf-8", "surrogatepass")) + b"\n"
                         for _, raw, new in _records(store, np.asarray(store.view), source, rep, progress))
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


def _document(store: core.DataStore, rep: JsonlReport, progress=None):
    """I byte del file intero: le righe non modificate, quelle vuote e i fine riga restano come sono."""
    src, eol = store.source, store.source.eol
    gaps, at, open_end = sorted(src.gaps), 0, False
    yield src.bom
    for rid, raw, new in _records(store, store.rows, src, rep, progress):
        if open_end:            # l'ultima riga del file era senza a capo, ma ora ne segue un'altra
            yield eol
        while rid < len(src.lines) and at < len(gaps) and gaps[at] <= rid:
            yield src.gaps[gaps[at]]
            at += 1
        end = raw[len(raw.rstrip(b"\r\n")):] if raw is not None else eol
        yield raw if new is None else new.encode("utf-8", "surrogatepass") + end
        open_end = not end
    if at < len(gaps):
        if open_end:
            yield eol
        for g in gaps[at:]:
            yield src.gaps[g]


def save(store: core.DataStore, path: str, backup: bool = True, overwrite_external: bool = False, progress=None) -> JsonlReport:
    """Riscrive il JSONL aperto, o lo scrive altrove: poi il documento e' quel file."""
    rep = JsonlReport()

    def write(tmp: str):
        size = 0
        with open(tmp, "wb") as f:
            for part in _document(store, rep, progress):
                size += f.write(part)
            f.flush()
            os.fsync(f.fileno())
        if os.path.getsize(tmp) != size or rep.rows != len(store.rows):
            raise EditorError(tr("Verifica fallita: il file originale non è stato toccato."))
    path = store.write_file(path, write, backup, overwrite_external)
    store.info, store.source.path = None, path
    store.disk_stamp = safety.stamp(path)
    return rep


# ------------------------------------------------------------------ recupero

def describe(store: core.DataStore) -> dict:
    """Quello che serve, oltre ai byte delle righe, per ricostruire Source da una copia di recupero."""
    src, pos = store.source, {int(r): i for i, r in enumerate(store.rows)}
    own = np.sort(store.rows[store.rows < len(src.lines)])

    def after(r: int) -> int:
        """Dove finiscono le righe vuote: prima della prossima riga del file rimasta, o in fondo."""
        at = int(np.searchsorted(own, r))
        return pos[int(own[at])] if at < len(own) else len(pos)
    if any(c.key not in src.keys for c in store.columns):
        loose = list(range(len(pos)))           # colonne riscritte in blocco: ogni riga puo' essere diversa
    else:
        edited = src.loose.union(*store.edits.values())
        loose = sorted(i for r, i in pos.items() if r >= len(src.lines) or r in edited)
    return {"loose": loose, "fields": src.fields, "names": src.names, "texts": sorted(src.texts), "bom": bool(src.bom),
            "columns": [src.field(c) for c in store.columns], "broken": sorted(pos[r] for r in src.broken if r in pos),
            "gaps": [[after(r), g.decode("latin-1")] for r, g in sorted(src.gaps.items())]}


def revive(store: core.DataStore, d: dict):
    """L'ultima colonna della copia contiene i byte delle righe: torna a essere la Source del documento."""
    lines = store.columns.pop().data.to_pylist()
    store._reindex()
    src = store.source = Source(lines, d["fields"], d["names"], d["texts"])
    src.keys, src.broken, src.loose = dict(enumerate(d["columns"])), set(d["broken"]), set(d["loose"])
    src.bom = BOM if d["bom"] else b""
    for at, g in d["gaps"]:
        src.gaps[at] = src.gaps.get(at, b"") + g.encode("latin-1")
    for c, i in zip(store.columns, d["columns"]):
        c.origin = None if i is None else src.names[i]


# ------------------------------------------------------------------ righe non valide

class LineRepair(core.Change):
    """La riga corretta prende i suoi valori nelle colonne; le altre righe non cambiano."""

    def __init__(self, store: core.DataStore, rid: int, raw: bytes, change: core.Change, added: list, text: set):
        self.store, self.rid, self.raw, self.change, self.added, self.text = store, rid, raw, change, added, text
        self.structural = change.structural

    def apply(self):
        src = self.store.source
        self.old = src.over.get(self.rid)
        src.over[self.rid] = self.raw
        src.broken.discard(self.rid)
        self.known = self.rid in src.loose
        src.loose.add(self.rid)             # nella griglia la riga nasce vuota: una cella svuotata non risulta modificata
        src.texts |= self.text
        for name, key in self.added:
            src.keys[key] = len(src.fields)
            src.fields.append(name)
            src.names.append(self.store_name(name, key))
        self.change.apply()

    def revert(self):
        src = self.store.source
        self.change.revert()
        for _, key in reversed(self.added):
            src.keys.pop(key)
            src.fields.pop()
            src.names.pop()
        src.texts -= self.text
        src.broken.add(self.rid)
        if not self.known:
            src.loose.discard(self.rid)
        if self.old is None:
            src.over.pop(self.rid)
        else:
            src.over[self.rid] = self.old

    def store_name(self, name: str, key: int) -> str:
        return next(c.colobj.name for c in self.change.changes if isinstance(c, core.ColumnAdd) and c.colobj.key == key)

    def cells(self):
        return [(self.rid, LINE)] + [(self.rid, c.key) for c in self.store.columns]


def parse_line(text: str) -> tuple:
    """(testo su una riga sola, oggetto) o EditorError."""
    text = text.strip()
    try:
        obj = json.loads(text)
    except (ValueError, RecursionError) as e:
        raise EditorError(tr("JSON non valido: {0}", core.json_error(e))) from None
    if not isinstance(obj, dict):
        raise EditorError(tr("Una riga JSONL deve essere un solo oggetto JSON {...}."))
    return re.sub(r"[\r\n]+", " ", text), obj        # a capo tra i campi: dentro i testi JSON non li ammette


def repair(store: core.DataStore, rid: int, text: str) -> LineRepair:
    """Sostituisce una riga non valida con quella corretta. Dove i suoi valori non entrano, la colonna si allarga."""
    src = store.source
    text, obj = parse_line(text)
    raw = src.raw(rid)
    places = {src.field(c): c for c in store.columns}
    changes, added, texts = [], [], set()
    for name, value in obj.items():
        if name not in src.fields:
            arr, as_text = _infer([value])
            label = base = name.strip() or tr("colonna_{0}", len(store.columns) + len(added) + 1)
            taken, n = {c.name for c in store.columns} | {c.colobj.name for c in changes if isinstance(c, core.ColumnAdd)}, 2
            while label in taken:
                label, n = f"{base}_{n}", n + 1
            col = core.Column(key=store.new_key(), name=label, type=arr.type, origin=label)
            changes.append(core.ColumnAdd(store, col, len(store.columns) + len(added)))
            if is_string(arr.type):
                texts.add(len(src.fields) + len(added))
            added.append((name, col.key))
            if value is not None:
                changes.append(core.CellsChange(store, [(rid, col.key, arr)]))
            continue
        col = places.get(src.fields.index(name))
        if col is None:                 # colonna eliminata
            continue
        t, problems = core.storage(col.type), []
        if is_string(t) and value is not None and not isinstance(value, str):
            arr = pa.array([json.dumps(value, ensure_ascii=False)], t)
        else:
            arr = _to_type([value], col, [1], problems)
        if not problems and arr is not None:
            arr = pa.ExtensionArray.from_storage(col.type, arr) if isinstance(col.type, pa.ExtensionType) else arr
            changes.append(core.CellsChange(store, [(rid, col.key, arr)]))
            continue
        vals = [value if r == rid else src.value(r, store, col, src.fields.index(name)) for r in range(store.next_row_id)]
        arr, as_text = _infer(vals)
        new = core.Column(key=store.new_key(), name=col.name, type=arr.type, data=pa.chunked_array([arr]), origin=src.names[src.fields.index(name)])
        changes.append(core.ColumnReplace(store, col.key, new))
        if is_string(arr.type) and src.fields.index(name) not in src.texts:
            texts.add(src.fields.index(name))
    return LineRepair(store, rid, text.encode("utf-8", "surrogatepass") + raw[len(raw.rstrip(b"\r\n")):],
                      core.Compound(changes), added, texts)
