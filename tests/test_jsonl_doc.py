"""JSONL aperto come documento: Salva riscrive lo stesso file, righe non valide, recupero."""
import json
import os
import random
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtWidgets import QDialog  # noqa: E402

from pqedit import chatcheck, chatui, core, jsonl, quality, recovery, ui  # noqa: E402
from tests.test_ui import app, win  # noqa: E402,F401

OK1 = '{"messages":[{"role":"user","content":"è","name":"A"},{"role":"assistant","content":"r"}],"n":1.50,"m":1}'
BAD = '{"messages": [{"role": "user", "content": "rotta"}, {"role": "assistant", "content": "x"}], "n": 7'
OK2 = '  {"n": 2, "messages": [{"content": "q", "role": "user", "name": null}, {"role": "assistente", "content": "\\u00e8"}], "m": "a"} '
OK3 = '{"messages": [], "n": NaN, "m": {"k": null}}'
RAW = b"\xef\xbb\xbf\r\n" + "\r\n".join([OK1, BAD, "", OK2, OK3]).encode()         # BOM, CRLF, righe vuote, niente a capo finale


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_bytes(RAW)
    return str(p)


def read(p):
    with open(p, "rb") as f:
        return f.read()


def col(st, name):
    return next(c for c in st.columns if c.name == name)


def put(st, row, name, text):
    c = col(st, name)
    ch = core.CellsChange(st, [(row, c.key, core.parse_value(text, c.type, c.nullable))])
    ch.apply()
    return ch


def test_untouched_file_is_written_back_byte_for_byte(path):
    st, rep = jsonl.load(path)
    assert rep.rows == 4 and list(st.broken_rows()) == [1] and st.file == path and rep.skipped == 0
    jsonl.save(st, path)
    assert read(path) == RAW and read(path + ".bak") == RAW and not st.changed_on_disk()


def test_one_edit_changes_one_value(path):
    st, _ = jsonl.load(path)
    ch = put(st, 0, "n", "3")
    jsonl.save(st, path)
    assert read(path) == RAW.replace(b"1.50", b"3.0") and read(path + ".bak") == RAW
    ch.revert()
    jsonl.save(st, path)
    assert read(path) == RAW and read(path + ".bak") == RAW


def test_rows_added_moved_deleted_and_copied(path):
    st, _ = jsonl.load(path)
    core.duplicate_rows(st, np.array([0, 1])).apply()                 # anche la copia di una riga non valida resta com'e'
    put(st, 4, "m", "")
    core.RowsDelete(st, [2]).apply()
    ids = st.allocate_row_ids(1)
    core.RowsInsert(st, ids, None).apply()
    jsonl.save(st, path)
    out = read(path)[3:].decode().split("\r\n")
    assert out == ["", OK1, BAD, OK1.replace('"m":1', '"m":""'), BAD, "", OK3, '{"messages": null, "n": null, "m": null}', ""]


def test_bulk_edit_and_type_change_keep_the_rest(tmp_path, monkeypatch):
    raw = ['{"a": [{"x": 1, "y": null}, {"x": 2}], "b": 1, "c": 1e3}', '{"b": 2, "a": [{"x": 3}]}']
    p = tmp_path / "s.jsonl"
    p.write_text("\n".join(raw) + "\n", encoding="utf-8", newline="")
    st, _ = jsonl.load(str(p))
    monkeypatch.setattr(core, "BULK_THRESHOLD", 0)
    a = col(st, "a")
    st.set_values(a, [1], core.parse_value('[{"x": 9}]', a.type, True)).apply()         # sostituisce la colonna intera
    b = col(st, "b")
    core.ColumnReplace(st, b.key, st.cast_column(b, pa.string())).apply()
    jsonl.save(st, str(p))
    assert p.read_text(encoding="utf-8").splitlines() == [raw[0].replace('"b": 1', '"b": "1"'), '{"b": "2", "a": [{"x": 9}]}']


def test_external_change_and_read_only(path, tmp_path):
    st, _ = jsonl.load(path)
    with open(path, "ab") as f:
        f.write(b"\r\n{}")
    assert st.changed_on_disk(path)
    with pytest.raises(core.EditorError):
        jsonl.save(st, path)
    assert read(path) == RAW + b"\r\n{}"
    jsonl.save(st, path, overwrite_external=True)
    assert read(path) == RAW and read(path + ".external.bak") == RAW + b"\r\n{}"
    (tmp_path / "t" / "_delta_log").mkdir(parents=True)
    log = tmp_path / "t" / "_delta_log" / "0.json"
    log.write_text('{"a": 1}\n')
    st, _ = jsonl.load(str(log))
    assert st.read_only == "Delta"
    with pytest.raises(core.EditorError):
        jsonl.save(st, str(log))


