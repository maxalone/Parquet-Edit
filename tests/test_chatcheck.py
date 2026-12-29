"""Controllo di conversazioni ed embedding, elenco dei problemi e correzione."""
import json
import os
import sys

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pqedit import chatcheck, chatui, core, extras, ui  # noqa: E402
from pqedit.chatcheck import Checker, Reference, check_chat, find_personal, find_secrets  # noqa: E402
from pqedit.core import DataStore, EditorError  # noqa: E402
from tests.test_ui import app, col, win  # noqa: E402,F401


def U(t="ciao"):
    return {"role": "user", "content": t}


def A(t="salve", **k):
    return {"role": "assistant", "content": t, **k}


def call(i="c1", name="meteo", args="{}"):
    return A(None, tool_calls=[{"id": i, "type": "function", "function": {"name": name, "arguments": args}}])


def tool(i="c1", t="sole"):
    return {"role": "tool", "tool_call_id": i, "content": t}


S = {"role": "system", "content": "Sei gentile."}


@pytest.mark.parametrize("chat", [
    [U(), A()], [S, U(), A(), U(), A()], [U(), call(), tool(), A()], [U(), call()], [S, dict(S, role="developer"), U(), A()],
    [U(), A(None, tool_calls=call("a")["tool_calls"] + call("b")["tool_calls"]), tool("b"), tool("a"), A()],
    [U(), call(args={"x": 1}), tool(), A()],
    [U(), A("<tool_call>\n{\"name\": \"x\"}</tool_call>"), {"role": "tool", "content": "ok"}, A()],
    [{"from": "human", "value": "a"}, {"from": "function_call", "value": '{"name": "f", "arguments": {}}'},
     {"from": "observation", "value": "1"}, {"from": "gpt", "value": "b"}],
    [U([{"type": "image", "image": "x"}]), A()], [U([{"type": "text", "text": "q"}]), A()],
    [dict(U(), tool_calls=None, name=None), A(tool_calls=None, function_call=None)],       # campi NULL di Parquet
])
def test_good_conversations_have_no_issues(chat):
    assert check_chat(chat) == []


@pytest.mark.parametrize("chat,want", [
    ([A(), U()], [("roles", 0), ("answer", 1)]),
    ([U(), U(), A()], [("roles", 1)]), ([U(), A(), A()], [("roles", 2)]), ([U(), S, A()], [("roles", 1)]),
    ([U(), {"role": "bot", "content": "x"}], [("roles", 1)]),
    ([U(" \n"), A()], [("empty", 0)]), ([U(), A("")], [("empty", 1)]), ([U(), A(None)], [("empty", 1)]),
    ([U([{"type": "text", "text": ""}]), A()], [("empty", 0)]),
    ([U()], [("answer", 0)]), ([U(), call(), tool()], [("answer", 2)]),
    ([U(), call(), A()], [("tools", 1), ("roles", 2)]),
    ([U(), call(), tool("zz"), A()], [("tools", 1), ("tools", 2)]), ([U(), tool(), A()], [("tools", 1)]),
    ([U(), call(args="{rotto"), tool(), A()], [("tools", 1)]), ([U(), call(name=None), tool(), A()], [("tools", 1)]),
    (None, [("format", None)]), ([], [("format", None)]), ("testo", [("format", None)]), ([1], [("format", None)]),
    ([U(), {"role": None, "content": "x"}, A()], [("format", 1)]),
])
def test_each_problem_is_found_at_its_message(chat, want):
    assert sorted((k, -1 if i is None else i) for k, i, _, _ in check_chat(chat)) == \
        sorted((k, -1 if i is None else i) for k, i in want)


def test_preference_columns():
    assert check_chat([A()], "chosen") == [] and check_chat([U()], "prompt") == []
    assert check_chat([A()], "messages")


