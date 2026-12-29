"""Un file aperto: problemi, correzioni, annullamento, salvataggio. Parquet usa core.DataStore di Parquet Edit;
nei JSONL si riscrive solo il campo corretto e ogni altro byte del file resta com'era.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from typing import Optional

import numpy as np
import pyarrow as pa

from pqedit import audit, chatcheck, core, guide, i18n, jsonl, quality, safety
from pqedit.chatcheck import Issue, inspect_chat, kind_label, message_keys
from pqedit.fmt import fmt_bytes, fmt_int
from pqedit.i18n import tr
from pqedit.jsonl import LINE, field_span
from texts import t

PAGE = 300
PREVIEW = 160
GROUPS = 50


def text_stamp(stamp) -> list:
    """Come testo: i nanosecondi superano i 53 bit dei numeri di JavaScript e tornerebbero arrotondati."""
    return [str(x) for x in stamp or ()]


class EngineError(Exception):
    def __init__(self, msg: str, code: str = ""):
        super().__init__(msg)
        self.code = code


def dump_like(value, original: Optional[str]) -> str:
    """JSON scritto nello stile dell'originale (stessa funzione di pqedit.chatui, che pero' richiede Qt)."""
    styles = [dict(ensure_ascii=a, separators=s) for a in (False, True) for s in (None, (",", ":"))]
    styles += [dict(ensure_ascii=a, indent=n) for a in (False, True) for n in (2, 4)]
    if original:
        try:
            old = json.loads(original)
            for st in styles:
                if json.dumps(old, **st) == original:
                    return json.dumps(value, **st)
        except (ValueError, RecursionError):
            pass
    return json.dumps(value, ensure_ascii=False)


# ------------------------------------------------------------------ messaggi nell'interfaccia

def show_message(m: dict) -> dict:
    """Un messaggio per l'interfaccia. raw torna indietro intatto: JavaScript perderebbe cifre dei numeri lunghi."""
    rk, ck = message_keys(m)
    content = m.get(ck)
    plain = content is None or isinstance(content, str)
    rest = {k: v for k, v in m.items() if v is not None and k != rk and (k != ck or not plain)}
    return {"raw": json.dumps(m, ensure_ascii=False), "sharegpt": rk == "from", "role": m[rk] if isinstance(m.get(rk), str) else "",
            "content": content if plain else None, "plain": plain,
            "rest": json.dumps(rest, ensure_ascii=False, indent=2) if rest else ""}


def read_message(d: dict, sharegpt: bool) -> dict:
    """Il messaggio con le sole parti cambiate (role, content, rest). Come ConversationDialog.store_current."""
    m = json.loads(d["raw"]) if d.get("raw") else ({"from": "", "value": ""} if sharegpt else {"role": "", "content": ""})
    rk, ck = message_keys(m)
    old = m.get(ck)
    plain = old is None or isinstance(old, str)
    rest = {k: v for k, v in m.items() if v is not None and k != rk and (k != ck or not plain)}
    if "rest" in d:
        try:
            rest = json.loads(d["rest"].strip() or "{}")
            if not isinstance(rest, dict):
                raise ValueError(tr("serve un oggetto JSON, per esempio {0}", '{"name": "…"}'))
        except (ValueError, RecursionError) as e:
            raise EngineError(tr("JSON non valido: {0}", core.json_error(e))) from None
    role = d["role"].strip() if "role" in d else m.get(rk)
    if not isinstance(role, str) or not role:
        raise EngineError(tr("Scegli il ruolo del messaggio."))
    text = d.get("content", old) if plain else None
    if "content" in d and old and "\r\n" in old and "\n" not in old.replace("\r\n", ""):
        text = text.replace("\n", "\r\n")
    new = {}
    for k, v in m.items():          # stesso ordine dei campi; quelli NULL restano NULL
        if k == rk:
            new[k] = role
        elif k in rest:
            new[k] = rest[k]
        elif k == ck and plain:
            new[k] = text
        elif v is None or k == ck:
            new[k] = None
    new.update((k, v) for k, v in rest.items() if k not in new)
    new.setdefault(rk, role)
    new.setdefault(ck, text)
    return new


# ------------------------------------------------------------------ memoria

def memory_left() -> Optional[int]:
    """Memoria disponibile, tenendo conto del limite del job (cgroup v1 e v2): su un cluster e' quello che conta."""
    left = [core.available_memory()]
    try:
        with open("/proc/self/cgroup") as f:
            groups = [line.rstrip("\n").split(":", 2) for line in f]
    except OSError:
        groups = []
    for _, names, path in (g for g in groups if len(g) == 3):
        if names == "":
            root, limit, used = "/sys/fs/cgroup", "memory.max", "memory.current"
        elif "memory" in names.split(","):
            root, limit, used = "/sys/fs/cgroup/memory", "memory.limit_in_bytes", "memory.usage_in_bytes"
        else:
            continue
        folder = path.strip("/")
        while True:
            here = os.path.join(root, folder)
            try:
                with open(os.path.join(here, limit)) as a, open(os.path.join(here, used)) as b:
                    most, now = a.read().strip(), int(b.read())
                cache = 0
                with open(os.path.join(here, "memory.stat")) as s:
                    for line in s:
                        k, _, v = line.partition(" ")
                        if k in ("inactive_file", "total_inactive_file"):
                            cache = max(cache, int(v))
                if most != "max":
                    left.append(int(most) - now + cache)
            except (OSError, ValueError):
                pass
            if not folder:
                break
            folder = os.path.dirname(folder)
    known = [x for x in left if x is not None]
    return max(min(known), 0) if known else None


