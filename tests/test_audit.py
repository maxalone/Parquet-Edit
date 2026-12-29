"""Audit: colonne di testo, conteggi, confronto dopo il salvataggio, report senza dati personali."""
import json
import os

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from PySide6.QtWidgets import QDialog, QFileDialog

from pqedit import audit, chatcheck, core, i18n, jsonl, ui
from pqedit.chatcheck import Checker, find_personal, inspect_chat
from tests.test_chatcheck import A, U
from tests.test_ui import app, win  # noqa: F401

MAIL, PHONE, TOKEN = "laura.bianchi@posta-inventata.org", "+44 7700 900143", "ghp_" + "aB3dE5gH7jK9mN1pQ3rS5tU7vW9xY1zA3bC5"


# ---- colonne di testo e correzioni dei due difetti

def test_every_text_column_is_searched():
    t = pa.table({"email": [MAIL, None, "niente"], "n": [1, 2, 3], "tag": pa.array(["a", TOKEN, "a"]).dictionary_encode(),
                  "liste": [["x"], [f"tel {PHONE}"], None], "s": [{"a": {"b": "ok"}}, {"a": {"b": "ok"}}, {"a": {"b": MAIL}}]})
    got = {(i.row_id, i.col_key, i.kind, i.find, i.message) for v in Checker(core.DataStore.from_table(t)).run().values() for i in v}
    assert got == {(0, 0, "personal", MAIL, None), (1, 2, "secret", TOKEN, None), (1, 3, "personal", PHONE, None), (2, 4, "personal", MAIL, None)}


def test_quick_filter_never_hides_a_finding():
    texts = [MAIL, PHONE, TOKEN, "tel 347 555 0186", "IT60 X054 2811 1010 0000 0123 456", "RSSMRA85T10A562S", "4111 1111 1111 1234",
             "AKIA" + "Q7RT2WX9KLMN4PZ8", "hf_" + "aB3dE5gH7jK9mN1pQ3rS5tU7vW9xY1zA3b", "+39 (347) 555-0186"]
    for s in texts:
        for text in (s, f"scrivi: {s}.", f"è{s}é", s.lower()):
            if chatcheck.find_secrets(text) or find_personal(text):
                assert chatcheck._MAYBE.search(text) and pa.compute.match_substring_regex(pa.array([text]), chatcheck.MAYBE)[0].as_py(), text


@pytest.mark.parametrize("text, want", [
    ("\\n@app.route('/')", []), ("-@app.post('/x')\n+@app.get('/x')", []), ("getty@tty1.service", []), ("GENCLUSTPlusPlus", []),
    ("Contatti:\\nmarta.riva@posta-prova.it", ["marta.riva@posta-prova.it"]), ("+paolo.neri@posta-prova.it", ["paolo.neri@posta-prova.it"]),
    ("\\u003canna.verdi@posta-prova.it\\u003e", ["anna.verdi@posta-prova.it"]), ("rosa@posta-prova.services", ["rosa@posta-prova.services"]),
    ("36-\n37-@pytest.fixture\n79-@app.route('/')", []), ("sed -i \"89i@app.route('/debug')\" app.py", []), ("sed -i '7a@pytest.fixture' x.py", []),
    ("89i@app.route('/x')", []), ("40718293@posta-prova.it", ["40718293@posta-prova.it"]), ("scrivi a 89a@posta-prova.it", ["89a@posta-prova.it"]),
    ("12-giulia.ferri@posta-prova.it", ["12-giulia.ferri@posta-prova.it"])])
def test_code_is_not_an_email(text, want):
    assert [s for _, s in find_personal(text)] == want