def test_secrets_and_personal_data():
    # chiavi finte composte qui, per non lasciare nel sorgente testi che sembrano veri
    body = "aB3dE5gH7jK9mN1pQ4rS6tU8vW0xY2zC5fG8"
    for name, key in (("OpenAI", "sk-proj-" + body), ("Anthropic", "sk-ant-" + body), ("GitHub", "ghp_" + body),
                      ("Hugging Face", "hf_" + body), ("AWS", "AKIA" + "Q7W3E9R1T5Y2U8I4"), ("Google", "AIza" + body[:35])):
        assert find_secrets(f"la chiave è {key}, ok") == [(name, key)]
    assert not find_secrets("sk-YOUR-KEY-HERE-your-key-here-0000 e sk-" + "x" * 40 + " task-force")

    def kinds(t):
        return [k for k, _ in find_personal(t)]
    assert kinds("scrivi a mario.rossi@azienda.it") == ["email"] and not kinds("a@example.com git@github.com:x/y.git")
    assert kinds("CF RSSMRA85T10A562S") == ["cf"] and not kinds("CF RSSMRA85T10A562A")
    assert find_personal("paga su IT60X0542811101000000123456 OGGI") == [("iban", "IT60X0542811101000000123456")]
    assert find_personal("IT60 X054 2811 1010 0000 0123 456 SUBITO") == [("iban", "IT60 X054 2811 1010 0000 0123 456")]
    assert not kinds("IT61X0542811101000000123456")
    assert kinds("carta 4111 1111 1111 1111") == [] and kinds("carta 4539 1488 0343 6467") == ["card"]
    assert kinds("tel 3331234567") == ["phone"] and kinds("333 1234567") == ["phone"] and kinds("+39 02 1234 5678") == ["phone"]
    assert not kinds("3331234567 + 1 = 3331234568; 12/03/2024 10:30; 3.14159265358979; coordinate +45.4642")
    out = check_chat([U("scrivi a mario.rossi@azienda.it"), A("sk-proj-" + body)])
    assert [(k, i) for k, i, _, _ in out] == [("personal", 0), ("secret", 1)]
    assert "mario.rossi" not in out[0][2] and body not in out[1][2] and out[0][3] == "mario.rossi@azienda.it"


def test_columns_and_storage_forms():
    good, bad = [U(), A()], [U(), U()]
    t = pa.table({"id": [1, 2], "m": [good, bad], "j": [json.dumps(good), json.dumps(bad)],
                  "s": [[{"from": "human", "value": "a"}, {"from": "gpt", "value": "b"}]] * 2,
                  "altro": ["[nota] uno", "due"], "ls": [["a"], ["b"]]})
    st = DataStore.from_table(t)
    assert [c.name for c in chatcheck.chat_columns(st)] == ["m", "j", "s"]
    found = Checker(st).run()
    assert set(found) == {(1, 1), (1, 2)}
    assert [i.kind for i in found[1, 1]] == [i.kind for i in found[1, 2]] == ["roles", "answer"]
    st = DataStore.from_table(pa.table({"j": [json.dumps(good)] * 3 + ["[rotto", None, ""]}))
    assert {r: i[0].kind for (r, _), i in Checker(st).run().items()} == {3: "format", 4: "format", 5: "format"}


def test_vectors():
    rng = np.random.default_rng(0)
    ok = [list(map(float, r)) for r in rng.normal(size=(6, 16))]
    vals = ok + [[0.0] * 16, [float("nan")] + [1.0] * 15, [None] + [1.0] * 15, [1.0] * 15, [], None, [float("inf")] * 16]
    for typ in (pa.list_(pa.float32()), pa.large_list(pa.float64())):
        st = DataStore.from_table(pa.table({"e": pa.array(vals, typ), "xy": pa.array([[0.0, 0.0]] * 13, typ),
                                            "serie": pa.array([[0.0] * (20 + i) for i in range(13)], typ)}))
        found = Checker(st).run()
        assert {r: [i.detail.split(":")[0].split(" ")[0] for i in v] for (r, _), v in found.items()} == \
            {6: ["Norma"], 7: ["Valori"], 8: ["Valori"], 9: ["Dimensione"], 10: ["Dimensione"], 12: ["Valori"]}
    fixed = pa.array([ok[0], None, [0.0] * 16, ok[1]], pa.list_(pa.float32(), 16))
    assert list(Checker(DataStore.from_table(pa.table({"e": fixed}))).run()) == [(2, 0)]


def test_reference(tmp_path):
    train = DataStore.from_table(pa.table({"m": [[U("a"), A("b")], [U("c"), A("d")], [U("e"), A("f")]]}))
    p = tmp_path / "test.jsonl"
    p.write_text("\n".join(json.dumps({"conversations": [{"from": "human", "value": q}, {"from": "gpt", "value": r}]})
                           for q, r in (("x", "y"), ("a ", "b"), ("c", "altra"))), encoding="utf-8")
    ref = Reference.load(str(p))
    found = Checker(train, ref).run()
    assert {r: i[0].detail for (r, _), i in found.items()} == {
        0: "Conversazione identica alla riga 2 di «test.jsonl»", 1: "Stessa domanda della riga 3 di «test.jsonl»"}
    pq.write_table(pa.table({"a": [1]}), tmp_path / "x.parquet")
    with pytest.raises(EditorError, match="conversazioni"):
        Reference.load(str(tmp_path / "x.parquet"))


# ------------------------------------------------------------------ finestra

@pytest.fixture
def chats(win, tmp_path):                                             # noqa: F811
    rows = [[U("uno"), A("due")], [U("tre"), A("")], [U("quattro"), U("cinque"), A("sei")], [A("sette")], [U("otto"), A("nove")]]
    p = str(tmp_path / "chat.parquet")
    pq.write_table(pa.table({"id": [1, 2, 3, 4, 5], "messages": rows}), p)
    win.open_path(p, ask=False)
    win.check_chats()
    return win


