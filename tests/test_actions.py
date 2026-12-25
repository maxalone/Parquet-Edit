"""Ogni funzione si trova in un menu e ha un pulsante visibile, anche quelle del clic destro."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QAction  # noqa: E402
from PySide6.QtWidgets import QApplication, QMenu, QToolButton  # noqa: E402

from pqedit import i18n, ui  # noqa: E402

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


def in_menus(w):
    out = set()

    def walk(menu):
        for a in menu.actions():
            if a.menu():
                out.add(a.menu())
                walk(a.menu())
            elif not a.isSeparator():
                out.add(a)
    for a in w.menuBar().actions():
        walk(a.menu())
    return out


def test_every_function_has_menu_and_button(win):
    menus, buttons = in_menus(win), win.ribbon.actions_shown()
    for m in [b for b in buttons if isinstance(b, QMenu)]:
        buttons |= set(m.actions())
    fixed = {win.a_undo: win.b_undo, win.a_redo: win.b_redo}      # stesso comando, testo fisso sulla barra
    named = {v for v in vars(win).values() if isinstance(v, QAction)} - set(fixed.values())
    assert len(named) > 60
    hidden = {a for a in named if not a.isVisible()}
    assert hidden <= {win.a_desktop}                             # solo su Linux
    assert [a.text() for a in named if a not in menus] == []
    every = named | {m for m in menus if m not in win.recent_menu.actions()}
    assert [a.text() if isinstance(a, QAction) else a.title() for a in every - hidden
            if fixed.get(a, a) not in buttons] == []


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
    assert {a for x in seen for a in x} <= in_menus(win)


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
    assert not win.a_fix.isEnabled() and "avvia il controllo" in win.a_fix.toolTip()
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
    win.b_undo.trigger()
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
        for width in (1200, w.minimumSizeHint().width()):
            w.resize(width, 760)
            for code in w.ribbon.pages:
                w.ribbon.show_tab(code)
                settle()
                for area in (w.ribbon.top, w.ribbon.pages[code]):
                    boxes = []
                    for b in area.findChildren(QToolButton):
                        assert b.isVisible() and area.rect().contains(b.geometry()), (code, b.text(), width)
                        assert w.rect().contains(b.rect().translated(b.mapTo(w, QPoint(0, 0)))), (code, b.text(), width)
                        assert not any(b.geometry().intersects(o) for o in boxes), (code, b.text())
                        boxes.append(b.geometry())
    finally:
        w.close()
        i18n.set_language("it")
