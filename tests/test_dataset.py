"""JSONL, vettori, pannello di lettura, controllo del dataset."""
import datetime as dt
import decimal
import json
import os
import sys

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pqedit import core, extras, jsonl, quality, ui  # noqa: E402
from pqedit.core import DataStore, EditorError  # noqa: E402
from tests.test_core import colk, sample_table  # noqa: E402
from tests.test_ui import app, col, disp, win  # noqa: E402,F401


def lines(tmp_path, *objs, name="d.jsonl"):
    p = tmp_path / name
    p.write_text("".join((o if isinstance(o, str) else json.dumps(o, ensure_ascii=False)) + "\n" for o in objs), encoding="utf-8")
    return str(p)


# ------------------------------------------------------------------ JSONL: lettura

def test_import_infers_without_reinterpreting(tmp_path):
    p = lines(tmp_path, {"id": 1, "testo": "2024-01-02", "voto": 1, "msg": [{"role": "user", "content": "ciao"}]}, "",
              {"id": 2, "voto": 2.5, "extra": None, "msg": [], "ok": True}, {"id": 3, "testo": "00144", "vuoti": [], "o": {}})
    t, rep = jsonl.import_new(p)
    assert t.column_names == ["id", "testo", "voto", "msg", "extra", "ok", "vuoti", "o"]
    assert t["testo"].to_pylist() == ["2024-01-02", None, "00144"] and t["testo"].type == pa.string()
    assert t["voto"].to_pylist() == [1.0, 2.5, None] and t["ok"].type == pa.bool_()
    assert t["msg"].to_pylist() == [[{"role": "user", "content": "ciao"}], [], None]
    assert rep.as_text == ["o"] and t["o"].to_pylist() == [None, None, "{}"]
    pq.write_table(t, tmp_path / "x.parquet")                         # tutto scrivibile in Parquet


def test_mixed_types_become_json_text(tmp_path):
    big = 2 ** 60 + 1
    p = lines(tmp_path, {"a": 1, "b": True, "c": big, "d": 2 ** 70}, {"a": {"x": 1}, "b": 1, "c": 0.5, "d": 1})
    t, rep = jsonl.import_new(p)
    assert rep.as_text == ["a", "b", "c", "d"] and "a, b, c, d" in rep.notes()[0]
    assert t["a"].to_pylist() == ["1", '{"x": 1}'] and t["b"].to_pylist() == ["true", "1"]
    assert t["c"][0].as_py() == str(big) and t["d"][0].as_py() == str(2 ** 70)       # nessuna cifra persa


def test_invalid_lines(tmp_path):
    p = lines(tmp_path, {"a": 1}, "{rotto", "[1]", {"a": 2})
    with pytest.raises(jsonl.InvalidLines) as e:
        jsonl.import_new(p)
    assert e.value.count == 2 and "riga 2" in str(e.value) and "riga 3" in str(e.value)
    t, rep = jsonl.import_new(p, skip_invalid=True)
    assert t["a"].to_pylist() == [1, 2] and rep.skipped == 2
    with pytest.raises(EditorError):
        jsonl.import_new(lines(tmp_path, "solo testo"))
    (tmp_path / "u16.jsonl").write_bytes('{"a": 1}\n'.encode("utf-16"))
    with pytest.raises(EditorError, match="UTF-16"):
        jsonl.import_new(str(tmp_path / "u16.jsonl"))


def test_json_array_and_bom_and_line_separator(tmp_path):
    p = tmp_path / "a.json"
    p.write_text(json.dumps([{"a": 1}, {"a": 2}], indent=2), encoding="utf-8")
    assert jsonl.import_new(str(p))[0]["a"].to_pylist() == [1, 2]
    p.write_bytes(b"\xef\xbb\xbf" + '{"a": "uno\u2028due"}\n'.encode())
    assert jsonl.import_new(str(p))[0]["a"].to_pylist() == ["uno\u2028due"]