def listed(w):
    return [(i.row_id, i.kind, i.message) for i in w.issues.model.items]


ALL = [(1, "empty", 1), (2, "roles", 1), (3, "roles", 0)]


def test_click_opens_the_conversation_at_the_message(chats):
    w = chats
    assert w.issues.isVisible() and listed(w) == ALL and "3" in w.issues.summary.text()
    w.issues._select(1)
    assert w.view.currentIndex().row() == 2 and w.panel.isVisible()
    w.update_panel()
    assert "▶ user" in w.panel.body.toPlainText().replace("\u00a0", " ") and "name=\"mark\"" in w.panel.body.toHtml()
    w.issues.step(1)
    assert w.view.currentIndex().row() == 3
    w.show_only([0], "x")
    assert w.model.rowCount() == 1 and w.issues.model.data(w.issues.model.index(0, 0)) == "—"
    w.issues.step(-1)                                                 # la riga era nascosta: il filtro si toglie
    assert w.model.rowCount() == 5 and w.view.currentIndex().row() == 2


def test_fixing_removes_the_issue_and_undo_brings_it_back(chats, monkeypatch):
    w, seen = chats, []

    def fix(dlg):
        seen.append((dlg.at, dlg.err.text()))
        dlg.text.setPlainText("risposta\u00a0vera")
        dlg.accept()
        return dlg.result()
    monkeypatch.setattr(ui.ConversationDialog, "exec", fix)
    w.issues._select(0)
    w.issues.b_fix.click()
    assert seen == [(1, "")] and listed(w) == ALL[1:]
    assert w.store.cell(1, w.store.columns[1])[0].as_py() == [U("tre"), A("risposta\u00a0vera")]
    assert w.view.currentIndex().row() == 2                           # gia' sul problema successivo
    w.undo.undo()
    assert listed(w) == ALL
    w.undo.redo()
    assert listed(w) == ALL[1:]


def test_delete_ignore_and_structural_changes(chats):
    w = chats
    w.issues._select(2)
    w.a_del_issue.trigger()
    assert listed(w) == ALL[:2] and len(w.store.rows) == 4
    w.undo.undo()
    assert listed(w) == ALL
    w.issues._select(0)
    w.issues.ignore()
    assert listed(w) == ALL[1:] and w.issues.tiles.numbers[3].text() == "1"
    w.check_chats()
    assert listed(w) == ALL
    w.view.selectRow(1)
    w.duplicate_rows()                                                # le righe nuove si controllano da sole
    assert [x[1] for x in listed(w)] == ["empty", "empty", "roles", "roles"] and not w.issues.stale
    w.undo.undo()
    assert listed(w) == ALL
    w.delete_column(1)
    assert listed(w) == [] and w.issues.stale and "Controlla tutto" in w.issues.summary.text()
    w.undo.undo()
    assert listed(w) == ALL and not w.issues.stale
    w.open_path(w.path, ask=False)
    assert w.issues.checker is None and not w.issues.isVisible()


def test_read_only_table_cannot_be_fixed(chats):
    w = chats
    w.store.read_only = "Delta"
    w.issues.refresh()
    assert not w.issues.b_fix.isEnabled() and not w.a_del_issue.isEnabled()
    w.fix_issue(w.issues.current())
    assert w.undo.isClean()


def dialog(value, original=None, index=0, typ=pa.string()):
    return chatui.ConversationDialog(None, "", value, original, index, "", lambda t: core.parse_value(t, typ))


def test_dialog_keeps_everything_it_does_not_change(app):              # noqa: F811
    v = [dict(U("a\r\nb\u00a0c\u2028d"), name=None), call(args='{"x": "\u2029"}'), tool(), A("fine")]
    for text in (json.dumps(v), json.dumps(v, ensure_ascii=False, separators=(",", ":")), json.dumps(v, indent=2)):
        d = dialog(json.loads(text), text, 1)
        for i in (0, 2, 3, 1, 0):
            d.list.setCurrentRow(i)
        d.accept()
        assert d.result_arr[0].as_py() == text
    d = dialog(v)
    d.text.appendPlainText("e")
    d.accept()
    assert d.msgs[0] == {"role": "user", "content": "a\r\nb\u00a0c\u2028d\r\ne", "name": None}


