"""Protezione dei dati: modifiche esterne, tabelle, .bak, chiave, recupero."""
import json
import os
import subprocess
import sys
import textwrap

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from pqedit import core, safety, ui  # noqa: E402
from pqedit.core import CellsChange, ColumnReplace, DataStore, EditorError, RowsInsert, parse_value  # noqa: E402
from tests.test_core import colk, sample_table  # noqa: E402
from tests.test_ui import app, disp, col, select, win  # noqa: E402,F401


def write(path, ids=(1, 2, 3), **meta):
    t = pa.table({"id": pa.array(ids, pa.int64()), "nome": [f"n{i}" for i in ids]})
    if meta:
        t = t.replace_schema_metadata({k.replace("__", "."): v for k, v in meta.items()})
    os.makedirs(os.path.dirname(str(path)), exist_ok=True)
    pq.write_table(t, path)
    return str(path)


def edit(st, row, name, text):
    c = colk(st, name)
    return CellsChange(st, [(row, c.key, parse_value(text, c.type))])


# ------------------------------------------------------------------ modifiche esterne e .bak

def test_external_change_is_never_overwritten_silently(tmp_path):
    p = write(tmp_path / "a.parquet")
    st = DataStore.load(p)
    edit(st, 0, "nome", "mio").apply()
    write(p, ids=(7, 8, 9, 10))
    assert st.changed_on_disk(p)
    with pytest.raises(EditorError, match="altro programma"):
        st.save(p)
    assert pq.read_table(p).num_rows == 4
    st.save(p, overwrite_external=True)
    assert pq.read_table(p)["nome"][0].as_py() == "mio"
    assert pq.read_table(p + ".external.bak").num_rows == 4          # la versione dell'altro programma resta
    assert not st.changed_on_disk(p)
    st.save(p)                                                       # il nostro salvataggio non e' "esterno"


def test_change_during_save_is_caught(tmp_path):
    p = write(tmp_path / "a.parquet")
    st = DataStore.load(p)
    with pytest.raises(EditorError, match="altro programma"):
        st.save(p, progress=lambda *_: write(p, ids=(5, 6)))
    assert pq.read_table(p)["id"].to_pylist() == [5, 6]
    assert not [f for f in os.listdir(tmp_path) if f.endswith(".tmp")]


def test_bak_keeps_the_session_start(tmp_path):
    p = write(tmp_path / "a.parquet")
    st = DataStore.load(p)
    for v in ("uno", "due", "tre"):
        edit(st, 0, "nome", v).apply()
        st.save(p)
    assert pq.read_table(p + ".bak")["nome"][0].as_py() == "n1"
    st = DataStore.load(p)                                            # nuova sessione
    edit(st, 0, "nome", "quattro").apply()
    st.save(p)
    assert pq.read_table(p + ".bak")["nome"][0].as_py() == "tre"


# ------------------------------------------------------------------ tabelle

def test_table_detection(tmp_path):
    d = write(tmp_path / "delta" / "anno=2026" / "p.parquet")
    os.makedirs(tmp_path / "delta" / "_delta_log")
    h = write(tmp_path / "hudi" / "p.parquet")
    os.makedirs(tmp_path / "hudi" / ".hoodie")
    i = write(tmp_path / "ice" / "data" / "p.parquet")
    os.makedirs(tmp_path / "ice" / "metadata")
    assert DataStore.load(i).read_only is None                        # "metadata" da sola non basta
    (tmp_path / "ice" / "metadata" / "v1.metadata.json").write_text("{}")
    plain = write(tmp_path / "x" / "p.parquet")
    assert [DataStore.load(p).read_only for p in (d, h, i, plain)] == ["Delta", "Hudi", "Iceberg", None]
    ck = write(tmp_path / "delta" / "_delta_log" / "c.checkpoint.parquet")
    assert DataStore.load(ck).read_only == "Delta"
    alone = write(tmp_path / "y" / "p.parquet", iceberg__schema="{}")
    assert DataStore.load(alone).read_only == "Iceberg"
    st = DataStore.load(plain)
    with pytest.raises(EditorError, match="Delta"):                   # nemmeno un file estraneo dentro la tabella
        st.save(str(tmp_path / "delta" / "nuovo.parquet"))
    st = DataStore.load(alone)
    with pytest.raises(EditorError):
        st.save(str(tmp_path / "z.parquet"))
    st.detach()
    st.save(str(tmp_path / "z.parquet"))
    assert b"iceberg.schema" not in (pq.read_schema(tmp_path / "z.parquet").metadata or {})


# ------------------------------------------------------------------ chiave

