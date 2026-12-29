"""Audit di un file: conteggio dei problemi trovati e risolti, prova di che cosa e' cambiato, report. Nessuna dipendenza da Qt.

Il report e' fatto per essere condiviso: non contiene mai i valori trovati, ne' le righe che avevano chiavi o dati personali,
ne' impronte di singole celle (un valore corto si indovina provandoli tutti).
"""
from __future__ import annotations

import datetime
import hashlib
import html
import json
import os
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from . import chatcheck, core, guide, i18n, quality, safety
from .chatcheck import Issue, kind_label
from .fmt import fmt_bytes, fmt_int
from .i18n import tr
from .jsonl import LINE

KINDS = ("secret", "personal", "roles", "empty", "answer", "tools", "format", "duplicate", "vector", "overlap")
CHAT_KINDS = ("roles", "empty", "answer", "tools")
PRIVATE = ("secret", "personal")
BATCH = 50_000
ROWS_SHOWN = 20


# ------------------------------------------------------------------ righe duplicate e celle vuote

@dataclass
class Table:
    """Cio' che l'audit guarda riga per riga e colonna per colonna."""
    copies: dict = field(default_factory=dict)      # riga ripetuta -> la prima uguale
    without: list = field(default_factory=list)     # nomi delle colonne lasciate fuori dal confronto
    empty: list = field(default_factory=list)       # [(nome, celle vuote)]


def _identifier(store: core.DataStore, c: quality.ColumnReport, rows: int) -> bool:
    """Una colonna che ha solo il compito di numerare le righe: finche' si confronta, nessuna riga risulta doppia."""
    t = core.storage(store.col(c.key).type)
    if c.distinct != rows or rows < 2:
        return False
    if pa.types.is_integer(t):
        return True
    if not core.is_string(t) or c.lengths is None or c.lengths[3] > 64:
        return False
    return not pc.any(pc.match_substring_regex(store.values(store.col(c.key), store.valid_rows()), r"\s")).as_py()


def table(store: core.DataStore, chats: list, progress=None) -> Table:
    """Con le conversazioni conta l'esempio, non il suo numero: gli identificativi non si confrontano. Altrove si confronta tutto."""
    without = []

    def skip(c: quality.ColumnReport, rows: int) -> bool:
        if c.key not in chats and _identifier(store, c, rows):
            without.append(c.name)
            return True
        return False
    rep = quality.analyze(store, None, progress, skip if chats else None)
    return Table({int(r): int(f) for r, f in zip(rep.extra_ids, rep.first_ids)}, without,
                 [(c.name, c.nulls + c.blanks) for c in rep.columns if c.nulls + c.blanks])


def copy_issues(copies: dict, number: Callable[[int], int]) -> dict:
    return {(r, LINE): [Issue(r, LINE, "duplicate", None, tr("Uguale alla riga {0}", fmt_int(number(f))), code="duplicate")]
            for r, f in copies.items()}


# ------------------------------------------------------------------ conteggio

class Tally:
    """Tutti i problemi visti da quando il file e' aperto, e che fine hanno fatto."""

    def __init__(self):
        self.known: dict = {}           # identita' del problema -> [quante volte, codice]
        self.names: dict = {LINE: ""}

    def see(self, issues, names: dict):
        """names: {chiave: nome} delle colonne di adesso. Una colonna convertita cambia chiave: i suoi problemi la seguono."""
        by_name = {n: k for k, n in names.items()}
        moved = {k: by_name[n] for k, n in self.names.items() if k != LINE and k not in names and n in by_name}
        if moved:
            self.known = {(i[0], moved.get(i[1], i[1]), *i[2:]): v for i, v in self.known.items()}
            for k in moved:
                del self.names[k]
        self.names.update(names)
        codes = {}
        for i in issues:
            codes[i.ident()] = i.code
        for ident, n in Counter(i.ident() for i in issues).items():
            old = self.known.get(ident)
            if old is None or old[0] < n:
                self.known[ident] = [n, codes[ident]]

    def outcomes(self, issues, ignored: Callable[[tuple, str], bool], alive) -> list:
        """[(identita', codice, corretti, eliminati, ignorati, rimasti)]. alive: insieme delle righe che ci sono ancora."""
        now, out = Counter(i.ident() for i in issues), []
        for ident, (n, code) in self.known.items():
            if ident[0] not in alive or ident[1] not in self.names:
                out.append((ident, code, 0, n, 0, 0))
                continue
            here = min(now[ident], n)
            skip = here if here and ignored(ident, code) else 0
            out.append((ident, code, n - here, 0, skip, here - skip))
        return out

    def drop_columns(self, names: dict):
        """Le colonne che non ci sono piu': i loro problemi se ne sono andati con loro."""
        self.names = {k: n for k, n in self.names.items() if k == LINE or k in names}