# ------------------------------------------------------------------ righe non valide

def test_repair_of_a_line(path):
    st, _ = jsonl.load(path)
    with pytest.raises(core.EditorError):
        jsonl.repair(st, 1, BAD)
    with pytest.raises(core.EditorError):
        jsonl.repair(st, 1, "[1]")
    ch = jsonl.repair(st, 1, BAD + "\n}")
    ch.apply()
    assert not len(st.broken_rows()) and core.edit_text(st.cell(1, col(st, "n"))) in ("7", "7.0")
    assert json.loads(core.edit_text(st.cell(1, col(st, "messages"))))[0]["content"] == "rotta"
    jsonl.save(st, path)
    fixed = RAW.replace(BAD.encode(), BAD.encode() + b" }")
    assert read(path) == fixed
    put(st, 1, "n", "8")
    jsonl.save(st, path)
    assert read(path) == fixed.replace(b'"n": 7', b'"n": 8.0')
    core.CellsChange(st, [(1, col(st, "n").key, None)]).apply()
    ch.revert()
    jsonl.save(st, path)
    assert read(path) == RAW and list(st.broken_rows()) == [1]


def test_cell_emptied_after_a_repair_is_saved(path, tmp_path):
    st, _ = jsonl.load(path)
    jsonl.repair(st, 1, BAD + "}").apply()
    core.CellsChange(st, [(1, col(st, "n").key, pa.nulls(1, col(st, "n").type))]).apply()
    want = RAW.replace(BAD.encode(), BAD.replace('"n": 7', '"n": null').encode() + b"}")
    new = recovered(st, path, tmp_path)
    for doc in (st, new):
        jsonl.save(doc, str(tmp_path / "o.jsonl"))
        assert read(tmp_path / "o.jsonl") == want


def test_repair_with_new_fields_and_wider_types(path):
    st, _ = jsonl.load(path)
    before = [c.name for c in st.columns]
    ch = jsonl.repair(st, 1, '{"messages": [{"role": "tool", "content": "x", "tool_call_id": "7"}], "n": 1, "peso": {"kg": 2}, " n ": 1}')
    ch.apply()
    assert [c.name for c in st.columns] == before + ["peso", "n_2"]
    assert json.loads(core.edit_text(st.cell(1, col(st, "messages"))))[0]["tool_call_id"] == "7"
    jsonl.save(st, path)
    want = RAW.replace(BAD.encode(), ch.raw.rstrip(b"\r\n"))
    assert read(path) == want
    put(st, 0, "peso", '{"kg": 5}')
    jsonl.save(st, path)
    assert read(path) == want.replace(b'"m":1}', b'"m":1, "peso": {"kg": 5}}')
    core.CellsChange(st, [(0, col(st, "peso").key, None)]).apply()
    ch.revert()
    assert [c.name for c in st.columns] == before
    jsonl.save(st, path)
    assert read(path) == RAW


def test_broken_lines_are_reported_but_never_exported_as_values(path, tmp_path):
    st, _ = jsonl.load(path)
    found = chatcheck.Checker(st).run()
    assert found[1, jsonl.LINE][0].code == "not_json" and [k for k in found if k[0] == 1] == [(1, jsonl.LINE)]
    assert quality.analyze(st).rows == 3
    with pytest.raises(core.EditorError):
        st.save(str(tmp_path / "o.parquet"))
    assert not os.path.exists(tmp_path / "o.parquet")


def test_comparison_file_may_have_broken_lines(path):
    st, _ = jsonl.load(path)
    found = chatcheck.Checker(st, chatcheck.Reference.load(path)).run()
    assert [i.detail for i in found[0, col(st, "messages").key] if i.kind == "overlap"] == ["Conversazione identica alla riga 2 di «s.jsonl»"]
    assert [i.kind for i in found[1, jsonl.LINE]] == ["format"]


def test_every_json_error_is_explained_in_italian():
    texts = ['{"a": 1', '{"a" 1}', '{a:1}', '{"a": "x', '{"a": }', '{"a":1} x', r'["\q"]', r'["\u12"]', '["a\tb"]', '{"a":1,}', '[1,]', '']
    for t in texts:
        with pytest.raises(ValueError) as e:
            json.loads(t)
        assert core.json_reason(e.value.msg) != e.value.msg, e.value.msg
    assert core.json_error(ValueError("x")) == "x"


def test_line_numbers_count_empty_lines(path):
    st, _ = jsonl.load(path)
    assert [st.source.number(r) for r in range(4)] == [2, 3, 5, 6]
    m = chatcheck.Reference.load(path).match(json.loads(OK2)["messages"])
    assert m[0] == "Conversazione identica alla riga 5 di «s.jsonl»"