@pytest.mark.parametrize("call, want", [
    ('<tool_call>\n{"name": "f", "arguments": {}}\n</tool_call>', []), ("<tool_call>\\n{\"name\": \"f\"}\\n</tool_call>", ["tool_bad_json"]),
    ("<tool_call>{'name': 'f'}</tool_call>", ["tool_bad_json"]), ('<tool_call>{"arguments": {}}</tool_call>', ["tool_no_name"]),
    ('<tool_call>{"name": "f"', ["tool_bad_json"]), ("<tool_call><function=f></function></tool_call>", []), ("il segno <tool_call> apre", []),
    ('<tool_call>{"function": "f", "arguments": {}}</tool_call>', []), ('<tool_call>{"function": {"name": "f"}}</tool_call>', []),
    ('<tool_call>{"function": " "}</tool_call>', ["tool_no_name"]), ('<tool_call>["f"]</tool_call>', ["tool_no_name"]),
    (json.dumps({"a": '<tool_call>\n{"name": "f", "arguments": {"x": "\u00e8 \\"y\\""}}\n</tool_call>'}), []),
    (json.dumps({"a": '<tool_call>{"arguments": {}}</tool_call>'}), ["tool_no_name"]),
    (json.dumps({"a": "<tool_call>{'name': \"f\"}</tool_call>"}), ["tool_bad_json"])])
def test_calls_inside_the_text(call, want):
    assert [x[4] for x in inspect_chat([U(), A(call)])] == want


# ---- righe duplicate

def test_identifiers_do_not_hide_repeated_conversations():
    chats = [[U("a"), A("b")], [U("c"), A("d")], [U("a"), A("b")]]
    st = core.DataStore.from_table(pa.table({"id": [1, 2, 3], "uuid": ["x1", "x2", "x3"], "messages": chats}))
    tab = audit.table(st, Checker(st).chats)
    assert tab.copies == {2: 0} and tab.without == ["id", "uuid"]
    st = core.DataStore.from_table(pa.table({"id": [1, 2, 3], "eta": [30, 30, 30]}))      # tre persone, non tre copie
    assert audit.table(st, []).copies == {}


def test_copies_follow_the_changes():
    text = {0: "a", 1: "a", 2: "a", 3: "b"}
    c = audit.Copies({1: 0, 2: 0}, lambda rows: [text[r] for r in rows])
    assert c.now({0, 1, 2, 3}) == {1: 0, 2: 0} and c.now({1, 2, 3}) == {2: 1} and c.now({2, 3}) == {}
    text[1] = "z"
    c.touch([1, 3])
    assert c.now({0, 1, 2}) == {2: 0}
    text[1] = "a"
    c.touch([1])
    assert c.now({0, 1, 2}) == {1: 0, 2: 0}


def test_a_deleted_copy_can_come_back_after_another_check():
    text = {0: "a", 1: "a", 2: "a", 3: "b", 4: "b"}
    def read(rows): return [text[r] for r in rows]                    # noqa: E704
    c = audit.Copies({1: 0, 2: 0, 4: 3}, read)
    d = audit.Copies({}, read, c, {2, 3})                             # eliminate 0, 1 e 4, poi un nuovo controllo
    assert d.now({2, 3}) == {} and d.now({0, 1, 2, 3, 4}) == {1: 0, 2: 0, 4: 3}
    e = audit.Copies({2: 1}, read, c, {1, 2})                         # eliminate 0, 3 e 4
    assert e.now({1, 2}) == {2: 1} and e.now({0, 1, 2, 3, 4}) == {1: 0, 2: 0, 4: 3}
    text[1] = "z"
    e.touch([0, 1, 3])
    assert e.now({0, 1, 2, 3}) == {2: 0}


# ---- confronto

def files(tmp_path, a, b):
    p, q = str(tmp_path / "a.parquet"), str(tmp_path / "b.parquet")
    pq.write_table(a, p), pq.write_table(b, q)
    return p, q