def totals(outcomes: list) -> dict:
    """{tipo: [trovati, corretti, eliminati, ignorati, rimasti]}, con il totale alla voce «»."""
    out = {k: [0] * 5 for k in ("", *KINDS)}
    for ident, _, *n in outcomes:
        for k in ("", ident[2]):
            row = out[k]
            row[0] += sum(n)
            for i, x in enumerate(n, 1):
                row[i] += x
    return out


# ------------------------------------------------------------------ confronto tra il file di partenza e quello salvato

class NoComparison(core.EditorError):
    """Il confronto non si puo' fare: il report lo dice e contiene il resto."""


@dataclass
class Origin:
    """Il file com'era all'apertura."""
    path: str
    stamp: tuple
    jsonl: bool = False
    names: dict = field(default_factory=dict)       # {chiave: nome} delle colonne di partenza

    @classmethod
    def of(cls, store: core.DataStore) -> "Origin":
        return cls(store.file, store.disk_stamp, bool(store.source), {c.key: c.name for c in store.columns})

    def find(self) -> Optional[str]:
        """Dove si trova adesso: al suo posto se non e' stato riscritto, altrimenti nella copia .bak di questa sessione."""
        for p in (self.path, self.path + ".bak"):
            if safety.stamp(p) == self.stamp:
                return p
        now = safety.stamp(self.path + ".bak")      # la copia conserva la data, ma certi dischi la arrotondano
        close = now and self.stamp and now[0] == self.stamp[0] and abs(now[1] - self.stamp[1]) < 2_000_000_000
        return self.path + ".bak" if close else None


@dataclass
class Difference:
    rows_before: int = 0
    rows_after: int = 0
    deleted: int = 0
    added: int = 0
    moved: bool = False                                 # le righe rimaste non sono piu' nello stesso ordine
    cells: list = field(default_factory=list)           # [(riga di partenza da 0, colonna)] delle celle cambiate; None = riga intera
    compared: int = 0                                   # celle confrontate (Parquet)
    same_rows: int = 0
    columns: list = field(default_factory=list)         # [(che cosa, nome, nome nuovo)]


def _order(order: np.ndarray, before: int, after: int) -> tuple:
    kept = np.nonzero(order >= 0)[0]
    src = order[kept]
    if len(order) != after or (len(src) and src.max() >= before) or len(np.unique(src)) != len(src):
        raise core.EditorError(tr("Il file è cambiato dopo il salvataggio: salvalo di nuovo e rifai il report."))
    return kept, src