def test_key_problems(tmp_path):
    st = DataStore.load(write(tmp_path / "a.parquet"))
    st.key_col = colk(st, "id").key
    assert not st.key_problems()
    ch = edit(st, 0, "id", "2")
    assert core.touches(ch, st.key_col) and not core.touches(edit(st, 0, "nome", "x"), st.key_col)
    ch.apply()
    assert "righe 1, 2" in st.key_problems()[0]
    with pytest.raises(EditorError, match="ripetuto 2 volte"):
        st.save(str(tmp_path / "b.parquet"))
    ch.revert()
    RowsInsert(st, st.allocate_row_ids(1), 0).apply()
    assert not st.key_problems()                                      # riga nuova: si puo' compilare dopo
    with pytest.raises(EditorError, match="NULL"):
        st.save(str(tmp_path / "b.parquet"))
    core.duplicate_rows(st, st.rows[:1].copy()).apply()
    assert not st.key_problems()                                      # la chiave non viene duplicata


def test_key_follows_type_change(tmp_path):
    st = DataStore.load(write(tmp_path / "a.parquet"))
    c = colk(st, "id")
    st.key_col = c.key
    ch = ColumnReplace(st, c.key, st.cast_column(c, pa.string()))
    ch.apply()
    assert st.key_column().type == pa.string()
    ch.revert()
    assert st.key_column() is c


def test_key_in_window(win):                                          # noqa: F811
    ci, m = col(win, "id"), win.model
    win.toggle_key(col(win, "nome"))                                  # contiene un NULL
    assert win.store.key_col is None and "non può essere" in win.errors[-1]
    win.toggle_key(ci)
    assert win.store.key_col == win.store.columns[ci].key and "🔑" in m.headerData(ci, ui.Qt.Orientation.Horizontal)
    assert not m.setData(m.index(0, ci), "3") and disp(win, 0, "id") == "0" and win.undo.isClean()
    assert m.setData(m.index(0, ci), "300") and disp(win, 0, "id") == "300"
    win.undo.undo()
    select(win, 0, ci, 2, ci)
    ui.QGuiApplication.clipboard().setText("9\n10\n11\n")             # 9 esiste gia'
    win.paste()
    assert disp(win, 0, "id") == "0" and win.undo.isClean()
    select(win, 0, 0, 0, 0)
    win.duplicate_rows()
    assert disp(win, 1, "id") == "NULL"
    win.undo.undo()
    path = win.path
    win.open_path(path, ask=False)
    assert win.store.key_column().name == "id"                        # ricordata alla riapertura


# ------------------------------------------------------------------ finestra: sola lettura ed esterne

def test_read_only_window(win, tmp_path, monkeypatch):                # noqa: F811
    p = write(tmp_path / "delta" / "p.parquet")
    os.makedirs(tmp_path / "delta" / "_delta_log")
    win.open_path(p, ask=False)
    m = win.model
    assert win.banner.isVisible() and "Delta" in win.banner_text.text()
    assert not m.flags(m.index(0, 0)) & ui.Qt.ItemFlag.ItemIsEditable
    win.delete_rows()
    win.insert_rows(False)
    assert m.rowCount() == 3 and win.undo.isClean()
    win.edit_copy()
    assert not win.banner.isVisible() and win.path is None and win.is_dirty()
    assert m.setData(m.index(0, 1), "ok")
    out = str(tmp_path / "copia.parquet")
    monkeypatch.setattr(ui.QFileDialog, "getSaveFileName", lambda *a, **k: (out, ""))
    assert win.save() and pq.read_table(out)["nome"][0].as_py() == "ok"
    assert pq.read_table(p)["nome"][0].as_py() == "n1" and win.path == out


def test_external_change_dialog(win, tmp_path, monkeypatch):          # noqa: F811
    m, path = win.model, win.path
    m.setData(m.index(0, col(win, "nome")), "mio")
    write(path)
    answers = []
    monkeypatch.setattr(ui.MainWindow, "_ask", lambda self, *a, **k: answers.pop(0))
    answers.append(-1)
    assert not win.save() and pq.read_table(path).num_rows == 3 and win.is_dirty()
    other = str(tmp_path / "altro.parquet")
    monkeypatch.setattr(ui.QFileDialog, "getSaveFileName", lambda *a, **k: (other, ""))
    answers.append(0)
    assert win.save() and win.path == other and pq.read_table(path).num_rows == 3
    m.setData(m.index(1, col(win, "nome")), "ancora")
    write(other)
    answers.append(1)
    assert win.save() and pq.read_table(other).num_rows == 10


def test_reload_when_clean(win):                                      # noqa: F811
    write(win.path)
    win.check_external()                                              # la domanda finta risponde Si'
    assert win.model.rowCount() == 3


# ------------------------------------------------------------------ recupero