def test_import_into_open_file(tmp_path):
    t = pa.table({"id": pa.array([1], pa.int64()), "giorno": pa.array([None], pa.date32()),
                  "prezzo": pa.array([None], pa.decimal128(10, 2)), "v": pa.array([[1.0]], pa.list_(pa.float32())),
                  "s": pa.array([None], pa.struct([("a", pa.int32())]))})
    st = DataStore.from_table(t)
    p = lines(tmp_path, {"ID": 2, "giorno": "2026-04-03", "prezzo": "9.90", "v": [1, 2.5], "s": {"a": 5}, "altro": 1})
    data, rep = jsonl.import_into(p, st)
    got = {st.col(k).name: v.to_pylist() for k, v in data.items()}
    assert got == {"id": [2], "giorno": [dt.date(2026, 4, 3)], "prezzo": [decimal.Decimal("9.90")], "v": [[1.0, 2.5]],
                   "s": [{"a": 5}]} and rep.ignored == ["altro"]
    for bad in ({"id": 1.5}, {"id": True}, {"giorno": "03/13/2026"}, {"s": {"a": 1, "zz": 2}}, {"v": ["x"]}):
        with pytest.raises(EditorError, match="riga 1"):
            jsonl.import_into(lines(tmp_path, bad), st)
    with pytest.raises(EditorError, match="corrisponde"):
        jsonl.import_into(lines(tmp_path, {"zzz": 1}), st)


# ------------------------------------------------------------------ JSONL: scrittura

def test_export_roundtrip_all_types(tmp_path):
    st = DataStore.from_table(sample_table())
    p = str(tmp_path / "o.jsonl")
    assert jsonl.export(st, p).rows == 10
    objs = [json.loads(x) for x in open(p, encoding="utf-8")]
    assert objs[3]["f64"] is None and objs[1]["f64"] == 1.5 and '"f64": 0.0' in open(p, encoding="utf-8").readline()
    assert objs[0]["u64"] == 2 ** 63 and objs[0]["dec"] == "0.25" and objs[0]["ts_ns"].endswith("123456789")
    assert objs[0]["strutt"] == {"a": 0, "b": ["x", "y"]} and objs[0]["mappa"] == {"k": 0}
    data, rep = jsonl.import_into(p, st)                              # rientra identico, tipo per tipo
    assert not rep.ignored
    for key, arr in data.items():
        c = st.col(key)
        assert arr.equals(st.values(c, st.rows)), c.name


def test_export_vectors_nan_and_view(tmp_path):
    t = pa.table({"e": pa.array([[0.1, 2.0], None, [float("nan")], []], pa.list_(pa.float32())),
                  "f": [1.0, float("inf"), None, 1e300], "t": ["a\nb", 'c"d', "è", ""]})
    st = DataStore.from_table(t)
    p = str(tmp_path / "o.jsonl")
    rep = jsonl.export(st, p)
    objs = [json.loads(x) for x in open(p, encoding="utf-8")]
    assert [o["e"] for o in objs] == [[0.1, 2.0], None, [None], []] and [o["f"] for o in objs] == [1.0, None, None, 1e300]
    assert [o["t"] for o in objs] == ["a\nb", 'c"d', "è", ""] and rep.not_finite == 2
    st.view = st.view[2:]
    assert jsonl.export(st, p).rows == 2


