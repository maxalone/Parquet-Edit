"""Smoke test della UI in modalita' offscreen (nessun display necessario)."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import Qt, QItemSelection, QItemSelectionModel  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox  # noqa: E402

from pqedit import ui  # noqa: E402
from tests.test_core import sample_table  # noqa: E402

R = Qt.ItemDataRole


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    yield a


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: QMessageBox.StandardButton.Yes)
    shown = []
    monkeypatch.setattr(ui.MainWindow, "show_error", lambda self, msg, details="": shown.append(msg))
    p = tmp_path / "dati.parquet"
    t = sample_table()
    t = t.cast(t.schema.set(0, ui.pa.field("id", ui.pa.int64(), nullable=False)))
    pq.write_table(t, p, compression="zstd")
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "ParquetEditorTest"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    w = ui.MainWindow()
    w.settings.clear()
    w.errors = shown
    w.resize(1300, 700)
    w.show()
    w.activateWindow()
    w.open_path(str(p), ask=False)
    QApplication.processEvents()
    yield w
    w.undo.setClean()
    w.close()


def col(w, name):
    return next(i for i, c in enumerate(w.store.columns) if c.name == name)


def disp(w, r, name):
    return w.model.data(w.model.index(r, col(w, name)), R.DisplayRole)


def editor_of(w):
    eds = [e for e in w.view.viewport().findChildren(QLineEdit) if e.isVisible()]
    assert eds, "nessun editor aperto"
    return eds[-1]


def select(w, r0, c0, r1, c1):
    m = w.model
    w.view.setCurrentIndex(m.index(r0, c0))
    w.view.selectionModel().select(QItemSelection(m.index(r0, c0), m.index(r1, c1)),
                                   QItemSelectionModel.SelectionFlag.ClearAndSelect)


def test_open_and_display(win):
    assert win.model.rowCount() == 10 and win.model.columnCount() == 19
    assert disp(win, 5, "nome") == "NULL"
    assert disp(win, 0, "strutt") == '{"a": 0, "b": ["x", "y"]}'
    assert disp(win, 0, "bin") == "0x00ff"
    assert disp(win, 1, "ts_tz").endswith("+0100")
    assert "dati.parquet" in win.windowTitle() and "*" not in win.windowTitle()


def test_inline_edit_with_keyboard(win):
    idx = win.model.index(2, col(win, "piccolo"))
    win.view.setCurrentIndex(idx)
    win.view.setFocus()
    QTest.keyClick(win.view, Qt.Key.Key_F2)
    editor = editor_of(win)
    editor.selectAll()
    QTest.keyClicks(editor, "300")
    QTest.keyClick(editor, Qt.Key.Key_Return)
    QApplication.processEvents()
    QApplication.processEvents()
    # valore non valido: l'editor si riapre con il testo digitato
    editor = editor_of(win)
    assert editor.text() == "300"
    editor.selectAll()
    QTest.keyClicks(editor, "-7")
    QTest.keyClick(editor, Qt.Key.Key_Return)
    QApplication.processEvents()
    QApplication.processEvents()
    assert disp(win, 2, "piccolo") == "-7"
    assert win.view.currentIndex().row() == 3          # Invio scende di una riga
    assert win.model.data(win.model.index(2, col(win, "piccolo")), R.BackgroundRole) is ui.MOD_BRUSH
    assert win.windowTitle().startswith("dati.parquet *")
    win.undo.undo()
    assert disp(win, 2, "piccolo") == "2"


def test_rows_and_widths(win):
    hh = win.view.horizontalHeader()
    hh.resizeSection(col(win, "nome"), 222)
    select(win, 3, 0, 4, 0)
    win.insert_rows(False)
    assert win.model.rowCount() == 12
    assert disp(win, 5, "id") == "NULL" and disp(win, 5, "nome") == "NULL"
    assert win.model.data(win.model.index(5, 0), R.BackgroundRole) is ui.NEW_BRUSH
    assert hh.sectionSize(col(win, "nome")) == 222
    select(win, 0, 0, 1, 0)
    win.duplicate_rows()
    assert win.model.rowCount() == 14 and disp(win, 2, "strutt") == disp(win, 0, "strutt")
    select(win, 0, 0, 0, 0)
    win.delete_rows()
    assert win.model.rowCount() == 13
    win.undo.undo(); win.undo.undo(); win.undo.undo()
    assert win.model.rowCount() == 10


def test_paste_from_excel_and_null(win):
    QGuiApplication.clipboard().setText("Anna\t31/12/2024\r\nLuca\t\r\n\"riga\ncon a capo\"\t2024-01-01\r\n")
    c = col(win, "nome")
    assert win.store.columns[c + 2].name == "bin"
    nome, giorno = col(win, "nome"), col(win, "giorno")
    # sposto 'giorno' accanto a 'nome' trascinando l'intestazione
    win.view.horizontalHeader().moveSection(giorno, nome + 1)
    assert win.store.columns[nome + 1].name == "giorno"
    select(win, 8, nome, 8, nome)
    win.paste()
    assert win.model.rowCount() == 11                    # una riga aggiunta in fondo
    assert disp(win, 8, "nome") == "Anna" and disp(win, 8, "giorno") == "2024-12-31"
    assert disp(win, 9, "giorno") == "NULL"
    assert disp(win, 10, "nome") == "riga⏎con a capo"
    select(win, 0, col(win, "f64"), 2, col(win, "f64"))
    win.set_null()
    assert disp(win, 1, "f64") == "NULL"
    select(win, 0, col(win, "id"), 0, col(win, "id"))
    win.set_null()                                       # colonna NOT NULL: bloccato
    assert disp(win, 0, "id") == "0"
    # incolla di un valore non valido: annullato con messaggio
    QGuiApplication.clipboard().setText("abc")
    select(win, 0, col(win, "piccolo"), 0, col(win, "piccolo"))
    win.paste()
    assert win.errors and "Incolla annullato" in win.errors[-1]


def test_sort_filter_find_replace(win):
    hh = win.view.horizontalHeader()
    hh.setSortIndicator(col(win, "f64"), Qt.SortOrder.DescendingOrder)
    assert disp(win, 0, "f64") == "13.5" and disp(win, 9, "f64") == "NULL"
    assert "Ordinate per «f64»" in win.filterbar.count.text()
    win.filterbar.set_filter(win.store.columns[col(win, "piccolo")].key, ">=", "5")
    win.apply_filter()
    assert win.model.rowCount() == 5 and "filtrate" in win.filterbar.count.text()
    win.find_dialog.find.setText("nome 7")
    win.view.setCurrentIndex(win.model.index(0, 0))
    win.find_step(+1)
    assert disp(win, win.view.currentIndex().row(), "id") == "7"
    win.find_dialog.find.setText("Nome")
    win.find_dialog.repl.setText("Persona")
    win.replace_all()
    assert "Sostituite 4" in win.find_dialog.status.text()   # la riga 5 ha nome NULL
    win.reset_view()
    assert win.model.rowCount() == 10 and disp(win, 0, "nome") == "Nome 0" and disp(win, 9, "nome") == "Persona 9"


def test_columns_and_save(win, tmp_path):
    st = win.store
    ci = col(win, "piccolo")
    new = st.cast_column(st.columns[ci], ui.pa.string())
    win.model.push(ui.core.ColumnReplace(st, st.columns[ci].key, new), "cast")
    assert "●" in win.model.headerData(ci, Qt.Orientation.Horizontal, R.DisplayRole)
    win.model.push(ui.core.ColumnRename(st, st.columns[col(win, "nome")].key, "nominativo"), "ren")
    win.model.setData(win.model.index(0, col(win, "nominativo")), "Zoe")
    out = str(tmp_path / "salvato.parquet")
    assert win._save_to(out)
    assert "*" not in win.windowTitle()
    t = pq.read_table(out)
    assert t.schema.field("piccolo").type == ui.pa.string()
    assert t.column("nominativo")[0].as_py() == "Zoe"
    assert win.model.data(win.model.index(0, col(win, "nominativo")), R.BackgroundRole) is None
    assert "●" not in win.model.headerData(ci, Qt.Orientation.Horizontal, R.DisplayRole)
    win.undo.undo()                       # l'undo funziona anche dopo il salvataggio
    assert disp(win, 0, "nominativo") == "Nome 0"
    assert win.model.data(win.model.index(0, col(win, "nominativo")), R.BackgroundRole) is ui.MOD_BRUSH


def test_selection_stats_and_profile(win):
    c = col(win, "f64")
    select(win, 0, c, 4, c)
    win.update_selection_stats()
    txt = win.sel_label.text()
    assert "Somma: 10,5" in txt and "Media: 2,625" in txt and "NULL: 1" in txt and "Max: 6" in txt


def test_screenshot(win, tmp_path):
    win.view.setCurrentIndex(win.model.index(2, col(win, "nome")))
    win.model.setData(win.model.index(2, col(win, "nome")), "Modificato")
    select(win, 4, 0, 4, 0)
    win.insert_rows(False)
    win.view.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
    QApplication.processEvents()
    out = os.environ.get("SHOT", str(tmp_path / "shot.png"))
    win.grab().save(out)
    assert os.path.getsize(out) > 10_000


# ------------------------------------------------------------------ import CSV

CSV_IT = "sep=;\r\nCodice;Città;CAP;Importo;Data\r\nA1;Roma;00144;1.234,56;31/12/2024\r\nA2;Napoli;80100;12,5;01/02/2025\r\n"


def _accept(monkeypatch, tweak=None):
    def fake_exec(self):
        if tweak:
            tweak(self)
        self.accept()
        return ui.QDialog.DialogCode.Accepted if self.plan else ui.QDialog.DialogCode.Rejected
    monkeypatch.setattr(ui.CsvImportDialog, "exec", fake_exec)


def test_import_csv_as_new_file(win, tmp_path, monkeypatch):
    p = tmp_path / "ordini.csv"
    p.write_bytes(CSV_IT.encode("cp1252"))
    _accept(monkeypatch)
    win.undo.setClean()
    win.open_path(str(p))                       # Apri accetta anche i CSV
    assert win.model.rowCount() == 2 and [c.name for c in win.store.columns] == ["Codice", "Città", "CAP", "Importo", "Data"]
    assert disp(win, 0, "CAP") == "00144" and disp(win, 0, "Importo") == "1234.56" and disp(win, 0, "Data") == "2024-12-31"
    assert win.windowTitle().startswith("ordini.parquet (non salvato) *")
    saved = {}
    monkeypatch.setattr(ui.QFileDialog, "getSaveFileName", lambda *a, **k: (saved.setdefault("start", a[2]), "")[0:2])
    assert win.save()
    assert saved["start"].endswith("ordini.parquet")
    t = pq.read_table(saved["start"])
    assert t.column("Città").to_pylist() == ["Roma", "Napoli"] and str(t.schema.field("Data").type) == "date32[day]"
    assert "*" not in win.windowTitle()


def test_import_csv_append_with_mapping(win, tmp_path, monkeypatch):
    p = tmp_path / "nuove.csv"
    p.write_text("ID;NOME;giorno;extra\n100;Nuovo;15/06/2025;x\n101;Altro;;y\n", encoding="utf-8")

    def choose_append(dlg):
        dlg.rb_append.setChecked(True)
        assert dlg.table.cellWidget(0, 2).currentText() == "id"        # abbinamento per nome, maiuscole ignorate
        assert dlg.table.cellWidget(3, 2).currentData() is None         # 'extra' non ha corrispondenza
    _accept(monkeypatch, choose_append)
    win.import_csv(str(p))
    assert win.model.rowCount() == 12
    assert disp(win, 10, "id") == "100" and disp(win, 10, "nome") == "Nuovo" and disp(win, 10, "giorno") == "2025-06-15"
    assert disp(win, 11, "giorno") == "NULL" and disp(win, 11, "f64") == "NULL"
    assert win.model.data(win.model.index(10, 0), R.BackgroundRole) is ui.NEW_BRUSH
    win.undo.undo()
    assert win.model.rowCount() == 10


def test_import_csv_append_rejects_bad_values(win, tmp_path, monkeypatch):
    p = tmp_path / "bad.csv"
    p.write_text("id,piccolo\n1,5\n2,mille\n", encoding="utf-8")
    _accept(monkeypatch, lambda d: d.rb_append.setChecked(True))
    win.import_csv(str(p))
    assert win.model.rowCount() == 10
    assert win.errors and "riga 3" in win.errors[-1] and "mille" in win.errors[-1]


def test_import_dialog_screenshot(win, tmp_path):
    p = tmp_path / "ordini.csv"
    p.write_bytes(CSV_IT.encode("cp1252"))
    dlg = ui.CsvImportDialog(win, str(p), win.store)
    assert dlg.enc.currentData() == "cp1252" and dlg.delim.currentData() == ";" and dlg.dec.currentData() is True
    assert dlg.table.cellWidget(2, 3).type() == ui.pa.string()           # CAP: testo per gli zeri iniziali
    dlg.show()
    QApplication.processEvents()
    dlg.grab().save(os.environ.get("SHOT_CSV", str(tmp_path / "csv.png")))
    dlg.close()


def test_about_shows_author_with_clickable_link(win):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QLabel
    seen = {}

    def grab():
        box = QApplication.activeModalWidget()
        lab = next(x for x in box.findChildren(QLabel) if "Camplone" in x.text())
        seen.update(text=lab.text(), ext=lab.openExternalLinks())
        box.grab().save(os.environ.get("SHOT_ABOUT", os.devnull), "PNG")
        box.close()
    QTimer.singleShot(200, grab)
    win.about()
    assert "Massimo Camplone" in seen["text"] and "https://tangram.page" in seen["text"] and seen["ext"]


def test_updates_page(monkeypatch):
    from pqedit import desktop
    monkeypatch.setattr(desktop.sys, "platform", "linux")
    assert not desktop.store_app() and desktop.updates_url() == desktop.RELEASES_PAGE
    monkeypatch.setattr(desktop.sys, "platform", "win32")
    for store, url in ((True, desktop.STORE_UPDATES), (False, desktop.STORE_PAGE)):
        monkeypatch.setattr(desktop, "store_app", lambda s=store: s)
        assert desktop.updates_url() == url


def test_check_updates_only_opens_the_page(win, monkeypatch):
    from pqedit import desktop
    opened, warned = [], []
    monkeypatch.setattr(desktop, "updates_url", lambda: "https://example.invalid/x")
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: warned.append(a[-1]))
    for ok in (True, False):
        monkeypatch.setattr(ui.QDesktopServices, "openUrl", lambda u, ok=ok: opened.append(u.toString()) or ok)
        win.a_updates.trigger()
    assert opened == ["https://example.invalid/x"] * 2
    assert len(warned) == 1 and "https://example.invalid/x" in warned[0]
