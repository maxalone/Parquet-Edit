"""La fascia che propone il controllo quando si apre un file con conversazioni o embedding."""
import json
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from pqedit import chatcheck, core, ui  # noqa: E402

CHAT = [{"role": "user", "content": "a"}, {"role": "user", "content": "b"}]
COLS = {"list": pa.array([CHAT] * 3), "json": pa.array([json.dumps(CHAT)] * 3), "text": pa.array(["a", "b", "c"]),
        "vec": pa.array([[0.5] * 32] * 3, pa.list_(pa.float32())), "fixed": pa.array([[0.5] * 32] * 3, pa.list_(pa.float32(), 32)),
        "short": pa.array([[0.5, 1.0]] * 3), "empty": pa.array([], pa.list_(pa.struct([("role", pa.string()), ("content", pa.string())])))}


@pytest.fixture
def win(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "Offer"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    monkeypatch.setattr(QMessageBox, "exec", lambda *a: pytest.fail("finestra bloccante"))
    w = ui.MainWindow()
    w.settings.clear()
    w.a_offer.setChecked(True)
    w.show()
    yield w
    w.undo.setClean()
    w.close()
    w.settings.clear()
    w.deleteLater()
    app.processEvents()


def load(w, tmp_path, *names):
    p = str(tmp_path / ("_".join(names) + ".parquet"))
    pq.write_table(pa.table({n: COLS[n] for n in names}), p)
    w.open_path(p, ask=False)


@pytest.mark.parametrize("names,chats,vectors", [
    (["list", "text"], 1, 0), (["json"], 1, 0), (["vec"], 0, 1), (["fixed", "text"], 0, 1), (["list", "vec"], 1, 1),
    (["text"], 0, 0), (["short"], 0, 0), (["empty"], 0, 0)])
def test_bar_only_when_needed(win, tmp_path, names, chats, vectors):
    load(win, tmp_path, *names)
    assert chatcheck.looks_like(win.store) == (bool(chats), bool(vectors))
    assert win.notice.isVisible() == bool(chats or vectors)
    text = win.notice.text.text()
    assert not win.notice.isVisible() or ("conversazioni" in text, "embedding" in text) == (bool(chats), bool(vectors))
    assert win.issues.checker is None and not win.issues.isVisible()            # il controllo non parte da solo


def test_check_and_close(win, tmp_path):
    load(win, tmp_path, "list")
    win.notice.b_close.click()
    assert not win.notice.isVisible() and win.issues.checker is None and win.a_offer.isChecked()
    load(win, tmp_path, "list", "vec")
    win.notice.b_check.click()
    assert not win.notice.isVisible() and win.issues.isVisible() and len(win.issues.model.items) == 8     # due per riga, e due righe ripetute
    load(win, tmp_path, "text")
    assert not win.notice.isVisible()


def test_never_again_and_back(win, tmp_path):
    load(win, tmp_path, "list")
    win.notice.b_never.click()
    assert not win.notice.isVisible() and not win.settings.value("offer_check", True, type=bool)
    assert "Avviso all'apertura" in win.statusBar().currentMessage()
    load(win, tmp_path, "json")
    assert not win.notice.isVisible()
    win.a_offer.trigger()
    assert win.notice.isVisible() and win.settings.value("offer_check", False, type=bool)
    win.notice.b_check.click()
    win.a_offer.trigger()
    win.a_offer.trigger()
    assert not win.notice.isVisible()               # gia' controllato: niente da proporre


def test_together_with_the_read_only_bar(win, tmp_path):
    load(win, tmp_path, "list")
    win.banner.show()
    QApplication.processEvents()
    assert win.notice.isVisible() and win.banner.isVisible() and not win.notice.geometry().intersects(win.banner.geometry())


def test_only_a_sample_is_read(monkeypatch):
    n = 50_000
    flat = pa.array(np.ones(n * 16, dtype=np.float32))
    store = core.DataStore.from_table(pa.table({"v": pa.ListArray.from_arrays(pa.array(np.arange(n + 1, dtype=np.int32) * 16), flat)}))
    seen, real = [], core.DataStore.values
    monkeypatch.setattr(core.DataStore, "values", lambda s, c, rows, *a: seen.append(len(rows)) or real(s, c, rows, *a))
    assert chatcheck.looks_like(store) == (False, True) and seen and max(seen) <= chatcheck.SAMPLE