def _unequal(a: pa.Array, b: pa.Array) -> list:
    """Posizioni diverse. Si dimezza finche' i pezzi sono uguali: di solito cambiano poche celle."""
    out, todo = [], [(0, len(a))]
    while todo:
        s, n = todo.pop()
        x, y = a.slice(s, n), b.slice(s, n)
        if x.equals(y):
            continue
        if n == 1:
            if x.null_count != y.null_count or core.format_array(x) != core.format_array(y):      # NaN e' diverso da se stesso
                out.append(s)
            continue
        todo += [(s, n // 2), (s + n // 2, n - n // 2)]
    return sorted(out)


def _flat(col: pa.ChunkedArray) -> pa.ChunkedArray:
    return pc.cast(col, col.type.value_type) if pa.types.is_dictionary(col.type) else col


def _one(col) -> pa.Array:
    return col.combine_chunks() if isinstance(col, pa.ChunkedArray) else col


def compare_parquet(before: str, after: str, order: np.ndarray, columns: list, progress=None) -> Difference:
    """order: per ogni riga del file salvato la posizione in quello di partenza, -1 se e' nuova.
    columns: per ogni colonna del file salvato la posizione in quello di partenza, None se e' nuova."""
    left, need = core.available_memory(), sum(core.inspect(p).uncompressed_bytes for p in (before, after)) * 1.5
    if left and need > left * 0.8:
        raise NoComparison(tr("Memoria insufficiente per confrontare i due file."))
    a, b = (pq.read_table(pa.OSFile(p, "rb")) for p in (before, after))
    kept, src = _order(order, len(a), len(b))
    if len(columns) != b.num_columns:
        raise core.EditorError(tr("Il file è cambiato dopo il salvataggio: salvalo di nuovo e rifai il report."))
    d = Difference(len(a), len(b), len(a) - len(src), len(b) - len(src), bool((np.diff(src) < 0).any()))
    gone = [n for i, n in enumerate(a.column_names) if i not in columns]
    touched, common = np.zeros(len(src), dtype=bool), [(i, j) for j, i in enumerate(columns) if i is not None]
    for j, i in enumerate(columns):
        new = b.column_names[j]
        if i is None:
            d.columns.append(("converted" if new in gone else "added", new, ""))
            gone = [n for n in gone if n != new]
        elif a.column_names[i] != new:
            d.columns.append(("renamed", a.column_names[i], new))
    d.columns += [("removed", n, "") for n in gone]
    if [i for i, _ in common] != sorted(i for i, _ in common):
        d.columns.append(("moved", "", ""))
    for done, (i, j) in enumerate(common):
        x, y, name = _flat(a.column(i)), _flat(b.column(j)), a.column_names[i]
        for s in range(0, len(src), BATCH):
            p, q = _one(x.take(pa.array(src[s:s + BATCH]))), _one(y.take(pa.array(kept[s:s + BATCH])))
            if p.type != q.type:
                try:
                    p = p.cast(q.type)
                except pa.ArrowException:
                    p, q = core.string_array(p), core.string_array(q)
            for k in _unequal(p, q):
                d.cells.append((int(src[s + k]), name))
                touched[s + k] = True
        if progress:
            progress(done + 1, len(common))
    d.compared, d.same_rows = len(src) * len(common), int((~touched).sum())
    return d


def _lines(path: str) -> list:
    with open(path, "rb") as f:
        data = f.read()
    return [x.rstrip(b"\r") for x in data.removeprefix(b"\xef\xbb\xbf").split(b"\n") if x.strip()]


def compare_jsonl(before: str, after: str, order: np.ndarray, progress=None) -> Difference:
    """Riga per riga, byte per byte; delle righe diverse si guarda quali campi sono cambiati."""
    a, b = _lines(before), _lines(after)
    kept, src = _order(order, len(a), len(b))
    d = Difference(len(a), len(b), len(a) - len(src), len(b) - len(src), bool((np.diff(src) < 0).any()))
    for n, (i, j) in enumerate(zip(src, kept)):
        if a[i] == b[j]:
            d.same_rows += 1
        else:
            x, y = ({} if v is None else v for v in map(_object, (a[i], b[j])))
            names = [k for k in dict.fromkeys([*x, *y]) if k not in x or k not in y or json.dumps(x[k]) != json.dumps(y[k])]
            d.cells += [(int(i), k) for k in names] if x and y and names else [(int(i), None)]
        if progress and n % 5000 == 4999:
            progress(n + 1, len(src))
    return d


def _object(line: bytes) -> Optional[dict]:
    try:
        v = json.loads(line.decode("utf-8"))
        return v if isinstance(v, dict) else None
    except (ValueError, RecursionError):
        return None


def sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() if hasattr(hashlib, "file_digest") else _sha(f)


def _sha(f) -> str:
    h = hashlib.sha256()
    for part in iter(lambda: f.read(1 << 20), b""):
        h.update(part)
    return h.hexdigest()


# ------------------------------------------------------------------ report

def not_run(chats: bool, vectors: bool, reference: bool) -> dict:
    """{tipo: motivo} dei controlli che su questo file non si sono fatti."""
    out = {} if chats else {k: tr("il file non contiene conversazioni") for k in CHAT_KINDS}
    if not vectors:
        out["vector"] = tr("il file non ne contiene")
    if not reference:
        out["overlap"] = tr("non richiesto")
    return out


def report(after: str, outcomes: list, skipped: dict, tab: Table, diff: Optional[Difference], before: Optional[str], why: str,
           names: dict, number: Callable[[int], int], base: int, program: str, edited: Optional[set] = None, now: Optional[datetime.datetime] = None) -> dict:
    """I dati del report, uguali per HTML e JSON. names: {chiave: nome di partenza}; number: numero di riga nel file di partenza;
    base: quante righe aveva; edited: le celle che il programma sa di aver cambiato; why: perche' il confronto non c'e'."""
    count = totals(outcomes)
    solved, hidden = {}, Counter()
    fixed_cells, fixed_rows = set(), set()
    for (row, key, kind, *_), code, fixed, gone, _, _ in outcomes:
        if not fixed and not gone:
            continue
        how, name = "fixed" if fixed else "deleted", names.get(key)
        if fixed:
            fixed_rows.add(row) if key == LINE else fixed_cells.add((row, name))
        if kind in PRIVATE:
            hidden[how, code, name] += fixed + gone
        elif row < base:
            solved.setdefault((how, code, name), set()).add(row)
    out = {
        "format": "parquet-edit-report", "format_version": 1, "program": program,
        "created": (now or datetime.datetime.now().astimezone()).isoformat(timespec="minutes"), "language": i18n.language(),
        "file": os.path.basename(after),
        "problems": {k or "total": dict(zip(("found", "fixed", "deleted", "ignored", "left"), n))
                     for k, n in count.items() if k not in skipped},
        "not_run": sorted(skipped), "duplicates_ignore_columns": tab.without,
        "empty_cells": {n: c for n, c in tab.empty},
        "solved": [{"how": how, "problem": code, "column": name, "count": len(rows), "rows": [number(r) for r in sorted(rows)][:ROWS_SHOWN]}
                   for (how, code, name), rows in solved.items()]
        + [{"how": how, "problem": code, "column": name, "count": n, "rows": None} for (how, code, name), n in hidden.items()],
        "changes": None, "changes_missing": why, "after": {"bytes": os.path.getsize(after), "sha256": sha256(after)}, "before": None}
    if diff is not None:
        other = [c for c in diff.cells if c not in fixed_cells and c[0] not in fixed_rows]
        out["before"] = {"bytes": os.path.getsize(before), "sha256": sha256(before)}
        out["changes"] = {
            "rows_before": diff.rows_before, "rows_after": diff.rows_after, "rows_deleted": diff.deleted, "rows_added": diff.added,
            "rows_reordered": diff.moved, "rows_identical": diff.same_rows, "cells_changed": len(diff.cells),
            "cells_compared": diff.compared or None, "cells_changed_without_a_problem": len(other),
            "cells_changed_unexpectedly": None if edited is None else sum(c not in edited for c in diff.cells),
            "columns": [dict(zip(("change", "name", "new_name"), c)) for c in diff.columns]}
    return out


def missing(origin: Optional[Origin], is_jsonl: bool) -> tuple:
    """(file di partenza, perche' il confronto non si puo' fare)"""
    if origin is None:
        return None, tr("Confronto non disponibile: il documento non viene da un file aperto in questa sessione.")
    if origin.jsonl != is_jsonl:
        return None, tr("Confronto non disponibile: il file è stato salvato in un formato diverso da quello di partenza.")
    before = origin.find()
    return before, "" if before else tr("Confronto non disponibile: manca la copia .bak del file com'era all'apertura.")


def store_report(store: core.DataStore, path: str, origin: Optional[Origin], outcomes: list, skipped: dict, tab: Table, program: str,
                 progress=None) -> dict:
    """Il report del documento appena salvato in path."""
    is_jsonl = bool(store.source and store.source.path)
    before, why = missing(origin, is_jsonl)
    diff = edited = None
    first = origin.names if origin else {}
    if before:
        order = np.where(store.rows < store.n_base, store.rows, -1)
        try:
            if is_jsonl:
                diff = compare_jsonl(before, path, order, progress)
            else:
                diff = compare_parquet(before, path, order, [c.key if c.key in first else None for c in store.columns], progress)
                edited = {(r, first.get(k)) for k, d in store.edits.items() for r in d}
        except NoComparison as e:
            why = str(e)
    names = {**{c.key: c.name for c in store.columns}, **first}
    return report(path, outcomes, skipped, tab, diff, before, why, names, store.source.number if store.source else lambda r: r + 1,
                  store.n_base, program, edited)


def to_json(r: dict) -> str:
    return json.dumps(r, ensure_ascii=False, indent=2) + "\n"


CSS = """
:root{color-scheme:light dark;--bg:#fff;--ink:#161616;--mut:#5c5c5c;--line:#d9d9d9;--ok:#0b6b3a;--gone:#7fb596;--ign:#d9a021;--ignt:#8a6100;--lft:#c4281c}
@media(prefers-color-scheme:dark){:root{--bg:#121212;--ink:#eee;--mut:#a8a8a8;--line:#3a3a3a;--ok:#5fcf92;--gone:#2f7a54;--ignt:#e3b341;--lft:#ff7a6b}}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 "Segoe UI",system-ui,Roboto,sans-serif}
main{max-width:860px;margin:auto;padding:36px 20px 60px}.mut{color:var(--mut)}p{margin:8px 0;max-width:72ch}
h1{font-size:clamp(26px,5vw,38px);line-height:1.12;margin:4px 0 8px}h2{font-size:20px;margin:40px 0 8px;padding-top:12px;border-top:2px solid var(--ink)}
.nums{display:grid;grid-template-columns:repeat(5,auto);gap:8px 22px;margin:26px 0 10px}.nums b{display:block;font-size:44px;line-height:1;font-weight:650}.nums span{font-size:14px}
.ok b{color:var(--ok)}.lft b{color:var(--lft)}.ign b{color:var(--ignt)}
.bar{display:flex;gap:2px;height:12px}.bar i.ok{background:var(--ok)}.bar i.gone{background:var(--gone)}.bar i.ign{background:var(--ign)}.bar i.lft{background:var(--lft)}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;margin:10px 0}th{font-size:13px;color:var(--mut);font-weight:600;text-align:left;vertical-align:bottom}
th,td{padding:7px 10px 7px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}.n{text-align:right;font-variant-numeric:tabular-nums}.z{color:var(--mut)}td.left{color:var(--lft);font-weight:700}tfoot td{font-weight:700;border-bottom:0}
code{font:13px/1.45 Consolas,"DejaVu Sans Mono",monospace;overflow-wrap:anywhere}ul{padding-left:20px;max-width:72ch}li{margin:5px 0}
@media(max-width:600px){.nums{grid-template-columns:repeat(2,auto)}th,td{padding-right:6px;font-size:13px}th{overflow-wrap:normal}}
@media print{:root{--bg:#fff;--ink:#161616;--mut:#5c5c5c;--line:#d9d9d9;--ok:#0b6b3a;--gone:#7fb596;--ignt:#8a6100;--lft:#c4281c}main{padding:0}h2{break-after:avoid}tr{break-inside:avoid}.bar i{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
"""


def to_html(r: dict) -> str:
    """Una pagina sola, senza script e senza niente da scaricare. Tutto cio' che viene dal file passa da esc()."""
    def esc(x) -> str:
        return html.escape(str(x))

    def grid(head: list, body: list, right=(), foot=None) -> str:
        def line(cells, tag="td"):
            return "<tr>" + "".join(f"<{tag}{' class=n' if i in right else ''}>{c}</{tag}>" for i, c in enumerate(cells)) + "</tr>"
        return ("<div class=scroll><table>" + (f"<thead>{line(head, 'th')}</thead>" if head else "")
                + f"<tbody>{''.join(map(line, body))}</tbody>" + (f"<tfoot>{line(foot)}</tfoot>" if foot else "") + "</table></div>")
    p, ch = r["problems"], r["changes"]
    order = ("found", "fixed", "deleted", "ignored", "left")
    total = [p["total"][k] for k in order]
    heads = [tr("Trovati"), tr("Corretti"), tr("Eliminati"), tr("Ignorati"), tr("Rimasti")]
    title = tr("Nessun problema trovato") if not total[0] else tr("Problemi trovati: {0}, rimasti: {1}", fmt_int(total[0]), fmt_int(total[4]))
    meta = r["created"].replace("T", " ")
    if ch:
        meta += " · " + tr("righe: {0} prima, {1} dopo", fmt_int(ch["rows_before"]), fmt_int(ch["rows_after"]))
    look = ("", "ok", "ok", "ign", "lft")
    out = [f"<div class=mut>{esc(tr('Report di controllo'))} · {esc(r['file'])}</div><h1>{esc(title)}</h1><div class=mut>{esc(meta)}</div>",
           "<div class=nums>" + "".join(f"<div class='{c}'><b>{fmt_int(n)}</b><span>{esc(h.lower())}</span></div>"
                                        for c, n, h in zip(look, total, heads)) + "</div>"]
    if total[0]:
        out.append("<div class=bar aria-hidden=true>" + "".join(
            f"<i class={c} style='flex:{n}'></i>" for c, n in zip(("ok", "gone", "ign", "lft"), total[1:]) if n) + "</div>")
    out.append("<p class=mut>" + esc(tr("«Eliminati»: il problema è andato via con la sua riga o la sua colonna. «Ignorati»: una persona ha "
                                        "visto la segnalazione e ha scelto di lasciare il dato com'è.")) + "</p>")

    def num(i, n):
        return f"<span class='{'z' if not n else ''}'>{fmt_int(n)}</span>" if i < 4 or not n else f"<b style='color:var(--lft)'>{fmt_int(n)}</b>"
    out.append(f"<h2>{esc(tr('Che cosa è stato controllato'))}</h2>")
    out.append(grid([tr("Controllo"), *heads], [[esc(kind_label(k)), *(num(i, p[k][o]) for i, o in enumerate(order))] for k in KINDS if k in p],
                    range(1, 6), [esc(tr("Totale")), *map(fmt_int, total)]))
    reasons = not_run(not set(CHAT_KINDS) & set(r["not_run"]), "vector" not in r["not_run"], "overlap" not in r["not_run"])
    if reasons:
        by = {}
        for k in KINDS:
            if k in reasons:
                by.setdefault(reasons[k], []).append(kind_label(k))
        out.append(f"<p><b>{esc(tr('Non eseguiti:'))}</b> " + esc("; ".join(f"{', '.join(v)} ({k})" for k, v in by.items())) + ".</p>")
    if r["duplicates_ignore_columns"]:
        out.append("<p>" + esc(tr("Righe duplicate: confrontate tutte le colonne tranne gli identificativi ({0}).",
                                  ", ".join(r["duplicates_ignore_columns"]))) + "</p>")
    if r["empty_cells"]:
        cells = ", ".join(f"{n}: {fmt_int(c)}" for n, c in list(r["empty_cells"].items())[:ROWS_SHOWN])
        out.append(f"<p><b>{esc(tr('Celle vuote, non contate come problemi:'))}</b> {esc(cells)}"
                   + ("…" if len(r["empty_cells"]) > ROWS_SHOWN else "") + "</p>")

    out.append(f"<h2>{esc(tr('Che cosa è cambiato nel file'))}</h2>")
    if ch:
        out.append("<p>" + esc(tr("Il file com'era all'apertura e quello salvato sono stati riletti dal disco e confrontati.")) + "</p>")
        what = {"added": tr("Colonna aggiunta"), "removed": tr("Colonna eliminata"), "renamed": tr("Colonna rinominata"),
                "converted": tr("Colonna convertita o riscritta: valori non confrontati"), "moved": tr("Colonne in un altro ordine")}
        body = [[esc(tr("Celle modificate")), f"<b>{fmt_int(ch['cells_changed'])}</b>"],
                [esc(tr("di cui senza un problema segnalato")), fmt_int(ch["cells_changed_without_a_problem"])],
                *([[esc(tr("di cui non previste dal programma")), f"<b style='color:var(--lft)'>{fmt_int(ch['cells_changed_unexpectedly'])}</b>"]]
                  if ch["cells_changed_unexpectedly"] else []),
                [esc(tr("Righe eliminate")), f"<b>{fmt_int(ch['rows_deleted'])}</b>"], [esc(tr("Righe aggiunte")), f"<b>{fmt_int(ch['rows_added'])}</b>"],
                [esc(tr("Righe rimaste identiche")), f"<b>{fmt_int(ch['rows_identical'])}</b>"]]
        if ch["cells_compared"]:
            same = fmt_int(ch["cells_compared"] - ch["cells_changed"])
            body.append([esc(tr("Altre celle confrontate, tutte uguali")), f"<b>{same}</b>"])
        if ch["rows_reordered"]:
            body.append([esc(tr("Ordine delle righe")), f"<b>{esc(tr('cambiato'))}</b>"])
        body += [[esc(what[c["change"]]), esc(" → ".join(x for x in (c["name"], c["new_name"]) if x))] for c in ch["columns"]] \
            or [[esc(tr("Nomi e ordine delle colonne")), f"<b>{esc(tr('uguali'))}</b>"]]
        out.append(grid([], body, (1,)))
    else:
        out.append("<p>" + esc(r["changes_missing"]) + "</p>")
    if r["solved"]:
        how = {"fixed": tr("Corretto"), "deleted": tr("Eliminato")}

        def rows(s):
            if s["rows"] is None:
                return esc(tr("non indicate"))
            return esc(", ".join(map(fmt_int, s["rows"]))) + ("…" if s["count"] > len(s["rows"]) else "")
        out.append(grid([tr("Problema"), tr("Esito"), tr("Quanti"), tr("Colonna"), tr("Righe nel file di partenza")],
                        [[esc(guide.explain(s["problem"])[0]), how[s["how"]], fmt_int(s["count"]), esc(s["column"] or tr("(riga intera)")), rows(s)]
                         for s in r["solved"]], (2,)))
        if any(s["rows"] is None for s in r["solved"]):
            out.append("<p class=mut>" + esc(tr("Le righe che contenevano chiavi o dati personali non sono indicate: in una vecchia copia del "
                                                "file porterebbero dritto al dato.")) + "</p>")

    out.append(f"<h2>{esc(tr('Come verificare questo report'))}</h2><p>" + esc(tr(
        "Queste impronte SHA-256 cambiano se nel file cambia anche un solo byte. Chi ha il file può ricalcolarle, in Windows con {0} e in Linux con {1}.",
        "Get-FileHash", "sha256sum")) + "</p>")
    out.append(grid([], [[f"{esc(n)}<br><span class=mut>{esc(fmt_bytes(f['bytes']))}</span>", f"<code>{f['sha256']}</code>"]
                         for n, f in ((tr("Prima"), r["before"]), (tr("Dopo"), r["after"])) if f]))
    limits = [tr("Non certifica che il file sia privo di dati personali: cerca email, telefoni, codici fiscali, IBAN e carte di pagamento con "
                 "regole automatiche. Nomi, indirizzi e dati sanitari non vengono cercati."),
              tr("Chiavi e dati personali sono cercati nelle colonne di testo, non in quelle di numeri, date o dati binari."),
              tr("Non giudica se i contenuti sono giusti."),
              tr("Non è firmato: le impronte legano il report al file, ma non provano chi lo ha scritto.")]
    out.append(f"<h2>{esc(tr('Che cosa questo report non dice'))}</h2><ul>" + "".join(f"<li>{esc(x)}</li>" for x in limits) + "</ul>")
    out.append("<p class=mut>" + esc(tr("Creato con {0} sulla macchina dove sta il file. Il programma non invia il file a nessuno.",
                                        r["program"])) + "</p>")
    return (f"<!DOCTYPE html>\n<html lang={r['language']}><head><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            f"<title>{esc(tr('Report di controllo'))} · {esc(r['file'])}</title><style>{CSS}</style></head><body><main>\n"
            + "\n".join(out) + "\n</main></body></html>\n")


def write(path: str, r: dict):
    """HTML o JSON secondo l'estensione, senza mai lasciare un file a meta'."""
    text = to_json(r) if path.lower().endswith(".json") else to_html(r)
    tmp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


# ------------------------------------------------------------------ duplicati che restano dopo le modifiche

class Copies:
    """I gruppi di righe uguali trovati dal controllo. Dopo una modifica si riguardano le sole righe toccate."""

    def __init__(self, copies: dict, read: Callable[[list], list], old: Optional["Copies"] = None, alive=()):
        """read(righe): per ognuna un valore uguale solo se il contenuto e' lo stesso.
        old: il controllo precedente. Una riga eliminata prima di questo puo' tornare con Annulla, e sarebbe ancora doppia."""
        self.read, self.groups = read, {}
        for r, first in copies.items():
            self.groups.setdefault(first, [first]).append(r)
        rows = [r for g in self.groups.values() for r in g]
        self.was = dict(zip(rows, read(rows))) if rows else {}
        self.changed: set = set()
        home = {r: g for g in self.groups.values() for r in g}
        for g in old.groups.values() if old else ():
            back = [r for r in g if r not in alive and r not in old.changed]
            here = [r for r in g if r in alive and r not in old.changed]
            if not back:
                continue
            group = home.get(here[0]) if here else None
            if group is None:
                group = self.groups[g[0]] = here[:1]
                self.was.update(zip(here[:1], read(here[:1])))
            self.was.update((r, self.was[here[0]] if here else old.was[r]) for r in back)
            group[:] = sorted({*group, *back})

    def touch(self, rows):
        """Righe modificate, anche con Annulla, e ancora presenti."""
        rows = [r for r in rows if r in self.was]
        for r, now in zip(rows, self.read(rows) if rows else []):
            (self.changed.discard if now == self.was[r] else self.changed.add)(r)

    def now(self, alive) -> dict:
        """{riga ripetuta: la prima uguale rimasta}"""
        out = {}
        for g in self.groups.values():
            left = [r for r in g if r in alive and r not in self.changed]
            out.update((r, left[0]) for r in left[1:])
        return out


def reader(store: core.DataStore, without: list) -> Callable[[list], list]:
    """Il contenuto delle righe nelle colonne confrontate."""
    keys = [c.key for c in store.columns if c.name not in without]

    def read(rows: list) -> list:
        marks = [hashlib.blake2b(digest_size=16) for _ in rows]
        for a in range(0, len(rows), BATCH):
            part = np.asarray(rows[a:a + BATCH], dtype=np.int64)
            for c in filter(None, map(store.col, keys)):
                for m, text in zip(marks[a:a + BATCH], core.format_array(store.values(c, part))):
                    m.update(b"\0" if text is None else b"\1" + text.encode("utf-8", "surrogatepass") + b"\2")
        return [m.digest() for m in marks]
    return read
