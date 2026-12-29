"""Parquet Editor - interfaccia Qt (PySide6)."""
from __future__ import annotations

import csv
import html
import io
import json
import os
import sys
import tempfile
import time
import traceback
from collections import OrderedDict, Counter
from typing import Optional

import numpy as np
import pyarrow as pa

from PySide6.QtCore import (QAbstractTableModel, QDateTime, QEvent, QEventLoop, QLibraryInfo, QLocale, QModelIndex,
                            QObject, QPoint, QSettings, QTranslator, QUrl,
                            QThread, QTimer, Qt, Signal, QItemSelectionModel, QItemSelection, QRectF)
from PySide6.QtGui import (QAction, QActionGroup, QBrush, QColor, QDesktopServices, QFont, QFontDatabase, QGuiApplication,
                           QIcon, QKeySequence, QPainter, QPixmap, QUndoCommand, QUndoStack, QPen)
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QGridLayout, QRadioButton, QTableWidget,
                               QTableWidgetItem, QApplication, QCheckBox,
                               QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow,
                               QMenu, QMessageBox, QPlainTextEdit, QProgressDialog, QPushButton,
                               QSpinBox, QStyle, QStyledItemDelegate, QTableView, QTabWidget,
                               QTextBrowser, QToolBar, QToolButton, QToolTip, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from . import audit, chatcheck, core, csvimport, desktop, guide, i18n, icons, jsonl, safety
from .chatui import ConversationDialog, GuideDialog, HelpBox, IssuesPanel, LineDialog, NoticeBar, compare_tip, exact_text, json_text, load_text
from .core import Filter, FILTER_OPS
from .extras import QualityDialog, ReadingPanel
from .fmt import _local, fmt_bytes, fmt_int, fmt_num
from .i18n import tr
from .recovery import Recovery, default_folder
from .ribbon import Ribbon

CSV_EXT = (".csv", ".tsv", ".txt", ".tab")
AUTOSAVE_MS = 30_000

APP_NAME = "Parquet Edit"
APP_VERSION = "1.7.0"
APP_AUTHOR = "Massimo Camplone"
APP_SITE = "https://tangram.page"
PAGE = 256
MAX_PAGES = 600
R = Qt.ItemDataRole
AL = Qt.AlignmentFlag

MOD_BRUSH = QBrush(QColor(255, 176, 0, 90))
NEW_BRUSH = QBrush(QColor(56, 168, 72, 70))
BAD_BRUSH = QBrush(QColor(214, 48, 49, 70))         # riga JSONL non valida
NULL_BRUSH = QBrush(QColor(140, 140, 140))

TYPE_CHOICES = [
    ("Testo (string)", pa.string()),
    ("Intero (int64)", pa.int64()),
    ("Intero (int32)", pa.int32()),
    ("Intero (int16)", pa.int16()),
    ("Intero (int8)", pa.int8()),
    ("Numero (double / float64)", pa.float64()),
    ("Numero (float / float32)", pa.float32()),
    ("Decimale esatto (decimal128)", "decimal"),
    ("Booleano (bool)", pa.bool_()),
    ("Data (date32)", pa.date32()),
    ("Data e ora (timestamp[us])", pa.timestamp("us")),
    ("Data e ora UTC (timestamp[us, UTC])", pa.timestamp("us", tz="UTC")),
    ("Data e ora (timestamp[ns])", pa.timestamp("ns")),
    ("Data e ora (timestamp[ms])", pa.timestamp("ms")),
    ("Ora (time64[us])", pa.time64("us")),
    ("Binario (binary)", pa.binary()),
    ("Lista di testi (list<string>)", pa.list_(pa.string())),
    ("Lista di interi (list<int64>)", pa.list_(pa.int64())),
]


# ------------------------------------------------------------------ utilità