def test_jsonl_in_window(win, tmp_path, monkeypatch):                 # noqa: F811
    answers = []
    monkeypatch.setattr(ui.MainWindow, "_ask", lambda self, *a, **k: answers.pop(0))
    monkeypatch.setattr(ui.QMessageBox, "information", lambda *a, **k: None)
    p = lines(tmp_path, {"id": 50, "nome": "da jsonl"}, "rotta")
    answers[:] = [1, 0]                                               # aggiungi; importa le altre righe
    win.import_jsonl(p)
    assert win.model.rowCount() == 11 and disp(win, 10, "nome") == "da jsonl"
    win.undo.undo()
    assert win.model.rowCount() == 10
    answers[:] = [-1]                                                 # rinuncia
    win.import_jsonl(p)
    assert win.model.rowCount() == 10
    win.open_path(p)                                                  # aprire non chiede niente
    assert win.model.rowCount() == 2 and win.path == p and not win.is_dirty()
    out = str(tmp_path / "e")
    monkeypatch.setattr(ui.QFileDialog, "getSaveFileName", lambda *a, **k: (out, ""))
    win.export_jsonl()
    assert open(out + ".jsonl", encoding="utf-8").read() == open(p, encoding="utf-8").read()


# ------------------------------------------------------------------ vettori

def test_vectors_are_summarized_but_kept_whole(win, tmp_path):        # noqa: F811
    v = np.random.default_rng(0).normal(size=(3, 1536)).astype(np.float32)
    flat = pa.array(v.ravel())
    for typ in (pa.list_(pa.float32()), pa.list_(pa.float32(), 1536), pa.large_list(pa.float32())):
        arr = pa.array([list(r) for r in v] + [None], typ)
        p = str(tmp_path / "v.parquet")
        pq.write_table(pa.table({"emb": arr, "corto": pa.array([[1.0, 2.0]] * 4)}), p)
        win.undo.setClean()
        win.open_path(p, ask=False)
        assert disp(win, 0, "emb") == "vettore · 1.536 valori" and disp(win, 3, "emb") == "NULL"
        assert disp(win, 0, "corto") == "[1.0, 2.0]"
        assert len(json.loads(win.model.text(0, 0))) == 1536
        body, info = extras.render(win.store.cell(0, win.store.columns[0]), 1000)
        assert "1.536" in info and ui.fmt_num(float(np.linalg.norm(v[0].astype(np.float64)))) in body
        assert win.store.find_all("0.1").size == 0                    # la ricerca generale salta gli embedding
    assert len(flat) == 3 * 1536


# ------------------------------------------------------------------ pannello

def test_chat_and_escape():
    chat = [{"role": "user", "content": "<img src='http://x/y.png'>"}, {"role": "assistant", "content": None, "tool_calls": [{"id": 1}]}]
    assert extras.as_chat(chat)[0] == ("user", "<img src='http://x/y.png'>")
    for arr in (pa.array([chat]), pa.array([json.dumps(chat)])):
        body, info = extras.render(arr, 10_000)
        assert "<img" not in body and "&lt;img" in body and "2 messaggi" in info and "tool_calls" in body
    assert extras.as_chat([{"from": "human", "value": "a"}]) == [("human", "a")]
    assert extras.as_chat([{"role": "user", "text": "a"}]) == [("user", "a")]
    assert extras.as_chat([{"role": "user", "content": [{"type": "text", "text": "q"}]}]) == [("user", "q")]
    assert extras.as_chat([1, 2]) is None and extras.as_chat([{"nome": 1}]) is None and extras.as_chat({}) is None
    body, info = extras.render(pa.array(["riga 1\nriga <2>"]), 10_000)
    assert "2 righe" in info and "&lt;2&gt;" in body
    assert "altri 90" in extras.render(pa.array(["x" * 100]), 10)[0]
    assert extras.render(pa.array(["[non json"]), 100)[0].count("[non json") == 1


def test_panel_follows_the_grid(win):                                 # noqa: F811
    win.panel.show()
    win.view.setCurrentIndex(win.model.index(1, col(win, "nome")))
    win.update_panel()
    assert "Nome 1" in win.panel.body.toPlainText() and "nome" in win.panel.head.text()
    win.panel.scope.setCurrentIndex(1)
    text = win.panel.body.toPlainText()
    assert "strutt" in text and "Nome 1" in text and "0x01ff" in text
    win.model.setData(win.model.index(1, col(win, "nome")), "Cambiato")
    win.update_panel()
    assert "Cambiato" in win.panel.body.toPlainText()