def _guard(need: int, allow: bool):
    left = memory_left()
    if not allow and left is not None and need > left * 0.8:
        raise EngineError(t("too_large", fmt_bytes(need), fmt_bytes(left)), "large")


# ------------------------------------------------------------------ parte comune

def _cut(text: str) -> str:
    text = " ".join(text[:PREVIEW * 4].split())
    return text if len(text) <= PREVIEW else text[:PREVIEW].rstrip() + "…"


class Doc:
    read_only: Optional[str] = None
    whole = False       # recuperato da una copia intera: finche' non si salva le differenze non bastano

    def __init__(self, path: str):
        self.path = path
        self.reference = None
        self.ignored: set = set()
        self.quiet: set = set()         # (codice, colonna) ignorati in tutto il file
        self.common: dict = {}          # (codice, colonna) -> righe, se il problema riguarda piu' di meta' del file
        self.found: dict = {}           # (riga, colonna) -> [Issue]
        self.undone: list = []
        self.done: list = []
        self.mark = None                # l'ultima modifica compresa nel file salvato
        self.recovered = False
        self.tally, self.tab, self.copies = audit.Tally(), audit.Table(), audit.Copies({}, list)
        self.origin: Optional[audit.Origin] = None      # il file com'era all'apertura; None = non si sa

    # da definire: chat_keys, names, order, numbers, original, _scan, _table, _marks, _compare, _set, _delete, save, save_as, snapshot

    def check(self, progress=None):
        """Tutti i controlli. Ignorati e conteggi restano."""
        self.found = self._scan(None, progress and (lambda i, n: progress(3 * i, 4 * n)))
        self.tab = self._table(progress and (lambda i, n: progress(3 * n + i, 4 * n)))
        self.copies = audit.Copies(self.tab.copies, self._marks, self.copies, set(int(r) for r in self.order()))
        self._see()

    def recheck(self, progress=None):
        """«Controlla tutto»: tornano anche le segnalazioni ignorate."""
        self.ignored.clear()
        self.quiet.clear()
        self.check(progress)

    def compare(self, path: str, progress=None):
        self.reference = chatcheck.Reference.load(path, progress)
        self.check(progress)

    def language(self, progress=None):
        """I dettagli dei problemi sono testi tradotti e fanno parte della loro identita': conteggi e ignorati li seguono."""
        old = self.present()
        self.check(progress)
        new = self.present()
        if len(old) == len(new):
            to = {a.ident(): b.ident() for a, b in zip(old, new)}
            for a, b in to.items():
                if a != b and a in self.tally.known:
                    self.tally.known[b] = self.tally.known.pop(a)
            self.ignored = {to.get(i, i) for i in self.ignored}

    def present(self) -> list:
        """Tutti i problemi che ci sono adesso, anche quelli ignorati, nell'ordine del file."""
        order = self.order()
        pos = {int(r): i for i, r in enumerate(order)}
        found = self.found
        if self.copies.was:
            found = {**found, **audit.copy_issues(self.copies.now(pos), self.numbers(order).__getitem__)}
        return [i for _, _, c in sorted((pos[r], k, (r, k)) for r, k in found if r in pos) for i in found[c]]

    def _see(self):
        self.tally.see(self.present(), self.names())

    def outcomes(self, present: list) -> list:
        return self.tally.outcomes(present, lambda ident, code: ident in self.ignored or (code, ident[1]) in self.quiet,
                                   set(int(r) for r in self.order()))

    def skipped(self) -> dict:
        return audit.not_run(bool(self.chat_keys()), bool(self.vector_keys()), bool(self.reference))

    def name(self, key: int) -> str:
        return tr("(riga intera)") if key == LINE else self.names()[key]

    def is_dirty(self) -> bool:
        return self.recovered or self._last() is not self.mark

    def report(self, format: str = "html", program: str = "Parquet Edit", progress=None) -> dict:
        """Il report del file salvato, come testo: dove scriverlo lo decide chi usa il plugin."""
        if self.is_dirty():
            raise EngineError(tr("Prima salva il file: il report descrive il file salvato."), "dirty")
        if safety.stamp(self.path) != tuple(self.stamp):
            raise EngineError(tr("Il file è cambiato dopo il salvataggio: salvalo di nuovo e rifai il report."), "changed")
        self.check(progress)
        r = self._report(self.outcomes(self.present()), self.skipped(), program, progress)
        ext = "json" if format == "json" else "html"
        return {"name": f"{os.path.splitext(os.path.basename(self.path))[0]}-report.{ext}", "text": audit.to_json(r) if ext == "json" else audit.to_html(r)}

    def issues(self) -> list:
        order = self.order()
        pos, issues = {int(r): i for i, r in enumerate(order)}, self.present()
        self.everything = issues
        self.common = chatcheck.common_issues(issues, len(pos))
        out, shown, self.touched = [], set(), set()
        for i in issues:
            k = i.code, i.col_key
            if k in self.quiet or i.ident() in self.ignored:
                continue
            self.touched.add(i.row_id)
            if k in self.common:        # una voce sola, con il numero di righe
                if k in shown:
                    continue
                shown.add(k)
            out.append(i)
        return out

    def state(self, kind: Optional[str] = None, limit: int = PAGE) -> dict:
        issues, order = self.issues(), self.order()
        number = self.numbers(order)
        count, skipped = audit.totals(self.outcomes(self.everything)), self.skipped()
        shown = [i for i in issues if kind in (None, "", i.kind)]
        out = tr("Righe con problemi: {0} su {1}.", fmt_int(len(self.touched)), fmt_int(len(order))) if issues \
            else tr("Nessun problema trovato dai controlli.")
        if self.reference:
            out += " " + tr("Confronto con «{0}».", self.reference.name)
        return {"name": os.path.basename(self.path), "summary": out, "total": len(shown),
                "counts": [fmt_int(n) for n in count[""]],
                # [tipo, nome, trovati, rimasti, si puo' scegliere, spiegazione]
                "kinds": [["", tr("Tutti i problemi"), fmt_int(count[""][0]), fmt_int(count[""][4]), True, ""]]
                         + [[k, kind_label(k), tr("non eseguito"), "", False, skipped[k]] if k in skipped and not count[k][0]
                            else [k, kind_label(k), fmt_int(count[k][0]), fmt_int(count[k][4]), count[k][0] > 0, ""] for k in audit.KINDS]
                         + [["empty_cells", tr("Celle vuote"), fmt_int(sum(n for _, n in self.tab.empty)), "", False, "\n".join(
                             [tr("Da sapere: non sono contate come problemi."), *(f"{n}: {fmt_int(c)}" for n, c in self.tab.empty[:20])])]],
                "compare": bool(self.chat_keys()),
                "read_only": t("read_only", self.read_only) if self.read_only else "",
                "can_undo": bool(self.done), "dirty": self.is_dirty(), "stamp": text_stamp(self.stamp),
                "issues": [{"row": i.row_id, "number": fmt_int(number[i.row_id]), "key": i.col_key, "column": self.name(i.col_key),
                            "kind": i.kind, "label": kind_label(i.kind), "message": i.message, "detail": i.detail,
                            "find": i.find, "code": i.code, "same": self._same(i, len(order))} for i in shown[:limit]]}

    def _same(self, i: Issue, total: int) -> str:
        n = self.common.get((i.code, i.col_key))
        return tr("Succede in {0} righe su {1}: forse il file è fatto così apposta. Compare una volta sola; «Ignora» vale per "
                  "tutte.", fmt_int(n), fmt_int(total)) if n else ""

    def _value(self, row: int, key: int):
        text = self.original(row, key)
        return chatcheck._loads(text), text

    def conversation(self, row: int, key: int, code: str = "", detail: str = "", find: str = "",
                     message: Optional[int] = None) -> dict:
        self._present(row)
        if code == "duplicate":         # si vede la riga; correggerla non ha senso, si elimina o si ignora
            return {"explain": guide.explain(code), "inside": guide.explain(code, inside=True), "example": guide.example(code),
                    "editable": False, "propose": None, "raw": self._row_text(row)}
        value, text = self._value(row, key)
        if key in self.text_keys():
            plan = guide.propose_text(text or "", self._nested(row, key), code, find)
            return {"explain": guide.explain(code), "inside": guide.explain(code, inside=True), "example": guide.example(code),
                    "editable": not self.read_only and text is not None, "raw": text or "", "propose": plan[0] if plan else None,
                    "text": plan[1] if plan else None}
        chat = isinstance(value, list) and bool(value) and all(isinstance(m, dict) for m in value)
        out = {"explain": guide.explain(code), "inside": guide.explain(code, inside=True), "example": guide.example(code),
               "editable": not self.read_only and not code.startswith(("vector", "overlap")), "propose": None}
        if code.startswith("vector"):
            return {**out, "vector": (text or "")[:600]}
        if not chat:
            empty = key != LINE and value in (None, []) and not (text or "").strip(" []\r\n\t").replace("null", "")
            if text is None and not empty:
                out["editable"] = False
            return {**out, "raw": None if empty else (text or ""), "starter": [show_message(m) for m in self._starter(key)] if empty else None}
        plan = guide.propose(value, self.name(key), code, detail, find, message)
        return {**out, "messages": [show_message(m) for m in value], "propose": plan.label if plan else None}

    def _row_text(self, row: int) -> str:
        cells = ((n, self.original(row, k)) for k, n in self.names().items())
        return "\n".join(f"{n}: {x if len(x) <= 2000 else x[:2000] + '…'}" for n, x in cells if x)

    def _starter(self, key: int) -> list:
        """Due messaggi vuoti con gli stessi nomi di campo delle altre righe."""
        for row in self.order()[:chatcheck.SAMPLE]:
            v = self._value(int(row), key)[0]
            if chatcheck._is_chat(v):
                rk, ck = message_keys(v[0])
                return [{rk: "human", ck: ""}, {rk: "gpt", ck: ""}] if rk == "from" else [{rk: "user", ck: ""}, {rk: "assistant", ck: ""}]
        return [{"role": "user", "content": ""}, {"role": "assistant", "content": ""}]

    def propose(self, key: int, draft: list, code: str, detail: str, find: str = "", message: Optional[int] = None) -> dict:
        value = [read_message(d, False) for d in draft]
        plan = guide.propose(value, self.name(key), code, detail, find, message)
        return {"messages": [show_message(m) for m in plan.value] if plan else None, "index": plan.index if plan else 0,
                "note": t("already") if not plan else ""}

    def _editable(self):
        if self.read_only:
            raise EngineError(t("read_only", self.read_only))

    def _present(self, row: int):
        if row not in set(int(r) for r in self.order()):
            raise EngineError(t("gone"))

    def apply(self, row: int, key: int, draft: Optional[list] = None, text: Optional[str] = None,
              messages: Optional[list] = None):
        """Una correzione in memoria: il file cambia solo con save."""
        self._editable()
        self._present(row)
        if draft is not None:
            messages = [read_message(d, bool(d.get("sharegpt"))) for d in draft]
        if messages is not None:
            value, old = self._value(row, key)
            if messages == value:
                return {"changed": False}
            if not messages or not all(isinstance(m, dict) and isinstance(m.get(message_keys(m)[0]), str)
                                       and m[message_keys(m)[0]].strip() for m in messages):
                raise EngineError(tr("Scegli il ruolo del messaggio."))
            text = dump_like(messages, old)
        else:
            old = self.original(row, key)
            if key != LINE and old and "\r\n" in old and "\n" not in old.replace("\r\n", ""):     # una textarea cambia i fine riga
                text = text.replace("\r\n", "\n").replace("\n", "\r\n")
            if text == old:
                return {"changed": False}
        self._push(self._set(row, key, text), [row])
        return {"changed": True}

    def delete(self, row: int):
        self._editable()
        self._present(row)
        if len(self.order()) == 1:
            raise EngineError(t("last_row"))
        self._push(self._delete([row]), [row])
        return {"changed": True}

    def duplicates(self, keys: Optional[list] = None, progress=None) -> dict:
        """Righe uguali in tutte le colonne di keys (tutte se None), con le stesse regole di Parquet Edit."""
        rep = self._analyze(keys, progress)
        number, extra = self.numbers(self.order()), len(rep.extra_ids)
        groups: dict = {}
        for first, row in zip(rep.first_ids, rep.extra_ids):
            groups.setdefault(int(first), []).append(int(row))
        used = [c for c in rep.columns if keys is None or c.key in keys]
        # colonne senza ripetizioni, come un identificativo: finche' sono spuntate nessuna riga puo' risultare doppia
        unique = [c.name for c in used if c.distinct == rep.rows]
        out = tr("<b>{0}</b> righe. ", fmt_int(rep.rows))
        if not used:
            out = t("no_column")
        elif extra == 1:
            out += tr("<b>1</b> è la ripetizione di un'altra.")
        elif extra and rep.groups == 1:
            out += tr("<b>{0}</b> sono ripetizioni di altre, in 1 gruppo.", fmt_int(extra))
        elif extra:
            out += tr("<b>{0}</b> sono ripetizioni di altre, in {1} gruppi.", fmt_int(extra), fmt_int(rep.groups))
        else:
            out += tr("Nessuna riga duplicata.")
        return {"columns": [[c.key, c.name, keys is None or c.key in keys] for c in rep.columns], "extra": extra,
                "summary": re.sub("</?b>", "", out),
                "hint": t("unique", ", ".join(t("quoted", n) for n in unique[:3])) if unique and rep.rows > 1 and len(unique) < len(rep.columns) else "",
                "groups": [{"number": fmt_int(number[first]), "copies": [fmt_int(number[r]) for r in rows[:8]], "more": max(len(rows) - 8, 0),
                            "preview": self._preview(first, [c.key for c in used])} for first, rows in list(groups.items())[:GROUPS]],
                "more_groups": max(len(groups) - GROUPS, 0)}

    def _preview(self, row: int, keys: list) -> str:
        """Le prime parole della riga: della conversazione, se c'e', il primo messaggio della persona."""
        for key in [k for k in self.chat_keys() if k in keys]:
            value = self._value(row, key)[0]
            if chatcheck._is_chat(value):
                texts = [(chatcheck.ROLES.get(m.get(message_keys(m)[0])), m.get(message_keys(m)[1])) for m in value]
                texts = [x for role, x in texts if role == "user" and isinstance(x, str)] or [x for _, x in texts if isinstance(x, str)]
                if texts:
                    return _cut(texts[0])
        return _cut(" · ".join(x for x in (self.original(row, k) for k in keys) if x))

    def delete_duplicates(self, keys: list, expected: int):
        """Tiene la prima riga di ogni gruppo. expected: quante ne ha viste l'utente prima di confermare."""
        self._editable()
        rows = [int(r) for r in self._analyze(keys).extra_ids]
        if len(rows) != expected:
            raise EngineError(t("dups_changed"))
        if not rows:
            return {"changed": False}
        self._push(self._delete(rows), rows)
        return {"changed": True}

    def guide(self) -> dict:
        """La spiegazione di tutti i problemi, con gli stessi testi della guida di Parquet Edit."""
        return {"intro": guide.INTRO[i18n.language()], "topics": [[*guide.explain(c), guide.example(c)] for c in guide.TEXTS]}

    def ignore(self, row: int, key: int, kind: str, detail: str, find: str = ""):
        want = chatcheck.Issue(row, key, kind, None, detail, find).ident()
        code = next((i.code for i in self.present() if i.ident() == want), "")
        if (code, key) in self.common:
            self.quiet.add((code, key))
        else:
            self.ignored.add(want)

    def _push(self, change, rows: list):
        change.apply()
        self.done.append((change, rows))
        self.undone.clear()
        self._rescan(rows)

    def _last(self):
        return self.done[-1][0] if self.done else None

    def _saved(self):
        self.mark, self.recovered, self.whole = self._last(), False, False

    def undo(self):
        if not self.done:
            raise EngineError(t("nothing_undo"))
        change, rows = self.done.pop()
        change.revert()
        self.undone.append((change, rows))
        self._rescan(rows)

    def redo(self):
        if not self.undone:
            raise EngineError(t("nothing_undo"))
        change, rows = self.undone.pop()
        change.apply()
        self.done.append((change, rows))
        self._rescan(rows)

    def _rescan(self, rows: list):
        gone = set(rows)
        for cell in [c for c in self.found if c[0] in gone]:
            del self.found[cell]
        back = [int(r) for r in self.order() if int(r) in gone]
        if back:
            self.found.update(self._scan(back))
            self.copies.touch(back)
        self._see()

    def _put(self, row, key, text):
        return self._set(row, key, text)

    def adopt(self, path: str, stamp: list):
        """Il documento letto da una copia di recupero torna a essere quello in path."""
        if stamp != text_stamp(safety.stamp(path)):
            raise EngineError(t("backup_stale"), "stale")
        self.path, self.whole, self.origin = path, True, None       # di quella copia non si sa da quali righe viene
        self._adopt(path, tuple(int(x) for x in stamp))

    def restore(self, backup: dict):
        if backup["stamp"] != text_stamp(self.stamp):
            raise EngineError(t("backup_stale"), "stale")
        order = [int(r) for r in self.order()]
        for pos, key, text in backup["cells"]:
            self._put(order[pos], key, text).apply()
        if backup["deleted"]:
            self._delete([order[pos] for pos in backup["deleted"]]).apply()
        self._rescan([order[pos] for pos in {*(c[0] for c in backup["cells"]), *backup["deleted"]}])


