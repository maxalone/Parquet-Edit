"""Nessuna scritta tagliata: caselle a discesa, pulsanti, etichette, intestazioni e titoli, nelle quattro lingue.

In modalita' offscreen gira con gli altri test. Per lo stile vero di Windows, anche ingrandito:
  $env:QT_QPA_PLATFORM='windows'; $env:QT_SCALE_FACTOR='1.5'; .\\.venv\\Scripts\\python -m pytest -q tests\\test_layout.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication, QEvent, Qt  # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QApplication, QComboBox, QDialog, QDockWidget,  # noqa: E402
                               QHeaderView, QLabel, QLineEdit, QTabBar, QTableView, QToolBar)

from pqedit import chatcheck, chatui, i18n, jsonl, ui  # noqa: E402

LANGS = ("it", "en", "es", "ru")


def settle(n=6):
    for _ in range(n):
        QApplication.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest)


def combo_width(combo, text):
    """Larghezza che serve a una casella nuova, con lo stesso carattere, per mostrare quel testo."""
    probe = QComboBox()
    probe.setFont(combo.font())
    probe.addItem(text)
    probe.ensurePolished()
    return probe.sizeHint().width()


def cut(root, narrow=False):
    """Elenco delle scritte che non entrano. narrow: finestra al minimo, dove il suggerimento nel campo puo' accorciarsi."""
    bad = []

    def need(kind, text, want, got):
        if got < want:
            bad.append(f"{kind}: {text!r} serve {want}, ha {got}")

    if isinstance(root, QDialog):
        need("titolo", root.windowTitle(), root.fontMetrics().horizontalAdvance(root.windowTitle()) + 90, root.width())
    for w in [root, *root.findChildren(ui.QWidget)]:
        if not w.isVisible() or isinstance(w.parent(), QLineEdit):
            continue
        if isinstance(w, QComboBox):
            for i in range(w.count()):
                if i == w.currentIndex() or w.sizeAdjustPolicy() == QComboBox.SizeAdjustPolicy.AdjustToContents:
                    need("casella", w.itemText(i), combo_width(w, w.itemText(i)), w.width())
        elif isinstance(w, QAbstractButton):
            if w.text() and not isinstance(w.parent(), (QToolBar, QDockWidget)):
                need("pulsante", w.text(), w.sizeHint().width(), w.width())
        elif isinstance(w, QAbstractSpinBox):
            need("numero", w.text(), w.sizeHint().width(), w.width())
        elif isinstance(w, QLabel):
            if w.text().strip() and w.wordWrap():
                # un pixel di arrotondamento non taglia niente, una riga mancante si'
                slack = w.fontMetrics().lineSpacing() // 4
                need("etichetta (altezza)", w.text(), w.heightForWidth(w.width()) - slack, w.height())
            elif w.text().strip():
                need("etichetta", w.text(), w.sizeHint().width(), w.width())
        elif isinstance(w, QLineEdit):
            if w.placeholderText() and not w.text() and not narrow:
                need("suggerimento", w.placeholderText(), w.fontMetrics().horizontalAdvance(w.placeholderText()) + 12, w.width())
        elif isinstance(w, QDockWidget):
            need("pannello", w.windowTitle(), w.fontMetrics().horizontalAdvance(w.windowTitle()) + 60, w.width())
        elif isinstance(w, QTabBar):
            if w.count() and isinstance(w.parent(), ui.QTabWidget):
                need("schede", w.tabText(0), w.sizeHint().width(), w.width())
        elif isinstance(w, QHeaderView):
            view = w.parent()
            if w.orientation() == Qt.Orientation.Horizontal and not isinstance(view, ui.GridView):
                for i in range(w.count()):
                    if not w.isSectionHidden(i):
                        need("intestazione", str(w.model().headerData(i, w.orientation())), w.sectionSizeHint(i), w.sectionSize(i))
        elif isinstance(w, QTableView) and not isinstance(w, ui.GridView):
            for c in range(w.model().columnCount()):
                for r in range(min(w.model().rowCount(), 12)):
                    cell = w.indexWidget(w.model().index(r, c))
                    if cell is not None:
                        need("cella", f"{r},{c}", cell.minimumSizeHint().width(), w.columnWidth(c))
                    elif isinstance(w.parent().parent(), chatui.IssuesPanel) and c < 4:
                        need("cella", str(w.model().index(r, c).data()), w.sizeHintForIndex(w.model().index(r, c)).width(),
                             w.columnWidth(c))
    return bad


@pytest.fixture(autouse=True)
def no_blocking(monkeypatch):
    for name in ("question", "warning", "information", "critical", "about"):
        monkeypatch.setattr(ui.QMessageBox, name, lambda *a, **k: ui.QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QDialog, "exec", lambda d: pytest.fail(d.windowTitle()))


def show(w):
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    w.show()
    settle()
    return w


U, A = ({"role": r, "content": "testo"} for r in ("user", "assistant"))
CHATS = [[U, A], [A, U, A], [U, {"role": "assistant", "content": ""}], [U], [U, {"role": "assistant", "content": None,
         "tool_calls": '[{"id": "c1"}]'}, A], [{"role": "user", "content": "scrivi a anna@posta-prova.it"}, A]]


