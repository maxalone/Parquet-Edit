"""Ogni funzione ha un pulsante, con icona e nome, in una scheda del menu: anche quelle del clic destro."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtGui import QAction, QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QToolButton  # noqa: E402

from pqedit import i18n, icons, ui  # noqa: E402

U, A = ({"role": r, "content": "testo"} for r in ("user", "assistant"))


def settle(n=6):
    for _ in range(n):
        QApplication.processEvents()


@pytest.fixture
def win(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "Actions"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    for name in ("question", "warning", "information", "critical", "about"):
        monkeypatch.setattr(ui.QMessageBox, name, lambda *a, **k: ui.QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(ui.MainWindow, "show_error", lambda self, text: None)
    w = ui.MainWindow()
    w.settings.clear()
    w.ribbon.show_tab("file")
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    w.resize(1200, 760)
    w.show()
    settle()
    yield w
    w.undo.setClean()
    w.close()


def load(w, tmp_path, chats=([U, A], [A, U, A], [U]), folder=""):
    d = tmp_path / folder
    (d / "_delta_log").mkdir(parents=True) if folder else None
    n = len(chats)
    pq.write_table(pa.table({"id": list(range(n)), "citta": ["Roma", "Bari", "Roma"][:n],
                             "messages": pa.array(chats, pa.list_(pa.struct([("role", pa.string()), ("content", pa.string())])))}),
                   d / "a.parquet")
    w.open_path(str(d / "a.parquet"), ask=False)
    settle()


def on_ribbon(w):
    """Azioni e menu che hanno un pulsante con il nome in una scheda."""
    return {what for b, what in w.ribbon.buttons if b.property("page")}


def test_every_function_has_a_button(win):
    named = {k[2:]: v for k, v in vars(win).items() if k.startswith("a_") and isinstance(v, QAction)}
    assert len(named) > 60 and not win.menuBar().actions()              # un solo menu
    hidden = {k for k, a in named.items() if not a.isVisible()}
    assert hidden <= {"desktop"}                                       # solo su Linux
    shown = on_ribbon(win)
    assert [k for k, a in named.items() if a not in shown and k not in hidden] == []
    assert {win.recent_menu, win.codec_menu, win.date_menu, win.lang_menu} <= shown
    pages = [b for b, _ in win.ribbon.buttons if b.property("page")]
    assert all(not b.icon().isNull() and b.text() for b in pages)


def test_icons_and_labels_are_complete(win):
    keys = set(win.ribbon.keys.values())
    assert keys == set(icons.ICONS) == set(icons.LABELS)
    assert len(set(icons.ICONS.values())) == len(keys)                  # un disegno diverso per ogni funzione
    for n, lang in enumerate(i18n.LANGUAGES):
        texts = [v[n] for v in icons.LABELS.values()]
        assert all(texts) and len(set(texts)) == len(texts), lang
    for key in keys:
        assert not icons.pixmap(key, 24, "#000", "#00f").toImage().allGray(), key       # si vede anche l'accento


def test_shortcuts_work_from_any_tab(win, tmp_path):
    """Le azioni stanno anche sulla finestra: i pulsanti delle schede chiuse non riceverebbero i tasti."""
    load(win, tmp_path)
    reach = set(win.actions()) | set(win.view.actions())
    assert [a.text() for a in on_ribbon(win) if isinstance(a, QAction) and a.shortcut().toString() and a not in reach] == []
    seqs = [s.toString() for a in reach for s in a.shortcuts()]
    assert len(seqs) == len(set(seqs)) > 35


def test_keyboard_reaches_tabs_and_buttons(win, tmp_path):
    load(win, tmp_path)
    r, K = win.ribbon, Qt.Key
    assert all("&" in t.text() for t in r.tabs.values())                # Alt+lettera

    def press(b, key):
        QApplication.sendEvent(b, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier))
    focus = []
    for b, _ in r.buttons:
        b.setFocus = lambda *_, b=b: focus.append(b)
    r.show_tab("rows")
    page = [b for b in r.pages["rows"].findChildren(QToolButton) if b.isEnabled()]
    for b in page:
        b.setFocus = lambda *_, b=b: focus.append(b)
    press(r.tabs["rows"], K.Key_Return)
    assert r.current == "rows"
    n = win.model.rowCount()
    win.view.setCurrentIndex(win.model.index(0, 0))
    press(page[0], K.Key_Return)
    assert win.model.rowCount() == n + 1
    left = []
    r.leave.connect(lambda: left.append(1))
    press(page[0], K.Key_Escape)
    assert left == [1]


def test_context_menus_have_no_private_entries(win, tmp_path, monkeypatch):
    load(win, tmp_path)
    seen = []
    monkeypatch.setattr(win, "_run_menu", lambda m, at: seen.append([x for x in m.actions() if not x.isSeparator()]))
    win.view.setCurrentIndex(win.model.index(0, 0))
    hh = win.view.horizontalHeader()
    win.header_menu(QPoint(hh.sectionViewportPosition(1) + 5, 5))
    win.header_menu(QPoint(hh.length() + 50, 5))
    win.row_header_menu(QPoint(5, 5))
    win.cell_menu(QPoint(5, 5))
    assert len(seen) == 4 and all(seen)
    assert {a for x in seen for a in x} <= on_ribbon(win)


def test_header_menu_acts_on_the_clicked_column(win, tmp_path, monkeypatch):
    load(win, tmp_path)
    win.view.setCurrentIndex(win.model.index(0, 0))
    hh = win.view.horizontalHeader()
    monkeypatch.setattr(win, "_run_menu", lambda m, at: win.a_move_left.trigger())
    win.header_menu(QPoint(hh.sectionViewportPosition(1) + 5, 5))
    assert [c.name for c in win.store.columns] == ["citta", "id", "messages"]
    assert win._menu_col is None


def test_column_and_filter_buttons(win, tmp_path):
    load(win, tmp_path)
    win.view.setCurrentIndex(win.model.index(0, 1))
    win.a_sort_asc.trigger()
    assert win.store.sort and win.a_sort_none.isEnabled()
    win.a_sort_none.trigger()
    assert win.store.sort is None and not win.a_sort_none.isEnabled()
    win.view.setCurrentIndex(win.model.index(0, 1))
    win.a_filter_value.trigger()
    assert win.model.rowCount() == 2 and win.a_case.isChecked()
    win.a_clear_filter.trigger()
    assert win.model.rowCount() == 3
    win.view.setCurrentIndex(win.model.index(0, 0))
    assert not win.a_move_left.isEnabled() and win.a_move_right.isEnabled()
    win.a_key_col.trigger()
    assert win.store.key_col is not None and win.a_key_col.isChecked()
    win.view.setCurrentIndex(win.model.index(0, 1))
    assert not win.a_key_col.isChecked()
    win.a_key_col.trigger()                                      # «Roma» e' ripetuta: rifiutata, la spunta non resta
    assert not win.a_key_col.isChecked()


def test_issue_buttons(win, tmp_path):
    acts = (win.a_fix, win.a_ignore, win.a_del_issue, win.a_next_issue, win.a_compare, win.a_recheck)
    assert not any(a.isEnabled() for a in acts) and "apri un file" in win.a_fix.toolTip()
    load(win, tmp_path)
    assert not win.a_fix.isEnabled() and "«Conversazioni ed embedding»" in win.a_fix.toolTip()
    assert win.a_compare.isEnabled()
    win.a_chats.trigger()
    settle()
    assert win.ribbon.current == "checks" and win.ribbon.pages["checks"].isVisible()
    assert all(a.isEnabled() for a in acts) and win.issues.b_fix.isEnabled()      # il primo problema e' gia' scelto
    win.a_next_issue.trigger()
    assert win.issues.current().row_id == 1 and win.view.currentIndex().row() == 1
    win.a_next_issue.trigger()
    assert win.issues.current().row_id == 2
    win.a_ignore.trigger()
    assert len(win.issues.model.items) == 1
    win.a_del_issue.trigger()
    assert win.model.rowCount() == 2 and not win.a_fix.isEnabled()
    win.a_undo.trigger()
    assert win.model.rowCount() == 3 and win.a_edit_copy.isEnabled() is False


def test_read_only(win, tmp_path):
    load(win, tmp_path, folder="tabella")
    assert win.store.read_only and win.a_edit_copy.isEnabled()
    win.a_chats.trigger()
    assert not win.a_fix.isEnabled() and "sola lettura" in win.a_fix.toolTip()
    assert win.a_ignore.isEnabled() and win.a_next_issue.isEnabled()
    win.a_edit_copy.trigger()
    settle()
    assert not win.store.read_only and win.a_fix.isEnabled() and not win.a_edit_copy.isEnabled()


@pytest.mark.parametrize("lang", list(i18n.LANGUAGES))
def test_no_button_is_hidden_when_narrow(tmp_path, monkeypatch, lang):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "Actions"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    i18n.set_language(lang)
    w = ui.MainWindow()
    try:
        w.settings.clear()
        w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        w.show()
        for width in (max(1200, max(w.ribbon._wide.values()) + 20), w.minimumSizeHint().width()):
            w.resize(width, 760)
            heights = set()
            for code, page in w.ribbon.pages.items():
                w.ribbon.show_tab(code)
                settle()
                heights.add(w.ribbon.height())
                boxes = []
                for b in page.findChildren(QToolButton):
                    assert b.isVisible() and page.rect().contains(b.geometry()), (code, b.text(), width)
                    assert w.rect().contains(b.rect().translated(b.mapTo(w, QPoint(0, 0)))), (code, b.text(), width)
                    assert not any(b.geometry().intersects(o) for o in boxes), (code, b.text())
                    boxes.append(b.geometry())
                assert len({x.top() for x in boxes}) == 1
            assert len(heights) == 1                                    # la griglia non salta cambiando scheda
    finally:
        w.close()
        i18n.set_language("it")


@pytest.mark.parametrize("lang", list(i18n.LANGUAGES))
def test_duplicates_here_and_in_another_file_are_told_apart(lang):
    old = i18n.language()
    i18n.set_language(lang)
    try:
        from pqedit.chatui import compare_tip
        here, other = icons.name("quality"), icons.name("compare")
        assert here in compare_tip() and here != other
        assert i18n.tr("Cerca doppioni in un altro file…").rstrip("…") == other      # stesso nome nella scheda e nel pannello
    finally:
        i18n.set_language(old)