# ------------------------------------------------------------------ Parquet

class ParquetDoc(Doc):
    def __init__(self, path: str, allow_large: bool = False, progress=None):
        super().__init__(path)
        _guard(int(core.inspect(path).uncompressed_bytes * 4.5), allow_large)     # misurato: apertura, controllo e salvataggio
        self.store = core.DataStore.load(path, progress)
        self.read_only = self.store.read_only
        self.checker = chatcheck.Checker(self.store)
        self.origin = audit.Origin.of(self.store)
        self._mark_saved()

    @property
    def stamp(self):
        return self.store.disk_stamp

    def _adopt(self, path, stamp):
        self.store.info.path, self.store.disk_stamp = path, stamp
        self.store.read_only = self.read_only = safety.table_format(path, self.store.info.kv_metadata)

    def _mark_saved(self):
        self.base = self.store.rows.copy()
        self.saved = {k: dict(v) for k, v in self.store.edits.items()}

    def chat_keys(self):
        return self.checker.chats

    def vector_keys(self):
        return self.checker.dims

    def text_keys(self):
        return self.checker.texts

    def names(self):
        return {c.key: c.name for c in self.store.columns}

    def _nested(self, row, key):
        return not core.is_string(core.storage(self.store.col(key).type)) and not pa.types.is_dictionary(core.storage(self.store.col(key).type))

    def _table(self, progress=None):
        return audit.table(self.store, self.checker.chats, progress)

    def _marks(self, rows):
        return audit.reader(self.store, self.tab.without)(rows)

    def _report(self, outcomes, skipped, program, progress):
        return audit.store_report(self.store, self.path, self.origin, outcomes, skipped, self.tab, program, progress)

    def order(self):
        return self.store.rows

    def numbers(self, order):
        return {int(r): i + 1 for i, r in enumerate(order)}

    def original(self, row, key):
        return core.edit_text(self.store.cell(row, self.store.col(key)))

    def check(self, progress=None):
        self.checker = chatcheck.Checker(self.store, self.reference)
        super().check(progress)

    def _scan(self, rows, progress=None):
        return self.checker.run(rows, progress)

    def _set(self, row, key, text):
        col = self.store.col(key)
        return core.CellsChange(self.store, [(row, key, core.parse_value(text, col.type, col.nullable))])

    def _delete(self, rows):
        return core.RowsDelete(self.store, np.asarray(rows, dtype=np.int64))

    def _analyze(self, keys, progress=None):
        return quality.analyze(self.store, keys, progress)

    def save(self, overwrite: bool = False):
        self._editable()
        if self.store.changed_on_disk() and not overwrite:
            raise EngineError(t("changed"), "changed")
        self.store.save(self.path, overwrite_external=overwrite)
        self._mark_saved()
        self._saved()

    def save_as(self, path: str):
        """Scrive altrove senza spostare il documento aperto."""
        st = self.store
        keep = st.info, st.disk_stamp, set(st.backed_up), st._saved_edits, st._saved_new, st._saved_cols
        try:
            st.save(path, overwrite_external=True)
        finally:
            st.info, st.disk_stamp, st.backed_up, st._saved_edits, st._saved_new, st._saved_cols = keep

    def snapshot(self) -> Optional[dict]:
        """Le differenze dal file salvato; None se non bastano a ricostruirle (annullata un'eliminazione gia' salvata)."""
        rows = self.store.rows
        if self.whole or not np.isin(rows, self.base).all():
            return None
        pos = {int(r): i for i, r in enumerate(self.base)}
        cells = []
        for key in set(self.store.edits) | set(self.saved):
            now, old = self.store.edits.get(key, {}), self.saved.get(key, {})
            cells += [[pos[r], key, self.original(r, key)] for r in set(now) | set(old)
                      if now.get(r) is not old.get(r) and r in pos]
        gone = np.nonzero(~np.isin(self.base, rows))[0]
        return {"stamp": text_stamp(self.stamp), "cells": cells, "deleted": [int(p) for p in gone]}