def test_compare_finds_exactly_what_changed(tmp_path):
    n = 1000
    a = pa.table({"i": list(range(n)), "f": [float("nan")] * n, "l": [[1.0, float("nan")]] * n, "t": [str(x) for x in range(n)], "v": ["x"] * n})
    t = a.column("t").to_pylist()
    t[500] = "altro"
    keep = [x for x in range(n) if x != 10]
    b = pa.table({"t": t, "i": a["i"], "f": a["f"], "l": a["l"], "nuova": [0] * n}).take(keep)
    b = b.rename_columns(["testo", "i", "f", "l", "nuova"])
    d = audit.compare_parquet(*files(tmp_path, a, b), np.array(keep), [3, 0, 1, 2, None])
    assert d.cells == [(500, "t")] and (d.deleted, d.added, d.same_rows, d.moved) == (1, 0, n - 2, False) and d.compared == 4 * (n - 1)
    assert set(d.columns) == {("renamed", "t", "testo"), ("added", "nuova", ""), ("removed", "v", ""), ("moved", "", "")}
    with pytest.raises(core.EditorError):
        audit.compare_parquet(*files(tmp_path, a, b), np.arange(n), [3, 0, 1, 2, None])


def test_compare_jsonl(tmp_path):
    p, q = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    p.write_bytes(b'\xef\xbb\xbf{"a": 1, "b": 2}\r\n\r\n{"a": 3}\r\n{rotta\r\n{"a": 5}\r\n')
    q.write_bytes(b'\xef\xbb\xbf{"a": 1, "b": 9}\r\n\r\n{"a": 4}\r\n{"a": 5}')
    d = audit.compare_jsonl(str(p), str(q), np.array([0, 2, 3]))
    assert d.cells == [(0, "b"), (2, None)] and (d.deleted, d.same_rows) == (1, 1)


# ---- finestra e report

@pytest.fixture
def opened(win, tmp_path, monkeypatch):                               # noqa: F811
    rows = [[U("uno"), A("due")], [U(f"scrivi a {MAIL}"), A("ok")], [U("tre"), {"role": "assistente", "content": "x"}], [U("uno"), A("due")],
            [U("q"), A("")], [U("q2"), A("")], [U(f"uso {TOKEN}"), A("ok")]]
    p = str(tmp_path / "chat.parquet")
    pq.write_table(pa.table({"id": list(range(1, 8)), "messages": rows, "nota": [None, "", "z", None, f"tel {PHONE}", "w", None]}), p)
    win.open_path(p, ask=False)
    monkeypatch.setattr(ui.QDesktopServices, "openUrl", lambda *_: True)
    monkeypatch.setattr(ui.ConversationDialog, "exec", lambda d: d.accept() or d.result())
    monkeypatch.setattr(ui.CellDialog, "exec", lambda d: d.accept() or d.result())
    return win


def numbers(w):
    return [int(x.text()) for x in w.issues.tiles.numbers]


def choose(w, row, kind):
    n = next(n for n, i in enumerate(w.issues.model.items) if (i.row_id, i.kind) == (row, kind))
    w.issues._select(n)


def make(w, tmp_path, monkeypatch, name="r.json"):
    out = str(tmp_path / name)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (out, ""))
    w.a_report.trigger()
    return open(out, encoding="utf-8").read()