CRASH = """
import os, sys
sys.path.insert(0, {root!r})
from PySide6.QtWidgets import QApplication
from pqedit import ui
app = QApplication([])
ui.MainWindow.SETTINGS = ("ParquetEditorTest", "ParquetEditorTest")
ui.MainWindow.RECOVERY_DIR = {rec!r}
w = ui.MainWindow()
w.open_path({path!r}, ask=False)
m = w.model
i = [c.name for c in w.store.columns].index("nome")
m.setData(m.index(0, i), "non salvato")
w.toggle_key(0)
w.view.selectRow(3)
w.insert_rows(False)
w.autosave()
w.recovery.wait()
assert not w.recovery.error, w.recovery.error
os.kill(os.getpid(), 9)        # terminazione forzata: su Windows os._exit scarica le DLL e puo' fallire
"""


def test_recovery_after_a_real_crash(app, tmp_path, monkeypatch):     # noqa: F811
    t = sample_table()
    t = t.cast(t.schema.set(0, pa.field("id", pa.int64(), nullable=False)))
    p, rec = str(tmp_path / "dati.parquet"), str(tmp_path / "rec")
    pq.write_table(t, p, compression="zstd")
    r = subprocess.run([sys.executable, "-c", textwrap.dedent(CRASH.format(root=ROOT, rec=rec, path=p))],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode in (9, -9), r.stderr       # Windows, Linux
    assert pq.read_table(p)["nome"][0].as_py() == "Nome 0"
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "ParquetEditorTest"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", rec)
    asked = []
    monkeypatch.setattr(ui.MainWindow, "_ask", lambda self, text, *a, **k: asked.append(text) or 0)
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Discard)
    w = ui.MainWindow()
    w.offer_recovery()
    assert "dati.parquet" in asked[0] and w.path == p and w.is_dirty()
    st = w.store
    assert w.model.rowCount() == 11 and disp(w, 0, "nome") == "non salvato"
    assert not st.columns[0].nullable and st.key_column().name == "id"
    assert str(st.output_schema().field("cat").type) == str(t.schema.field("cat").type)
    assert st.schema_metadata == (t.schema.metadata or {}) and st.info.main_codec == "zstd"
    other = ui.MainWindow()
    assert other.recovery.orphans() == []                             # la copia e' di una finestra aperta
    assert w.model.setData(w.model.index(4, 0), "999")
    assert w._save_to(p)
    back = pq.read_table(p)
    assert back.num_rows == 11 and back["nome"][0].as_py() == "non salvato" and back["ts_ns"][0] == t["ts_ns"][0]
    assert not [f for f in os.listdir(rec) if f.endswith((".parquet", ".json", ".tmp"))]
    w.settings.clear()
    for x in (w, other):
        x.close()


def test_recovery_warns_if_the_original_changed(app, tmp_path):       # noqa: F811
    from pqedit.recovery import Recovery
    p = write(tmp_path / "a.parquet")
    st = DataStore.load(p)
    edit(st, 0, "nome", "x").apply()
    r = Recovery(str(tmp_path / "rec"))
    r.snapshot(st, p, None)
    r.wait()
    r.lock.unlock()                                                   # come se il processo fosse morto
    write(p, ids=(4, 5))
    fresh = Recovery(str(tmp_path / "rec"))
    (o,) = fresh.orphans()
    back = fresh.load(o)
    assert back.changed_on_disk(p)
    with pytest.raises(EditorError):
        back.save(p)
    fresh.discard(o)
    assert fresh.orphans() == []


def test_autosave_only_when_needed_and_cleared(win, tmp_path):        # noqa: F811
    rec = tmp_path / "rec"

    def files():
        return sorted(f.suffix for f in rec.glob("*") if f.suffix != ".lock") if rec.exists() else []
    win.autosave()
    assert files() == []
    win.model.setData(win.model.index(0, col(win, "nome")), "a")
    win.autosave()
    win.recovery.wait()
    assert files() == [".json", ".parquet"]
    before = os.stat(next(rec.glob("*.parquet"))).st_mtime_ns
    win._snap_after = 0
    win.autosave()
    assert not win.recovery.busy() and os.stat(next(rec.glob("*.parquet"))).st_mtime_ns == before
    win.undo.undo()
    win.autosave()                                                    # niente da salvare: copia eliminata
    assert files() == []
    win.model.setData(win.model.index(0, col(win, "nome")), "b")
    win.a_recovery.setChecked(False)
    win._toggle_recovery(False)
    win.autosave()
    assert files() == []


def test_stamp_and_same_path(tmp_path):
    p = write(tmp_path / "a.parquet")
    assert safety.stamp(p) == safety.stamp(p) and safety.stamp(p + "x") is None
    assert safety.same_path(p, os.path.join(str(tmp_path), ".", "a.parquet"))
    assert json.dumps(safety.stamp(p)) and np.asarray(safety.stamp(p)).shape == (2,)