# ------------------------------------------------------------------ JSONL

class LineChange:
    structural = True

    def __init__(self, doc, row: int, new: Optional[bytes]):
        self.doc, self.row, self.new = doc, row, new

    def apply(self):
        self.old = self.doc.lines[self.row]
        self.doc.lines[self.row] = self.new

    def revert(self):
        self.doc.lines[self.row] = self.old


class JsonlDoc(Doc):
    """lines: i byte di ogni riga con il suo fine riga; None = eliminata. L'indice e' l'identificativo della riga."""

    def __init__(self, path: str, allow_large: bool = False, progress=None):
        super().__init__(path)
        _guard(os.path.getsize(path) * 6, allow_large)
        before = safety.stamp(path)
        with open(path, "rb") as f:
            self.lines = f.readlines()
        if safety.stamp(path) != before:
            raise core.EditorError(tr("Il file è cambiato durante la lettura: un altro programma lo sta scrivendo. Riprova."))
        if self.lines and self.lines[0].startswith((b"\xff\xfe", b"\xfe\xff")):
            raise core.EditorError(tr("Il file è in UTF-16: i file JSONL devono essere in UTF-8."))
        self.bom = b"\xef\xbb\xbf" if self.lines and self.lines[0].startswith(b"\xef\xbb\xbf") else b""
        if self.bom:
            self.lines[0] = self.lines[0][3:]
        self.stamp, self.backed_up = before, False
        self.base = list(self.lines)
        self.start = {r: i for i, r in enumerate(self.order())}         # riga -> posizione nel file di partenza
        self.origin = audit.Origin(path, before, True)
        self.fields, self.chats, self.dims, self.prompts, self.texts = [], [], {}, set(), []

    def _adopt(self, path, stamp):
        self.stamp = stamp

    def _load(self) -> tuple:
        """(righe leggibili, le stesse righe come tabella): il numero di una colonna resta sempre lo stesso."""
        rows, objs = [], []
        for r in self.order():
            o = self._object(r)[0]
            if o is not None:
                rows.append(r)
                objs.append(o)
        self.fields += [n for n in jsonl._field_names(objs) if n not in self.fields]
        table = pa.table([jsonl._infer([o.get(n) for o in objs])[0] for n in self.fields],
                         names=[str(i) for i in range(len(self.fields))])
        return np.asarray(rows, dtype=np.int64), core.DataStore.from_table(table)

    def check(self, progress=None):
        """Colonne di conversazioni, di embedding e di testo, con le stesse regole di Parquet Edit."""
        self.loaded = self._load()
        try:
            found = chatcheck.Checker(self.loaded[1], names=self.fields)
            self.chats, self.dims, self.prompts, self.texts = found.chats, found.dims, found.prompts, found.texts
            super().check(progress)
        finally:
            del self.loaded             # occupa memoria quanto il file

    def chat_keys(self):
        return self.chats

    def vector_keys(self):
        return self.dims

    def text_keys(self):
        return self.texts

    def names(self):
        return dict(enumerate(self.fields))

    def _nested(self, row, key):
        return not isinstance((self._object(row)[0] or {}).get(self.fields[key]), str)

    def _table(self, progress=None):
        ids, store = self.loaded
        tab = audit.table(store, self.chats, progress)
        return audit.Table({int(ids[r]): int(ids[f]) for r, f in tab.copies.items()}, [self.fields[int(n)] for n in tab.without],
                           [(self.fields[int(n)], c) for n, c in tab.empty])

    def _marks(self, rows):
        names = [n for n in self.fields if n not in self.tab.without]
        objs = (self._object(r)[0] for r in rows)
        return [None if o is None else hashlib.blake2b(json.dumps([o.get(n) for n in names], sort_keys=True).encode(), digest_size=16).digest()
                for o in objs]

    def _report(self, outcomes, skipped, program, progress):
        before, why = audit.missing(self.origin, True)
        diff = None
        if before:
            order = np.array([self.start.get(r, -1) for r in self.order()], dtype=np.int64)
            diff = audit.compare_jsonl(before, self.path, order, progress)
        return audit.report(self.path, outcomes, skipped, self.tab, diff, before, why, self.names(), lambda r: r + 1, len(self.lines), program)

    def order(self):
        return [i for i, b in enumerate(self.lines) if b is not None and b.strip()]

    def numbers(self, order):
        """Il numero di riga che si vede aprendo il file con un editor di testo."""
        out, n = {}, 0
        for i, b in enumerate(self.lines):
            n += b is not None
            out[i] = n
        return out

    def _text(self, row) -> Optional[str]:
        try:
            return self.lines[row].decode("utf-8")
        except UnicodeDecodeError:
            return None

    def _object(self, row) -> tuple:
        """(oggetto, errore) della riga."""
        try:
            o = json.loads(self.lines[row].decode("utf-8").rstrip("\r\n"))
            return (o, "") if isinstance(o, dict) else (None, tr("non è un oggetto JSON {...}"))
        except (ValueError, RecursionError) as e:
            return None, core.json_error(e)

    def original(self, row, key):
        text = self._text(row)
        if key == LINE:
            return None if text is None else text.rstrip("\r\n")
        o = self._object(row)[0]
        if o is None or o.get(self.fields[key]) is None:
            return None
        if isinstance(o[self.fields[key]], str):        # la conversazione e' un testo JSON dentro il JSON
            return o[self.fields[key]]
        a, b = field_span(text, self.fields[key])
        return text[a:b]

    def _scan(self, rows, progress=None):
        out = {}
        if self.texts and rows is None:
            self._scan_texts(*self.loaded, out)
        elif self.texts:
            ids, objs = zip(*[(r, o) for r in rows if (o := self._object(r)[0]) is not None] or [((), ())])
            cols = [jsonl._infer([o.get(n) for o in objs])[0] if i in self.texts else pa.nulls(len(objs)) for i, n in enumerate(self.fields)]
            self._scan_texts(ids, core.DataStore.from_table(pa.table(cols, names=[str(i) for i in range(len(cols))])), out) if objs else None
        rows = self.order() if rows is None else rows
        vectors = {k: [] for k in self.dims}
        for n, row in enumerate(rows):
            o, err = self._object(row)
            if o is None:
                out[row, LINE] = [Issue(row, LINE, "format", None, tr("La riga non è un oggetto JSON valido: {0}", err), code="not_json")]
                continue
            for key in self.chats:
                raw = o.get(self.fields[key])
                value = chatcheck._loads(raw) if isinstance(raw, str) else raw
                if value is None and isinstance(raw, str) and raw.strip():
                    value = raw
                found = [Issue(row, key, *x) for x in inspect_chat(value, "prompt" if key in self.prompts else self.fields[key])]
                same = self.reference.match(value) if self.reference else None
                if same:
                    found.append(Issue(row, key, "overlap", None, same[0], code=same[1]))
                if found:
                    out[row, key] = found
            for key in self.dims:
                vectors[key].append((row, o.get(self.fields[key])))
            if progress and n % 5000 == 4999:
                progress(n + 1, len(rows))
        for key, cells in vectors.items():
            good = [(r, v) for r, v in cells if isinstance(v, list) and all(
                x is None or (isinstance(x, (int, float)) and not isinstance(x, bool)) for x in v)]
            arr = pa.array([None if v is None else [None if x is None else float(x) for x in v] for _, v in good],
                           pa.list_(pa.float64()))
            for i, detail, code in chatcheck.check_vectors(arr, self.dims[key]) if len(arr) else ():
                row = good[i][0]
                out.setdefault((row, key), []).append(Issue(row, key, "vector", None, detail, code=code))
        return out

    def _scan_texts(self, ids, store, out: dict):
        for key in self.texts:
            for i, found in chatcheck.scan_texts(store.values(store.col(key), store.rows)):
                out[int(ids[i]), key] = [Issue(int(ids[i]), key, *x) for x in found]

    def _set(self, row, key, text):
        line = self._text(row)
        if line is None:
            raise EngineError(t("line_not_text"))
        body = line.rstrip("\r\n")
        end = line[len(body):]
        if key == LINE:
            new = text.strip()
            try:
                ok = isinstance(json.loads(new), dict)
            except (ValueError, RecursionError) as e:
                raise EngineError(tr("JSON non valido: {0}", core.json_error(e))) from None
            if not ok:
                raise EngineError(t("one_line"))
            new = re.sub(r"[\r\n]+", " ", new)      # a capo tra i campi: dentro i testi JSON non li ammette
        else:
            name = self.fields[key]
            value = self._object(row)[0].get(name)
            if isinstance(value, str):
                a, b = field_span(body, name)
                piece = json.dumps(text, ensure_ascii=json.dumps(value) == body[a:b])
            else:
                try:
                    json.loads(text)
                except (ValueError, RecursionError) as e:
                    raise EngineError(tr("JSON non valido: {0}", core.json_error(e))) from None
                piece = text
            span = field_span(body, name)
            if span:
                new = body[:span[0]] + piece + body[span[1]:]
            else:
                close = body.rindex("}")
                comma = "" if not body[:close].rstrip().rstrip("{").strip() else ", "
                new = body[:close].rstrip() + comma + json.dumps(name, ensure_ascii=False) + ": " + piece + body[close:]
            before, after = self._object(row)[0], json.loads(new)
            if {**before, name: None} != {**after, name: None}:     # nessun altro campo deve essere cambiato
                raise EngineError(t("verify"))
        return LineChange(self, row, (new + end).encode("utf-8"))

    def _put(self, row, key, text):
        """Recupero: la riga com'era, spazi iniziali compresi."""
        old = self.lines[row]
        return LineChange(self, row, text.encode("utf-8") + old[len(old.rstrip(b"\r\n")):])

    def _delete(self, rows):
        return core.Compound([LineChange(self, r, None) for r in rows])

    def _analyze(self, keys, progress=None):
        """Il controllo di Parquet Edit sulle righe leggibili; i numeri di riga tornano quelli del file."""
        ids, store = self._load()
        rep = quality.analyze(store, keys, progress)
        for c in rep.columns:
            c.name = self.fields[c.key]
        rep.extra_ids, rep.first_ids = ids[rep.extra_ids], ids[rep.first_ids]
        return rep

    def save(self, overwrite: bool = False):
        external = safety.stamp(self.path) not in (None, self.stamp)
        if external and not overwrite:
            raise EngineError(t("changed"), "changed")
        self._write(self.path, external, overwrite)
        self.stamp, self.base = safety.stamp(self.path), list(self.lines)
        self._saved()

    def save_as(self, path: str):
        self._write(path, False, True)

    def _write(self, path: str, external: bool, overwrite: bool):
        path = os.path.abspath(path)
        target = safety.real_target(path)
        if safety.not_writable(target):
            raise EngineError(t("readonly_file"))
        own = safety.same_path(path, self.path)
        tmp = os.path.join(os.path.dirname(target), f".{os.path.basename(target)}.{os.getpid()}.tmp")
        data = [b for b in self.lines if b is not None]
        try:
            if os.path.exists(target):
                safety.private_tmp(tmp)
            with open(tmp, "wb") as f:
                f.write(self.bom)
                f.writelines(data)
                f.flush()
                os.fsync(f.fileno())
            if os.path.getsize(tmp) != len(self.bom) + sum(map(len, data)):
                raise EngineError(t("verify"))
            if own and not external and safety.stamp(path) not in (None, self.stamp):
                if not overwrite:
                    raise EngineError(t("changed"), "changed")
                external = True
            if os.path.exists(path):
                if external:
                    safety.copy_atomic(path, path + ".external.bak")
                elif not own or not self.backed_up:
                    safety.copy_atomic(path, path + ".bak")
                if own:
                    self.backed_up = True
                safety.copy_owner(target, tmp)
            os.replace(tmp, target)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    def snapshot(self) -> Optional[dict]:
        kept = [i for i, b in enumerate(self.base) if b is not None and b.strip()]
        alive = set(kept)
        if self.whole or any(b is not None and b.strip() and i not in alive for i, b in enumerate(self.lines)):
            return None
        cells, deleted = [], []
        for pos, i in enumerate(kept):
            if self.lines[i] is None:
                deleted.append(pos)
            elif self.lines[i] != self.base[i]:
                cells.append([pos, LINE, self.lines[i].decode("utf-8").rstrip("\r\n")])
        return {"stamp": text_stamp(self.stamp), "cells": cells, "deleted": deleted}


def open_doc(path: str, backup: Optional[dict] = None, allow_large: bool = False, progress=None) -> Doc:
    kind = JsonlDoc if path.lower().endswith((".jsonl", ".ndjson")) else ParquetDoc
    copy = backup and backup.get("copy")
    doc = kind(copy or path, allow_large, progress)
    if copy:
        doc.adopt(path, backup["stamp"])
    doc.check(progress)
    if backup and not copy:
        doc.restore(backup)             # dopo il controllo: cosi' si contano anche i problemi gia' corretti prima dell'interruzione
    doc.recovered = bool(backup)
    return doc