def test_file_without_any_valid_line_is_refused(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_text("uno\ndue\n")
    with pytest.raises(core.EditorError):
        jsonl.load(str(p))


# ------------------------------------------------------------------ recupero

def recovered(st, path, tmp_path):
    r = recovery.Recovery(str(tmp_path / "rec"))
    r.snapshot(st, path, None)
    r.wait()
    assert r.error is None
    r.lock.unlock()
    o, = recovery.Recovery(str(tmp_path / "rec")).orphans()
    return recovery.Recovery(str(tmp_path / "rec")).load(o)


def test_recovery_keeps_the_original_lines(path, tmp_path):
    st, _ = jsonl.load(path)
    put(st, 0, "m", "nuovo")
    core.RowsDelete(st, [2]).apply()
    core.RowsInsert(st, st.allocate_row_ids(1), None).apply()
    new = recovered(st, path, tmp_path)
    assert new.file == path and list(new.broken_rows()) == [1] and not new.changed_on_disk()
    a, b = str(tmp_path / "a.jsonl"), str(tmp_path / "b.jsonl")
    put(new, 0, "n", "4")
    put(st, 0, "n", "4")
    jsonl.save(st, a)
    jsonl.save(new, b)
    assert read(a) == read(b) and b'"m":"nuovo"' in read(b) and OK3.encode() in read(b)
    jsonl.repair(new, 1, BAD + "}").apply()
    jsonl.save(new, b)
    assert BAD.encode() + b"}\r\n" in read(b)


# ------------------------------------------------------------------ molte modifiche a caso

def random_object(rnd):
    o = {}
    if rnd.random() < .9:
        o["messages"] = [{k: rnd.choice(["è", "a\nb", "", None, "x\u2028y"]) for k in ("role", "content", "name") if rnd.random() < .8}
                         for _ in range(rnd.randrange(3))]
    for k in ("n", "t", "misto"):
        if rnd.random() < .8:
            o[k] = {"n": rnd.choice([1, 2.5, None, float("nan")]), "t": rnd.choice(["1", "null", "", None]),
                    "misto": rnd.choice([1, "1", [1, "a"], {"z": None}, None, True, "[1]"])}[k]
    keys = list(o)
    rnd.shuffle(keys)
    return {k: o[k] for k in keys}


@pytest.mark.parametrize("seed", range(60))
def test_random_edits_touch_only_their_cells(tmp_path, seed):
    """Dopo modifiche a caso ogni altra riga resta uguale byte per byte; annullando tutto torna il file di partenza."""
    rnd = random.Random(seed)
    lines = []
    for _ in range(rnd.randrange(2, 25)):
        x = rnd.random()
        lines.append(b"" if x < .1 else b'{"rotta": ' if x < .2 else json.dumps(
            random_object(rnd), ensure_ascii=rnd.random() < .5, separators=rnd.choice([None, (",", ":")])).encode())
    lines.append(b'{"messages": [{"role": "user", "content": "q", "name": "z"}], "n": 1.5, "t": "k", "misto": 1}')
    raw = rnd.choice([b"\n", b"\r\n"]).join(lines) + rnd.choice([b"", b"\n"])
    p = str(tmp_path / "r.jsonl")
    with open(p, "wb") as f:
        f.write(raw)
    st, _ = jsonl.load(p)
    done, touched = [], set()
    for _ in range(rnd.randrange(1, 6)):
        rid, c = int(rnd.choice(st.valid_rows())), rnd.choice(st.columns)
        value = rnd.choice([None, *(st.cell(int(r), c).to_pylist()[0] for r in st.valid_rows()[:5])])
        ch = core.CellsChange(st, [(rid, c.key, pa.array([value], c.type))])
        ch.apply()
        done.append(ch)
        touched.add(rid)
    jsonl.save(st, p)
    now = read(p).splitlines()
    assert len(now) == len(raw.splitlines())
    rows = [i for i, b in enumerate(raw.splitlines()) if b.strip()]
    for rid, i in enumerate(rows):
        if rid not in touched:
            assert now[i] == raw.splitlines()[i]
    back, _ = jsonl.load(p)                 # riletto, ogni cella ha il valore che si vedeva
    if [c.name for c in back.columns] == [c.name for c in st.columns]:
        for c, d in zip(st.columns, back.columns):
            if c.type == d.type:
                a, b = (json.dumps(jsonl._bare(s.values(x, s.valid_rows()).to_pylist())) for s, x in ((st, c), (back, d)))
                assert a == b, c.name
    new = recovered(st, p, tmp_path)
    jsonl.save(new, p + "2")
    assert read(p + "2") == read(p)
    for ch in reversed(done):
        ch.revert()
    jsonl.save(st, p)
    assert read(p) == raw


# ------------------------------------------------------------------ finestra

@pytest.fixture
def run(monkeypatch):
    """Risponde alle finestre: run.todo e' una lista di funzioni che ricevono la finestra."""
    class Run:
        todo = []
    monkeypatch.setattr(QDialog, "exec", lambda d: Run.todo.pop(0)(d))
    Run.todo = []
    return Run


def test_open_fix_and_save_in_the_window(win, path, run, monkeypatch):               # noqa: F811
    win.open_path(path)
    assert win.path == path and not win.is_dirty() and win.model.rowCount() == 4
    assert win.notice.isVisibleTo(win) and "Righe non valide" in win.notice.text.text()
    assert win.model.data(win.model.index(1, 0)).startswith("⚠ {") and win.model.data(win.model.index(1, 1)) == ""
    assert win.model.needs_dialog(win.model.index(1, 0))
    win.panel.show_cell(win.store, 1, 1)
    assert win.panel.body.toPlainText() == BAD and "Riga non valida" in win.panel.head.text()
    refused = []
    win.model.errorOccurred.connect(refused.append)
    assert not win.model.setData(win.model.index(1, 1), "5") and refused and win.undo.isClean()
    win.save()
    assert read(path) == RAW
    win.check_chats()
    first = win.issues.current()
    assert first.col_key == jsonl.LINE and win.issues.model.data(win.issues.model.index(0, 1)) == "(riga intera)"

    def fix(d):
        assert isinstance(d, chatui.LineDialog) and "JSON non valido" in d.err.text()
        d.accept()
        assert d.result_text is None                                   # non ancora corretta: la finestra resta
        d.edit.setPlainText(BAD + "}")
        d.accept()
        return d.result()
    run.todo[:] = [fix]
    win.a_fix.trigger()
    assert win.is_dirty() and not len(win.store.broken_rows()) and win.issues.current().ident() != first.ident()
    assert win.save() and not win.is_dirty() and read(path) == RAW.replace(BAD.encode(), BAD.encode() + b"}")
    win.undo.undo()
    assert win.issues.model.items[0].ident() == first.ident() and win.is_dirty()
    win.save()
    assert read(path) == RAW


def test_save_as_parquet_never_loses_lines_silently(win, path, tmp_path, monkeypatch):      # noqa: F811
    answers, out = [], str(tmp_path / "o.parquet")
    monkeypatch.setattr(ui.MainWindow, "_ask", lambda self, *a, **k: answers.pop(0))
    monkeypatch.setattr(ui.QFileDialog, "getSaveFileName", lambda *a, **k: (out, ""))
    win.open_path(path)
    for answer in (-1, 0):
        answers[:] = [answer]
        assert not win.save_as() and not os.path.exists(out) and win.path == path
    assert win.issues.model.items                                                    # 0 = mostra l'elenco
    answers[:] = [1]
    assert win.save_as() and win.path == out and pq.read_metadata(out).num_rows == 3 and read(path) == RAW
    assert win.store.source.path is None and win.save() and read(path) == RAW         # ora Salva scrive il Parquet
    win.undo.undo()
    assert win.model.rowCount() == 4


def test_parquet_is_not_saved_with_a_jsonl_name(win, tmp_path, monkeypatch):         # noqa: F811
    out = str(tmp_path / "o.jsonl")
    monkeypatch.setattr(ui.QFileDialog, "getSaveFileName", lambda *a, **k: (out, ""))
    assert not win.save_as() and not os.path.exists(out)


def test_recovery_in_the_window(win, path, monkeypatch):                             # noqa: F811
    win.open_path(path)
    c = win.store.col_index(col(win.store, "n").key)
    assert win.model.setData(win.model.index(0, c), "3")
    win.autosave()
    win.recovery.wait()
    win.recovery.lock.unlock()
    win.recovery.ident = win.recovery.lock = None               # come se l'app si fosse chiusa di colpo
    win.undo.setClean()
    monkeypatch.setattr(ui.MainWindow, "_ask", lambda self, *a, **k: 0)
    win.offer_recovery()
    assert win.path == path and win.is_dirty() and win.store.file == path
    assert win.save() and read(path) == RAW.replace(b"1.50", b"3.0")


def test_proposed_fix_can_be_removed(win, path, run):                                # noqa: F811
    win.open_path(path)
    win.check_chats()
    it = next(i for i in win.issues.model.items if i.code == "unknown_role")
    seen = []

    def drop(d):
        seen.append(d.msgs[1]["role"])
        d.b_propose.click()
        seen.append((d.msgs[1]["role"], d.at))
        return QDialog.DialogCode.Rejected
    run.todo[:] = [drop]
    win.fix_issue(it)
    assert seen == ["assistant", ("assistente", 1)] and not win.is_dirty()