def icon_pixmap(size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = QRectF(size * 0.06, size * 0.06, size * 0.88, size * 0.88)
    p.setBrush(QColor(37, 99, 235))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(r, size * 0.18, size * 0.18)
    p.setPen(QPen(QColor(255, 255, 255, 230), max(1.0, size / 22)))
    x0, y0, w, h = r.x() + size * 0.17, r.y() + size * 0.2, r.width() - size * 0.34, r.height() - size * 0.4
    for i in range(4):
        y = y0 + h * i / 3
        p.drawLine(int(x0), int(y), int(x0 + w), int(y))
    for i in range(3):
        x = x0 + w * i / 2
        p.drawLine(int(x), int(y0), int(x), int(y0 + h))
    p.setBrush(QColor(255, 190, 40))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRect(QRectF(x0 + w / 2 + 1, y0 + h / 3 + 1, w / 2 - 2, h / 3 - 2))
    p.end()
    return pm


def error_css() -> str:
    dark = QGuiApplication.palette().window().color().lightness() < 128
    return "color: #ff8a80" if dark else "color: #c62828"


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(icon_pixmap(size))
    return icon


def theme_icon(window: QWidget, theme: str, fallback: QStyle.StandardPixmap) -> QIcon:
    enum = getattr(QIcon, "ThemeIcon", None)
    if enum is not None and hasattr(enum, theme):
        ic = QIcon.fromTheme(getattr(enum, theme))
        if not ic.isNull():
            return ic
    return window.style().standardIcon(fallback)


def tsv_escape(v: Optional[str]) -> str:
    if v is None:
        return ""
    if any(ch in v for ch in "\t\n\r\""):
        return '"' + v.replace('"', '""') + '"'
    return v


# ---------------------------------------------------------------- modello

class ChangeCommand(QUndoCommand):
    def __init__(self, model: "ParquetModel", change: core.Change, text: str):
        super().__init__(text)
        self.model, self.change = model, change

    def redo(self):
        self.change.apply()
        self.model.after_change(self.change)

    def undo(self):
        self.change.revert()
        self.model.after_change(self.change)


class ParquetModel(QAbstractTableModel):
    errorOccurred = Signal(str)
    contentChanged = Signal()
    changed = Signal(object)            # modifica applicata o annullata

    def __init__(self, parent=None):
        super().__init__(parent)
        self.store: Optional[core.DataStore] = None
        self.undo: Optional[QUndoStack] = None
        self.version = 0
        self.last_names: list = []
        self._cache: OrderedDict = OrderedDict()
        self._italic = QFont()
        self._italic.setItalic(True)

    # ---- ciclo di vita
    def set_store(self, store: Optional[core.DataStore]):
        self.beginResetModel()
        self.store = store
        self._cache.clear()
        self.version += 1
        self.endResetModel()
        self._snap()

    def full_reset(self):
        self.beginResetModel()
        self._cache.clear()
        self.version += 1
        self.endResetModel()
        self._snap()
        self.contentChanged.emit()

    def _snap(self):
        self.last_names = [c.name for c in self.store.columns] if self.store else []

    def refusal(self, change: core.Change) -> Optional[str]:
        """Motivo per cui la modifica non e' ammessa, o None."""
        st = self.store
        if st.read_only:
            return tr("Il file fa parte di una tabella {0} ed è aperto in sola lettura. Usa «Modifica una copia».",
                      st.read_only)
        if st.source and st.source.broken and not isinstance(change, jsonl.LineRepair) and not core.adds_column(change):
            hit = next((r for r, _ in change.cells() if r in st.source.broken), None) if hasattr(change, "cells") else None
            if hit is not None:
                return tr("La riga {0} non è valida: prima correggila per intero (doppio clic).",
                          fmt_int(int(st.data_positions([hit])[0]) + 1))
        key = st.key_column()
        if key is None or not core.touches(change, key.key):
            return None
        change.apply()
        try:
            problems = st.key_problems()
        finally:
            change.revert()
        if not problems:
            return None
        return tr("Modifica annullata: «{0}» è la colonna chiave e non ammette NULL o duplicati.\n\n• ", key.name) \
            + "\n• ".join(problems)

    def push(self, change: core.Change, text: str) -> bool:
        why = self.refusal(change)
        if why:
            self.errorOccurred.emit(why)
            return False
        self.undo.push(ChangeCommand(self, change, text))
        return True

    def after_change(self, change: core.Change):
        if change.structural:
            self.full_reset()
            self.changed.emit(change)
            return
        self.version += 1
        cells = change.cells()
        if not cells:
            return
        rids = np.fromiter((r for r, _ in cells), dtype=np.int64, count=len(cells))
        rows = np.nonzero(np.isin(self.store.view, rids))[0]
        cols = [self.store.col_index(k) for _, k in cells]
        cols = [c for c in cols if c >= 0]
        if len(rows) and cols:
            self.dataChanged.emit(self.index(int(rows.min()), min(cols)), self.index(int(rows.max()), max(cols)))
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, max(0, self.columnCount() - 1))
        self.contentChanged.emit()
        self.changed.emit(change)

    # ---- accesso ai valori
    def _page(self, col: core.Column, page: int) -> list:
        key = (col.key, page)
        v = self._cache.get(key)
        if v is None:
            ids = self.store.view[page * PAGE:(page + 1) * PAGE]
            v = core.display_array(self.store.values(col, ids, with_edits=False))
            self._cache[key] = v
            if len(self._cache) > MAX_PAGES:
                self._cache.popitem(last=False)
        else:
            self._cache.move_to_end(key)
        return v

    def shown(self, row: int, colidx: int) -> Optional[str]:
        """Testo della griglia: come text(), ma i vettori lunghi sono riassunti."""
        col = self.store.columns[colidx]
        e = self.store.cell_edit(int(self.store.view[row]), col.key)
        if e is not None:
            return core.display_array(e)[0]
        return self._page(col, row // PAGE)[row % PAGE]

    def text(self, row: int, colidx: int) -> Optional[str]:
        """Valore completo della cella."""
        col = self.store.columns[colidx]
        if core.is_vector_type(col.type):
            return core.format_array(self.store.cell(int(self.store.view[row]), col))[0]
        return self.shown(row, colidx)

    def row_id(self, row: int) -> int:
        return int(self.store.view[row])

    def column(self, colidx: int) -> core.Column:
        return self.store.columns[colidx]

    def needs_dialog(self, index: QModelIndex) -> bool:
        col = self.column(index.column())
        if core.is_nested(col.type) or self.is_broken(index.row()):
            return True
        v = self.text(index.row(), index.column())
        return v is not None and (len(v) > 200 or "\n" in v)

    def is_broken(self, row: int) -> bool:
        """Vero se la riga del JSONL non e' un oggetto JSON: si vede il testo, non i valori."""
        src = self.store.source
        return bool(src and src.broken) and int(self.store.view[row]) in src.broken

    def _broken_data(self, r: int, c: int, role):
        if role == R.DisplayRole:
            return "⚠ " + self.store.source.raw(self.row_id(r))[:1200].decode("utf-8", "replace")[:300].strip() if c == 0 else ""
        if role == R.ToolTipRole:
            return tr("Riga non valida: doppio clic per correggerla")
        if role == R.BackgroundRole:
            return BAD_BRUSH
        return "" if role == R.EditRole else None

    # ---- Qt API
    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.store is None else len(self.store.view)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.store is None else len(self.store.columns)

    def data(self, index: QModelIndex, role=R.DisplayRole):
        if not index.isValid() or self.store is None:
            return None
        r, c = index.row(), index.column()
        if self.is_broken(r):
            return self._broken_data(r, c, role)
        if role == R.DisplayRole:
            v = self.shown(r, c)
            if v is None:
                return "NULL"
            if len(v) > 300:
                v = v[:300] + "…"
            return v.replace("\r\n", "⏎").replace("\n", "⏎").replace("\t", "→")
        if role == R.EditRole:
            v = self.text(r, c)
            return "" if v is None else v
        if role == R.ToolTipRole:
            v = self.shown(r, c)
            if v is None:
                return tr("NULL (nessun valore)")
            if len(v) < 60 and "\n" not in v:
                return None
            return html.escape(v[:3000] + ("…" if len(v) > 3000 else "")).replace("\n", "<br>")
        if role == R.ForegroundRole:
            return NULL_BRUSH if self.shown(r, c) is None else None
        if role == R.FontRole:
            return self._italic if self.shown(r, c) is None else None
        if role == R.BackgroundRole:
            rid = self.row_id(r)
            if self.store.is_new_row(rid):           # riga nuova: tutta verde, anche se compilata
                return NEW_BRUSH
            if self.store.is_modified(rid, self.store.columns[c].key):
                return MOD_BRUSH
            return None
        if role == R.TextAlignmentRole:
            t = self.store.columns[c].type
            if core.is_numeric(t) or pa.types.is_temporal(t):
                return AL.AlignRight | AL.AlignVCenter
            return AL.AlignLeft | AL.AlignVCenter
        return None

    def headerData(self, section, orientation, role=R.DisplayRole):
        if self.store is None:
            return None
        if orientation == Qt.Orientation.Horizontal:
            if section >= len(self.store.columns):
                return None
            col = self.store.columns[section]
            if role == R.DisplayRole:
                return ("🔑 " if col.key == self.store.key_col else "") + col.name + ("  ●" if self.store.is_column_modified(col) else "")
            if role == R.ToolTipRole:
                lines = [f"<b>{html.escape(col.name)}</b>",
                         tr("Tipo: <code>{0}</code> — {1}", html.escape(str(col.output_field().type)), core.type_label(col.type)),
                         tr("Obbligatoria (NOT NULL)") if not col.nullable else tr("Ammette NULL")]
                if col.key == self.store.key_col:
                    lines.append(tr("Colonna chiave: niente NULL né duplicati"))
                if col.origin is None:
                    lines.append(tr("<i>Colonna nuova</i>"))
                if self.store.is_column_modified(col):
                    lines.append(tr("<i>● modificata, non ancora salvata</i>"))
                return "<br>".join(lines)
            return None
        if section >= len(self.store.view):
            return None
        rid = int(self.store.view[section])
        if role == R.DisplayRole:
            return fmt_int(section + 1)
        if role == R.ToolTipRole:
            if rid < self.store.n_base:
                return tr("Riga {0} del file originale", fmt_int(self.store.source.number(rid) if self.store.source else rid + 1))
            return tr("Riga aggiunta")
        if role == R.ForegroundRole and self.store.is_new_row(rid):
            return QBrush(QColor(46, 140, 60))
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        base = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
        return base if self.store.read_only or self.is_broken(index.row()) else base | Qt.ItemFlag.ItemIsEditable

    def try_set(self, index: QModelIndex, text: str) -> Optional[str]:
        """Applica il testo digitato. Ritorna un messaggio d'errore o None."""
        col = self.column(index.column())
        old = self.text(index.row(), index.column())
        if (old is None and text == "") or (old is not None and text == old):
            return None
        try:
            arr = core.parse_value(text, col.type, col.nullable)
        except core.ParseError as e:
            return str(e)
        change = core.CellsChange(self.store, [(self.row_id(index.row()), col.key, arr)])
        why = self.refusal(change)
        if why:
            return why
        self.undo.push(ChangeCommand(self, change, tr("Modifica «{0}»", col.name)))
        return None

    def setData(self, index, value, role=R.EditRole):
        if role != R.EditRole or not index.isValid():
            return False
        err = self.try_set(index, "" if value is None else str(value))
        if err:
            self.errorOccurred.emit(err)
            return False
        return True

    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        if self.store is None:
            return
        old = self.store.sort
        self.store.sort = None if column < 0 or column >= len(self.store.columns) else \
            (self.store.columns[column].key, order == Qt.SortOrder.DescendingOrder)
        if self.store.sort == old:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.store.refresh_view()
        except core.EditorError as e:
            self.store.sort = old
            self.errorOccurred.emit(str(e))
        finally:
            QApplication.restoreOverrideCursor()
        self.full_reset()


# --------------------------------------------------------------- delegate e vista

class CellDelegate(QStyledItemDelegate):
    def __init__(self, view: "GridView"):
        super().__init__(view)
        self.view = view
        self.pending = None
        self.move_down = False

    def setEditorData(self, editor, index):
        if self.pending and self.pending[0] == (index.row(), index.column()):
            editor.setText(self.pending[1])
            self.pending = None
            return
        super().setEditorData(editor, index)

    def eventFilter(self, editor, event):
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.move_down = not (event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        return super().eventFilter(editor, event)

    def setModelData(self, editor, model, index):
        text = editor.text()
        err = model.try_set(index, text)
        move, self.move_down = self.move_down, False
        if err:
            self.pending = ((index.row(), index.column()), text)
            QTimer.singleShot(0, lambda: self.view.reopen(index, err))
        elif move:
            QTimer.singleShot(0, lambda: self.view.move_current(1, 0))


class GridView(QTableView):
    openDialog = Signal(QModelIndex)
    errorShown = Signal(str)

    def edit(self, index, trigger=None, event=None):
        if trigger is None:
            return super().edit(index)
        if index.isValid() and trigger in (QAbstractItemView.EditTrigger.DoubleClicked,
                                           QAbstractItemView.EditTrigger.EditKeyPressed,
                                           QAbstractItemView.EditTrigger.AnyKeyPressed):
            if self.model().needs_dialog(index):
                if trigger != QAbstractItemView.EditTrigger.AnyKeyPressed:
                    self.openDialog.emit(index)
                return False
        return super().edit(index, trigger, event)

    def reopen(self, index: QModelIndex, err: str):
        self.setCurrentIndex(index)
        super().edit(index)
        rect = self.visualRect(index)
        QToolTip.showText(self.viewport().mapToGlobal(rect.bottomLeft()), err, self)
        self.errorShown.emit(err.splitlines()[0])

    def move_current(self, dr: int, dc: int):
        cur = self.currentIndex()
        if not cur.isValid():
            return
        r = min(max(cur.row() + dr, 0), self.model().rowCount() - 1)
        c = min(max(cur.column() + dc, 0), self.model().columnCount() - 1)
        self.setCurrentIndex(self.model().index(r, c))

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.state() != QAbstractItemView.State.EditingState:
            self.move_current(-1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1, 0)
            return
        super().keyPressEvent(event)


# ----------------------------------------------------------------- dialoghi

class CellDialog(QDialog):
    def __init__(self, parent, col: core.Column, text: Optional[str], issue=None):
        super().__init__(parent)
        self.col, self.result_arr = col, None
        self.setWindowTitle(tr("Modifica «{0}»", col.name))
        self.resize(620, 420)
        lay = QVBoxLayout(self)
        if issue is not None:
            box = HelpBox(inside=True)
            box.show_issue(issue)
            lay.addWidget(box)
        head = QLabel(f"<b>{html.escape(col.name)}</b> — <code>{html.escape(str(col.type))}</code> "
                      f"({core.type_label(col.type)})")
        head.setWordWrap(True)          # i tipi annidati sono lunghi: la finestra non deve allargarsi
        lay.addWidget(head)
        self.edit = QPlainTextEdit()
        self.edit.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        if text is not None and core.is_nested(col.type):
            try:
                text = json_text(json.loads(text))
            except ValueError:
                pass
        plan = guide.propose_text(text, core.is_nested(col.type), issue.code, issue.find) if issue is not None and text else None
        before = text
        if plan:
            text = json_text(json.loads(plan[1])) if core.is_nested(col.type) else plan[1]
            row = QHBoxLayout()
            note = QLabel(f"<b>{html.escape(plan[0])}</b>: " + html.escape(
                tr("la correzione è già qui sotto. Controllala e premi OK. Con Annulla non cambia niente.")))
            note.setWordWrap(True)
            row.addWidget(note, 1)
            b = QPushButton(tr("Togli la correzione proposta"))
            b.setAutoDefault(False)

            def drop():
                self.shown = before
                load_text(self.edit, before)
                note.hide()
                b.hide()
            b.clicked.connect(drop)
            row.addWidget(b)
            lay.addLayout(row)
        self.shown = text
        load_text(self.edit, text)
        self.edit.setPlaceholderText("NULL" if text is None else "")
        lay.addWidget(self.edit)
        hint = QLabel(tr("Formato: {0}", core.type_example(col.type)))
        hint.setTextFormat(Qt.TextFormat.PlainText)
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)
        self.err = QLabel()
        self.err.setWordWrap(True)
        self.err.setStyleSheet(error_css())
        lay.addWidget(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setToolTip(tr("Ctrl+Invio"))
        if col.nullable:
            b = bb.addButton(tr("Imposta NULL"), QDialogButtonBox.ButtonRole.ResetRole)
            b.clicked.connect(self.set_null)
        if core.is_nested(col.type):
            b = bb.addButton(tr("Formatta JSON"), QDialogButtonBox.ButtonRole.ActionRole)
            b.clicked.connect(self.pretty)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        sc = QAction(self)
        sc.setShortcuts([QKeySequence("Ctrl+Return"), QKeySequence("Ctrl+Enter")])
        sc.triggered.connect(self.accept)
        self.addAction(sc)

    def pretty(self):
        try:
            self.edit.setPlainText(json_text(json.loads(exact_text(self.edit, self.shown))))
            self.err.clear()
        except ValueError as e:
            self.err.setText(tr("JSON non valido: {0}", core.json_error(e)))

    def set_null(self):
        self.result_arr = pa.nulls(1, self.col.type)
        super().accept()

    def accept(self):
        text = exact_text(self.edit, self.shown)
        if core.is_nested(self.col.type):
            try:
                text = json.dumps(json.loads(text), ensure_ascii=False)
            except ValueError:
                pass
        try:
            self.result_arr = core.parse_value(text, self.col.type, self.col.nullable)
        except core.ParseError as e:
            self.err.setText(str(e))
            return
        super().accept()


class TypePicker(QWidget):
    def __init__(self, current: Optional[pa.DataType] = None):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.combo = QComboBox()
        for label, t in TYPE_CHOICES:
            self.combo.addItem(tr(label))
        self.prec, self.scale = QSpinBox(), QSpinBox()
        self.prec.setRange(1, 38)
        self.prec.setValue(18)
        self.scale.setRange(0, 38)
        self.scale.setValue(2)
        self.prec.setPrefix(tr("cifre "))
        self.scale.setPrefix(tr("decimali "))
        lay.addWidget(self.combo, 1)
        lay.addWidget(self.prec)
        lay.addWidget(self.scale)
        self.combo.currentIndexChanged.connect(self._sync)
        if current is not None:
            for i, (_, t) in enumerate(TYPE_CHOICES):
                if (t == "decimal" and pa.types.is_decimal(current)) or (t != "decimal" and t == current):
                    self.combo.setCurrentIndex(i)
                    break
            if pa.types.is_decimal(current):
                self.prec.setValue(current.precision)
                self.scale.setValue(current.scale)
        self._sync()

    def _sync(self):
        dec = TYPE_CHOICES[self.combo.currentIndex()][1] == "decimal"
        self.prec.setVisible(dec)
        self.scale.setVisible(dec)

    def type(self) -> pa.DataType:
        t = TYPE_CHOICES[self.combo.currentIndex()][1]
        if t == "decimal":
            p, s = self.prec.value(), min(self.scale.value(), self.prec.value())
            return pa.decimal128(p, s)
        return t


class AddColumnDialog(QDialog):
    def __init__(self, parent, store: core.DataStore):
        super().__init__(parent)
        self.store = store
        self.setWindowTitle(tr("Aggiungi colonna"))
        form = QFormLayout(self)
        self.name = QLineEdit()
        n = len(store.columns) + 1
        while any(c.name == tr("colonna_{0}", n) for c in store.columns):
            n += 1
        self.name.setText(tr("colonna_{0}", n))
        self.name.selectAll()
        self.picker = TypePicker()
        self.nullable = QCheckBox(tr("Ammette NULL"))
        self.nullable.setChecked(True)
        self.default = QLineEdit()
        self.default.setPlaceholderText(tr("vuoto = NULL"))
        form.addRow(tr("Nome:"), self.name)
        form.addRow(tr("Tipo:"), self.picker)
        form.addRow("", self.nullable)
        form.addRow(tr("Valore iniziale:"), self.default)
        self.err = QLabel()
        self.err.setStyleSheet(error_css())
        self.err.setWordWrap(True)
        form.addRow(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        form.addRow(bb)
        self.result = None

    def accept(self):
        try:
            name = self.store.check_name(self.name.text())
        except core.EditorError as e:
            self.err.setText(str(e))
            return
        t, nullable, txt = self.picker.type(), self.nullable.isChecked(), self.default.text()
        default = None
        if txt != "" or (core.is_string(t) and not nullable):
            try:
                default = core.parse_value(txt, t, nullable)
            except core.ParseError as e:
                self.err.setText(str(e))
                return
        elif not nullable and len(self.store.rows):
            self.err.setText(tr("Una colonna obbligatoria (NOT NULL) richiede un valore iniziale per le righe esistenti."))
            return
        self.result = (name, t, nullable, default)
        super().accept()


class FindDialog(QDialog):
    def __init__(self, win: "MainWindow"):
        super().__init__(win)
        self.win = win
        self.setWindowTitle(tr("Trova e sostituisci"))
        form = QFormLayout(self)
        self.find = QLineEdit()
        self.repl = QLineEdit()
        self.case = QCheckBox(tr("Maiuscole/minuscole"))
        self.only_col = QCheckBox(tr("Solo colonna corrente"))
        form.addRow(tr("Trova:"), self.find)
        form.addRow(tr("Sostituisci con:"), self.repl)
        row = QHBoxLayout()
        row.addWidget(self.case)
        row.addWidget(self.only_col)
        form.addRow(row)
        self.status = QLabel(" ")
        form.addRow(self.status)
        btns = QHBoxLayout()
        b_next = QPushButton(tr("Trova successivo"))
        b_prev = QPushButton(tr("Precedente"))
        b_all = QPushButton(tr("Sostituisci tutto"))
        b_all.setToolTip(tr("Solo colonne di testo, solo righe visibili (rispetta il filtro)"))
        b_close = QPushButton(tr("Chiudi"))
        for b in (b_next, b_prev, b_all, b_close):
            b.setAutoDefault(False)
            btns.addWidget(b)
        b_next.setDefault(True)
        form.addRow(btns)
        b_next.clicked.connect(lambda: win.find_step(+1))
        b_prev.clicked.connect(lambda: win.find_step(-1))
        b_all.clicked.connect(win.replace_all)
        b_close.clicked.connect(self.hide)
        self.find.returnPressed.connect(lambda: win.find_step(+1))


class InfoDialog(QDialog):
    def __init__(self, parent, store: core.DataStore, path: Optional[str]):
        super().__init__(parent)
        self.setWindowTitle(tr("Informazioni sul file"))
        self.resize(720, 520)
        lay = QVBoxLayout(self)
        tabs = QTabWidget()
        lay.addWidget(tabs)
        info = store.info
        gen = QWidget()
        form = QFormLayout(gen)

        def add(label, value):
            lbl = QLabel(str(value))
            lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            lbl.setWordWrap(True)
            form.addRow(label, lbl)

        if info is None and store.file:
            add(tr("Percorso:"), store.file)
            if os.path.exists(store.file):
                add(tr("Dimensione:"), fmt_bytes(os.path.getsize(store.file)))
            add(tr("Righe non valide:"), fmt_int(len(store.broken_rows())))
        elif info is None:
            add(tr("Stato:"), tr("File nuovo, non ancora salvato"))
        else:
            add(tr("Percorso:"), info.path)
            add(tr("Dimensione:"), tr("{0} (non compresso ≈ {1})", fmt_bytes(info.file_size), fmt_bytes(info.uncompressed_bytes)))
            add(tr("Righe:"), fmt_int(info.num_rows))
            add(tr("Colonne:"), fmt_int(info.num_columns))
            add(tr("Row group:"), tr("{0} (prima: {1} righe)", fmt_int(info.num_row_groups), fmt_int(info.row_group_rows)))
            codecs = Counter(info.codecs.values())
            add(tr("Compressione:"), ", ".join(f"{k} × {v}" for k, v in codecs.most_common()) or "—")
            add(tr("Versione formato:"), info.format_version)
            add(tr("Creato da:"), info.created_by or "—")
            add(tr("Timestamp INT96:"), tr("sì (mantenuti al salvataggio)") if info.int96 else tr("no"))
        add(tr("Righe in memoria:"), tr("{0} (visibili {1})", fmt_int(len(store.rows)), fmt_int(len(store.view))))
        tabs.addTab(gen, tr("Generale"))

        tree = QTreeWidget()
        tree.setHeaderLabels([tr("Nome"), tr("Tipo"), "NULL"])
        for c in store.columns:
            tree.addTopLevelItem(self._item(c.output_field()))
        tree.expandToDepth(1)
        tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        tabs.addTab(tree, tr("Schema"))

        meta = QPlainTextEdit()
        meta.setReadOnly(True)
        meta.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        parts = []
        kv = info.kv_metadata if info else {k.decode(errors="replace"): v.decode(errors="replace")
                                            for k, v in store.schema_metadata.items()}
        for k, v in kv.items():
            try:
                v = json.dumps(json.loads(v), ensure_ascii=False, indent=2)
            except ValueError:
                pass
            if len(v) > 20000:
                v = v[:20000] + "\n…"
            parts.append(f"■ {k}\n{v}\n")
        meta.setPlainText("\n".join(parts) or tr("Nessun metadato chiave/valore."))
        tabs.addTab(meta, tr("Metadati"))
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _item(self, f: pa.Field) -> QTreeWidgetItem:
        t = f.type
        short = str(t) if not core.is_nested(t) else core.type_label(t)
        it = QTreeWidgetItem([f.name, short, tr("sì") if f.nullable else tr("no")])
        it.setToolTip(1, str(t))
        if pa.types.is_struct(t):
            for i in range(t.num_fields):
                it.addChild(self._item(t.field(i)))
        elif pa.types.is_map(t):
            it.addChild(self._item(pa.field(tr("chiave"), t.key_type, False)))
            it.addChild(self._item(pa.field(tr("valore"), t.item_type)))
        elif core.is_list_like(t):
            it.addChild(self._item(t.value_field))
        return it


class CsvImportDialog(QDialog):
    ENCODINGS = [("UTF-8", "utf-8"), ("UTF-8 con BOM", "utf-8-sig"), ("Windows / ANSI (cp1252)", "cp1252"),
                 ("Windows cirillico (cp1251)", "cp1251"),
                 ("ISO-8859-1 (Latin-1)", "latin-1"), ("UTF-16 (Excel «Testo Unicode»)", "utf-16")]
    DELIMS = [("Virgola  ,", ","), ("Punto e virgola  ;", ";"), ("Tabulazione", "\t"), ("Barra verticale  |", "|")]

    def __init__(self, parent, path: str, store: Optional[core.DataStore]):
        super().__init__(parent)
        self.path, self.store, self.plan, self.preview = path, store, None, None
        self.setWindowTitle(tr("Importa CSV — {0}", os.path.basename(path)))
        self.resize(1000, 640)
        opts = csvimport.sniff(path)
        self.skip_lines = opts.skip_lines
        self.unsure_encoding = opts.encoding if opts.encoding_unsure else None
        lay = QVBoxLayout(self)
        info = QLabel(tr("<b>{0}</b> · {1} · formato rilevato automaticamente, puoi correggerlo qui sotto", html.escape(os.path.basename(path)), fmt_bytes(os.path.getsize(path))))
        lay.addWidget(info)
        grid = QGridLayout()
        self.enc, self.delim, self.dec, self.dates = QComboBox(), QComboBox(), QComboBox(), QComboBox()
        for label, code in self.ENCODINGS:
            self.enc.addItem(tr(label), code)
        if self.enc.findData(opts.encoding) < 0:
            self.enc.addItem(opts.encoding, opts.encoding)
        self.enc.setCurrentIndex(self.enc.findData(opts.encoding))
        for label, code in self.DELIMS:
            self.delim.addItem(tr(label), code)
        if self.delim.findData(opts.delimiter) < 0:
            self.delim.addItem(repr(opts.delimiter), opts.delimiter)
        self.delim.setCurrentIndex(self.delim.findData(opts.delimiter))
        self.dec.addItem(tr("Punto  (1234.56)"), False)
        self.dec.addItem(tr("Virgola  (1.234,56)"), True)
        self.dec.setCurrentIndex(1 if opts.decimal_comma else 0)
        self.dates.addItem(tr("Giorno/mese/anno"), "dmy")
        self.dates.addItem(tr("Mese/giorno/anno"), "mdy")
        self.dates.addItem(tr("Non so: rifiuta le date ambigue"), "")
        self.dates.setCurrentIndex(self.dates.findData(opts.date_order))
        self.header = QCheckBox(tr("La prima riga contiene i nomi delle colonne"))
        self.header.setChecked(opts.header)
        self.empty_null = QCheckBox(tr("Celle vuote nelle colonne di testo → NULL"))
        self.empty_null.setChecked(True)
        self.invalid_null = QCheckBox(tr("Valori non convertibili → NULL (altrimenti l'importazione si ferma e indica le righe)"))
        grid.addWidget(QLabel(tr("Codifica:")), 0, 0)
        grid.addWidget(self.enc, 0, 1)
        grid.addWidget(QLabel(tr("Separatore:")), 0, 2)
        grid.addWidget(self.delim, 0, 3)
        grid.addWidget(QLabel(tr("Decimali:")), 0, 4)
        grid.addWidget(self.dec, 0, 5)
        grid.addWidget(QLabel(tr("Date:")), 0, 6)
        grid.addWidget(self.dates, 0, 7)
        grid.addWidget(self.header, 1, 0, 1, 8)
        grid.addWidget(self.empty_null, 2, 0, 1, 8)
        grid.addWidget(self.invalid_null, 3, 0, 1, 8)
        grid.setColumnStretch(8, 1)
        lay.addLayout(grid)
        dest = QHBoxLayout()
        dest.addWidget(QLabel(tr("Destinazione:")))
        self.rb_new = QRadioButton(tr("Nuovo file"))
        self.rb_append = QRadioButton(tr("Aggiungi le righe in fondo al file aperto")
                                      + (tr(" ({0} righe)", fmt_int(len(store.rows))) if store else ""))
        self.rb_new.setChecked(True)
        self.rb_append.setEnabled(store is not None)
        grp = QButtonGroup(self)
        grp.addButton(self.rb_new)
        grp.addButton(self.rb_append)
        dest.addWidget(self.rb_new)
        dest.addWidget(self.rb_append)
        dest.addStretch(1)
        lay.addLayout(dest)
        self.table = QTableWidget(0, 5)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        lay.addWidget(self.table, 1)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setStyleSheet("color: gray")
        lay.addWidget(self.note)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.ok = bb.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setText(tr("Importa"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        for w in (self.enc, self.delim, self.dec, self.dates):
            w.currentIndexChanged.connect(self.refresh)
        self.header.toggled.connect(self.refresh)
        self.rb_append.toggled.connect(lambda _: self.fill_table())
        self.refresh()

    def options(self) -> csvimport.CsvOptions:
        return csvimport.CsvOptions(encoding=self.enc.currentData(), delimiter=self.delim.currentData(),
                                    header=self.header.isChecked(), decimal_comma=self.dec.currentData(),
                                    date_order=self.dates.currentData(),
                                    empty_is_null=self.empty_null.isChecked(),
                                    invalid_to_null=self.invalid_null.isChecked(), skip_lines=self.skip_lines)

    def refresh(self, *_):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.preview = csvimport.preview(self.path, self.options())
        except Exception as e:      # noqa: BLE001
            self.preview = None
            self.table.setRowCount(0)
            self.note.setText(tr("Impossibile leggere il file con queste impostazioni: {0}", e))
            self.ok.setEnabled(False)
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.ok.setEnabled(True)
        self.fill_table()

    def fill_table(self):
        pv = self.preview
        if pv is None:
            return
        append = self.rb_append.isChecked()
        self.table.clear()
        self.table.setHorizontalHeaderLabels([tr("Importa"), tr("Colonna nel CSV"),
                                              tr("Colonna di destinazione") if append else tr("Nome nel Parquet"),
                                              tr("Tipo"), tr("Esempi")])
        self.table.setRowCount(len(pv.names))
        ro = Qt.ItemFlag.ItemIsEnabled
        for i, name in enumerate(pv.names):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Checked)
            self.table.setItem(i, 0, chk)
            src = QTableWidgetItem(name)
            src.setFlags(ro)
            self.table.setItem(i, 1, src)
            if append:
                combo = QComboBox()
                combo.addItem(tr("(ignora)"), None)
                match = 0
                for j, c in enumerate(self.store.columns):
                    combo.addItem(c.name, c.key)
                    if (pv.options.header and c.name.strip().casefold() == name.strip().casefold()) or \
                            (not pv.options.header and j == i):
                        match = j + 1
                combo.setCurrentIndex(match)
                tcell = QTableWidgetItem()
                tcell.setFlags(ro)
                self.table.setItem(i, 3, tcell)
                combo.currentIndexChanged.connect(lambda _=0, r=i: self._sync_target(r))
                self.table.setCellWidget(i, 2, combo)
                self._sync_target(i)
            else:
                nm = QTableWidgetItem(name)
                self.table.setItem(i, 2, nm)
                picker = TypePicker(pv.types[i])
                self.table.setCellWidget(i, 3, picker)
                picker.combo.currentIndexChanged.connect(self._fit_types)
            ex = QTableWidgetItem(csvimport.examples(pv.columns[i]))
            ex.setFlags(ro)
            self.table.setItem(i, 4, ex)
        self.table.setColumnHidden(0, append)
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(2, max(self.table.columnWidth(2), 180))
        self.table.setColumnWidth(3, max(self.table.columnWidth(3), 260))
        self._fit_types()
        self.table.horizontalHeader().setStretchLastSection(True)
        note = tr("Anteprima su {0} righe", fmt_int(pv.rows))
        note += tr(" (il file è più lungo: i tipi sono dedotti da queste)") if pv.truncated else ""
        note += tr(". Durante l'importazione ogni valore viene comunque verificato.")
        if self.skip_lines:
            note += tr(" La riga iniziale «sep=» di Excel è stata riconosciuta e saltata.")
        if pv.options.encoding == self.unsure_encoding:
            note += tr(" Codifica incerta: se negli esempi i testi sono illeggibili, cambia «Codifica».")
        if pv.ambiguous_dates:
            note += tr(" Alcune date sono ambigue: scegli l'ordine in «Date» per importarle come date.")
        if append:
            note += (tr(" I valori vengono convertiti nel tipo della colonna di destinazione; le colonne del "
                        "file senza corrispondenza restano NULL."))
        self.note.setText(note)

    def _fit_types(self, *_):
        """Il tipo decimale aggiunge due caselle: la colonna si allarga per mostrarle."""
        pickers = [w for w in (self.table.cellWidget(i, 3) for i in range(self.table.rowCount())) if w is not None]
        if pickers:
            self.table.setColumnWidth(3, max(self.table.columnWidth(3), *(w.sizeHint().width() + 2 for w in pickers)))

    def _sync_target(self, row: int):
        combo = self.table.cellWidget(row, 2)
        key = combo.currentData()
        col = self.store.col(key) if key is not None else None
        self.table.item(row, 3).setText(f"{col.type}  ({core.type_label(col.type)})" if col else "—")

    def accept(self):
        pv = self.preview
        if pv is None:
            return
        specs, keys = [], []
        try:
            if self.rb_append.isChecked():
                used = {}
                for i in range(len(pv.names)):
                    key = self.table.cellWidget(i, 2).currentData()
                    if key is None:
                        continue
                    col = self.store.col(key)
                    if key in used:
                        raise core.EditorError(tr("La colonna «{0}» è assegnata a due colonne del CSV.", col.name))
                    used[key] = i
                    specs.append(csvimport.ColumnSpec(i, col.name, col.type, col.nullable))
                    keys.append(key)
                missing = [c.name for c in self.store.columns if not c.nullable and c.key not in used]
                if missing:
                    raise core.EditorError(tr("Colonne obbligatorie (NOT NULL) senza corrispondenza nel CSV: ")
                                           + ", ".join(tr("«{0}»", m) for m in missing))
            else:
                names = set()
                for i in range(len(pv.names)):
                    if self.table.item(i, 0).checkState() != Qt.CheckState.Checked:
                        continue
                    name = self.table.item(i, 2).text().strip()
                    if not name:
                        raise core.EditorError(tr("La colonna {0} non ha un nome.", i + 1))
                    if name in names:
                        raise core.EditorError(tr("Nome di colonna ripetuto: «{0}».", name))
                    names.add(name)
                    specs.append(csvimport.ColumnSpec(i, name, self.table.cellWidget(i, 3).type()))
            if not specs:
                raise core.EditorError(tr("Seleziona almeno una colonna da importare."))
        except core.EditorError as e:
            QMessageBox.warning(self, APP_NAME, str(e))
            return
        self.plan = (self.options(), list(pv.names), specs, self.rb_append.isChecked(), keys)
        super().accept()


# --------------------------------------------------------------- filtro

class FilterBar(QWidget):
    apply = Signal()
    clear = Signal()

    def __init__(self):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(6, 3, 6, 3)
        lay.addWidget(QLabel(tr("Filtro:")))
        self.col = QComboBox()
        self.col.setMinimumContentsLength(max(14, len(tr("Tutte le colonne"))))
        self.col.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.op = QComboBox()
        self.op.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)      # le voci cambiano con la colonna
        self.value = QLineEdit()
        self.value.setPlaceholderText(tr("valore…  (Invio per filtrare)"))
        self.value.setClearButtonEnabled(True)
        self.case = QToolButton()
        self.case.setText("Aa")
        self.case.setCheckable(True)
        self.case.setToolTip(tr("Distingui maiuscole/minuscole"))
        b_apply = QPushButton(tr("Filtra"))
        self.b_clear = QPushButton(tr("Rimuovi filtro"))
        self.count = QLabel()
        self.count.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        for w in (self.col, self.op):
            lay.addWidget(w)
        lay.addWidget(self.value, 1)
        lay.addWidget(self.case)
        lay.addWidget(b_apply)
        lay.addWidget(self.b_clear)
        lay.addSpacing(12)
        lay.addWidget(self.count)
        self.col.currentIndexChanged.connect(self._sync_ops)
        self.op.currentIndexChanged.connect(self._sync_value)
        self.value.returnPressed.connect(self.apply)
        b_apply.clicked.connect(self.apply)
        self.b_clear.clicked.connect(self.clear)
        self._types = {}

    def set_columns(self, columns: list):
        key = self.col.currentData()
        self.col.blockSignals(True)
        self.col.clear()
        self.col.addItem(tr("Tutte le colonne"), None)
        self._types = {}
        for c in columns:
            self.col.addItem(c.name, c.key)
            self._types[c.key] = c.type
        i = self.col.findData(key)
        self.col.setCurrentIndex(max(i, 0))
        self.col.blockSignals(False)
        self._sync_ops()

    def _sync_ops(self):
        cur = self.op.currentData()
        key = self.col.currentData()
        t = self._types.get(key)
        self.op.blockSignals(True)
        self.op.clear()
        for code, label in FILTER_OPS:
            if key is None and code not in ("contains", "not_contains"):
                continue
            if t is not None and core.is_nested(t) and code not in ("contains", "not_contains", "is_null", "not_null"):
                continue
            self.op.addItem(tr(label), code)
        i = self.op.findData(cur)
        self.op.setCurrentIndex(max(i, 0))
        self.op.blockSignals(False)
        self.op.setMinimumWidth(self.op.sizeHint().width())     # non si stringe sotto la voce piu' lunga
        self._sync_value()

    def _sync_value(self):
        self.value.setEnabled(self.op.currentData() not in ("is_null", "not_null"))

    def set_filter(self, key, op, text):
        self.col.setCurrentIndex(max(self.col.findData(key), 0))
        self.op.setCurrentIndex(max(self.op.findData(op), 0))
        self.value.setText(text)

    def current(self) -> Filter:
        return Filter(self.col.currentData(), self.op.currentData(), self.value.text(), self.case.isChecked())


# --------------------------------------------------------------- task in background

class _Worker(QObject):
    progress = Signal(int, int)
    done = Signal(object)
    failed = Signal(str, str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            res = self.fn(lambda a, b: self.progress.emit(a, b))
            self.done.emit(res)
        except core.EditorError as e:
            self.failed.emit(str(e), "")
        except Exception as e:      # noqa: BLE001
            self.failed.emit(f"{type(e).__name__}: {e}", traceback.format_exc())


class _Task(QObject):
    def __init__(self, parent: QWidget, title: str):
        super().__init__(parent)
        self.loop = QEventLoop()
        self.result, self.error = None, None
        self.dlg = QProgressDialog(title, "", 0, 0, parent)
        self.dlg.setWindowTitle(APP_NAME)
        self.dlg.setCancelButton(None)
        self.dlg.setWindowModality(Qt.WindowModality.WindowModal)
        self.dlg.setMinimumDuration(0)
        self.dlg.setAutoClose(False)
        self.dlg.setAutoReset(False)

    def on_progress(self, a, b):
        self.dlg.setMaximum(b)
        self.dlg.setValue(a)

    def on_done(self, res):
        self.result = res
        self.loop.quit()

    def on_failed(self, msg, tb):
        self.error = (msg, tb)
        self.loop.quit()


# --------------------------------------------------------------- finestra

class MainWindow(QMainWindow):
    SETTINGS = ("ParquetEditor", "ParquetEditor")
    RECOVERY_DIR: Optional[str] = None          # None = cartella dati dell'utente

    def __init__(self):
        super().__init__()
        self.recovery = Recovery(self.RECOVERY_DIR)
        self._snap_state = None         # ultimo stato gia' copiato
        self._snap_after = 0.0          # non prima di questo istante
        self._seen_stamp = None         # modifica esterna gia' segnalata
        self.settings = QSettings(*self.SETTINGS)
        self.path: Optional[str] = None
        self.codec: Optional[str] = None
        self._busy = False
        self._widths: dict = {}
        self._saved_pos = None
        self._find_cache = None
        self._loading = False
        self.suggested_path: Optional[str] = None
        self.force_dirty = False
        self.setWindowIcon(app_icon())
        self.setAcceptDrops(True)

        self.undo = QUndoStack(self)
        self.undo.setUndoLimit(150)
        self.model = ParquetModel(self)
        self.model.undo = self.undo
        self.view = GridView()
        self.view.setModel(self.model)
        self.delegate = CellDelegate(self.view)
        self.view.setItemDelegate(self.delegate)
        self.view.setWordWrap(False)
        self.view.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.view.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                                  | QAbstractItemView.EditTrigger.EditKeyPressed
                                  | QAbstractItemView.EditTrigger.AnyKeyPressed)
        self.view.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        vh = self.view.verticalHeader()
        vh.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        vh.setDefaultSectionSize(self.fontMetrics().height() + 8)
        vh.setDefaultAlignment(AL.AlignRight | AL.AlignVCenter)
        hh = self.view.horizontalHeader()
        hh.setSectionsMovable(True)
        hh.setHighlightSections(True)
        hh.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        if hasattr(hh, "setSortIndicatorClearable"):
            hh.setSortIndicatorClearable(True)
        self.view.setSortingEnabled(True)
        hh.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        vh.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        hh.customContextMenuRequested.connect(self.header_menu)
        vh.customContextMenuRequested.connect(self.row_header_menu)
        self.view.customContextMenuRequested.connect(self.cell_menu)
        hh.sectionMoved.connect(self.on_section_moved)
        self.view.openDialog.connect(self.edit_in_dialog)
        self.view.errorShown.connect(lambda m: self.status(m, error=True))
        self.model.errorOccurred.connect(self.on_model_error)
        self.model.modelAboutToBeReset.connect(self._before_reset)
        self.model.modelReset.connect(self._after_reset)
        self.model.contentChanged.connect(self._content_changed)
        self.undo.cleanChanged.connect(self.update_title)
        self.undo.indexChanged.connect(lambda _: self._invalidate_find())

        self.filterbar = FilterBar()
        self.filterbar.apply.connect(self.apply_filter)
        self.filterbar.clear.connect(self.clear_filter)
        central = QWidget()
        lay = QVBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.banner = QWidget()
        blay = QHBoxLayout(self.banner)
        blay.setContentsMargins(10, 6, 10, 6)
        self.banner_text = QLabel()
        self.banner_text.setWordWrap(True)
        self.banner_button = QPushButton(tr("Modifica una copia"))
        self.banner_button.clicked.connect(self.edit_copy)
        blay.addWidget(self.banner_text, 1)
        blay.addWidget(self.banner_button)
        self.banner.setObjectName("banner")
        self.banner.setStyleSheet("#banner { background: #fff1cc; } #banner QLabel { color: #3d2f00; }")
        self.banner.hide()
        lay.addWidget(self.banner)
        self.notice = NoticeBar()
        self.notice.check.connect(lambda: self.check_chats())
        self.notice.never.connect(lambda: self.a_offer.trigger())
        lay.addWidget(self.notice)
        lay.addWidget(self.filterbar)
        lay.addWidget(self.view)
        self.setCentralWidget(central)

        self.sel_label = QLabel()
        self.sel_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.statusBar().addPermanentWidget(self.sel_label)
        self._sel_timer = QTimer(self)
        self._sel_timer.setSingleShot(True)
        self._sel_timer.setInterval(150)
        self._sel_timer.timeout.connect(self.update_selection_stats)
        self.view.selectionModel().selectionChanged.connect(lambda *_: self._sel_timer.start())

        self.panel = ReadingPanel(self)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.panel)
        self.panel.hide()
        self.panel.editRequested.connect(lambda: self.edit_in_dialog(self.view.currentIndex()))
        self._panel_timer = QTimer(self)
        self._panel_timer.setSingleShot(True)
        self._panel_timer.setInterval(60)
        self._panel_timer.timeout.connect(self.update_panel)
        self.view.selectionModel().currentChanged.connect(lambda *_: self._panel_timer.start())
        self.model.contentChanged.connect(self._panel_timer.start)
        self.model.modelReset.connect(self._panel_timer.start)
        self.panel.scope.currentIndexChanged.connect(self.update_panel)
        self.panel.visibilityChanged.connect(lambda _: self._panel_timer.start())
        self._menu_col: Optional[int] = None    # colonna del menu aperto con il clic destro sull'intestazione
        self._mark = None               # (riga, colonna, messaggio, testo) del problema scelto nell'elenco
        self.issues = IssuesPanel(self)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.issues)
        self.issues.goTo.connect(self.goto_issue)
        self.issues.fix.connect(self.fix_issue)
        self.issues.deleteRow.connect(self.delete_issue_row)
        self.model.changed.connect(self.issues.on_change)
        self.model.modelReset.connect(lambda: self.issues.checker and self.issues.refresh())
        self._autosave = QTimer(self)
        self._autosave.setInterval(AUTOSAVE_MS)
        self._autosave.timeout.connect(self.autosave)
        self._autosave.start()

        self.find_dialog = FindDialog(self)
        self._build_actions()
        self._build_ribbon()
        self.update_title()
        self.set_enabled_state()
        geo = self.settings.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        else:
            self.resize(1200, 760)
        state = self.settings.value("state")
        if state is not None:
            self.restoreState(state)
        self.issues.hide()              # vuoto finche' non si esegue il controllo

    # ---------------------------------------------------------- azioni
    def _act(self, text, slot, shortcut=None, tip=None, icon=None, on_view=False, checkable=False):
        a = QAction(text, self)
        if shortcut:
            seqs = shortcut if isinstance(shortcut, list) else [shortcut]
            a.setShortcuts([QKeySequence(s) for s in seqs])
        keys = f" ({a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)})" if shortcut else ""
        a.setToolTip(text.replace("&", "").rstrip("…") + keys + (f"\n{tip}" if tip else ""))
        if tip:
            a.setStatusTip(tip)
        if icon:
            a.setIcon(theme_icon(self, *icon))
        a.setCheckable(checkable)
        if on_view:
            a.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            self.view.addAction(a)
        a.triggered.connect(slot)
        return a

    def _build_actions(self):
        SP = QStyle.StandardPixmap
        self.a_new = self._act(tr("&Nuovo"), self.new_file, "Ctrl+N", tr("Crea un nuovo file Parquet"), ("DocumentNew", SP.SP_FileIcon))
        self.a_open = self._act(tr("&Apri…"), self.open_dialog, "Ctrl+O", tr("Apri un file Parquet"), ("DocumentOpen", SP.SP_DialogOpenButton))
        self.a_import = self._act(tr("&Importa CSV…"), lambda: self.import_csv_dialog(), "Ctrl+Shift+O",
                                  tr("Importa un CSV come nuovo file o in fondo a quello aperto"))
        self.a_save = self._act(tr("&Salva"), self.save, "Ctrl+S", tr("Salva (con copia .bak dell'originale)"), ("DocumentSave", SP.SP_DialogSaveButton))
        self.a_save_as = self._act(tr("Salva &con nome…"), self.save_as, "Ctrl+Shift+S", tr("Salva in un altro file"))
        self.a_export = self._act(tr("&Esporta vista in CSV…"), self.export_csv, None, tr("Esporta righe visibili in CSV"))
        self.a_import_jsonl = self._act(tr("Importa &JSONL…"), self.import_jsonl_dialog, None,
                                        tr("Importa un file con un oggetto JSON per riga"))
        self.a_export_jsonl = self._act(tr("Esporta vista in J&SONL…"), self.export_jsonl, None,
                                        tr("Esporta le righe visibili, un oggetto JSON per riga"))
        self.a_quality = self._act(tr("Controllo del &dataset…"), self.show_quality, "Ctrl+Shift+D",
                                   tr("Righe duplicate, valori vuoti, lunghezze"))
        self.a_audit = self._act(tr("Controlla &tutto"), lambda: self.check_chats(), "Ctrl+Shift+K",
                                 tr("Tutti i controlli insieme: chiavi, dati personali, righe duplicate, conversazioni, embedding"))
        self.a_report = self._act(tr("Crea re&port…"), self.create_report, None,
                                  tr("Che cosa è stato trovato, corretto e cambiato, in un file da condividere: senza i dati trovati"))
        self.a_compare = self._act(tr("Cerca doppioni in un altro file…"), self.compare_chats, None, compare_tip())
        self.a_fix = self._act(tr("Correggi…"), self.issues.b_fix.click)
        self.a_ignore = self._act(tr("Ignora"), self.issues.ignore)
        self.a_del_issue = self._act(tr("Elimina la riga"), lambda: self.issues._emit(self.issues.deleteRow))
        self.a_next_issue = self._act(tr("Problema successivo"), lambda: self.issues.step(1), "F8")
        self.a_prev_issue = self._act(tr("Problema precedente"), lambda: self.issues.step(-1), "Shift+F8")
        self.a_issues = self.issues.toggleViewAction()
        self.a_edit_copy = self._act(tr("Modifica una copia"), self.edit_copy)
        self.a_key_col = self._act(tr("Colonna c&hiave"), lambda: (self.toggle_key(None), self.sync_actions()), None,
                                   tr("Blocca NULL e duplicati nella colonna corrente"), checkable=True)
        asc, desc = Qt.SortOrder.AscendingOrder, Qt.SortOrder.DescendingOrder
        self.a_sort_asc = self._act(tr("Ordina crescente ↑"), lambda: self.sort_by(self._col_index(None), asc))
        self.a_sort_desc = self._act(tr("Ordina decrescente ↓"), lambda: self.sort_by(self._col_index(None), desc))
        self.a_sort_none = self._act(tr("Rimuovi ordinamento"), lambda: self.sort_by(-1, asc))
        self.a_filter_col = self._act(tr("Filtra su questa colonna…"), self.filter_column)
        self.a_col_left = self._act(tr("Inserisci colonna a sinistra…"), lambda: self.add_column(None, after=False))
        self.a_col_right = self._act(tr("Inserisci colonna a destra…"), lambda: self.add_column(None, after=True))
        self.a_move_left = self._act(tr("Sposta a sinistra"), lambda: self.move_column(self._col_index(None), -1))
        self.a_move_right = self._act(tr("Sposta a destra"), lambda: self.move_column(self._col_index(None), +1))
        self.a_filter_value = self._act(tr("Filtra per questo valore"),
                                        lambda: self.filter_by_cell(self.view.currentIndex(), False))
        self.a_filter_not = self._act(tr("Escludi questo valore"),
                                      lambda: self.filter_by_cell(self.view.currentIndex(), True))
        self.a_clear_filter = self._act(tr("Rimuovi filtro"), self.clear_filter)
        self.a_case = self._act(tr("Distingui maiuscole/minuscole"), self.filterbar.case.setChecked, checkable=True)
        self.filterbar.case.toggled.connect(self.a_case.setChecked)
        self.a_panel = self.panel.toggleViewAction()
        self.a_panel.setText(tr("Pannello di &lettura"))
        self.a_panel.setShortcut(QKeySequence("F7"))
        self.a_panel.setToolTip(tr("Mostra per intero la cella o la riga corrente (F7)"))
        self.a_panel.setIcon(theme_icon(self, "FormatJustifyLeft", SP.SP_FileDialogDetailedView))
        self.a_offer = self._act(tr("Avviso all'apertura di file con conversazioni o embedding"), self._toggle_offer,
                                 tip=tr("Propone il controllo quando apri uno di questi file"), checkable=True)
        self.a_offer.setChecked(self.settings.value("offer_check", True, type=bool))
        self.a_recovery = self._act(tr("&Recupero dopo un'interruzione"), self._toggle_recovery, checkable=True)
        self.a_recovery.setChecked(self.settings.value("recovery", True, type=bool))
        self.a_info = self._act(tr("&Informazioni sul file…"), self.show_info, "Ctrl+I", tr("Schema, compressione, metadati"), ("DialogInformation", SP.SP_FileDialogInfoView))
        self.a_quit = self._act(tr("E&sci"), self.close, "Ctrl+Q")
        self.a_undo = self.undo.createUndoAction(self, tr("&Annulla"))
        self.a_undo.setShortcut(QKeySequence.StandardKey.Undo)
        self.a_undo.setIcon(theme_icon(self, "EditUndo", SP.SP_ArrowBack))
        self.a_redo = self.undo.createRedoAction(self, tr("&Ripeti"))
        self.a_redo.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        self.a_redo.setIcon(theme_icon(self, "EditRedo", SP.SP_ArrowForward))
        self.a_copy = self._act(tr("&Copia"), self.copy, "Ctrl+C", tr("Copia le celle (incollabili in Excel)"), on_view=True)
        self.a_copy_h = self._act(tr("Copia con &intestazioni"), lambda: self.copy(True), "Ctrl+Shift+C", on_view=True)
        self.a_paste = self._act(tr("I&ncolla"), self.paste, "Ctrl+V", tr("Incolla da Excel o da altre celle"), on_view=True)
        self.a_null = self._act(tr("Imposta &NULL"), self.set_null, "Del", tr("Svuota le celle selezionate (NULL)"), on_view=True)
        self.a_edit_dlg = self._act(tr("Modifica in &finestra…"), lambda: self.edit_in_dialog(self.view.currentIndex()), ["Ctrl+E", "Shift+F2"], on_view=True)
        self.a_find = self._act(tr("&Trova e sostituisci…"), self.show_find, ["Ctrl+F", "Ctrl+H"], tr("Cerca in tutte le colonne"), ("EditFind", SP.SP_FileDialogContentsView))
        self.a_find_next = self._act(tr("Trova successivo"), lambda: self.find_step(+1), "F3")
        self.a_find_prev = self._act(tr("Trova precedente"), lambda: self.find_step(-1), "Shift+F3")
        self.a_goto = self._act(tr("&Vai alla riga…"), self.goto_row, "Ctrl+G")
        self.a_ins_below = self._act(tr("Inserisci riga &sotto"), lambda: self.insert_rows(False), ["Ctrl++", "Ctrl+=", "Ins"], tr("Inserisce righe vuote sotto la selezione"), ("ListAdd", SP.SP_FileDialogNewFolder), on_view=True)
        self.a_ins_above = self._act(tr("Inserisci riga s&opra"), lambda: self.insert_rows(True), "Ctrl+Shift+Ins", on_view=True)
        self.a_dup = self._act(tr("&Duplica righe"), self.duplicate_rows, "Ctrl+D", tr("Duplica le righe selezionate"), on_view=True)
        self.a_del_rows = self._act(tr("&Elimina righe"), self.delete_rows, ["Ctrl+-", "Ctrl+Del"], tr("Elimina le righe selezionate"), ("ListRemove", SP.SP_TrashIcon), on_view=True)
        self.a_sort_perm = self._act(tr("Applica l'&ordinamento ai dati"), self.apply_sort_to_data, None, tr("Salva le righe nell'ordine attualmente visualizzato"))
        self.a_add_col = self._act(tr("&Aggiungi colonna…"), lambda: self.add_column(None), None, tr("Aggiunge una colonna"), ("InsertText", SP.SP_FileDialogNewFolder))
        self.a_ren_col = self._act(tr("&Rinomina colonna…"), lambda: self.rename_column(None), "F4")
        self.a_cast_col = self._act(tr("Cambia &tipo colonna…"), lambda: self.cast_column(None))
        self.a_del_col = self._act(tr("&Elimina colonna"), lambda: self.delete_column(None))
        self.a_prof_col = self._act(tr("&Profilo colonna…"), lambda: self.profile_column(None), "Ctrl+P", tr("Valori distinti, minimo, massimo, più frequenti"))
        self.a_sel_col = self._act(tr("Seleziona colonna"), lambda: self.view.selectColumn(self._col_index(None)), "Ctrl+Space", on_view=True)
        self.a_sel_row = self._act(tr("Seleziona riga"), lambda: self.view.selectRow(self.view.currentIndex().row()), "Shift+Space", on_view=True)
        self.a_autosize = self._act(tr("Adatta &larghezza colonne"), self.autosize_columns, "Ctrl+Shift+W")
        self.a_focus_filter = self._act(tr("&Filtro…"), lambda: (self.filterbar.value.setFocus(), self.filterbar.value.selectAll()), "Ctrl+L")
        self.a_reset_view = self._act(tr("&Rimuovi filtro e ordinamento"), self.reset_view, "Ctrl+Shift+L")
        self.a_backup = self._act(tr("Crea copia &.bak al salvataggio"), self._toggle_backup, checkable=True)
        self.a_backup.setChecked(self.settings.value("backup", True, type=bool))
        self.lang_group, self.date_group = QActionGroup(self), QActionGroup(self)
        current = self.settings.value("language", "auto")
        for code, label in [("auto", tr("Automatica (come il sistema)")), *i18n.LANGUAGES.items()]:
            self._choice(self.lang_group, label, code, code == current, self.choose_language)
        for code, label in (("dmy", tr("Giorno/mese/anno")), ("mdy", tr("Mese/giorno/anno")),
                            ("", tr("Rifiuta le date ambigue"))):
            self._choice(self.date_group, label, code, code == core.FORMATS.date_order, self.choose_date_order)
        self.a_guide = self._act(tr("&Guida ai problemi…"), lambda: self.show_guide())
        self.a_shortcuts = self._act(tr("&Scorciatoie da tastiera"), self.show_shortcuts, "F1")
        self.a_about = self._act(tr("&Informazioni su ") + APP_NAME, self.about)
        self.a_updates = self._act(tr("Verifica &aggiornamenti…"), self.check_updates)
        self.a_desktop = self._act(tr("&Menu delle applicazioni…"), self.desktop_entry, None,
                                   tr("Aggiunge Parquet Edit al menu delle applicazioni, oppure lo toglie"))
        self.a_desktop.setVisible(desktop.available())

        self.codec_group = QActionGroup(self)
        self.codec_actions = {}
        for code, label in [(None, tr("Come il file originale"))] + [(c, c if c != "none" else tr("nessuna")) for c in core.CODECS]:
            a = QAction(label, self, checkable=True)
            a.setData(code)
            a.triggered.connect(lambda _=False, c=code: setattr(self, "codec", c))
            self.codec_group.addAction(a)
            self.codec_actions[code] = a
        self.codec_actions[None].setChecked(True)

    def _choice(self, group, label, code, checked, slot):
        a = QAction(label, self, checkable=True)
        a.setChecked(checked)
        a.triggered.connect(lambda _=False: slot(code))
        group.addAction(a)

    def choose_language(self, code: str):
        self.settings.setValue("language", code)
        QMessageBox.information(self, APP_NAME, tr("La nuova lingua sarà attiva al prossimo avvio."))

    def choose_date_order(self, code: str):
        self.settings.setValue("date_order", code or "ask")
        core.set_formats(code, core.FORMATS.decimal_comma, core.FORMATS.space_thousands)
        self.status(tr("Ordine delle date: {0}", self.date_group.checkedAction().text()))

    def _build_ribbon(self):
        """Un solo menu: le schede, con un pulsante per ogni funzione."""
        def sub(title, actions=()):
            m = QMenu(title, self)
            m.addActions(actions)
            return m
        self.recent_menu = sub(tr("File &recenti"))
        self.recent_menu.aboutToShow.connect(self._fill_recent)
        self.codec_menu = sub(tr("Compressione al salvataggio"), self.codec_group.actions())
        self.date_menu = sub(tr("&Ordine delle date"), self.date_group.actions())
        self.lang_menu = sub("Lingua / Language", self.lang_group.actions())
        keys = {v: k[2:] for k, v in vars(self).items() if k.startswith("a_") and isinstance(v, QAction)}
        keys.update({self.recent_menu: "m_recent", self.codec_menu: "m_codec", self.date_menu: "m_dates",
                     self.lang_menu: "m_langs"})
        tabs = [
            ("file", tr("&File"), [
                self.a_new, self.a_open, self.recent_menu, None, self.a_save, self.a_save_as, self.a_edit_copy,
                self.codec_menu, self.a_backup, self.a_recovery, None,
                self.a_import, self.a_import_jsonl, self.a_export, self.a_export_jsonl, None, self.a_info, self.a_quit]),
            ("edit", tr("&Modifica"), [
                self.a_undo, self.a_redo, None, self.a_copy, self.a_copy_h, self.a_paste, self.a_null,
                self.a_edit_dlg, None, self.a_find, self.a_find_next, self.a_find_prev, self.a_goto, None,
                self.a_sel_row, self.a_sel_col]),
            ("rows", tr("&Righe"), [
                self.a_ins_above, self.a_ins_below, self.a_dup, self.a_del_rows, None, self.a_sort_perm]),
            ("columns", tr("&Colonne"), [
                self.a_add_col, self.a_col_left, self.a_col_right, None, self.a_ren_col, self.a_cast_col,
                self.a_move_left, self.a_move_right, self.a_del_col, None, self.a_key_col, self.a_prof_col,
                self.a_autosize]),
            ("checks", tr("C&ontrolli"), [
                self.a_audit, self.a_report, None, self.a_fix, self.a_ignore, self.a_del_issue, self.a_prev_issue,
                self.a_next_issue, None, self.a_quality, self.a_compare, None, self.a_issues, self.a_offer, self.a_guide]),
            ("view", tr("&Vista"), [
                self.a_panel, None, self.a_sort_asc, self.a_sort_desc, self.a_sort_none, None,
                self.a_focus_filter, self.a_filter_col, self.a_filter_value, self.a_filter_not, self.a_case,
                self.a_clear_filter, self.a_reset_view, None, self.date_menu, self.lang_menu]),
            ("help", tr("&Aiuto"), [self.a_guide, self.a_shortcuts, self.a_desktop, self.a_updates, self.a_about]),
        ]
        self.ribbon = Ribbon(self, [self.a_open, self.a_save, self.a_undo, self.a_redo], tabs, keys)
        self.ribbon.leave.connect(self.view.setFocus)
        on_view = set(self.view.actions())
        self.addActions([a for a in keys if isinstance(a, QAction) and a not in on_view])   # scorciatoie sempre attive
        self.undo.undoTextChanged.connect(self._undo_tip)
        self.undo.redoTextChanged.connect(self._redo_tip)
        self._undo_tip("")
        self._redo_tip("")
        tb = QToolBar(tr("Principale"))
        tb.setObjectName("main_toolbar")
        tb.setMovable(False)
        tb.toggleViewAction().setVisible(False)     # il menu non si puo' nascondere per sbaglio
        tb.addWidget(self.ribbon)
        self.addToolBar(tb)
        self.ribbon.show_tab(self.settings.value("tab", "file"))
        self.view.selectionModel().currentChanged.connect(lambda *_: self.sync_actions())
        self.model.modelReset.connect(self.sync_actions)
        self.model.contentChanged.connect(self.sync_actions)
        self.issues.synced.connect(self.sync_actions)

    def _undo_tip(self, t: str):
        self.a_undo.setToolTip(tr("Annulla: {0} (Ctrl+Z)", t) if t else tr("Annulla (Ctrl+Z)"))

    def _redo_tip(self, t: str):
        self.a_redo.setToolTip(tr("Ripeti: {0} (Ctrl+Y)", t) if t else tr("Ripeti (Ctrl+Y)"))

    def sync_actions(self):
        """Funzioni che dipendono dalla cella o dal problema scelto; quando sono spente il suggerimento dice perche'."""
        st, ci = self.store, self._col_index(None)
        has, col = st is not None, ci is not None
        for a in (self.a_sort_asc, self.a_sort_desc, self.a_filter_col, self.a_col_left, self.a_col_right,
                  self.a_ren_col, self.a_cast_col, self.a_del_col, self.a_key_col, self.a_prof_col, self.a_sel_col):
            a.setEnabled(col)
        self.a_move_left.setEnabled(col and ci > 0)
        self.a_move_right.setEnabled(col and ci < len(st.columns) - 1)
        self.a_key_col.setChecked(col and st.columns[ci].key == st.key_col)
        self.a_sort_none.setEnabled(has and st.sort is not None)
        self.a_clear_filter.setEnabled(has and bool(st.filters))
        for a in (self.a_filter_value, self.a_filter_not):
            a.setEnabled(has and self.view.currentIndex().isValid())
        why = self.issues.why_not()
        compare = why["compare"] if self.issues.checker else ""
        for a, reason in ((self.a_fix, why["fix"]), (self.a_ignore, why["ignore"]), (self.a_del_issue, why["delete"]),
                          (self.a_next_issue, why["step"]), (self.a_prev_issue, why["step"]),
                          (self.a_report, self._why_no_report()), (self.a_compare, compare),
                          (self.a_edit_copy, "" if has and st.read_only else tr("Serve solo per i file in sola lettura."))):
            if not has:
                reason = tr("Prima apri un file.")
            if not hasattr(a, "tip"):
                a.tip = a.toolTip()
            a.setEnabled(not reason)
            a.setToolTip(a.tip + (f"\n{reason}" if reason else ""))
        self.a_issues.setEnabled(self.issues.checker is not None)

    def filter_column(self):
        ci = self._col_index(None)
        if ci is not None:
            self.filterbar.set_filter(self.store.columns[ci].key, "contains", "")
            self.filterbar.value.setFocus()

    def set_enabled_state(self):
        has = self.model.store is not None
        for a in (self.a_save, self.a_save_as, self.a_export, self.a_export_jsonl, self.a_quality, self.a_audit,
                  self.a_info, self.a_copy, self.a_copy_h,
                  self.a_paste, self.a_null, self.a_edit_dlg, self.a_find, self.a_find_next, self.a_find_prev,
                  self.a_goto, self.a_ins_below, self.a_ins_above, self.a_dup, self.a_del_rows,
                  self.a_sort_perm, self.a_add_col, self.a_autosize, self.a_focus_filter, self.a_case,
                  self.a_reset_view, self.a_sel_row):
            a.setEnabled(has)
        self.sync_actions()
        self.filterbar.setEnabled(has)
        kind = self.store.read_only if has else None
        self.banner.setVisible(bool(kind))
        if kind:
            self.banner_text.setText(tr("<b>Sola lettura.</b> Questo file fa parte di una tabella {0}: modificarlo qui può "
                                        "danneggiarla. Per cambiare i dati usa il motore della tabella.", kind))

    # ---------------------------------------------------------- stato/titolo
    @property
    def store(self) -> Optional[core.DataStore]:
        return self.model.store

    def update_title(self, *_):
        if self.path:
            name = os.path.basename(self.path)
        elif self.store is not None:
            name = os.path.basename(self.suggested_path) + tr(" (non salvato)") if self.suggested_path else tr("Senza titolo")
        else:
            name = ""
        dirty = "" if self.undo.isClean() and not self.force_dirty else " *"
        self.setWindowTitle(f"{name}{dirty} — {APP_NAME}" if name else APP_NAME)

    def status(self, msg: str, error: bool = False, ms: int = 6000):
        self.statusBar().setStyleSheet(error_css() if error else "")
        self.statusBar().showMessage(msg, ms)

    def on_model_error(self, msg: str):
        QApplication.beep()
        if "\n" in msg or len(msg) > 120:
            QMessageBox.warning(self, APP_NAME, msg)
        else:
            self.status(msg, error=True)
        if self.store is not None and self.store.sort is None:
            hh = self.view.horizontalHeader()
            hh.blockSignals(True)
            hh.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
            hh.blockSignals(False)

    def show_error(self, msg: str, details: str = ""):
        box = QMessageBox(QMessageBox.Icon.Critical, APP_NAME, msg, parent=self)
        if details:
            box.setDetailedText(details)
        box.exec()

    def _content_changed(self):
        n, tot = len(self.store.view) if self.store else 0, len(self.store.rows) if self.store else 0
        cols = len(self.store.columns) if self.store else 0
        txt = tr("Righe: <b>{0}</b>", fmt_int(n))
        if self.store and (n != tot or self.store.filters):
            txt += tr(" di {0} <span style='color:#b26a00'>(filtrate)</span>", fmt_int(tot))
        txt += tr(" · Colonne: {0}", cols)
        if self.store and self.store.sort:
            c = self.store.col(self.store.sort[0])
            if c:
                txt += tr(" · Ordinate per «{0}» ({1})", html.escape(c.name), tr("decrescente") if self.store.sort[1] else tr("crescente"))
        self.filterbar.count.setText(txt)
        self.filterbar.b_clear.setEnabled(bool(self.store and self.store.filters))
        self._sel_timer.start()

    # ---------------------------------------------------------- reset: posizione e larghezze
    def _before_reset(self):
        if self._loading:
            return
        hh = self.view.horizontalHeader()
        for i, name in enumerate(self.model.last_names[:hh.count()]):
            self._widths[name] = hh.sectionSize(i)
        cur = self.view.currentIndex()
        self._saved_pos = (cur.row(), cur.column(), self.view.verticalScrollBar().value(),
                           self.view.horizontalScrollBar().value()) if cur.isValid() else None

    def _after_reset(self):
        if self.store is None:
            return
        hh = self.view.horizontalHeader()
        need_auto = []
        for i, c in enumerate(self.store.columns):
            w = self._widths.get(c.name)
            if w:
                hh.resizeSection(i, w)
            else:
                need_auto.append(i)
        if need_auto:
            self.autosize_columns(need_auto)
        if self._saved_pos and self.model.rowCount() and self.model.columnCount():
            r, c, vs, hs = self._saved_pos
            r = min(r, self.model.rowCount() - 1)
            c = min(c, self.model.columnCount() - 1)
            self.view.setCurrentIndex(self.model.index(r, c))
            self.view.verticalScrollBar().setValue(vs)
            self.view.horizontalScrollBar().setValue(hs)
        self.filterbar.set_columns(self.store.columns)
        hh.blockSignals(True)
        if self.store.sort:
            hh.setSortIndicator(self.store.col_index(self.store.sort[0]),
                                Qt.SortOrder.DescendingOrder if self.store.sort[1] else Qt.SortOrder.AscendingOrder)
        else:
            hh.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        hh.blockSignals(False)

    def autosize_columns(self, which=None):
        if self.store is None:
            return
        fm = self.view.fontMetrics()
        hh = self.view.horizontalHeader()
        rows = min(self.model.rowCount(), 120)
        cols = range(self.model.columnCount()) if not isinstance(which, list) else which
        for i in cols:
            name = self.store.columns[i].name
            w = fm.horizontalAdvance(name) + 40
            for r in range(rows):
                v = self.model.data(self.model.index(r, i), R.DisplayRole) or ""
                w = max(w, fm.horizontalAdvance(v[:80]) + 18)
            hh.resizeSection(i, max(60, min(w, 380)))

    # ---------------------------------------------------------- task
    def run_task(self, title: str, fn):
        """Esegue fn(progress) in un thread; ritorna (ok, risultato)."""
        self._busy = True
        task = _Task(self, title)
        thread = QThread(self)
        worker = _Worker(fn)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.progress.connect(task.on_progress)
        worker.done.connect(task.on_done)
        worker.failed.connect(task.on_failed)
        task.dlg.show()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        thread.start()
        task.loop.exec()
        thread.quit()
        thread.wait()
        QApplication.restoreOverrideCursor()
        task.dlg.close()
        worker.deleteLater()
        task.deleteLater()
        self._busy = False
        if task.error:
            self.show_error(*task.error)
            return False, None
        return True, task.result

    # ---------------------------------------------------------- file
    def new_file(self):
        if not self.maybe_save():
            return
        self.set_store(core.DataStore.new(), None)

    def open_dialog(self):
        start = self.settings.value("last_dir", os.path.expanduser("~"))
        path, _ = QFileDialog.getOpenFileName(self, tr("Apri file Parquet, CSV o JSONL"), start,
                                              tr("Tutti i formati (*.parquet *.parq *.pq *.csv *.tsv *.txt *.jsonl *.ndjson *.json);;"
                                                 "File Parquet (*.parquet *.parq *.pq);;CSV (*.csv *.tsv *.txt);;"
                                                 "JSONL (*.jsonl *.ndjson *.json);;Tutti i file (*)"))
        if path:
            self.open_path(path)

    def open_path(self, path: str, ask: bool = True):
        if os.path.splitext(path)[1].lower() in CSV_EXT:
            self.import_csv(path)
            return
        if os.path.splitext(path)[1].lower() in jsonl.EXTENSIONS:
            self.open_jsonl(path, ask)
            return
        if ask and not self.maybe_save():
            return
        try:
            info = core.inspect(path)
        except Exception as e:      # noqa: BLE001
            self.show_error(tr("Impossibile leggere «{0}» come file Parquet.\n\n{1}", os.path.basename(path), e))
            return
        avail = core.available_memory()
        need = int(info.uncompressed_bytes * 1.5)
        if avail and need > avail * 0.8:
            r = QMessageBox.warning(self, APP_NAME,
                                    tr("Il file occupa circa {0} in memoria; ne sono disponibili {1}.\n"
                                       "L'apertura potrebbe rallentare molto il PC. Continuare?", fmt_bytes(need), fmt_bytes(avail)),
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                return
        ok, store = self.run_task(tr("Apertura di {0}…", os.path.basename(path)),
                                  lambda p: core.DataStore.load(path, p))
        if ok:
            self.set_store(store, path)
            self.origin = audit.Origin.of(store)
            if self._restore_key():
                return
            self.status(tr("Aperto: {0} righe, {1} colonne, {2}", fmt_int(info.num_rows), info.num_columns, fmt_bytes(info.file_size)))

    def set_store(self, store, path):
        self.recovery.clear()
        self._snap_state = self._seen_stamp = None
        self.path = path
        self.suggested_path = None
        self.force_dirty = False
        self.codec = None
        self.codec_actions[None].setChecked(True)
        self.undo.clear()
        self._widths = {}
        self._saved_pos = None
        self._mark = None
        self.origin = None              # il file com'era all'apertura, per dimostrare nel report che cosa e' cambiato
        self.issues.clear()
        self.issues.hide()
        self._loading = True
        try:
            self.model.set_store(store)
        finally:
            self._loading = False
        if self.model.rowCount() and self.model.columnCount():
            self.view.setCurrentIndex(self.model.index(0, 0))
        self.filterbar.set_columns(store.columns)
        self._content_changed()
        self.set_enabled_state()
        self.update_title()
        if path:
            self.settings.setValue("last_dir", os.path.dirname(path))
            rec = [p for p in (self.settings.value("recent", [], type=list) or []) if p != path]
            self.settings.setValue("recent", [path] + rec[:9])
        self._offer_check()
        self.view.setFocus()

    def import_csv_dialog(self):
        start = self.settings.value("last_dir", os.path.expanduser("~"))
        path, _ = QFileDialog.getOpenFileName(self, tr("Importa CSV"), start,
                                              tr("CSV e testo delimitato (*.csv *.tsv *.txt *.tab);;Tutti i file (*)"))
        if path:
            self.import_csv(path)

    def import_csv(self, path: str):
        name = os.path.basename(path)
        try:
            dlg = CsvImportDialog(self, path, self.store)
        except Exception as e:      # noqa: BLE001
            self.show_error(tr("Impossibile leggere «{0}» come CSV.\n\n{1}", name, e))
            return
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.plan is None:
            return
        opts, names, specs, append, keys = dlg.plan
        if not append and not self.maybe_save():
            return
        ok, res = self.run_task(tr("Importazione di {0}…", name),
                                lambda p: csvimport.import_csv(path, opts, names, specs, p))
        if not ok:
            return
        table, report = res
        self.settings.setValue("last_dir", os.path.dirname(path))
        if append:
            if not self._append_rows([(k, table.column(i)) for i, k in enumerate(keys)], table.num_rows, name):
                return
        else:
            self._new_from_table(table, path)
        msg = tr("Importate {0} righe e {1} colonne da {2}", fmt_int(report.rows), len(specs), name)
        self._import_done(msg, append, report.notes())

    def _append_rows(self, columns: list, n: int, name: str) -> bool:
        """Aggiunge n righe in fondo: columns = [(chiave colonna, valori)]."""
        st = self.store
        if n == 0:
            self.status(tr("Il file non contiene righe da importare."))
            return False
        ids = st.allocate_row_ids(n)
        changes = [core.RowsInsert(st, ids, None)]
        for key, values in columns:
            changes.append(st.set_values(st.col(key), ids, values))
        if not self.model.push(core.Compound(changes), tr("Importa {0} righe da {1}", fmt_int(n), name)):
            return False
        first = self.model.rowCount() - n
        self.view.setCurrentIndex(self.model.index(first, 0))
        self.view.selectionModel().select(
            QItemSelection(self.model.index(first, 0),
                           self.model.index(first + n - 1, self.model.columnCount() - 1)),
            QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.view.scrollTo(self.model.index(first, 0), QAbstractItemView.ScrollHint.PositionAtTop)
        return True

    def _new_from_table(self, table, path: str):
        self.set_store(core.DataStore.from_table(table), None)
        self.suggested_path = os.path.splitext(path)[0] + ".parquet"
        self.force_dirty = True
        self.update_title()

    def _import_done(self, msg: str, append: bool, notes: list):
        if not append:
            msg += tr(". Salva (Ctrl+S) per creare il file Parquet")
        if notes:
            QMessageBox.information(self, APP_NAME, msg + ".\n\n" + "\n".join(notes))
        else:
            self.status(msg + ".", ms=10000)

    # ---------------------------------------------------------- JSONL
    def import_jsonl_dialog(self):
        start = self.settings.value("last_dir", os.path.expanduser("~"))
        path, _ = QFileDialog.getOpenFileName(self, tr("Importa JSONL"), start,
                                              tr("JSONL (*.jsonl *.ndjson *.json);;Tutti i file (*)"))
        if path:
            self.import_jsonl(path)

    def _ask(self, text: str, buttons: list, icon=QMessageBox.Icon.Question) -> int:
        """Domanda con pulsanti propri piu' Annulla; ritorna l'indice scelto o -1."""
        box = QMessageBox(icon, APP_NAME, text, parent=self)
        made = [box.addButton(b, QMessageBox.ButtonRole.ActionRole) for b in buttons]
        box.setEscapeButton(box.addButton(QMessageBox.StandardButton.Cancel))
        box.setDefaultButton(made[0])
        box.exec()
        return made.index(box.clickedButton()) if box.clickedButton() in made else -1

    def import_jsonl(self, path: str):
        """Dal comando Importa: aggiunge le righe al file aperto, oppure apre il JSONL."""
        name = os.path.basename(path)
        choice = 0
        if self.store is not None and not self.store.read_only:
            choice = self._ask(tr("Dove vuoi importare «{0}»?", name),
                               [tr("Nuovo file"), tr("Aggiungi le righe in fondo al file aperto")])
        if choice < 0:
            return
        if choice == 0:
            self.open_jsonl(path)
            return
        store, skip = self.store, False
        while True:
            invalid = []

            def work(p):
                try:
                    return jsonl.import_into(path, store, skip, p)
                except jsonl.InvalidLines as e:
                    invalid.append(str(e))
                    return None
            ok, res = self.run_task(tr("Importazione di {0}…", name), work)
            if not ok:
                return
            if not invalid:
                break
            if self._ask(invalid[0], [tr("Importa le altre righe")], QMessageBox.Icon.Warning) < 0:
                return
            skip = True
        data, report = res
        self.settings.setValue("last_dir", os.path.dirname(path))
        if self._append_rows(list(data.items()), report.rows, name):
            self._import_done(tr("Importate {0} righe e {1} colonne da {2}", fmt_int(report.rows), len(data), name),
                              True, report.notes())

    def open_jsonl(self, path: str, ask: bool = True):
        """Apre il JSONL come documento: Salva riscrive lo stesso file."""
        if ask and not self.maybe_save():
            return
        name = os.path.basename(path)
        ok, res = self.run_task(tr("Apertura di {0}…", name), lambda p: jsonl.load(path, p))
        if not ok:
            return
        store, report = res
        self.set_store(store, store.file)
        self.origin = audit.Origin.of(store) if store.file else None
        if store.file is None:              # array JSON: si salva come JSONL o Parquet
            self.settings.setValue("last_dir", os.path.dirname(path))
            self.suggested_path = os.path.splitext(path)[0] + ".jsonl"
            self.force_dirty = True
            self.update_title()
        elif self._restore_key():
            return
        self.status(" ".join([tr("Aperto: {0} righe, {1} colonne, {2}", fmt_int(report.rows), len(store.columns),
                                 fmt_bytes(os.path.getsize(path))) + ".", *report.notes()]), ms=10000)

    def export_jsonl(self):
        if self.store is None:
            return
        known = self.path or self.suggested_path
        base = os.path.splitext(known)[0] + ".jsonl" if known else tr("dati.jsonl")
        path, _ = QFileDialog.getSaveFileName(self, tr("Esporta vista in JSONL"), base, "JSONL (*.jsonl)")
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".jsonl"
        store, backup = self.store, self.a_backup.isChecked()
        ok, rep = self.run_task(tr("Esportazione JSONL…"), lambda p: jsonl.export(store, path, p, store.source, backup))
        if ok:
            msg = tr("Esportate {0} righe in {1}", fmt_int(rep.rows), os.path.basename(path))
            if rep.not_finite:
                msg += tr(" · {0} valori NaN o infiniti scritti come null", fmt_int(rep.not_finite))
            if rep.broken:
                msg += tr(" · {0} righe non valide lasciate come sono", fmt_int(rep.broken))
            self.status(msg)

    # ---------------------------------------------------------- dataset, chiave, lettura
    def show_quality(self):
        if self.store is None:
            return
        dlg = QualityDialog(self, self.store, self.run_task)
        dlg.showRows.connect(self.show_only)
        dlg.deleteRows.connect(self._delete_duplicates)
        if dlg.refresh():
            if self.issues.isVisible():         # in alto, per lasciare in vista l'elenco dei problemi
                dlg.move(self.mapToGlobal(QPoint(max(0, (self.width() - dlg.width()) // 2), 0)))
            dlg.exec()

    def show_only(self, ids, what: str):
        st = self.store
        st.filters = [Filter(None, "rows", rows=np.asarray(ids))]
        st.refresh_view()
        self._saved_pos = None
        self.model.full_reset()
        if self.model.rowCount():
            self.view.setCurrentIndex(self.model.index(0, 0))
        self.status(tr("{0} righe mostrate: {1}. «Rimuovi filtro» per tornare a tutte.", fmt_int(len(st.view)), what), ms=10000)

    def _delete_duplicates(self, ids):
        if self.model.push(core.RowsDelete(self.store, np.asarray(ids).copy()), tr("Elimina duplicati")):
            self.status(tr("Eliminate {0} righe (Ctrl+Z per annullare)", fmt_int(len(ids))))

    def _key_names(self) -> dict:
        try:
            return dict(json.loads(self.settings.value("keys", "{}")))
        except (TypeError, ValueError):
            return {}

    def _remember_key(self):
        """La scelta resta nelle preferenze, non nel file Parquet."""
        if not self.path:
            return
        names, col = self._key_names(), self.store.key_column()
        names.pop(self.path, None)
        if col is not None:
            names[self.path] = col.name
        self.settings.setValue("keys", json.dumps(dict(list(names.items())[-100:])))

    def _restore_key(self) -> bool:
        """Riattiva la chiave scelta in passato; vero se ha gia' scritto un avviso nella barra di stato."""
        name = self._key_names().get(self.path)
        col = next((c for c in self.store.columns if c.name == name), None) if name else None
        if col is None:
            return False
        self.store.key_col = col.key
        if self.store.key_problems():
            self.store.key_col = None
            self.status(tr("La colonna chiave «{0}» ora contiene NULL o duplicati: controllo disattivato.", name),
                        error=True, ms=15000)
            return True
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, self.model.columnCount() - 1)
        return False

    def toggle_key(self, ci):
        ci = self._col_index(ci)
        if ci is None:
            return
        st, col = self.store, self.store.columns[ci]
        old = st.key_col
        if old == col.key:
            st.key_col = None
            self.status(tr("«{0}» non è più la colonna chiave", col.name))
        else:
            if core.is_nested(core.storage(col.type)):
                self.show_error(tr("Una struttura o una lista non può essere una chiave."))
                return
            st.key_col = col.key
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                problems = st.key_problems(new_rows_may_be_null=False)
            finally:
                QApplication.restoreOverrideCursor()
            if problems:
                st.key_col = old
                self.show_error(tr("«{0}» non può essere la chiave:\n\n• ", col.name) + "\n• ".join(problems))
                return
            self.status(tr("«{0}» è la colonna chiave: NULL e duplicati verranno rifiutati", col.name))
        self._remember_key()
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, self.model.columnCount() - 1)

    def update_panel(self, *_):
        if self.panel.isVisible():
            cur = self.view.currentIndex()
            mark = None
            if self._mark and cur.isValid():
                here = self.model.row_id(cur.row()), self.model.column(cur.column()).key
                mark = self._mark[2:] if here == self._mark[:2] else None
            self.panel.show_cell(self.store, cur.row(), cur.column(), mark)

    # ---------------------------------------------------------- conversazioni
    def _offer_check(self):
        """Fascia per i file con conversazioni o embedding; il controllo parte solo se lo si chiede."""
        wanted = self.store is not None and self.a_offer.isChecked() and self.issues.checker is None
        broken = len(self.store.broken_rows()) if self.store is not None and self.issues.checker is None else 0
        self.notice.offer(*(chatcheck.looks_like(self.store) if wanted else (False, False)), broken)

    def _toggle_offer(self, on: bool):
        self.settings.setValue("offer_check", on)
        self._offer_check()
        self.status(tr("Avviso attivo.") if on else
                    tr("Avviso disattivato: si riattiva dalla scheda Controlli, con «{0}».", icons.name("offer")))

    def check_chats(self, reference=None):
        st = self.store
        if st is None:
            return
        if reference is None and self.issues.checker:       # "Ricontrolla" mantiene il file di confronto
            reference = self.issues.checker.reference

        ok, res = self.run_task(tr("Controllo del file…"), lambda p: self._audit(st, reference, p))
        if ok:
            self._mark = None
            self.notice.hide()
            self.issues.set_result(*res)
            self.ribbon.show_tab("checks")          # i pulsanti che servono adesso
            self.issues.show()
            self.issues.raise_()

    @staticmethod
    def _audit(st, reference, progress) -> tuple:
        checker = chatcheck.Checker(st, reference)
        found = checker.run(progress=lambda i, n: progress(i * 3, n * 4))
        return checker, found, audit.table(st, checker.chats, lambda i, n: progress(3 * n + i, n * 4))

    # ---------------------------------------------------------- report
    def _why_no_report(self) -> str:
        if self.issues.checker is None:
            return tr("Prima premi «{0}».", icons.name("audit"))
        if not self.path or self.force_dirty or not self.undo.isClean():
            return tr("Prima salva il file: il report descrive il file salvato.")
        return ""

    def create_report(self):
        if self.store is None or self._why_no_report():
            return
        base = os.path.splitext(self.path)[0] + "-report.html"
        path, kind = QFileDialog.getSaveFileName(self, tr("Crea report"), base, tr("Pagina da leggere (*.html);;Dati per i programmi (*.json)"))
        if not path:
            return
        if not path.lower().endswith((".html", ".htm", ".json")):
            path += ".json" if ".json" in kind else ".html"
        if safety.same_path(path, self.path):
            return
        st, checker = self.store, self.issues.checker
        if st.changed_on_disk():
            self.show_error(tr("Il file è cambiato dopo il salvataggio: salvalo di nuovo e rifai il report."))
            return
        ok, res = self.run_task(tr("Controllo del file…"), lambda p: self._audit(st, checker.reference, p))
        if not ok:
            return
        self.issues.set_result(*res, keep=True)         # il report parla del file com'e' adesso, non dell'ultimo controllo
        outcomes, skipped = self.issues.outcomes(), self.issues.skipped()
        ok, data = self.run_task(tr("Confronto con il file di partenza…"), lambda p: audit.store_report(
            st, self.path, self.origin, outcomes, skipped, res[2], f"Parquet Edit {APP_VERSION}", p))
        if not ok:
            return
        try:
            audit.write(path, data)
        except OSError as e:
            self.show_error(tr("Impossibile scrivere «{0}».\n\n{1}", os.path.basename(path), e))
            return
        self.status(tr("Report creato: {0}", os.path.basename(path)), ms=10000)
        if path.lower().endswith((".html", ".htm")):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def compare_chats(self):
        start = self.settings.value("last_dir", os.path.expanduser("~"))
        path, _ = QFileDialog.getOpenFileName(self, tr("Scegli il file in cui cercare i doppioni"), start,
                                              tr("Parquet e JSONL (*.parquet *.parq *.pq *.jsonl *.ndjson *.json);;"
                                                 "Tutti i file (*)"))
        if not path:
            return
        ok, ref = self.run_task(tr("Lettura di {0}…", os.path.basename(path)),
                                lambda p: chatcheck.Reference.load(path, p))
        if ok:
            self.check_chats(ref)

    def goto_issue(self, issue):
        """Mostra la conversazione nel punto del problema."""
        st = self.store
        row = np.nonzero(st.view == issue.row_id)[0]
        ci = 0 if issue.col_key == jsonl.LINE else st.col_index(issue.col_key)
        if ci < 0:
            return
        if not len(row):
            self.clear_filter()
            row = np.nonzero(st.view == issue.row_id)[0]
            if not len(row):
                return
            self.status(tr("Filtro tolto per mostrare la riga {0}.", fmt_int(int(row[0]) + 1)))
        self._mark = (issue.row_id, issue.col_key, issue.message, issue.find)
        self.panel.scope.setCurrentIndex(0)
        self.panel.show()
        idx = self.model.index(int(row[0]), ci)
        self.view.setCurrentIndex(idx)
        self.view.scrollTo(idx, QAbstractItemView.ScrollHint.PositionAtCenter)
        self._panel_timer.start()

    def fix_issue(self, issue):
        """Apre la correzione; a problema risolto passa a quello che ne prende il posto nell'elenco."""
        if issue.kind == "duplicate":
            return
        if issue.col_key == jsonl.LINE:
            if not self.store.read_only:
                self.goto_issue(issue)
                self.fix_line(issue.row_id, issue)
            return
        st, col = self.store, self.store.col(issue.col_key)
        if col is None or st.read_only or issue.kind == "overlap":
            return
        self.goto_issue(issue)
        idx = self.view.currentIndex()
        text = core.edit_text(st.cell(issue.row_id, col))
        try:
            value = json.loads(text or "null")
        except (ValueError, RecursionError):
            value = None
        empty = issue.code == "empty_chat" and value in (None, []) and col.key in self.issues.checker.chats
        if empty:
            value = chatcheck.starter(st, col)      # niente da correggere: si scrive la conversazione
        if not (isinstance(value, list) and value and all(isinstance(m, dict) for m in value)):
            self.edit_in_dialog(idx, issue)     # non e' una conversazione: resta la modifica come testo
        else:
            dlg = ConversationDialog(self, tr("Correggi la conversazione · riga {0}", fmt_int(idx.row() + 1)), value, text,
                                     issue.message or 0, issue.find,
                                     lambda t: core.parse_value(t, col.type, col.nullable), issue.detail, issue, col.name)
            if dlg.exec() != QDialog.DialogCode.Accepted or dlg.result_arr is None or (dlg.msgs == value and not empty):
                return
            if not self.model.push(core.CellsChange(st, [(issue.row_id, col.key, dlg.result_arr)]),
                                   tr("Modifica «{0}»", col.name)):
                return
        now = self.issues.current()
        if now is not None and now.ident() != issue.ident():
            self.goto_issue(now)

    def fix_line(self, rid: int, issue=None):
        """Corregge una riga JSONL non valida: diventa una riga come le altre."""
        st = self.store
        if st.read_only:
            return
        text = st.source.text(rid)
        if text is None:
            self.show_error(tr("Questa riga non è testo UTF-8: si può solo eliminare."))
            return
        found = issue or next(iter(chatcheck.Checker(st).run([rid]).get((rid, jsonl.LINE), ())), None)
        dlg = LineDialog(self, tr("Correggi la riga {0}", fmt_int(int(st.data_positions([rid])[0]) + 1)), text, found, jsonl.parse_line)
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.result_text is None:
            return
        try:
            change = jsonl.repair(st, rid, dlg.result_text)
        except core.EditorError as e:
            self.show_error(str(e))
            return
        if not self.model.push(change, tr("Correggi la riga {0}", fmt_int(int(st.data_positions([rid])[0]) + 1))):
            return
        if self.issues.checker is None:
            self._offer_check()
        elif self.issues.stale or not self.issues.checker.keys:         # la riga ha portato colonne o tipi nuovi
            self.check_chats()
        now = self.issues.current()
        if issue is not None and now is not None and now.ident() != issue.ident():
            self.goto_issue(now)

    def delete_issue_row(self, issue):
        if self.model.push(core.RowsDelete(self.store, np.asarray([issue.row_id])), tr("Elimina righe")):
            self.status(tr("Eliminate {0} righe (Ctrl+Z per annullare)", 1))
            now = self.issues.current()
            if now is not None:
                self.goto_issue(now)

    # ---------------------------------------------------------- tabelle e modifiche esterne
    def edit_copy(self):
        st = self.store
        if st is None or not st.read_only:
            return
        name = os.path.splitext(os.path.basename(self.path))[0]
        self.suggested_path = os.path.join(os.path.expanduser("~"), name + tr("-copia") + ".parquet")
        self.path = None
        self.force_dirty = True
        st.detach()
        self.set_enabled_state()
        self.update_title()
        self.update_panel()
        self.status(tr("Ora modifichi una copia: al salvataggio scegli una cartella fuori dalla tabella."), ms=10000)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.ActivationChange and self.isActiveWindow() and hasattr(self, "find_dialog"):
            QTimer.singleShot(0, self.check_external)

    def check_external(self):
        """Tornando sulla finestra: se il file e' stato riscritto da altri, lo dice subito."""
        st = self.store
        if self._busy or st is None or not self.path or QApplication.activeModalWidget() or not st.changed_on_disk():
            return
        now = os.stat(self.path).st_mtime_ns
        if now == self._seen_stamp:
            return
        self._seen_stamp = now
        if self.is_dirty():
            self.status(tr("Attenzione: «{0}» è stato modificato da un altro programma.", os.path.basename(self.path)),
                        error=True, ms=30000)
        elif QMessageBox.question(self, APP_NAME, tr("«{0}» è stato modificato da un altro programma. Ricaricarlo?",
                                                     os.path.basename(self.path))) == QMessageBox.StandardButton.Yes:
            self.open_path(self.path, ask=False)

    # ---------------------------------------------------------- recupero
    def is_dirty(self) -> bool:
        return self.store is not None and (self.force_dirty or not self.undo.isClean())

    def _toggle_recovery(self, on):
        self.settings.setValue("recovery", bool(on))
        if not on:
            self.recovery.clear()
            self._snap_state = None

    def autosave(self):
        """Copia di recupero, solo se c'e' qualcosa di nuovo e non si sta scrivendo in una cella."""
        if not self.is_dirty():
            self.recovery.clear()
            self._snap_state = None
            return
        state = (self.model.version, self.undo.index(), self.store.key_col)
        if (not self.a_recovery.isChecked() or self._busy or self.recovery.busy() or state == self._snap_state
                or time.monotonic() < self._snap_after or QApplication.activeModalWidget()
                or self.view.state() == QAbstractItemView.State.EditingState):
            return
        start = time.monotonic()
        try:
            self.recovery.snapshot(self.store, self.path, self.suggested_path)
        except Exception as e:      # noqa: BLE001 - es. disco pieno: si riprova al giro successivo
            self.recovery.error = str(e)
            return
        self._snap_state = state
        # con tabelle enormi la copia rallenta: piu' e' lenta, piu' rara diventa
        self._snap_after = time.monotonic() + 100 * (time.monotonic() - start)

    def offer_recovery(self):
        orphans = self.recovery.orphans()
        for i, o in enumerate(orphans):
            path = o.meta.get("path") or o.meta.get("suggested")
            name = os.path.basename(path) if path else tr("Senza titolo")
            when = QDateTime.fromSecsSinceEpoch(int(o.meta.get("time", 0)))
            choice = self._ask(tr("L'app si è chiusa senza salvare le modifiche a «{0}».\nUltima copia: {1}, {2} righe.",
                                  name, QLocale(i18n.language()).toString(when, QLocale.FormatType.ShortFormat),
                                  fmt_int(o.meta.get("rows", 0))),
                               [tr("Recupera"), tr("Elimina la copia")], QMessageBox.Icon.Warning)
            if choice == 1:
                self.recovery.discard(o)
            elif choice == 0:
                ok, store = self.run_task(tr("Recupero di {0}…", name), lambda p, o=o: self.recovery.load(o, p))
                if not ok:
                    o.lock.unlock()
                    continue
                self.set_store(store, store.file)
                self.recovery.adopt(o)
                self.suggested_path = None if store.file else path
                self.force_dirty = True
                self.update_title()
                self.status(tr("Modifiche recuperate. Salva per conservarle."), ms=15000)
                for other in orphans[i + 1:]:       # restano per il prossimo avvio
                    other.lock.unlock()
                return
            else:
                o.lock.unlock()

    def _fill_recent(self):
        self.recent_menu.clear()
        rec = self.settings.value("recent", [], type=list) or []
        for p in rec:
            a = self.recent_menu.addAction(p)
            a.setEnabled(os.path.exists(p))
            a.triggered.connect(lambda _=False, p=p: self.open_path(p))
        if not rec:
            self.recent_menu.addAction(tr("(nessuno)")).setEnabled(False)

    def _toggle_backup(self, on):
        self.settings.setValue("backup", bool(on))

    def save(self) -> bool:
        if self.store is None:
            return False
        if not self.path or self.store.file is None:
            return self.save_as()
        return self._save_to(self.path)

    def save_as(self) -> bool:
        if self.store is None:
            return False
        start = self.path or self.suggested_path or \
            os.path.join(self.settings.value("last_dir", os.path.expanduser("~")), tr("dati.parquet"))
        kinds = [tr("File Parquet (*.parquet)")]
        if self.store.source:
            kinds.insert(0 if self._is_jsonl(start) else 1, "JSONL (*.jsonl)")
        path, kind = QFileDialog.getSaveFileName(self, tr("Salva con nome"), start, ";;".join(kinds + [tr("Tutti i file (*)")]))
        if not path:
            return False
        if not os.path.splitext(path)[1]:
            path += ".jsonl" if "jsonl" in kind else ".parquet"
        if self._is_jsonl(path) and not self.store.source:
            self.show_error(tr("Questo file non viene da un JSONL: per crearne uno usa «{0}» nella scheda File.", icons.name("export_jsonl")))
            return False
        if self._save_to(path):
            self.path = self.store.file       # puo' differire se si e' scelto un altro nome strada facendo
            self._remember_key()
            self.settings.setValue("last_dir", os.path.dirname(path))
            self.update_title()
            return True
        return False

    @staticmethod
    def _is_jsonl(path: str) -> bool:
        return os.path.splitext(path)[1].lower() in jsonl.EXTENSIONS

    def _drop_broken(self) -> bool:
        """Un Parquet non puo' contenere righe non valide: si tolgono solo se l'utente lo decide."""
        st = self.store
        bad = st.broken_rows()
        if not len(bad):
            return True
        choice = self._ask(tr("{0} righe non sono JSON valido e non possono entrare in un file Parquet.", fmt_int(len(bad))),
                           [tr("Mostrale nell'elenco dei problemi"), tr("Salva senza quelle righe")], QMessageBox.Icon.Warning)
        if choice == 0:
            self.check_chats()
        return choice == 1 and self.model.push(core.RowsDelete(st, bad.copy()), tr("Elimina {0} righe", fmt_int(len(bad))))

    def _save_to(self, path: str) -> bool:
        if self.view.state() == QAbstractItemView.State.EditingState:
            self.filterbar.value.setFocus()     # il cambio di focus conferma la cella in modifica
            self.view.setFocus()
        store, codec, backup = self.store, self.codec, self.a_backup.isChecked()
        as_jsonl, force = self._is_jsonl(path), False
        if not as_jsonl and not self._drop_broken():
            return False
        if store.changed_on_disk(path):
            choice = self._ask(tr("«{0}» è stato modificato da un altro programma dopo l'apertura.\n\nSe sovrascrivi, "
                                  "le sue modifiche vengono sostituite dalle tue.", os.path.basename(path))
                               + (tr(" Una copia resta in .external.bak.") if backup else ""),
                               [tr("Salva con nome…"), tr("Sovrascrivi")], QMessageBox.Icon.Warning)
            if choice == 0:
                return self.save_as()
            if choice < 0:
                return False
            force = True
        ok, info = self.run_task(tr("Salvataggio di {0}…", os.path.basename(path)),
                                 (lambda p: jsonl.save(store, path, backup, force, p)) if as_jsonl else
                                 lambda p: store.save(path, codec=codec, backup=backup, overwrite_external=force, progress=p))
        if not ok:
            return False
        self.recovery.clear()
        self._snap_state = None
        self.undo.setClean()
        self.force_dirty = False
        self.suggested_path = None
        self.sync_actions()             # il report si puo' fare solo a file salvato
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, max(0, self.model.columnCount() - 1))
        self.model.headerDataChanged.emit(Qt.Orientation.Vertical, 0, max(0, self.model.rowCount() - 1))
        self.view.viewport().update()
        if as_jsonl:
            msg = tr("Salvato: {0} righe, {1}", fmt_int(info.rows), fmt_bytes(os.path.getsize(store.file)))
            if info.not_finite:
                msg += tr(" · {0} valori NaN o infiniti scritti come null", fmt_int(info.not_finite))
            if info.broken:
                msg += tr(" · {0} righe non valide lasciate come sono", fmt_int(info.broken))
        else:
            msg = tr("Salvato: {0} righe, {1}, compressione {2}", fmt_int(info.num_rows), fmt_bytes(info.file_size), info.main_codec)
        self.status(msg + (tr(" · versione iniziale in .bak") if backup else ""))
        return True

    def maybe_save(self) -> bool:
        if not self.is_dirty():
            return True
        name = os.path.basename(self.path) if self.path else tr("Senza titolo")
        r = ask_save(self, tr("Salvare le modifiche a «{0}»?", name))
        if r == QMessageBox.StandardButton.Save:
            return self.save()
        return r == QMessageBox.StandardButton.Discard

    def export_csv(self):
        if self.store is None:
            return
        base = os.path.splitext(self.path)[0] + ".csv" if self.path else tr("dati.csv")
        f_std, f_xl = tr("CSV standard, virgola, UTF-8 (*.csv)"), tr("CSV per Excel italiano, punto e virgola (*.csv)")
        first, second = (f_xl, f_std) if i18n.decimal_comma() else (f_std, f_xl)
        path, flt = QFileDialog.getSaveFileName(self, tr("Esporta vista in CSV"), base, f"{first};;{second}")
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".csv"
        store, excel = self.store, flt == f_xl
        ids = store.valid_rows(store.view)
        ok, _ = self.run_task(tr("Esportazione CSV…"), lambda p: store.export_csv(path, excel_it=excel, ids=ids))
        if ok:
            left = len(store.view) - len(ids)
            self.status(tr("Esportate {0} righe in {1}", fmt_int(len(ids)), os.path.basename(path))
                        + (tr(" · {0} righe non valide lasciate fuori", fmt_int(left)) if left else ""))

    def show_info(self):
        if self.store is not None:
            InfoDialog(self, self.store, self.path).exec()

    # ---------------------------------------------------------- selezione
    def _ranges(self):
        return [(r.top(), r.bottom(), r.left(), r.right()) for r in self.view.selectionModel().selection()]

    def selected_rows(self) -> np.ndarray:
        rngs = self._ranges()
        if not rngs:
            cur = self.view.currentIndex()
            return np.array([cur.row()]) if cur.isValid() else np.array([], dtype=np.int64)
        return np.unique(np.concatenate([np.arange(t, b + 1) for t, b, _, _ in rngs]))

    def _cells_by_column(self) -> dict:
        """{indice colonna: posizioni di vista selezionate}"""
        out: dict = {}
        for t, b, l, r in self._ranges():
            for c in range(l, r + 1):
                out.setdefault(c, []).append(np.arange(t, b + 1))
        if not out:
            cur = self.view.currentIndex()
            if cur.isValid():
                out[cur.column()] = [np.array([cur.row()])]
        return {c: np.unique(np.concatenate(v)) for c, v in out.items()}

    def update_selection_stats(self):
        if self.store is None:
            self.sel_label.clear()
            return
        rngs = self._ranges()
        total = sum((b - t + 1) * (r - l + 1) for t, b, l, r in rngs)
        if total <= 1:
            self.sel_label.clear()
            return
        if total > 5_000_000:
            self.sel_label.setText(tr("Celle: {0}", fmt_int(total)))
            return
        nulls, cnt, s, mn, mx = 0, 0, 0.0, None, None
        numeric = False
        for ci, pos in self._cells_by_column().items():
            col = self.store.columns[ci]
            ag = self.store.aggregate(col, self.store.view[pos])
            nulls += ag["nulls"]
            if "sum" in ag:
                numeric = True
                cnt += ag["count"] - ag["nulls"]
                s += ag["sum"] or 0
                mn = ag["min"] if mn is None else min(mn, ag["min"])
                mx = ag["max"] if mx is None else max(mx, ag["max"])
        parts = [tr("Celle: {0}", fmt_int(total))]
        if nulls:
            parts.append(f"NULL: {fmt_int(nulls)}")
        if numeric and cnt:
            parts += [tr("Somma: {0}", fmt_num(s)), tr("Media: {0}", fmt_num(s / cnt)), tr("Min: {0}", fmt_num(mn)), tr("Max: {0}", fmt_num(mx))]
        self.sel_label.setText("   ".join(parts))

    # ---------------------------------------------------------- appunti
    def copy(self, headers: bool = False):
        if self.store is None:
            return
        rngs = self._ranges()
        if not rngs:
            return
        t, b = min(x[0] for x in rngs), max(x[1] for x in rngs)
        l, r = min(x[2] for x in rngs), max(x[3] for x in rngs)
        ncells = (b - t + 1) * (r - l + 1)
        if ncells > 2_000_000 and QMessageBox.question(
                self, APP_NAME, tr("Copiare {0} celle? L'operazione può richiedere tempo.", fmt_int(ncells))) \
                != QMessageBox.StandardButton.Yes:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            ids = self.store.view[t:b + 1]
            cols = [core.format_array(self.store.values(self.store.columns[c], ids)) for c in range(l, r + 1)]
            single = len(rngs) == 1
            lines = []
            if headers:
                lines.append("\t".join(tsv_escape(self.store.columns[c].name) for c in range(l, r + 1)))
            sel = self.view.selectionModel()
            for i in range(b - t + 1):
                row = []
                for j in range(r - l + 1):
                    if single or sel.isSelected(self.model.index(t + i, l + j)):
                        row.append(tsv_escape(cols[j][i]))
                    else:
                        row.append("")
                lines.append("\t".join(row))
            QGuiApplication.clipboard().setText("\r\n".join(lines) + "\r\n")
        finally:
            QApplication.restoreOverrideCursor()
        self.status(tr("Copiate {0} celle", fmt_int(ncells)))

    def paste(self):
        if self.store is None:
            return
        text = QGuiApplication.clipboard().text()
        if not text:
            return
        if text.endswith("\r\n"):
            text = text[:-2]
        elif text.endswith("\n"):
            text = text[:-1]
        grid = list(csv.reader(io.StringIO(text), delimiter="\t"))
        if not grid:
            grid = [[""]]
        cur = self.view.currentIndex()
        rngs = self._ranges()
        if not cur.isValid() and not rngs:
            return
        st = self.store
        changes: list = []
        if len(grid) == 1 and len(grid[0]) == 1 and sum((b - t + 1) * (r - l + 1) for t, b, l, r in rngs) > 1:
            # un solo valore su più celle: riempi la selezione
            for ci, pos in self._cells_by_column().items():
                col = st.columns[ci]
                arr, err = core.parse_column([grid[0][0]], col.type, col.nullable)
                if err:
                    self.show_error(tr("«{0}»: {1}", col.name, err[0][1]))
                    return
                changes.append(st.set_values(col, st.view[pos], pa.repeat(arr[0], len(pos))))
            if not self.model.push(core.Compound(changes), tr("Incolla")):
                return
            return
        r0 = min((x[0] for x in rngs), default=cur.row())
        c0 = min((x[2] for x in rngs), default=cur.column())
        ncols = max(len(r) for r in grid)
        if c0 + ncols > len(st.columns):
            self.status(tr("Ignorate {0} colonne in eccesso", c0 + ncols - len(st.columns)), error=True)
            ncols = len(st.columns) - c0
        extra = r0 + len(grid) - len(st.view)
        new_ids = np.array([], dtype=np.int64)
        if extra > 0:
            r = QMessageBox.question(self, APP_NAME, tr("I dati incollati superano la fine della tabella.\nAggiungere {0} righe in fondo?", fmt_int(extra)),
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                                     | QMessageBox.StandardButton.Cancel)
            if r == QMessageBox.StandardButton.Cancel:
                return
            if r == QMessageBox.StandardButton.No:
                grid = grid[:len(st.view) - r0]
                extra = 0
        ids = st.view[r0:r0 + len(grid)]
        errors = []
        parsed = []
        for j in range(ncols):
            col = st.columns[c0 + j]
            texts = [row[j] if j < len(row) else "" for row in grid]
            arr, err = core.parse_column(texts, col.type, col.nullable)
            for i, msg in err:
                errors.append(tr("Riga {0}, «{1}»: {2}", r0 + i + 1, col.name, msg.splitlines()[0]))
            parsed.append((col, arr))
            if len(errors) >= 10:
                break
        if errors:
            self.show_error(tr("Incolla annullato, alcuni valori non sono validi:\n\n") + "\n".join(errors[:10]))
            return
        if extra > 0:
            new_ids = st.allocate_row_ids(extra)
            anchor = int(st.view[-1]) if len(st.view) else None
            changes.append(core.RowsInsert(st, new_ids, anchor))
        all_ids = np.concatenate([ids, new_ids])
        for col, arr in parsed:
            changes.append(st.set_values(col, all_ids, arr))
        if not self.model.push(core.Compound(changes), tr("Incolla")):
            return
        sel = QItemSelection(self.model.index(r0, c0), self.model.index(r0 + len(grid) - 1, c0 + ncols - 1))
        self.view.selectionModel().select(sel, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.status(tr("Incollate {0} celle", fmt_int(len(grid) * ncols)))

    def set_null(self):
        if self.store is None:
            return
        st = self.store
        changes, blocked = [], []
        for ci, pos in self._cells_by_column().items():
            col = st.columns[ci]
            if not col.nullable:
                blocked.append(col.name)
                continue
            changes.append(st.set_values(col, st.view[pos], pa.nulls(len(pos), col.type)))
        if blocked:
            self.status(tr("Colonne obbligatorie (NOT NULL) non svuotate: {0}", ', '.join(blocked)), error=True)
        if changes:
            if not self.model.push(core.Compound(changes), tr("Imposta NULL")):
                return

    def edit_in_dialog(self, index: QModelIndex, issue=None):
        if self.store is None or not index.isValid():
            return
        if self.model.is_broken(index.row()):
            self.fix_line(self.model.row_id(index.row()))
            return
        col = self.model.column(index.column())
        rid = self.model.row_id(index.row())
        dlg = CellDialog(self, col, self.model.text(index.row(), index.column()), issue)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_arr is not None:
            if not self.model.push(core.CellsChange(self.store, [(rid, col.key, dlg.result_arr)]), tr("Modifica «{0}»", col.name)):
                return

    # ---------------------------------------------------------- righe
    def insert_rows(self, before: bool):
        st = self.store
        if st is None:
            return
        rows = self.selected_rows()
        n = max(1, len(rows))
        if len(st.view):
            anchor_pos = int(rows.min() if before else rows.max()) if len(rows) else len(st.view) - 1
            anchor = int(st.view[anchor_pos])
        else:
            anchor_pos, anchor = -1, None
        ids = st.allocate_row_ids(n)
        if not self.model.push(core.RowsInsert(st, ids, anchor, before), tr("Inserisci righe")):
            return
        first = anchor_pos if before else anchor_pos + 1
        col = max(self.view.currentIndex().column(), 0)
        self.view.setCurrentIndex(self.model.index(max(first, 0), col))
        self.view.selectionModel().select(QItemSelection(self.model.index(max(first, 0), 0),
                                                         self.model.index(max(first, 0) + n - 1, self.model.columnCount() - 1)),
                                          QItemSelectionModel.SelectionFlag.ClearAndSelect)

    def duplicate_rows(self):
        st = self.store
        rows = self.selected_rows()
        if st is None or not len(rows):
            return
        if not self.model.push(core.duplicate_rows(st, st.view[rows]), tr("Duplica {0} righe", len(rows))):
            return
        self.status(tr("Duplicate {0} righe", fmt_int(len(rows))))

    def delete_rows(self):
        st = self.store
        rows = self.selected_rows()
        if st is None or not len(rows):
            return
        cur = self.view.currentIndex()
        if not self.model.push(core.RowsDelete(st, st.view[rows].copy()), tr("Elimina {0} righe", len(rows))):
            return
        if self.model.rowCount():
            self.view.setCurrentIndex(self.model.index(min(int(rows.min()), self.model.rowCount() - 1), max(cur.column(), 0)))
        self.status(tr("Eliminate {0} righe (Ctrl+Z per annullare)", fmt_int(len(rows))))

    def apply_sort_to_data(self):
        st = self.store
        if st is None:
            return
        if not st.sort:
            self.status(tr("Nessun ordinamento attivo: clicca un'intestazione di colonna per ordinare."), error=True)
            return
        if not self.model.push(core.RowsReorder(st, st.sorted_rows()), tr("Applica ordinamento")):
            return
        self.status(tr("Le righe verranno salvate nell'ordine visualizzato."))

    def goto_row(self):
        n = self.model.rowCount()
        if not n:
            return
        r, ok = QInputDialog.getInt(self, tr("Vai alla riga"), tr("Riga (1 – {0}):", fmt_int(n)),
                                    self.view.currentIndex().row() + 1, 1, n)
        if ok:
            idx = self.model.index(r - 1, max(self.view.currentIndex().column(), 0))
            self.view.setCurrentIndex(idx)
            self.view.scrollTo(idx, QAbstractItemView.ScrollHint.PositionAtCenter)

    # ---------------------------------------------------------- colonne
    def _col_index(self, ci):
        if ci is None:
            ci = self.view.currentIndex().column() if self._menu_col is None else self._menu_col
        return ci if self.store is not None and 0 <= ci < len(self.store.columns) else None

    def add_column(self, ci, after: bool = True):
        st = self.store
        if st is None:
            return
        dlg = AddColumnDialog(self, st)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        name, t, nullable, default = dlg.result
        ci = self._col_index(ci)
        pos = len(st.columns) if ci is None else (ci + 1 if after else ci)
        col = core.Column(key=st.new_key(), name=name, type=t, nullable=nullable)
        changes = [core.ColumnAdd(st, col, pos)]
        if default is not None and len(st.rows):
            changes.append(st.set_values(col, st.rows, pa.repeat(default[0], len(st.rows))))
        if not self.model.push(core.Compound(changes), tr("Aggiungi colonna «{0}»", name)):
            return
        self.view.setCurrentIndex(self.model.index(max(self.view.currentIndex().row(), 0), pos))

    def rename_column(self, ci):
        ci = self._col_index(ci)
        if ci is None:
            return
        col = self.store.columns[ci]
        name, ok = QInputDialog.getText(self, tr("Rinomina colonna"), tr("Nuovo nome per «{0}»:", col.name), text=col.name)
        if not ok or name == col.name:
            return
        try:
            ch = core.ColumnRename(self.store, col.key, name)
        except core.EditorError as e:
            self.show_error(str(e))
            return
        self._widths[name.strip()] = self.view.horizontalHeader().sectionSize(ci)
        if not self.model.push(ch, tr("Rinomina «{0}»", col.name)):
            return

    def cast_column(self, ci):
        ci = self._col_index(ci)
        if ci is None:
            return
        col = self.store.columns[ci]
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Cambia tipo di «{0}»", col.name))
        form = QFormLayout(dlg)
        form.addRow(tr("Tipo attuale:"), QLabel(f"<code>{html.escape(str(col.type))}</code> ({core.type_label(col.type)})"))
        picker = TypePicker(col.type)
        form.addRow(tr("Nuovo tipo:"), picker)
        note = QLabel(tr("I valori vengono convertiti senza perdita di dati; se qualche valore non è convertibile "
                         "l'operazione viene annullata e ti mostro quali righe correggere.\n"
                         "Dal testo sono accettati anche formati come 31/12/2024 e 3,14."))
        note.setWordWrap(True)
        note.setStyleSheet("color: gray")
        form.addRow(note)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        form.addRow(bb)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        t = picker.type()
        if t == col.type:
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            new = self.store.cast_column(col, t)
        except core.EditorError as e:
            QApplication.restoreOverrideCursor()
            self.show_error(str(e))
            return
        QApplication.restoreOverrideCursor()
        if not self.model.push(core.ColumnReplace(self.store, col.key, new), tr("Cambia tipo «{0}» in {1}", col.name, t)):
            return
        self.status(tr("«{0}» ora è {1}", col.name, t))

    def delete_column(self, ci):
        ci = self._col_index(ci)
        if ci is None:
            return
        col = self.store.columns[ci]
        if len(self.store.columns) == 1:
            self.show_error(tr("Un file Parquet deve avere almeno una colonna."))
            return
        if not self.model.push(core.ColumnRemove(self.store, col.key), tr("Elimina colonna «{0}»", col.name)):
            return
        self.status(tr("Colonna «{0}» eliminata (Ctrl+Z per annullare)", col.name))

    def move_column(self, ci, delta):
        n = len(self.store.columns)
        if not 0 <= ci + delta < n:
            return
        col = self.store.columns[ci]
        if not self.model.push(core.ColumnMove(self.store, col.key, ci + delta), tr("Sposta «{0}»", col.name)):
            return

    def on_section_moved(self, logical, old_visual, new_visual):
        hh = self.view.horizontalHeader()
        hh.blockSignals(True)
        hh.moveSection(new_visual, old_visual)
        hh.blockSignals(False)
        if self.store is not None and logical < len(self.store.columns):
            col = self.store.columns[logical]
            if not self.model.push(core.ColumnMove(self.store, col.key, new_visual), tr("Sposta «{0}»", col.name)):
                return

    def profile_column(self, ci):
        ci = self._col_index(ci)
        if ci is None:
            return
        col = self.store.columns[ci]
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            pr = self.store.profile(col)
        finally:
            QApplication.restoreOverrideCursor()
        rows = []
        for k, v in pr.items():
            if k == "_top":
                continue
            val = fmt_num(v) if isinstance(v, (int, float)) else html.escape(str(v))
            rows.append(f"<tr><td>{tr(k)}</td><td align='right'><b>{val}</b></td></tr>")
        top = ""
        if pr.get("_top"):
            tot = max(pr["Righe"], 1)
            top = tr("<h4>Valori più frequenti</h4><table cellspacing='0' cellpadding='3'>") + "".join(
                f"<tr><td>{html.escape(core._short(v, 60)) if v is not None else '<i>NULL</i>'}</td>"
                f"<td align='right'>{fmt_int(n)}</td><td align='right' style='color:gray'>{_local(f'{n * 100 / tot:.1f}')}%</td></tr>"
                for v, n in pr["_top"]) + "</table>"
        txt = (f"<h3>{html.escape(col.name)}</h3><p><code>{html.escape(str(col.type))}</code> — "
               f"{core.type_label(col.type)}</p><table cellspacing='0' cellpadding='3'>{''.join(rows)}</table>{top}")
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Profilo di «{0}»", col.name))
        dlg.resize(460, 520)
        lay = QVBoxLayout(dlg)
        tb = QTextBrowser()
        tb.setHtml(txt)
        lay.addWidget(tb)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        dlg.exec()

    # ---------------------------------------------------------- vista
    def apply_filter(self):
        st = self.store
        if st is None:
            return
        f = self.filterbar.current()
        if f.op not in ("is_null", "not_null") and f.text == "":
            self.clear_filter()
            return
        old = st.filters
        st.filters = [f]
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            st.refresh_view()
        except core.EditorError as e:
            st.filters = old
            QApplication.restoreOverrideCursor()
            self.show_error(str(e))
            return
        QApplication.restoreOverrideCursor()
        self._saved_pos = None
        self.model.full_reset()
        if self.model.rowCount():
            self.view.setCurrentIndex(self.model.index(0, max(self.view.currentIndex().column(), 0)))
        self.status(tr("{0} righe corrispondono al filtro", fmt_int(len(st.view))))

    def clear_filter(self):
        st = self.store
        if st is None:
            return
        self.filterbar.value.clear()
        if not st.filters:
            return
        st.filters = []
        st.refresh_view()
        self.model.full_reset()

    def reset_view(self):
        st = self.store
        if st is None:
            return
        st.filters, st.sort = [], None
        self.filterbar.value.clear()
        st.refresh_view()
        self.model.full_reset()

    def filter_by_cell(self, index: QModelIndex, exclude: bool):
        col = self.model.column(index.column())
        v = self.model.text(index.row(), index.column())
        if v is None:
            op, txt = ("not_null" if exclude else "is_null"), ""
        else:
            op, txt = ("!=" if exclude else "="), v
            if core.is_nested(col.type):
                op = "not_contains" if exclude else "contains"
        self.filterbar.set_filter(col.key, op, txt)
        self.filterbar.case.setChecked(True)
        self.apply_filter()

    def sort_by(self, ci, order):
        self.view.horizontalHeader().setSortIndicator(ci, order)

    # ---------------------------------------------------------- trova
    def show_find(self):
        cur = self.view.currentIndex()
        if cur.isValid() and not self.find_dialog.find.text():
            v = self.model.text(cur.row(), cur.column())
            if v and len(v) < 60 and "\n" not in v:
                self.find_dialog.find.setText(v)
        self.find_dialog.show()
        self.find_dialog.raise_()
        self.find_dialog.activateWindow()
        self.find_dialog.find.setFocus()
        self.find_dialog.find.selectAll()

    def _invalidate_find(self):
        self._find_cache = None

    def find_step(self, direction: int):
        st = self.store
        text = self.find_dialog.find.text()
        if st is None or not text:
            self.show_find()
            return
        cur = self.view.currentIndex()
        only = self.find_dialog.only_col.isChecked() and cur.isValid()
        keys = {st.columns[cur.column()].key} if only else None
        key = (text, self.find_dialog.case.isChecked(), tuple(sorted(keys)) if keys else None, self.model.version)
        if self._find_cache is None or self._find_cache[0] != key:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                hits = st.find_all(text, keys, self.find_dialog.case.isChecked())
            finally:
                QApplication.restoreOverrideCursor()
            self._find_cache = (key, hits)
        hits = self._find_cache[1]
        if not len(hits):
            self.find_dialog.status.setText(tr("Nessun risultato"))
            QApplication.beep()
            return
        r, c = (cur.row(), cur.column()) if cur.isValid() else (-1, -1)
        lin = hits[:, 0] * 1_000_000 + hits[:, 1]
        here = r * 1_000_000 + c
        if direction > 0:
            i = int(np.searchsorted(lin, here, side="right"))
            wrapped = i >= len(hits)
            i = 0 if wrapped else i
        else:
            i = int(np.searchsorted(lin, here, side="left")) - 1
            wrapped = i < 0
            i = len(hits) - 1 if wrapped else i
        idx = self.model.index(int(hits[i, 0]), int(hits[i, 1]))
        self.view.setCurrentIndex(idx)
        self.view.scrollTo(idx, QAbstractItemView.ScrollHint.PositionAtCenter)
        self.find_dialog.status.setText(tr("Risultato {0} di {1}", fmt_int(i + 1), fmt_int(len(hits)))
                                        + (tr("  (ricominciato dall'inizio)") if wrapped and direction > 0 else "")
                                        + (tr("  (ricominciato dalla fine)") if wrapped and direction < 0 else ""))

    def replace_all(self):
        st = self.store
        text = self.find_dialog.find.text()
        if st is None or not text:
            return
        cur = self.view.currentIndex()
        only = self.find_dialog.only_col.isChecked() and cur.isValid()
        keys = {st.columns[cur.column()].key} if only else None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            ch, n = st.replace_all(text, self.find_dialog.repl.text(), keys, self.find_dialog.case.isChecked())
        finally:
            QApplication.restoreOverrideCursor()
        if ch is None:
            self.find_dialog.status.setText(tr("Nessuna occorrenza nelle colonne di testo"))
            return
        if not self.model.push(ch, tr("Sostituisci «{0}»", text)):
            return
        self.find_dialog.status.setText(tr("Sostituite {0} celle (Ctrl+Z per annullare)", fmt_int(n)))

    # ---------------------------------------------------------- menu contestuali
    def _popup(self, entries: list, at: QPoint):
        """Il clic destro mostra solo funzioni che esistono anche nei menu e sulla barra."""
        m = QMenu(self)
        for a in entries:
            m.addSeparator() if a is None else m.addSection(a) if isinstance(a, str) else m.addAction(a)
        self._run_menu(m, at)

    @staticmethod
    def _run_menu(m: QMenu, at: QPoint):
        m.exec(at)

    def header_menu(self, pos: QPoint):
        if self.store is None:
            return
        hh = self.view.horizontalHeader()
        ci = hh.logicalIndexAt(pos)
        if ci < 0:
            self._popup([self.a_add_col, self.a_autosize], hh.mapToGlobal(pos))
            return
        self._menu_col = ci             # le azioni valgono per la colonna cliccata, non per quella della cella corrente
        self.sync_actions()
        try:
            self._popup([self.store.columns[ci].name, self.a_sort_asc, self.a_sort_desc, self.a_sort_none,
                         self.a_filter_col, None, self.a_ren_col, self.a_cast_col, self.a_col_left, self.a_col_right,
                         self.a_move_left, self.a_move_right, self.a_del_col, None, self.a_sel_col, self.a_prof_col,
                         self.a_key_col, self.a_autosize], hh.mapToGlobal(pos))
        finally:
            self._menu_col = None
            self.sync_actions()

    def row_header_menu(self, pos: QPoint):
        if self.store is None:
            return
        r = self.view.verticalHeader().logicalIndexAt(pos)
        if r >= 0 and r not in set(self.selected_rows().tolist()):
            self.view.selectRow(r)
        self._popup([self.a_ins_above, self.a_ins_below, self.a_dup, self.a_del_rows, None, self.a_copy, self.a_paste],
                    self.view.verticalHeader().mapToGlobal(pos))

    def cell_menu(self, pos: QPoint):
        if self.store is None:
            return
        self._popup([self.a_copy, self.a_copy_h, self.a_paste, self.a_null, self.a_edit_dlg, None,
                     self.a_filter_value, self.a_filter_not, None,
                     self.a_ins_above, self.a_ins_below, self.a_dup, self.a_del_rows],
                    self.view.viewport().mapToGlobal(pos))

    # ---------------------------------------------------------- aiuto
    def show_guide(self):
        """Si apre sul problema scelto nell'elenco, se c'e'."""
        it = self.issues.current()
        GuideDialog(self, it.code if it else None).exec()

    def show_shortcuts(self):
        rows = [("Ctrl+O / Ctrl+S / Ctrl+Shift+S", tr("Apri (Parquet, CSV, JSONL) / Salva / Salva con nome")),
                ("Ctrl+Shift+O", tr("Importa CSV (nuovo file o righe in fondo al file aperto)")),
                (tr("Doppio clic, F2 o digitare"), tr("Modifica la cella (Invio conferma e scende, Esc annulla)")),
                ("Ctrl+E", tr("Modifica in finestra (testi lunghi, JSON)")),
                (tr("Canc"), tr("Imposta NULL nelle celle selezionate")),
                ("Ctrl+C / Ctrl+Shift+C / Ctrl+V", tr("Copia / copia con intestazioni / incolla (compatibile Excel)")),
                ("Ctrl+Z / Ctrl+Y", tr("Annulla / Ripeti (illimitato fino a 150 passi, anche dopo il salvataggio)")),
                (tr("Ctrl++ o Ins / Ctrl+Maiusc+Ins"), tr("Inserisci righe sotto / sopra")),
                ("Ctrl+D", tr("Duplica righe")),
                (tr("Ctrl+- o Ctrl+Canc"), tr("Elimina righe")),
                (tr("Clic sull'intestazione"), tr("Ordina (crescente → decrescente → nessuno)")),
                (tr("Trascina l'intestazione"), tr("Sposta la colonna")),
                ("F4", tr("Rinomina colonna")),
                ("Ctrl+L / Ctrl+Shift+L", tr("Filtro / rimuovi filtro e ordinamento")),
                ("Ctrl+F, F3, Shift+F3", tr("Trova e sostituisci, successivo, precedente")),
                ("Ctrl+G", tr("Vai alla riga")),
                ("F7", tr("Pannello di lettura: cella o riga intera")),
                ("Ctrl+Shift+D", tr("Controllo del dataset: duplicati, vuoti, lunghezze")),
                ("Ctrl+Shift+K", tr("Controlla tutto: elenco dei problemi")),
                ("F8 / Shift+F8", tr("Problema successivo / precedente")),
                ("Ctrl+P", tr("Profilo della colonna")),
                ("Ctrl+I", tr("Informazioni sul file (schema, compressione, metadati)")),
                (tr("Ctrl+Spazio / Maiusc+Spazio"), tr("Seleziona colonna / riga"))]
        txt = "<table cellpadding='4'>" + "".join(f"<tr><td><b>{html.escape(k)}</b></td><td>{html.escape(v)}</td></tr>"
                                                  for k, v in rows) + "</table>"
        txt += (tr("<p style='color:gray'>Colori: <span "
                   "style='background:#ffd36b'>&nbsp;giallo&nbsp;</span> cella modificata non salvata, "
                   "<span style='background:#9fd8a6'>&nbsp;verde&nbsp;</span> riga nuova, <i>NULL</i> in "
                   "grigio corsivo. ● sull'intestazione: colonna modificata.</p>"))
        QMessageBox.information(self, tr("Scorciatoie da tastiera"), txt)

    def desktop_entry(self):
        """Solo AppImage: voce di menu e doppio clic sui .parquet. Ogni clic ha una risposta visibile."""
        if not desktop.installed():
            ok, _ = self.run_task(tr("Aggiunta al menu delle applicazioni…"), lambda p: desktop.install())
            if ok:
                QMessageBox.information(self, APP_NAME, tr(
                    "Parquet Edit è nel menu delle applicazioni e apre i file .parquet con un doppio clic.\n\n"
                    "Se sposti o rinomini il file AppImage, aprilo una volta dalla nuova posizione: la voce si aggiorna da sola."))
        elif self._ask(tr("Parquet Edit è già nel menu delle applicazioni. Vuoi toglierlo?\n\nIl file AppImage e i tuoi "
                          "dati restano dove sono."), [tr("Togli dal menu")]) == 0:
            ok, _ = self.run_task(tr("Rimozione dal menu delle applicazioni…"), lambda p: desktop.uninstall())
            if ok:
                QMessageBox.information(self, APP_NAME, tr("Voce rimossa dal menu delle applicazioni."))

    def check_updates(self):
        url = desktop.updates_url()
        if not QDesktopServices.openUrl(QUrl(url)):
            QMessageBox.warning(self, APP_NAME, tr("Impossibile aprire la pagina degli aggiornamenti:\n{0}", url))

    def about(self):        QMessageBox.about(self, APP_NAME,
                          tr("<h3>{0} {1}</h3><p>Editor di file Apache Parquet, con importazione CSV.</p><p>Autore: "
                             "<b>{2}</b><br>Sito professionale: <a href='{3}'>Tangram.page</a></p><p>Apache Arrow {4} "
                             "· Qt (PySide6), licenza LGPLv3</p><p>Il file viene riscritto per intero a ogni "
                             "salvataggio, in modo atomico: prima un file temporaneo verificato, poi la "
                             "sostituzione.</p>", APP_NAME, APP_VERSION, APP_AUTHOR, APP_SITE, pa.__version__))

    # ---------------------------------------------------------- eventi finestra
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for url in e.mimeData().urls():
            if url.isLocalFile():
                self.open_path(url.toLocalFile())
                break

    def closeEvent(self, e):
        if self._busy or not self.maybe_save():
            e.ignore()
            return
        self._autosave.stop()
        self.recovery.clear()
        self.settings.setValue("geometry", self.saveGeometry())
        self.settings.setValue("state", self.saveState())
        self.settings.setValue("tab", self.ribbon.current)
        self.find_dialog.close()
        e.accept()


# --------------------------------------------------------------- avvio

def _excepthook(exc_type, exc, tb):
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    # su Linux /tmp e' condivisa tra gli utenti e il log puo' contenere dati
    folder = tempfile.gettempdir() if os.name == "nt" else os.path.dirname(default_folder())
    try:
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "parquet-editor-errori.log"), "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError:
        pass
    sys.stderr.write(text)
    app = QApplication.instance()
    if app is not None:
        box = QMessageBox(QMessageBox.Icon.Critical, APP_NAME,
                          tr("Si è verificato un errore imprevisto:\n{0}\n\n"
                             "I dati in memoria non sono stati persi: se possibile salva con nome in un nuovo file.", exc))
        box.setDetailedText(text)
        box.exec()


def ask_save(parent, text: str):
    """Salva, Scarta o Annulla."""
    sb = QMessageBox.StandardButton
    buttons = sb.Save | sb.Discard | sb.Cancel
    if i18n.language() != "ru":
        return QMessageBox.question(parent, APP_NAME, text, buttons, sb.Save)
    # il «Отклонить» di Qt vuol dire "rifiuta": in una domanda sul salvataggio non si capisce che le modifiche si perdono
    box = QMessageBox(QMessageBox.Icon.Question, APP_NAME, text, buttons, parent)
    box.setDefaultButton(sb.Save)
    box.button(sb.Discard).setText("Не сохранять")
    return sb(box.exec())


def setup_language(settings: QSettings, system_languages=None, system_decimal=None):
    """Lingua e formati prima di creare la finestra: scelta dell'utente o, in automatico, lingua del sistema.

    Lo spagnolo cambia da un Paese all'altro: su un sistema in spagnolo il separatore decimale e' quello di Windows,
    e per Stati Uniti e Porto Rico (mese/giorno) le date ambigue si rifiutano, come in inglese.
    """
    langs = list(system_languages if system_languages is not None else QLocale.system().uiLanguages())
    first = (langs[0] if langs else "").lower().replace("_", "-").split("-")
    decimal = (system_decimal or QLocale.system().decimalPoint()) if first[0] == "es" else ","
    i18n.set_language(i18n.pick_language(settings.value("language", "auto"), langs), decimal)
    lang = i18n.language()
    day_first = lang != "en" and not (lang == "es" and first[0] == "es" and {"us", "pr"} & set(first[1:]))
    order = settings.value("date_order", "dmy" if day_first else "ask")
    core.set_formats(order if order in ("dmy", "mdy") else "", i18n.decimal_comma(), lang == "ru")


def qt_translator(parent=None) -> Optional[QTranslator]:
    """Pulsanti standard di Qt (OK, Annulla, Chiudi...) nella lingua dell'interfaccia; in inglese non serve."""
    out = QTranslator(parent)
    ok = i18n.language() != "en" and out.load(QLocale(i18n.language()), "qtbase", "_",
                                              QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    return out if ok else None


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if "--selftest" in argv:
        from .selftest import run
        return run()
    if desktop.available() and ("--install" in argv or "--uninstall" in argv):
        desktop.restore_env()
        desktop.install() if "--install" in argv else desktop.uninstall()
        return 0
    portal = False
    if sys.platform.startswith("linux"):
        QGuiApplication.setDesktopFileName(desktop.APP_ID)
        if getattr(sys, "frozen", False):
            desktop.restore_env()
            if not os.environ.get("QT_QPA_PLATFORMTHEME"):      # finestre Apri e Salva del desktop in uso
                os.environ["QT_QPA_PLATFORMTHEME"], portal = "xdgdesktopportal", True
    QApplication.setApplicationName(APP_NAME)
    QApplication.setOrganizationName("ParquetEditor")
    app = QApplication(argv)
    if portal:
        del os.environ["QT_QPA_PLATFORMTHEME"]
    app.setWindowIcon(app_icon())
    setup_language(QSettings(*MainWindow.SETTINGS))
    qt_tr = qt_translator(app)
    if qt_tr:
        app.installTranslator(qt_tr)
    sys.excepthook = _excepthook
    try:
        desktop.repair()
    except OSError:
        pass
    win = MainWindow()
    win.show()

    def start():
        win.offer_recovery()
        if len(argv) > 1 and os.path.isfile(argv[1]):
            win.open_path(argv[1])
    QTimer.singleShot(0, start)
    return app.exec()