@pytest.fixture(params=LANGS)
def win(request, tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "Layout"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    i18n.set_language(request.param)
    qt = ui.qt_translator(app)
    if qt:
        app.installTranslator(qt)
    msg = pa.struct([(k, pa.string()) for k in ("role", "content", "tool_calls")])
    n = len(CHATS)
    pq.write_table(pa.table({"id": list(range(n)), "testo": ["a"] * n, "importo": pa.array([1] * n, pa.decimal128(18, 2)),
                             "messages": pa.array(CHATS, pa.list_(msg)),
                             "vec": pa.array([[0.0] * 16] + [[1.0] * 16] * (n - 1), pa.list_(pa.float32()))}),
                   tmp_path / "dati.parquet")
    w = ui.MainWindow()
    w.settings.clear()
    w.resize(1366, 768)
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    w.show()
    w.open_path(str(tmp_path / "dati.parquet"), ask=False)
    settle()
    w.resize(max(1366, w.minimumSizeHint().width() + 900), 768)     # i caratteri offscreen sono molto larghi
    settle()
    yield w
    w.undo.setClean()
    w.close()
    if qt:
        app.removeTranslator(qt)
    i18n.set_language("it")


def test_main_window(win):
    if not win.panel.isVisible():
        win.a_panel.trigger()
    settle()
    assert cut(win) == []
    bar = win.filterbar
    for c in range(bar.col.count()):            # le condizioni cambiano con il tipo della colonna
        bar.col.setCurrentIndex(c)
        settle()
        assert cut(bar) == [], bar.col.currentText()
        for i in range(bar.op.count()):
            bar.op.setCurrentIndex(i)
            settle(2)
            assert cut(bar) == []
    bar.col.setCurrentIndex(0)
    win.resize(win.minimumSizeHint())
    settle()
    assert cut(win, narrow=True) == []


def test_issues(win):
    win.check_chats()
    settle()
    panel = win.findChild(chatui.IssuesPanel)
    assert {i.kind for i in panel.model.items} >= {"roles", "empty", "answer", "personal", "vector"}
    assert cut(win) == []


def test_conversation(win):
    d = show(chatui.ConversationDialog(win, i18n.tr("Correggi la conversazione · riga {0}", 1), [dict(U), dict(A)], None, 0, "",
                                       lambda t: t, "x"))
    assert cut(d) == []
    for chat, code in (([U, dict(A, role="assistente")], "unknown_role"), ([U, U, A], "two_in_row")):
        kind, at, detail, find, _ = next(x for x in chatcheck.inspect_chat(chat) if x[4] == code)
        issue = chatcheck.Issue(0, 0, kind, at, detail, find, code)
        d = show(chatui.ConversationDialog(win, i18n.tr("Correggi la conversazione · riga {0}", 1), chat, None, 0, "",
                                           lambda t: t, detail, issue))
        assert cut(d) == [] and (d.b_propose is not None) == (code == "unknown_role")
        if d.b_propose:
            d.b_propose.click()
            settle()
            assert cut(d) == []


def test_broken_line(win, tmp_path):
    p = tmp_path / "s.jsonl"
    p.write_text('{"a": 1}\n{"a": \n', encoding="utf-8")
    win.open_path(str(p), ask=False)
    settle()
    assert win.notice.isVisible() and cut(win) == []
    win.check_chats()
    settle()
    issue = win.issues.current()
    d = show(chatui.LineDialog(win, i18n.tr("Correggi la riga {0}", 2), win.store.source.text(1), issue, jsonl.parse_line))
    assert cut(d) == [] and d.err.text()


def test_guide(win):
    d = show(chatui.GuideDialog(win))
    assert cut(d) == []
    assert d.list.sizeHintForColumn(0) <= d.list.viewport().width()


@pytest.mark.parametrize("append", [False, True])
def test_csv(win, tmp_path, append):
    p = tmp_path / "a.csv"
    p.write_text("id;testo;importo;giorno\n1;a;3,50;01/02/2025\n2;b;4,10;03/04/2025\n", encoding="utf-8")
    d = show(ui.CsvImportDialog(win, str(p), win.store))
    d.unsure_encoding = d.enc.currentData()
    (d.rb_append if append else d.rb_new).setChecked(True)
    d.fill_table()
    settle()
    assert cut(d) == []
    if not append:
        types = [t for _, t in ui.TYPE_CHOICES]
        d.table.cellWidget(2, 3).combo.setCurrentIndex(types.index("decimal"))
        settle()
        assert cut(d) == []


def test_other_dialogs(win, monkeypatch):
    seen = []

    def fake(d):
        show(d)
        for picker in d.findChildren(ui.TypePicker):
            picker.combo.setCurrentIndex([t for _, t in ui.TYPE_CHOICES].index("decimal"))
        settle()
        if isinstance(d, ui.QMessageBox):
            d.close()
            return 0
        seen.append(d.windowTitle())
        assert cut(d) == [], d.windowTitle()
        d.close()
        return 0
    monkeypatch.setattr(QDialog, "exec", fake)
    win.view.setCurrentIndex(win.model.index(0, 1))
    win.show_info()
    win.show_quality()
    win.cast_column(1)
    win.add_column(1)
    win.profile_column(1)
    win.edit_in_dialog(win.model.index(0, 1))
    win.edit_in_dialog(win.model.index(0, 4))
    show(win.find_dialog)
    assert cut(win.find_dialog) == []
    assert len(set(seen)) >= 6, seen