# ------------------------------------------------------------------ controllo del dataset

def dataset():
    return DataStore.from_table(pa.table({
        "id": [1, 2, 3, 4, 5, 6], "testo": ["a", "a", " ", None, "a", "bb"],
        "e": pa.array([[1.0, 2.0], [1.0, 2.0], None, None, [1.0, 2.5], []], pa.list_(pa.float32())),
        "s": [{"x": 1}, {"x": 1}, {"x": 2}, {"x": 2}, {"x": 1}, None]}))


def test_analyze():
    st = dataset()
    rep = quality.analyze(st)
    assert rep.rows == 6 and len(rep.extra_ids) == 0 and rep.groups == 0
    keys = [colk(st, n).key for n in ("testo", "e", "s")]
    rep = quality.analyze(st, keys)
    assert rep.duplicate_ids.tolist() == [0, 1] and rep.extra_ids.tolist() == [1] and rep.groups == 1
    t = rep.columns[1]
    assert (t.nulls, t.blanks, t.distinct, t.lengths) == (1, 1, 3, (1, 1, 1, 2)) and t.missing_ids.tolist() == [2, 3]
    assert rep.columns[2].nulls == 2 and rep.columns[2].distinct == 3 and rep.columns[2].lengths[3] == 2
    rep = quality.analyze(st, [keys[0]])
    assert rep.extra_ids.tolist() == [1, 4]
    assert len(quality.analyze(st, []).duplicate_ids) == 0
    st.rows = st.rows[:0]
    assert quality.analyze(st).rows == 0


def test_analyze_every_type_matches_brute_force():
    t = sample_table()
    t = pa.concat_tables([t, t.slice(2, 3)])
    st = DataStore.from_table(t)
    rep = quality.analyze(st)
    assert rep.extra_ids.tolist() == [10, 11, 12] and rep.groups == 3
    for c, r in zip(st.columns, rep.columns):
        texts = core.format_array(st.values(c, st.rows))
        assert r.distinct == len({x for x in texts if x is not None}), c.name


def test_quality_dialog(win, monkeypatch, tmp_path):                  # noqa: F811
    p = str(tmp_path / "q.parquet")
    pq.write_table(dataset().to_table(), p)
    win.open_path(p, ask=False)
    made = []

    def run(self):
        made.append(self)
        self.table.item(0, 0).setCheckState(ui.Qt.CheckState.Unchecked)
        assert self.refresh()
        assert "1" in self.summary.text() and self.b_delete.isEnabled()
        self.table.selectRow(1)
        assert self.b_missing.isEnabled()
        getattr(self, action)()
    monkeypatch.setattr(ui.QualityDialog, "exec", run)
    action = "_show_duplicates"
    win.show_quality()
    assert win.model.rowCount() == 2 and "filtrate" in win.filterbar.count.text()
    action = "_show_missing"
    win.show_quality()
    assert [disp(win, i, "id") for i in range(win.model.rowCount())] == ["3", "4"]
    win.clear_filter()
    action = "_delete"
    win.show_quality()
    assert win.model.rowCount() == 5
    win.undo.undo()
    assert win.model.rowCount() == 6


def test_speed(tmp_path):
    import time
    n = 200_000
    st = DataStore.from_table(pa.table({"id": np.arange(n), "t": [f"testo {i % 50_000}" for i in range(n)]}))
    t0 = time.perf_counter()
    rep = quality.analyze(st, [1])
    p = str(tmp_path / "s.jsonl")
    jsonl.export(st, p)
    jsonl.import_new(p)
    st.key_col = 0
    assert not st.key_problems() and len(rep.extra_ids) == n - 50_000 and time.perf_counter() - t0 < 10