def test_counts_and_report(opened, tmp_path, monkeypatch):
    w = opened
    assert not w.a_report.isEnabled()
    w.a_audit.trigger()
    assert numbers(w) == [7, 0, 0, 0, 7] and w.a_report.isEnabled()
    for row, kind in ((1, "personal"), (2, "roles"), (4, "personal"), (6, "secret")):
        choose(w, row, kind)
        w.issues.b_fix.click()
    assert numbers(w) == [7, 4, 0, 0, 3] and not w.a_report.isEnabled() and "salva" in w.a_report.toolTip()
    choose(w, 3, "duplicate")
    assert not w.a_fix.isEnabled() and w.a_del_issue.isEnabled()
    w.a_del_issue.trigger()
    choose(w, 4, "empty")
    w.a_ignore.trigger()
    assert numbers(w) == [7, 4, 1, 1, 1]
    w.undo.undo()
    assert numbers(w) == [7, 4, 0, 1, 2]
    w.undo.redo()
    assert w.save() and w.a_report.isEnabled()
    r = json.loads(make(w, tmp_path, monkeypatch))
    assert r["problems"]["total"] == {"found": 7, "fixed": 4, "deleted": 1, "ignored": 1, "left": 1} and numbers(w) == [7, 4, 1, 1, 1]
    ch = r["changes"]
    assert (ch["rows_before"], ch["rows_after"], ch["cells_changed"], ch["rows_identical"]) == (7, 6, 4, 2)
    assert ch["cells_changed_without_a_problem"] == ch["cells_changed_unexpectedly"] == 0
    assert r["duplicates_ignore_columns"] == ["id"] and r["empty_cells"] == {"nota": 3} and r["not_run"] == ["overlap", "vector"]
    w.undo.undo()                                                     # dopo il report torna la riga doppia
    assert numbers(w) == [7, 4, 0, 1, 2]
    assert [s["rows"] for s in r["solved"] if s["problem"] in ("secret", "personal")] == [None] * 3
    assert {(s["problem"], tuple(s["rows"])) for s in r["solved"] if s["rows"]} == {("unknown_role", (3,)), ("duplicate", (4,))}
    assert r["before"]["sha256"] == audit.sha256(w.path + ".bak") and r["after"]["sha256"] == audit.sha256(w.path)


@pytest.mark.parametrize("lang", list(i18n.LANGUAGES))
def test_the_report_never_shows_the_data(opened, tmp_path, monkeypatch, lang):
    w = opened
    w.a_audit.trigger()
    choose(w, 1, "personal")
    w.issues.b_fix.click()
    assert w.save()
    i18n.set_language(lang)
    try:
        for name in ("r.html", "r.json"):
            text = make(w, tmp_path, monkeypatch, name)
            for piece in ("laura", "posta-inventata", "7700", "143", "ghp_", "+44", "assistente", str(tmp_path), "<script", "http"):
                assert piece not in text.replace(audit.sha256(w.path), "").replace(audit.sha256(w.path + ".bak"), ""), (name, piece)
        assert lang == "it" or not any(x in text for x in ("Trovati", "Riga"))
    finally:
        i18n.set_language("it")


def test_names_are_escaped(win, tmp_path, monkeypatch):               # noqa: F811
    p = str(tmp_path / "a&b.parquet")
    pq.write_table(pa.table({"<b>x</b>": [None, "a", "a"], "k": [1, 2, 2]}), p)
    win.open_path(p, ask=False)
    win.a_audit.trigger()
    win.a_del_issue.trigger()
    assert win.save()
    text = make(win, tmp_path, monkeypatch, "r.html")
    assert "<b>x</b>" not in text and "&lt;b&gt;x&lt;/b&gt;" in text and "a&amp;b.parquet" in text


def test_report_after_two_saves_and_without_backup(opened, tmp_path, monkeypatch):
    w = opened
    w.a_audit.trigger()
    choose(w, 1, "personal")
    w.issues.b_fix.click()
    assert w.save()
    choose(w, 2, "roles")
    w.issues.b_fix.click()
    assert w.save()
    r = json.loads(make(w, tmp_path, monkeypatch))
    assert r["changes"]["cells_changed"] == 2 and r["problems"]["total"]["fixed"] == 2
    os.remove(w.path + ".bak")
    r = json.loads(make(w, tmp_path, monkeypatch))
    assert r["changes"] is None and ".bak" in r["changes_missing"] and r["problems"]["total"]["fixed"] == 2
    os.utime(w.path, (1, 1))
    shown = []
    monkeypatch.setattr(ui.MainWindow, "show_error", lambda self, msg, details="": shown.append(msg))
    os.remove(tmp_path / "r.json")
    w.a_report.trigger()
    assert shown and not (tmp_path / "r.json").exists()