def test_dialog_add_move_delete_and_errors(app):                      # noqa: F811
    d = dialog([U(), call(args="{rotto"), tool()], index=1)
    d.rest.setPlainText("{no")
    d.list.setCurrentRow(2)
    assert d.at == 1 and d.list.currentRow() == 1 and "JSON" in d.err.text()
    d.rest.setPlainText(json.dumps({"tool_calls": call()["tool_calls"]}))
    d.list.setCurrentRow(2)
    assert d.at == 2 and not d.err.text()
    d.add()
    assert d.role.currentText() == "assistant"
    d.text.setPlainText("Oggi sole")
    d.accept()
    assert check_chat(d.msgs) == [] and [m["role"] for m in d.msgs] == ["user", "assistant", "tool", "assistant"]
    d.move_by(-1)
    d.remove()
    assert [m["role"] for m in d.msgs] == ["user", "assistant", "tool"]


def test_struct_type_roundtrip(app):                                  # noqa: F811
    arr = pa.array([[U(), call(), tool(), A("")]])
    d = dialog(json.loads(core.edit_text(arr)), core.edit_text(arr), 3, arr.type)
    d.text.setPlainText("sole")
    d.accept()
    assert d.result_arr.type == arr.type
    want = arr[0].as_py()
    want[3]["content"] = "sole"
    assert d.result_arr[0].as_py() == want


def test_cell_dialog_keeps_special_spaces_and_line_ends(app):          # noqa: F811
    c = core.Column(key=0, name="t", type=pa.string())
    text = "a\u00a0b\r\nc\u202fd\u2028e"
    d = ui.CellDialog(None, c, text)
    d.accept()
    assert d.result_arr[0].as_py() == text
    d = ui.CellDialog(None, c, text)
    d.edit.appendPlainText("f")
    d.accept()
    assert d.result_arr[0].as_py() == text + "\r\nf"
    n = core.Column(key=0, name="l", type=pa.list_(pa.string()))
    d = ui.CellDialog(None, n, json.dumps(["a\u00a0b\u2029c"], ensure_ascii=False))
    d.pretty()
    d.accept()
    assert d.result_arr[0].as_py() == ["a\u00a0b\u2029c"]


def test_a_table_without_conversations_is_checked_too(win):           # noqa: F811
    win.check_chats()
    assert win.issues.isVisible() and not win.issues.checker.chats
    assert set(win.issues.skipped()) == {"roles", "empty", "answer", "tools", "vector", "overlap"}


def test_marked_text_is_still_escaped():
    body, _ = extras.render(pa.array([[U("x <img src=a> y"), A()]]), 1000, 0, "<img src=a>")
    assert "<img" not in body and "&lt;img src=a&gt;</span>" in body


def test_speed():
    import time
    n = 20_000
    st = DataStore.from_table(pa.table({"m": [[U("domanda numero uno " * 20), A("risposta " * 40)]] * n}))
    t0 = time.perf_counter()
    assert not Checker(st).run() and time.perf_counter() - t0 < 20
    print(f"{time.perf_counter() - t0:.2f} s")


def test_role_and_text_conversations():
    st = DataStore.from_table(pa.table({"m": [[{"role": "user", "text": "q"}, {"role": "assistant", "text": ""}]]}))
    found = Checker(st).run()
    assert [(i.code, i.message) for v in found.values() for i in v] == [("empty", 1)]


def test_a_problem_of_the_whole_file_is_listed_once(win, tmp_path):   # noqa: F811
    p = str(tmp_path / "many.parquet")
    pq.write_table(pa.table({"m": [[A("ciao"), U(f"q{i}"), A("r")] for i in range(30)] + [[U("q"), A("")], [U("w"), A("")]]}), p)
    win.open_path(p, ask=False)
    win.check_chats()
    panel = win.issues
    codes = [i.code for i in panel.model.items]
    assert codes == ["starts_assistant", "empty", "empty"] and "32" in panel.summary.text()
    assert "30" in panel.help.text.text()
    panel._select(1)
    assert "30" not in panel.help.text.text()
    panel._select(0)
    panel.ignore()                                                    # vale per tutte le 30 righe
    assert [i.code for i in panel.model.items] == ["empty", "empty"]
    win.check_chats()
    assert len(panel.model.items) == 3


def test_an_empty_conversation_starts_with_two_messages(win, tmp_path, monkeypatch):          # noqa: F811
    p = str(tmp_path / "e.parquet")
    rows = [[{"from": "human", "value": "q"}, {"from": "gpt", "value": "r"}], [], None]
    pq.write_table(pa.table({"c": rows}), p)
    win.open_path(p, ask=False)
    win.check_chats()

    def fix(dlg):
        assert [m["from"] for m in dlg.msgs] == ["human", "gpt"]
        dlg.text.setPlainText("domanda")
        dlg.list.setCurrentRow(1)
        dlg.text.setPlainText("risposta")
        dlg.accept()
        return dlg.result()
    monkeypatch.setattr(ui.ConversationDialog, "exec", fix)
    for left in (1, 0):
        win.issues._select(0)
        win.issues.b_fix.click()
        assert len(win.issues.model.items) == left