# ------------------------------------------------------------------ JSONL: cambia solo cio' che si modifica

RAW = ['{"messages":[{"role":"user","content":"è","name":"A"},{"role":"assistant","content":"","tool_calls":["x"]}],"n":1.50}',
       '{"n": 2, "messages": [{"content": "q", "role": "user", "name": null}, {"role": "assistant", "content": "r"}], "x": "\\u00e8"}',
       '{"messages": [], "n": null}']


def _imported(tmp_path, raw):
    p = tmp_path / "s.jsonl"
    p.write_bytes(("\n".join(raw) + "\n").encode())
    table, rep = jsonl.import_new(str(p))
    st = DataStore.from_table(table)
    st.source = rep.source
    return st, str(p)


def _edit(st, row, name, text):
    c = next(c for c in st.columns if c.name == name)
    ch = core.CellsChange(st, [(row, c.key, core.parse_value(text, c.type, c.nullable))])
    ch.apply()
    return ch


def _export(st, p):
    jsonl.export(st, p, None, st.source, True)
    return open(p, encoding="utf-8").read().splitlines()


def test_untouched_jsonl_comes_back_identical(tmp_path):
    st, p = _imported(tmp_path, RAW)
    assert _export(st, p) == RAW and open(p + ".bak", encoding="utf-8").read().splitlines() == RAW


def test_only_the_edited_field_changes(tmp_path):
    st, p = _imported(tmp_path, RAW)
    m = json.loads(core.edit_text(st.cell(1, st.columns[0])))
    assert "tool_calls" in m[0]                                       # aggiunto dalla colonna Parquet
    m[1]["content"] = "nuova"
    ch = _edit(st, 1, "messages", json.dumps(m))
    _edit(st, 2, "x", "aggiunto")
    out = _export(st, p)
    assert out[0] == RAW[0] and out[1] == RAW[1].replace('"r"', '"nuova"')
    assert json.loads(out[2]) == {"messages": [], "n": None, "x": "aggiunto"}
    assert open(p + ".bak", encoding="utf-8").read().splitlines() == RAW
    ch.revert()
    assert _export(st, p)[1] == RAW[1]
    assert open(p + ".bak", encoding="utf-8").read().splitlines() == RAW      # resta la versione iniziale


def test_mixed_conversations_are_not_exported_as_text(tmp_path):
    raw = ['{"messages": [{"role": "user", "content": "q"}]}',
           '{"messages": [{"role": "user", "content": [{"type": "text", "text": "q"}]}, {"role": "assistant", "content": ""}]}']
    st, p = _imported(tmp_path, raw)
    assert core.is_string(st.columns[0].type)
    _edit(st, 1, "messages", core.edit_text(st.cell(1, st.columns[0])).replace('"content": ""', '"content": "r"'))
    assert _export(st, p) == [raw[0], raw[1].replace('"content": ""', '"content": "r"')]


def test_jsonl_with_changed_columns_and_rows(tmp_path):
    st, p = _imported(tmp_path, RAW)
    core.ColumnRename(st, 1, "peso").apply()
    core.ColumnRemove(st, 2).apply()
    ids = st.allocate_row_ids(1)
    core.RowsInsert(st, ids, None).apply()
    out = _export(st, p)
    assert '"peso": 1.50' in out[0] and "x" not in json.loads(out[1]) and '"name": null' in out[1]
    assert json.loads(out[2]) == {"messages": [], "peso": None} and json.loads(out[3]) == {"messages": None, "peso": None}


def test_json_array_exports_as_lines(tmp_path):
    p = tmp_path / "a.json"
    p.write_text('[{"a": 1}, {"b": "è"}]', encoding="utf-8")
    table, rep = jsonl.import_new(str(p))
    st = DataStore.from_table(table)
    st.source = rep.source
    assert _export(st, str(tmp_path / "o.jsonl")) == ['{"a": 1}', '{"b": "è"}']