def test_jsonl_report(win, tmp_path, monkeypatch):                    # noqa: F811
    p = tmp_path / "c.jsonl"
    rows = [{"messages": [U("a"), A("b")], "x": 1}, {"messages": [U("a"), A(f"c {MAIL}")], "x": MAIL}, {"messages": [U("a"), A("b")], "x": 1}]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n{rotta\n", encoding="utf-8")
    monkeypatch.setattr(ui.ConversationDialog, "exec", lambda d: d.accept() or d.result())
    win.open_path(str(p), ask=False)
    win.a_audit.trigger()
    assert numbers(win) == [4, 0, 0, 0, 4]
    win.a_fix.trigger()
    choose(win, 2, "duplicate")
    win.a_del_issue.trigger()
    assert win.save()
    r = json.loads(make(win, tmp_path, monkeypatch))
    assert r["changes"]["cells_changed"] == 1 and r["changes"]["rows_deleted"] == 1 and r["changes"]["rows_identical"] == 2
    assert r["problems"]["total"] == {"found": 4, "fixed": 1, "deleted": 1, "ignored": 0, "left": 2}


def test_column_of_emails_is_listed_once_but_counted_all(win, tmp_path, monkeypatch):    # noqa: F811
    p = str(tmp_path / "persone.parquet")
    pq.write_table(pa.table({"n": list(range(50)), "email": [f"anna{i}.verdi@posta-prova.it" for i in range(50)]}), p)
    win.open_path(p, ask=False)
    win.a_audit.trigger()
    assert numbers(win) == [50, 0, 0, 0, 50] and len(win.issues.model.items) == 1 and not win.a_compare.isEnabled()
    win.a_ignore.trigger()
    assert numbers(win) == [50, 0, 0, 50, 0]
    win.a_audit.trigger()
    col = next(i for i, c in enumerate(win.store.columns) if c.name == "email")
    win.rename = win.model.push(core.ColumnRename(win.store, win.store.columns[col].key, "posta"), "x")
    assert numbers(win) == [50, 0, 0, 0, 50]
    win.model.push(core.ColumnRemove(win.store, win.store.columns[col].key), "x")
    assert numbers(win) == [50, 0, 50, 0, 0]
    win.undo.undo()
    assert numbers(win) == [50, 0, 0, 0, 50]


def test_the_list_filters_by_check(opened):
    w = opened
    w.a_audit.trigger()
    row = next(r for r in range(w.issues.kinds.rowCount()) if w.issues.kinds.item(r, 0).text() == "Dato personale")
    w.issues.kinds.setCurrentCell(row, 0)
    assert {i.kind for i in w.issues.model.items} == {"personal"} and w.issues.kind() == "personal"


def test_an_empty_list_of_calls_is_readable():
    assert [v for _, v in chatcheck._text_calls("<tool_call>[]</tool_call><tool_call>[1</tool_call>")] == [[], None]


@pytest.mark.parametrize("lang", ("it", "en", "es", "ru"))
def test_the_list_of_checks_has_room_for_its_texts(app, lang):
    """Windows 11 disegna le celle con margini che lo stile non dichiara: servono almeno 24 pixel oltre al testo."""
    i18n.set_language(lang)
    try:
        w = ui.MainWindow()
        w.resize(1440, 810)
        w.show()
        kinds, texts = w.issues.kinds, {0: [chatcheck.kind_label(k) for k in audit.KINDS], 1: [i18n.tr("non eseguito")], 2: []}
        for c in range(3):
            texts[c].append(kinds.horizontalHeaderItem(c).text())
            need = max(map(kinds.fontMetrics().horizontalAdvance, texts[c])) + 24
            room = kinds.columnWidth(c) if c else kinds.width() - kinds.columnWidth(1) - kinds.columnWidth(2) - kinds.verticalScrollBar().sizeHint().width()
            assert room >= need, (lang, c, room, need)
        w.close()
    finally:
        i18n.set_language("it")
