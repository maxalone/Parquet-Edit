"""Parquet Editor - interfaccia Qt (PySide6)."""
from __future__ import annotations

import csv
import html
import io
import json
import os
import sys
import tempfile
import traceback
from collections import OrderedDict, Counter
from typing import Optional

import numpy as np
import pyarrow as pa

from PySide6.QtCore import (QAbstractTableModel, QEvent, QEventLoop, QLibraryInfo, QLocale, QModelIndex,
                            QObject, QPoint, QSettings, QTranslator,
                            QThread, QTimer, Qt, Signal, QItemSelectionModel, QItemSelection, QRectF)
from PySide6.QtGui import (QAction, QActionGroup, QBrush, QColor, QFont, QFontDatabase, QGuiApplication,
                           QIcon, QKeySequence, QPainter, QPixmap, QUndoCommand, QUndoStack, QPen)
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QGridLayout, QRadioButton, QTableWidget,
                               QTableWidgetItem, QApplication, QCheckBox,
                               QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow,
                               QMenu, QMessageBox, QPlainTextEdit, QProgressDialog, QPushButton,
                               QSpinBox, QStyle, QStyledItemDelegate, QTableView, QTabWidget,
                               QTextBrowser, QToolBar, QToolButton, QToolTip, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from . import core, csvimport
from .core import Filter, FILTER_OPS

CSV_EXT = (".csv", ".tsv", ".txt", ".tab")

APP_NAME = "Parquet Edit"
APP_VERSION = "1.2.0"
APP_AUTHOR = "Massimo Camplone"
APP_SITE = "https://tangram.page"
PAGE = 256
MAX_PAGES = 600
R = Qt.ItemDataRole
AL = Qt.AlignmentFlag

MOD_BRUSH = QBrush(QColor(255, 176, 0, 90))
NEW_BRUSH = QBrush(QColor(56, 168, 72, 70))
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

def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def fmt_num(x) -> str:
    if x is None:
        return "—"
    try:
        f = float(x)
    except (TypeError, ValueError):
        return str(x)
    if f != f or f in (float("inf"), float("-inf")):
        return str(f)
    if f.is_integer() and abs(f) < 1e15:
        return fmt_int(int(f))
    s = f"{f:,.6g}" if abs(f) >= 1e15 or abs(f) < 1e-4 else f"{f:,.4f}".rstrip("0").rstrip(".")
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def fmt_bytes(n: int) -> str:
    for unit in ("byte", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit == "byte" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return str(n)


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

    def push(self, change: core.Change, text: str):
        self.undo.push(ChangeCommand(self, change, text))

    def after_change(self, change: core.Change):
        if change.structural:
            self.full_reset()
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

    # ---- accesso ai valori
    def _page(self, col: core.Column, page: int) -> list:
        key = (col.key, page)
        v = self._cache.get(key)
        if v is None:
            ids = self.store.view[page * PAGE:(page + 1) * PAGE]
            v = core.format_array(self.store.values(col, ids, with_edits=False))
            self._cache[key] = v
            if len(self._cache) > MAX_PAGES:
                self._cache.popitem(last=False)
        else:
            self._cache.move_to_end(key)
        return v

    def text(self, row: int, colidx: int) -> Optional[str]:
        col = self.store.columns[colidx]
        rid = int(self.store.view[row])
        e = self.store.cell_edit(rid, col.key)
        if e is not None:
            return core.format_array(e)[0]
        return self._page(col, row // PAGE)[row % PAGE]

    def row_id(self, row: int) -> int:
        return int(self.store.view[row])

    def column(self, colidx: int) -> core.Column:
        return self.store.columns[colidx]

    def needs_dialog(self, index: QModelIndex) -> bool:
        col = self.column(index.column())
        if core.is_nested(col.type):
            return True
        v = self.text(index.row(), index.column())
        return v is not None and (len(v) > 200 or "\n" in v)

    # ---- Qt API
    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.store is None else len(self.store.view)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.store is None else len(self.store.columns)

    def data(self, index: QModelIndex, role=R.DisplayRole):
        if not index.isValid() or self.store is None:
            return None
        r, c = index.row(), index.column()
        if role == R.DisplayRole:
            v = self.text(r, c)
            if v is None:
                return "NULL"
            if len(v) > 300:
                v = v[:300] + "…"
            return v.replace("\r\n", "⏎").replace("\n", "⏎").replace("\t", "→")
        if role == R.EditRole:
            v = self.text(r, c)
            return "" if v is None else v
        if role == R.ToolTipRole:
            v = self.text(r, c)
            if v is None:
                return "NULL (nessun valore)"
            if len(v) < 60 and "\n" not in v:
                return None
            return html.escape(v[:3000] + ("…" if len(v) > 3000 else "")).replace("\n", "<br>")
        if role == R.ForegroundRole:
            return NULL_BRUSH if self.text(r, c) is None else None
        if role == R.FontRole:
            return self._italic if self.text(r, c) is None else None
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
                return col.name + ("  ●" if self.store.is_column_modified(col) else "")
            if role == R.ToolTipRole:
                lines = [f"<b>{html.escape(col.name)}</b>",
                         f"Tipo: <code>{html.escape(str(col.output_field().type))}</code> — {core.type_label(col.type)}",
                         "Obbligatoria (NOT NULL)" if not col.nullable else "Ammette NULL"]
                if col.origin is None:
                    lines.append("<i>Colonna nuova</i>")
                if self.store.is_column_modified(col):
                    lines.append("<i>● modificata, non ancora salvata</i>")
                return "<br>".join(lines)
            return None
        if section >= len(self.store.view):
            return None
        rid = int(self.store.view[section])
        if role == R.DisplayRole:
            return fmt_int(section + 1)
        if role == R.ToolTipRole:
            if rid < self.store.n_base:
                return f"Riga {fmt_int(rid + 1)} del file originale"
            return "Riga aggiunta"
        if role == R.ForegroundRole and self.store.is_new_row(rid):
            return QBrush(QColor(46, 140, 60))
        return None

    def flags(self, index):
        if not index.isValid():
            return Qt.ItemFlag.NoItemFlags
        return Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsEditable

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
        self.push(core.CellsChange(self.store, [(self.row_id(index.row()), col.key, arr)]),
                  f"Modifica «{col.name}»")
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
    def __init__(self, parent, col: core.Column, text: Optional[str]):
        super().__init__(parent)
        self.col, self.result_arr = col, None
        self.setWindowTitle(f"Modifica «{col.name}»")
        self.resize(620, 420)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"<b>{html.escape(col.name)}</b> — <code>{html.escape(str(col.type))}</code> "
                             f"({core.type_label(col.type)})"))
        self.edit = QPlainTextEdit()
        self.edit.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        if text is not None and core.is_nested(col.type):
            try:
                text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
            except ValueError:
                pass
        self.edit.setPlainText(text or "")
        self.edit.setPlaceholderText("NULL" if text is None else "")
        lay.addWidget(self.edit)
        hint = QLabel(f"Formato: {core.type_example(col.type)}")
        hint.setTextFormat(Qt.TextFormat.PlainText)
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)
        self.err = QLabel()
        self.err.setWordWrap(True)
        self.err.setStyleSheet("color: #c62828")
        lay.addWidget(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setToolTip("Ctrl+Invio")
        if col.nullable:
            b = bb.addButton("Imposta NULL", QDialogButtonBox.ButtonRole.ResetRole)
            b.clicked.connect(self.set_null)
        if core.is_nested(col.type):
            b = bb.addButton("Formatta JSON", QDialogButtonBox.ButtonRole.ActionRole)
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
            self.edit.setPlainText(json.dumps(json.loads(self.edit.toPlainText()), ensure_ascii=False, indent=2))
            self.err.clear()
        except ValueError as e:
            self.err.setText(f"JSON non valido: {e}")

    def set_null(self):
        self.result_arr = pa.nulls(1, self.col.type)
        super().accept()

    def accept(self):
        text = self.edit.toPlainText()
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
            self.combo.addItem(label)
        self.prec, self.scale = QSpinBox(), QSpinBox()
        self.prec.setRange(1, 38)
        self.prec.setValue(18)
        self.scale.setRange(0, 38)
        self.scale.setValue(2)
        self.prec.setPrefix("cifre ")
        self.scale.setPrefix("decimali ")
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
        self.setWindowTitle("Aggiungi colonna")
        form = QFormLayout(self)
        self.name = QLineEdit()
        n = len(store.columns) + 1
        while any(c.name == f"colonna_{n}" for c in store.columns):
            n += 1
        self.name.setText(f"colonna_{n}")
        self.name.selectAll()
        self.picker = TypePicker()
        self.nullable = QCheckBox("Ammette NULL")
        self.nullable.setChecked(True)
        self.default = QLineEdit()
        self.default.setPlaceholderText("vuoto = NULL")
        form.addRow("Nome:", self.name)
        form.addRow("Tipo:", self.picker)
        form.addRow("", self.nullable)
        form.addRow("Valore iniziale:", self.default)
        self.err = QLabel()
        self.err.setStyleSheet("color: #c62828")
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
            self.err.setText("Una colonna obbligatoria (NOT NULL) richiede un valore iniziale per le righe esistenti.")
            return
        self.result = (name, t, nullable, default)
        super().accept()


class FindDialog(QDialog):
    def __init__(self, win: "MainWindow"):
        super().__init__(win)
        self.win = win
        self.setWindowTitle("Trova e sostituisci")
        form = QFormLayout(self)
        self.find = QLineEdit()
        self.repl = QLineEdit()
        self.case = QCheckBox("Maiuscole/minuscole")
        self.only_col = QCheckBox("Solo colonna corrente")
        form.addRow("Trova:", self.find)
        form.addRow("Sostituisci con:", self.repl)
        row = QHBoxLayout()
        row.addWidget(self.case)
        row.addWidget(self.only_col)
        form.addRow(row)
        self.status = QLabel(" ")
        form.addRow(self.status)
        btns = QHBoxLayout()
        b_next = QPushButton("Trova successivo")
        b_prev = QPushButton("Precedente")
        b_all = QPushButton("Sostituisci tutto")
        b_all.setToolTip("Solo colonne di testo, solo righe visibili (rispetta il filtro)")
        b_close = QPushButton("Chiudi")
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
        self.setWindowTitle("Informazioni sul file")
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

        if info is None:
            add("Stato:", "File nuovo, non ancora salvato")
        else:
            add("Percorso:", info.path)
            add("Dimensione:", f"{fmt_bytes(info.file_size)} (non compresso ≈ {fmt_bytes(info.uncompressed_bytes)})")
            add("Righe:", fmt_int(info.num_rows))
            add("Colonne:", fmt_int(info.num_columns))
            add("Row group:", f"{fmt_int(info.num_row_groups)} (prima: {fmt_int(info.row_group_rows)} righe)")
            codecs = Counter(info.codecs.values())
            add("Compressione:", ", ".join(f"{k} × {v}" for k, v in codecs.most_common()) or "—")
            add("Versione formato:", info.format_version)
            add("Creato da:", info.created_by or "—")
            add("Timestamp INT96:", "sì (mantenuti al salvataggio)" if info.int96 else "no")
        add("Righe in memoria:", f"{fmt_int(len(store.rows))} (visibili {fmt_int(len(store.view))})")
        tabs.addTab(gen, "Generale")

        tree = QTreeWidget()
        tree.setHeaderLabels(["Nome", "Tipo", "NULL"])
        for c in store.columns:
            tree.addTopLevelItem(self._item(c.output_field()))
        tree.expandToDepth(1)
        tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        tabs.addTab(tree, "Schema")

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
        meta.setPlainText("\n".join(parts) or "Nessun metadato chiave/valore.")
        tabs.addTab(meta, "Metadati")
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _item(self, f: pa.Field) -> QTreeWidgetItem:
        t = f.type
        short = str(t) if not core.is_nested(t) else core.type_label(t)
        it = QTreeWidgetItem([f.name, short, "sì" if f.nullable else "no"])
        it.setToolTip(1, str(t))
        if pa.types.is_struct(t):
            for i in range(t.num_fields):
                it.addChild(self._item(t.field(i)))
        elif pa.types.is_map(t):
            it.addChild(self._item(pa.field("chiave", t.key_type, False)))
            it.addChild(self._item(pa.field("valore", t.item_type)))
        elif core.is_list_like(t):
            it.addChild(self._item(t.value_field))
        return it


class CsvImportDialog(QDialog):
    ENCODINGS = [("UTF-8", "utf-8"), ("UTF-8 con BOM", "utf-8-sig"), ("Windows / ANSI (cp1252)", "cp1252"),
                 ("ISO-8859-1 (Latin-1)", "latin-1"), ("UTF-16 (Excel «Testo Unicode»)", "utf-16")]
    DELIMS = [("Virgola  ,", ","), ("Punto e virgola  ;", ";"), ("Tabulazione", "\t"), ("Barra verticale  |", "|")]

    def __init__(self, parent, path: str, store: Optional[core.DataStore]):
        super().__init__(parent)
        self.path, self.store, self.plan, self.preview = path, store, None, None
        self.setWindowTitle(f"Importa CSV — {os.path.basename(path)}")
        self.resize(1000, 640)
        opts = csvimport.sniff(path)
        self.skip_lines = opts.skip_lines
        lay = QVBoxLayout(self)
        info = QLabel(f"<b>{html.escape(os.path.basename(path))}</b> · {fmt_bytes(os.path.getsize(path))} · "
                      "formato rilevato automaticamente, puoi correggerlo qui sotto")
        lay.addWidget(info)
        grid = QGridLayout()
        self.enc, self.delim, self.dec = QComboBox(), QComboBox(), QComboBox()
        for label, code in self.ENCODINGS:
            self.enc.addItem(label, code)
        if self.enc.findData(opts.encoding) < 0:
            self.enc.addItem(opts.encoding, opts.encoding)
        self.enc.setCurrentIndex(self.enc.findData(opts.encoding))
        for label, code in self.DELIMS:
            self.delim.addItem(label, code)
        if self.delim.findData(opts.delimiter) < 0:
            self.delim.addItem(repr(opts.delimiter), opts.delimiter)
        self.delim.setCurrentIndex(self.delim.findData(opts.delimiter))
        self.dec.addItem("Punto  (1234.56)", False)
        self.dec.addItem("Virgola  (1.234,56)", True)
        self.dec.setCurrentIndex(1 if opts.decimal_comma else 0)
        self.header = QCheckBox("La prima riga contiene i nomi delle colonne")
        self.header.setChecked(opts.header)
        self.empty_null = QCheckBox("Celle vuote nelle colonne di testo → NULL")
        self.empty_null.setChecked(True)
        self.invalid_null = QCheckBox("Valori non convertibili → NULL (altrimenti l'importazione si ferma e indica le righe)")
        grid.addWidget(QLabel("Codifica:"), 0, 0)
        grid.addWidget(self.enc, 0, 1)
        grid.addWidget(QLabel("Separatore:"), 0, 2)
        grid.addWidget(self.delim, 0, 3)
        grid.addWidget(QLabel("Decimali:"), 0, 4)
        grid.addWidget(self.dec, 0, 5)
        grid.addWidget(self.header, 1, 0, 1, 6)
        grid.addWidget(self.empty_null, 2, 0, 1, 6)
        grid.addWidget(self.invalid_null, 3, 0, 1, 6)
        grid.setColumnStretch(6, 1)
        lay.addLayout(grid)
        dest = QHBoxLayout()
        dest.addWidget(QLabel("Destinazione:"))
        self.rb_new = QRadioButton("Nuovo file")
        self.rb_append = QRadioButton("Aggiungi le righe in fondo al file aperto"
                                      + (f" ({fmt_int(len(store.rows))} righe)" if store else ""))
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
        self.ok.setText("Importa")
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        for w in (self.enc, self.delim, self.dec):
            w.currentIndexChanged.connect(self.refresh)
        self.header.toggled.connect(self.refresh)
        self.rb_append.toggled.connect(lambda _: self.fill_table())
        self.refresh()

    def options(self) -> csvimport.CsvOptions:
        return csvimport.CsvOptions(encoding=self.enc.currentData(), delimiter=self.delim.currentData(),
                                    header=self.header.isChecked(), decimal_comma=self.dec.currentData(),
                                    empty_is_null=self.empty_null.isChecked(),
                                    invalid_to_null=self.invalid_null.isChecked(), skip_lines=self.skip_lines)

    def refresh(self, *_):
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.preview = csvimport.preview(self.path, self.options())
        except Exception as e:      # noqa: BLE001
            self.preview = None
            self.table.setRowCount(0)
            self.note.setText(f"Impossibile leggere il file con queste impostazioni: {e}")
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
        self.table.setHorizontalHeaderLabels(["Importa", "Colonna nel CSV",
                                              "Colonna di destinazione" if append else "Nome nel Parquet",
                                              "Tipo", "Esempi"])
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
                combo.addItem("(ignora)", None)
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
                self.table.setCellWidget(i, 3, TypePicker(pv.types[i]))
            ex = QTableWidgetItem(csvimport.examples(pv.columns[i]))
            ex.setFlags(ro)
            self.table.setItem(i, 4, ex)
        self.table.setColumnHidden(0, append)
        self.table.resizeColumnsToContents()
        self.table.setColumnWidth(2, max(self.table.columnWidth(2), 180))
        self.table.setColumnWidth(3, max(self.table.columnWidth(3), 260))
        self.table.horizontalHeader().setStretchLastSection(True)
        note = f"Anteprima su {fmt_int(pv.rows)} righe"
        note += " (il file è più lungo: i tipi sono dedotti da queste)" if pv.truncated else ""
        note += ". Durante l'importazione ogni valore viene comunque verificato."
        if self.skip_lines:
            note += " La riga iniziale «sep=» di Excel è stata riconosciuta e saltata."
        if append:
            note += (" I valori vengono convertiti nel tipo della colonna di destinazione; le colonne del file "
                     "senza corrispondenza restano NULL.")
        self.note.setText(note)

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
                        raise core.EditorError(f"La colonna «{col.name}» è assegnata a due colonne del CSV.")
                    used[key] = i
                    specs.append(csvimport.ColumnSpec(i, col.name, col.type, col.nullable))
                    keys.append(key)
                missing = [c.name for c in self.store.columns if not c.nullable and c.key not in used]
                if missing:
                    raise core.EditorError("Colonne obbligatorie (NOT NULL) senza corrispondenza nel CSV: "
                                           + ", ".join(f"«{m}»" for m in missing))
            else:
                names = set()
                for i in range(len(pv.names)):
                    if self.table.item(i, 0).checkState() != Qt.CheckState.Checked:
                        continue
                    name = self.table.item(i, 2).text().strip()
                    if not name:
                        raise core.EditorError(f"La colonna {i + 1} non ha un nome.")
                    if name in names:
                        raise core.EditorError(f"Nome di colonna ripetuto: «{name}».")
                    names.add(name)
                    specs.append(csvimport.ColumnSpec(i, name, self.table.cellWidget(i, 3).type()))
            if not specs:
                raise core.EditorError("Seleziona almeno una colonna da importare.")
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
        lay.addWidget(QLabel("Filtro:"))
        self.col = QComboBox()
        self.col.setMinimumContentsLength(14)
        self.col.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.op = QComboBox()
        self.value = QLineEdit()
        self.value.setPlaceholderText("valore…  (Invio per filtrare)")
        self.value.setClearButtonEnabled(True)
        self.case = QToolButton()
        self.case.setText("Aa")
        self.case.setCheckable(True)
        self.case.setToolTip("Distingui maiuscole/minuscole")
        b_apply = QPushButton("Filtra")
        self.b_clear = QPushButton("Rimuovi filtro")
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
        self.col.addItem("Tutte le colonne", None)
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
            self.op.addItem(label, code)
        i = self.op.findData(cur)
        self.op.setCurrentIndex(max(i, 0))
        self.op.blockSignals(False)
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

    def __init__(self):
        super().__init__()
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

        self.find_dialog = FindDialog(self)
        self._build_actions()
        self._build_menus()
        self.update_title()
        self.set_enabled_state()
        geo = self.settings.value("geometry")
        if geo is not None:
            self.restoreGeometry(geo)
        else:
            self.resize(1200, 760)

    # ---------------------------------------------------------- azioni
    def _act(self, text, slot, shortcut=None, tip=None, icon=None, on_view=False, checkable=False):
        a = QAction(text, self)
        if shortcut:
            seqs = shortcut if isinstance(shortcut, list) else [shortcut]
            a.setShortcuts([QKeySequence(s) for s in seqs])
        if tip:
            a.setStatusTip(tip)
            a.setToolTip(f"{text.replace('&', '').rstrip('…')}" + (f" ({a.shortcut().toString(QKeySequence.SequenceFormat.NativeText)})" if shortcut else ""))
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
        self.a_new = self._act("&Nuovo", self.new_file, "Ctrl+N", "Crea un nuovo file Parquet", ("DocumentNew", SP.SP_FileIcon))
        self.a_open = self._act("&Apri…", self.open_dialog, "Ctrl+O", "Apri un file Parquet", ("DocumentOpen", SP.SP_DialogOpenButton))
        self.a_import = self._act("&Importa CSV…", lambda: self.import_csv_dialog(), "Ctrl+Shift+O",
                                  "Importa un CSV come nuovo file o in fondo a quello aperto")
        self.a_save = self._act("&Salva", self.save, "Ctrl+S", "Salva (con copia .bak dell'originale)", ("DocumentSave", SP.SP_DialogSaveButton))
        self.a_save_as = self._act("Salva &con nome…", self.save_as, "Ctrl+Shift+S", "Salva in un altro file")
        self.a_export = self._act("&Esporta vista in CSV…", self.export_csv, None, "Esporta righe visibili in CSV")
        self.a_info = self._act("&Informazioni sul file…", self.show_info, "Ctrl+I", "Schema, compressione, metadati", ("DialogInformation", SP.SP_FileDialogInfoView))
        self.a_quit = self._act("E&sci", self.close, "Ctrl+Q")
        self.a_undo = self.undo.createUndoAction(self, "&Annulla")
        self.a_undo.setShortcut(QKeySequence.StandardKey.Undo)
        self.a_undo.setIcon(theme_icon(self, "EditUndo", SP.SP_ArrowBack))
        self.a_redo = self.undo.createRedoAction(self, "&Ripeti")
        self.a_redo.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        self.a_redo.setIcon(theme_icon(self, "EditRedo", SP.SP_ArrowForward))
        self.a_copy = self._act("&Copia", self.copy, "Ctrl+C", "Copia le celle (incollabili in Excel)", on_view=True)
        self.a_copy_h = self._act("Copia con &intestazioni", lambda: self.copy(True), "Ctrl+Shift+C", on_view=True)
        self.a_paste = self._act("I&ncolla", self.paste, "Ctrl+V", "Incolla da Excel o da altre celle", on_view=True)
        self.a_null = self._act("Imposta &NULL", self.set_null, "Del", "Svuota le celle selezionate (NULL)", on_view=True)
        self.a_edit_dlg = self._act("Modifica in &finestra…", lambda: self.edit_in_dialog(self.view.currentIndex()), ["Ctrl+E", "Shift+F2"], on_view=True)
        self.a_find = self._act("&Trova e sostituisci…", self.show_find, ["Ctrl+F", "Ctrl+H"], "Cerca in tutte le colonne", ("EditFind", SP.SP_FileDialogContentsView))
        self.a_find_next = self._act("Trova successivo", lambda: self.find_step(+1), "F3")
        self.a_find_prev = self._act("Trova precedente", lambda: self.find_step(-1), "Shift+F3")
        self.a_goto = self._act("&Vai alla riga…", self.goto_row, "Ctrl+G")
        self.a_ins_below = self._act("Inserisci riga &sotto", lambda: self.insert_rows(False), ["Ctrl++", "Ctrl+=", "Ins"], "Inserisce righe vuote sotto la selezione", ("ListAdd", SP.SP_FileDialogNewFolder), on_view=True)
        self.a_ins_above = self._act("Inserisci riga s&opra", lambda: self.insert_rows(True), "Ctrl+Shift+Ins", on_view=True)
        self.a_dup = self._act("&Duplica righe", self.duplicate_rows, "Ctrl+D", "Duplica le righe selezionate", on_view=True)
        self.a_del_rows = self._act("&Elimina righe", self.delete_rows, ["Ctrl+-", "Ctrl+Del"], "Elimina le righe selezionate", ("ListRemove", SP.SP_TrashIcon), on_view=True)
        self.a_sort_perm = self._act("Applica l'&ordinamento ai dati", self.apply_sort_to_data, None, "Salva le righe nell'ordine attualmente visualizzato")
        self.a_add_col = self._act("&Aggiungi colonna…", lambda: self.add_column(None), None, "Aggiunge una colonna", ("InsertText", SP.SP_FileDialogNewFolder))
        self.a_ren_col = self._act("&Rinomina colonna…", lambda: self.rename_column(None), "F4")
        self.a_cast_col = self._act("Cambia &tipo colonna…", lambda: self.cast_column(None))
        self.a_del_col = self._act("&Elimina colonna", lambda: self.delete_column(None))
        self.a_prof_col = self._act("&Profilo colonna…", lambda: self.profile_column(None), "Ctrl+P", "Valori distinti, minimo, massimo, più frequenti")
        self.a_sel_col = self._act("Seleziona colonna", lambda: self.view.selectColumn(self.view.currentIndex().column()), "Ctrl+Space", on_view=True)
        self.a_sel_row = self._act("Seleziona riga", lambda: self.view.selectRow(self.view.currentIndex().row()), "Shift+Space", on_view=True)
        self.a_autosize = self._act("Adatta &larghezza colonne", self.autosize_columns, "Ctrl+Shift+W")
        self.a_focus_filter = self._act("&Filtro…", lambda: (self.filterbar.value.setFocus(), self.filterbar.value.selectAll()), "Ctrl+L")
        self.a_reset_view = self._act("&Rimuovi filtro e ordinamento", self.reset_view, "Ctrl+Shift+L")
        self.a_backup = self._act("Crea copia &.bak al salvataggio", self._toggle_backup, checkable=True)
        self.a_backup.setChecked(self.settings.value("backup", True, type=bool))
        self.a_shortcuts = self._act("&Scorciatoie da tastiera", self.show_shortcuts, "F1")
        self.a_about = self._act("&Informazioni su " + APP_NAME, self.about)

        self.codec_group = QActionGroup(self)
        self.codec_actions = {}
        for code, label in [(None, "Come il file originale")] + [(c, c if c != "none" else "nessuna") for c in core.CODECS]:
            a = QAction(label, self, checkable=True)
            a.setData(code)
            a.triggered.connect(lambda _=False, c=code: setattr(self, "codec", c))
            self.codec_group.addAction(a)
            self.codec_actions[code] = a
        self.codec_actions[None].setChecked(True)

    def _build_menus(self):
        mb = self.menuBar()
        m = mb.addMenu("&File")
        for a in (self.a_new, self.a_open, self.a_import):
            m.addAction(a)
        self.recent_menu = m.addMenu("File &recenti")
        self.recent_menu.aboutToShow.connect(self._fill_recent)
        m.addSeparator()
        m.addAction(self.a_save)
        m.addAction(self.a_save_as)
        cm = m.addMenu("Compressione al salvataggio")
        for a in self.codec_group.actions():
            cm.addAction(a)
        m.addAction(self.a_backup)
        m.addSeparator()
        m.addAction(self.a_export)
        m.addAction(self.a_info)
        m.addSeparator()
        m.addAction(self.a_quit)

        m = mb.addMenu("&Modifica")
        for a in (self.a_undo, self.a_redo, None, self.a_copy, self.a_copy_h, self.a_paste, self.a_null,
                  self.a_edit_dlg, None, self.a_find, self.a_find_next, self.a_find_prev, self.a_goto,
                  None, self.a_sel_row, self.a_sel_col):
            m.addSeparator() if a is None else m.addAction(a)
        m = mb.addMenu("&Righe")
        for a in (self.a_ins_below, self.a_ins_above, self.a_dup, self.a_del_rows, None, self.a_sort_perm):
            m.addSeparator() if a is None else m.addAction(a)
        m = mb.addMenu("&Colonne")
        for a in (self.a_add_col, self.a_ren_col, self.a_cast_col, self.a_del_col, None, self.a_prof_col,
                  self.a_autosize):
            m.addSeparator() if a is None else m.addAction(a)
        m = mb.addMenu("&Vista")
        m.addAction(self.a_focus_filter)
        m.addAction(self.a_reset_view)
        m = mb.addMenu("&Aiuto")
        m.addAction(self.a_shortcuts)
        m.addAction(self.a_about)

        tb = QToolBar("Principale")
        tb.setObjectName("main_toolbar")
        tb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        tb.setMovable(False)
        tb_undo = QAction(self.a_undo.icon(), "Annulla", self)
        tb_undo.triggered.connect(self.undo.undo)
        self.undo.canUndoChanged.connect(tb_undo.setEnabled)
        self.undo.undoTextChanged.connect(lambda t: tb_undo.setToolTip(f"Annulla: {t} (Ctrl+Z)" if t else "Annulla (Ctrl+Z)"))
        tb_undo.setEnabled(False)
        tb_redo = QAction(self.a_redo.icon(), "Ripeti", self)
        tb_redo.triggered.connect(self.undo.redo)
        self.undo.canRedoChanged.connect(tb_redo.setEnabled)
        self.undo.redoTextChanged.connect(lambda t: tb_redo.setToolTip(f"Ripeti: {t} (Ctrl+Y)" if t else "Ripeti (Ctrl+Y)"))
        tb_redo.setEnabled(False)
        for a in (self.a_open, self.a_save, None, tb_undo, tb_redo, None, self.a_ins_below,
                  self.a_dup, self.a_del_rows, self.a_add_col, None, self.a_find, self.a_info):
            tb.addSeparator() if a is None else tb.addAction(a)
        self.addToolBar(tb)

    def set_enabled_state(self):
        has = self.model.store is not None
        for a in (self.a_save, self.a_save_as, self.a_export, self.a_info, self.a_copy, self.a_copy_h,
                  self.a_paste, self.a_null, self.a_edit_dlg, self.a_find, self.a_find_next, self.a_find_prev,
                  self.a_goto, self.a_ins_below, self.a_ins_above, self.a_dup, self.a_del_rows,
                  self.a_sort_perm, self.a_add_col, self.a_ren_col, self.a_cast_col, self.a_del_col,
                  self.a_prof_col, self.a_autosize, self.a_focus_filter, self.a_reset_view):
            a.setEnabled(has)
        self.filterbar.setEnabled(has)

    # ---------------------------------------------------------- stato/titolo
    @property
    def store(self) -> Optional[core.DataStore]:
        return self.model.store

    def update_title(self, *_):
        if self.path:
            name = os.path.basename(self.path)
        elif self.store is not None:
            name = os.path.basename(self.suggested_path) + " (non salvato)" if self.suggested_path else "Senza titolo"
        else:
            name = ""
        dirty = "" if self.undo.isClean() and not self.force_dirty else " *"
        self.setWindowTitle(f"{name}{dirty} — {APP_NAME}" if name else APP_NAME)

    def status(self, msg: str, error: bool = False, ms: int = 6000):
        self.statusBar().setStyleSheet("color: #c62828" if error else "")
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
        txt = f"Righe: <b>{fmt_int(n)}</b>"
        if self.store and (n != tot or self.store.filters):
            txt += f" di {fmt_int(tot)} <span style='color:#b26a00'>(filtrate)</span>"
        txt += f" · Colonne: {cols}"
        if self.store and self.store.sort:
            c = self.store.col(self.store.sort[0])
            if c:
                txt += f" · Ordinate per «{html.escape(c.name)}» ({'decrescente' if self.store.sort[1] else 'crescente'})"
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
        path, _ = QFileDialog.getOpenFileName(self, "Apri file Parquet o CSV", start,
                                              "File Parquet e CSV (*.parquet *.parq *.pq *.csv *.tsv *.txt);;"
                                              "File Parquet (*.parquet *.parq *.pq);;CSV (*.csv *.tsv *.txt);;"
                                              "Tutti i file (*)")
        if path:
            self.open_path(path)

    def open_path(self, path: str, ask: bool = True):
        if os.path.splitext(path)[1].lower() in CSV_EXT:
            self.import_csv(path)
            return
        if ask and not self.maybe_save():
            return
        try:
            info = core.inspect(path)
        except Exception as e:      # noqa: BLE001
            self.show_error(f"Impossibile leggere «{os.path.basename(path)}» come file Parquet.\n\n{e}")
            return
        avail = core.available_memory()
        need = int(info.uncompressed_bytes * 1.5)
        if avail and need > avail * 0.8:
            r = QMessageBox.warning(self, APP_NAME,
                                    f"Il file occupa circa {fmt_bytes(need)} in memoria; ne sono disponibili "
                                    f"{fmt_bytes(avail)}.\nL'apertura potrebbe rallentare molto il PC. Continuare?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                return
        ok, store = self.run_task(f"Apertura di {os.path.basename(path)}…",
                                  lambda p: core.DataStore.load(path, p))
        if ok:
            self.set_store(store, path)
            self.status(f"Aperto: {fmt_int(info.num_rows)} righe, {info.num_columns} colonne, "
                        f"{fmt_bytes(info.file_size)}")

    def set_store(self, store, path):
        self.path = path
        self.suggested_path = None
        self.force_dirty = False
        self.codec = None
        self.codec_actions[None].setChecked(True)
        self.undo.clear()
        self._widths = {}
        self._saved_pos = None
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
        self.view.setFocus()

    def import_csv_dialog(self):
        start = self.settings.value("last_dir", os.path.expanduser("~"))
        path, _ = QFileDialog.getOpenFileName(self, "Importa CSV", start,
                                              "CSV e testo delimitato (*.csv *.tsv *.txt *.tab);;Tutti i file (*)")
        if path:
            self.import_csv(path)

    def import_csv(self, path: str):
        name = os.path.basename(path)
        try:
            dlg = CsvImportDialog(self, path, self.store)
        except Exception as e:      # noqa: BLE001
            self.show_error(f"Impossibile leggere «{name}» come CSV.\n\n{e}")
            return
        if dlg.exec() != QDialog.DialogCode.Accepted or dlg.plan is None:
            return
        opts, names, specs, append, keys = dlg.plan
        if not append and not self.maybe_save():
            return
        ok, res = self.run_task(f"Importazione di {name}…",
                                lambda p: csvimport.import_csv(path, opts, names, specs, p))
        if not ok:
            return
        table, report = res
        self.settings.setValue("last_dir", os.path.dirname(path))
        if append:
            st, n = self.store, table.num_rows
            if n == 0:
                self.status("Il CSV non contiene righe da importare.")
                return
            ids = st.allocate_row_ids(n)
            changes = [core.RowsInsert(st, ids, None)]
            for i, key in enumerate(keys):
                changes.append(st.set_values(st.col(key), ids, table.column(i)))
            self.model.push(core.Compound(changes), f"Importa {fmt_int(n)} righe da {name}")
            first = self.model.rowCount() - n
            self.view.setCurrentIndex(self.model.index(first, 0))
            self.view.selectionModel().select(
                QItemSelection(self.model.index(first, 0),
                               self.model.index(first + n - 1, self.model.columnCount() - 1)),
                QItemSelectionModel.SelectionFlag.ClearAndSelect)
            self.view.scrollTo(self.model.index(first, 0), QAbstractItemView.ScrollHint.PositionAtTop)
        else:
            self.set_store(core.DataStore.from_table(table), None)
            self.suggested_path = os.path.splitext(path)[0] + ".parquet"
            self.force_dirty = True
            self.update_title()
        msg = f"Importate {fmt_int(report.rows)} righe e {len(specs)} colonne da {name}"
        if not append:
            msg += ". Salva (Ctrl+S) per creare il file Parquet"
        notes = report.notes()
        if notes:
            QMessageBox.information(self, APP_NAME, msg + ".\n\n" + "\n".join(notes))
        else:
            self.status(msg + ".", ms=10000)

    def _fill_recent(self):
        self.recent_menu.clear()
        rec = self.settings.value("recent", [], type=list) or []
        for p in rec:
            a = self.recent_menu.addAction(p)
            a.setEnabled(os.path.exists(p))
            a.triggered.connect(lambda _=False, p=p: self.open_path(p))
        if not rec:
            self.recent_menu.addAction("(nessuno)").setEnabled(False)

    def _toggle_backup(self, on):
        self.settings.setValue("backup", bool(on))

    def save(self) -> bool:
        if self.store is None:
            return False
        if not self.path or self.store.info is None:
            return self.save_as()
        return self._save_to(self.path)

    def save_as(self) -> bool:
        if self.store is None:
            return False
        start = self.path or self.suggested_path or \
            os.path.join(self.settings.value("last_dir", os.path.expanduser("~")), "dati.parquet")
        path, _ = QFileDialog.getSaveFileName(self, "Salva con nome", start, "File Parquet (*.parquet);;Tutti i file (*)")
        if not path:
            return False
        if not os.path.splitext(path)[1]:
            path += ".parquet"
        if self._save_to(path):
            self.path = path
            self.settings.setValue("last_dir", os.path.dirname(path))
            self.update_title()
            return True
        return False

    def _save_to(self, path: str) -> bool:
        if self.view.state() == QAbstractItemView.State.EditingState:
            self.filterbar.value.setFocus()     # il cambio di focus conferma la cella in modifica
            self.view.setFocus()
        store, codec, backup = self.store, self.codec, self.a_backup.isChecked()
        ok, info = self.run_task(f"Salvataggio di {os.path.basename(path)}…",
                                 lambda p: store.save(path, codec=codec, backup=backup, progress=p))
        if not ok:
            return False
        self.undo.setClean()
        self.force_dirty = False
        self.suggested_path = None
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, max(0, self.model.columnCount() - 1))
        self.model.headerDataChanged.emit(Qt.Orientation.Vertical, 0, max(0, self.model.rowCount() - 1))
        self.view.viewport().update()
        self.status(f"Salvato: {fmt_int(info.num_rows)} righe, {fmt_bytes(info.file_size)}, "
                    f"compressione {info.main_codec}" + (" · copia precedente in .bak" if backup else ""))
        return True

    def maybe_save(self) -> bool:
        if self.store is None or (self.undo.isClean() and not self.force_dirty):
            return True
        name = os.path.basename(self.path) if self.path else "Senza titolo"
        r = QMessageBox.question(self, APP_NAME, f"Salvare le modifiche a «{name}»?",
                                 QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                                 | QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Save)
        if r == QMessageBox.StandardButton.Save:
            return self.save()
        return r == QMessageBox.StandardButton.Discard

    def export_csv(self):
        if self.store is None:
            return
        base = os.path.splitext(self.path)[0] + ".csv" if self.path else "dati.csv"
        f_std, f_xl = "CSV standard, virgola, UTF-8 (*.csv)", "CSV per Excel italiano, punto e virgola (*.csv)"
        path, flt = QFileDialog.getSaveFileName(self, "Esporta vista in CSV", base, f"{f_xl};;{f_std}")
        if not path:
            return
        if not os.path.splitext(path)[1]:
            path += ".csv"
        store, excel = self.store, flt == f_xl
        ok, _ = self.run_task("Esportazione CSV…", lambda p: store.export_csv(path, excel_it=excel))
        if ok:
            self.status(f"Esportate {fmt_int(len(store.view))} righe in {os.path.basename(path)}")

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
            self.sel_label.setText(f"Celle: {fmt_int(total)}")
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
        parts = [f"Celle: {fmt_int(total)}"]
        if nulls:
            parts.append(f"NULL: {fmt_int(nulls)}")
        if numeric and cnt:
            parts += [f"Somma: {fmt_num(s)}", f"Media: {fmt_num(s / cnt)}", f"Min: {fmt_num(mn)}", f"Max: {fmt_num(mx)}"]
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
                self, APP_NAME, f"Copiare {fmt_int(ncells)} celle? L'operazione può richiedere tempo.") \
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
        self.status(f"Copiate {fmt_int(ncells)} celle")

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
                    self.show_error(f"«{col.name}»: {err[0][1]}")
                    return
                changes.append(st.set_values(col, st.view[pos], pa.repeat(arr[0], len(pos))))
            self.model.push(core.Compound(changes), "Incolla")
            return
        r0 = min((x[0] for x in rngs), default=cur.row())
        c0 = min((x[2] for x in rngs), default=cur.column())
        ncols = max(len(r) for r in grid)
        if c0 + ncols > len(st.columns):
            self.status(f"Ignorate {c0 + ncols - len(st.columns)} colonne in eccesso", error=True)
            ncols = len(st.columns) - c0
        extra = r0 + len(grid) - len(st.view)
        new_ids = np.array([], dtype=np.int64)
        if extra > 0:
            r = QMessageBox.question(self, APP_NAME, f"I dati incollati superano la fine della tabella.\n"
                                     f"Aggiungere {fmt_int(extra)} righe in fondo?",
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
                errors.append(f"Riga {r0 + i + 1}, «{col.name}»: {msg.splitlines()[0]}")
            parsed.append((col, arr))
            if len(errors) >= 10:
                break
        if errors:
            self.show_error("Incolla annullato, alcuni valori non sono validi:\n\n" + "\n".join(errors[:10]))
            return
        if extra > 0:
            new_ids = st.allocate_row_ids(extra)
            anchor = int(st.view[-1]) if len(st.view) else None
            changes.append(core.RowsInsert(st, new_ids, anchor))
        all_ids = np.concatenate([ids, new_ids])
        for col, arr in parsed:
            changes.append(st.set_values(col, all_ids, arr))
        self.model.push(core.Compound(changes), "Incolla")
        sel = QItemSelection(self.model.index(r0, c0), self.model.index(r0 + len(grid) - 1, c0 + ncols - 1))
        self.view.selectionModel().select(sel, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        self.status(f"Incollate {fmt_int(len(grid) * ncols)} celle")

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
            self.status(f"Colonne obbligatorie (NOT NULL) non svuotate: {', '.join(blocked)}", error=True)
        if changes:
            self.model.push(core.Compound(changes), "Imposta NULL")

    def edit_in_dialog(self, index: QModelIndex):
        if self.store is None or not index.isValid():
            return
        col = self.model.column(index.column())
        rid = self.model.row_id(index.row())
        dlg = CellDialog(self, col, self.model.text(index.row(), index.column()))
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_arr is not None:
            self.model.push(core.CellsChange(self.store, [(rid, col.key, dlg.result_arr)]), f"Modifica «{col.name}»")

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
        self.model.push(core.RowsInsert(st, ids, anchor, before), "Inserisci righe")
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
        self.model.push(core.duplicate_rows(st, st.view[rows]), f"Duplica {len(rows)} righe")
        self.status(f"Duplicate {fmt_int(len(rows))} righe")

    def delete_rows(self):
        st = self.store
        rows = self.selected_rows()
        if st is None or not len(rows):
            return
        cur = self.view.currentIndex()
        self.model.push(core.RowsDelete(st, st.view[rows].copy()), f"Elimina {len(rows)} righe")
        if self.model.rowCount():
            self.view.setCurrentIndex(self.model.index(min(int(rows.min()), self.model.rowCount() - 1), max(cur.column(), 0)))
        self.status(f"Eliminate {fmt_int(len(rows))} righe (Ctrl+Z per annullare)")

    def apply_sort_to_data(self):
        st = self.store
        if st is None:
            return
        if not st.sort:
            self.status("Nessun ordinamento attivo: clicca un'intestazione di colonna per ordinare.", error=True)
            return
        self.model.push(core.RowsReorder(st, st.sorted_rows()), "Applica ordinamento")
        self.status("Le righe verranno salvate nell'ordine visualizzato.")

    def goto_row(self):
        n = self.model.rowCount()
        if not n:
            return
        r, ok = QInputDialog.getInt(self, "Vai alla riga", f"Riga (1 – {fmt_int(n)}):",
                                    self.view.currentIndex().row() + 1, 1, n)
        if ok:
            idx = self.model.index(r - 1, max(self.view.currentIndex().column(), 0))
            self.view.setCurrentIndex(idx)
            self.view.scrollTo(idx, QAbstractItemView.ScrollHint.PositionAtCenter)

    # ---------------------------------------------------------- colonne
    def _col_index(self, ci):
        if ci is None:
            ci = self.view.currentIndex().column()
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
        self.model.push(core.Compound(changes), f"Aggiungi colonna «{name}»")
        self.view.setCurrentIndex(self.model.index(max(self.view.currentIndex().row(), 0), pos))

    def rename_column(self, ci):
        ci = self._col_index(ci)
        if ci is None:
            return
        col = self.store.columns[ci]
        name, ok = QInputDialog.getText(self, "Rinomina colonna", f"Nuovo nome per «{col.name}»:", text=col.name)
        if not ok or name == col.name:
            return
        try:
            ch = core.ColumnRename(self.store, col.key, name)
        except core.EditorError as e:
            self.show_error(str(e))
            return
        self._widths[name.strip()] = self.view.horizontalHeader().sectionSize(ci)
        self.model.push(ch, f"Rinomina «{col.name}»")

    def cast_column(self, ci):
        ci = self._col_index(ci)
        if ci is None:
            return
        col = self.store.columns[ci]
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Cambia tipo di «{col.name}»")
        form = QFormLayout(dlg)
        form.addRow("Tipo attuale:", QLabel(f"<code>{html.escape(str(col.type))}</code> ({core.type_label(col.type)})"))
        picker = TypePicker(col.type)
        form.addRow("Nuovo tipo:", picker)
        note = QLabel("I valori vengono convertiti senza perdita di dati; se qualche valore non è convertibile "
                      "l'operazione viene annullata e ti mostro quali righe correggere.\n"
                      "Dal testo sono accettati anche formati come 31/12/2024 e 3,14.")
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
        self.model.push(core.ColumnReplace(self.store, col.key, new), f"Cambia tipo «{col.name}» in {t}")
        self.status(f"«{col.name}» ora è {t}")

    def delete_column(self, ci):
        ci = self._col_index(ci)
        if ci is None:
            return
        col = self.store.columns[ci]
        if len(self.store.columns) == 1:
            self.show_error("Un file Parquet deve avere almeno una colonna.")
            return
        self.model.push(core.ColumnRemove(self.store, col.key), f"Elimina colonna «{col.name}»")
        self.status(f"Colonna «{col.name}» eliminata (Ctrl+Z per annullare)")

    def move_column(self, ci, delta):
        n = len(self.store.columns)
        if not 0 <= ci + delta < n:
            return
        col = self.store.columns[ci]
        self.model.push(core.ColumnMove(self.store, col.key, ci + delta), f"Sposta «{col.name}»")

    def on_section_moved(self, logical, old_visual, new_visual):
        hh = self.view.horizontalHeader()
        hh.blockSignals(True)
        hh.moveSection(new_visual, old_visual)
        hh.blockSignals(False)
        if self.store is not None and logical < len(self.store.columns):
            col = self.store.columns[logical]
            self.model.push(core.ColumnMove(self.store, col.key, new_visual), f"Sposta «{col.name}»")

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
            rows.append(f"<tr><td>{k}</td><td align='right'><b>{val}</b></td></tr>")
        top = ""
        if pr.get("_top"):
            tot = max(pr["Righe"], 1)
            top = "<h4>Valori più frequenti</h4><table cellspacing='0' cellpadding='3'>" + "".join(
                f"<tr><td>{html.escape(core._short(v, 60)) if v is not None else '<i>NULL</i>'}</td>"
                f"<td align='right'>{fmt_int(n)}</td><td align='right' style='color:gray'>{f'{n * 100 / tot:.1f}'.replace('.', ',')}%</td></tr>"
                for v, n in pr["_top"]) + "</table>"
        txt = (f"<h3>{html.escape(col.name)}</h3><p><code>{html.escape(str(col.type))}</code> — "
               f"{core.type_label(col.type)}</p><table cellspacing='0' cellpadding='3'>{''.join(rows)}</table>{top}")
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Profilo di «{col.name}»")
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
        self.status(f"{fmt_int(len(st.view))} righe corrispondono al filtro")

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
            self.find_dialog.status.setText("Nessun risultato")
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
        self.find_dialog.status.setText(f"Risultato {fmt_int(i + 1)} di {fmt_int(len(hits))}"
                                        + ("  (ricominciato dall'inizio)" if wrapped and direction > 0 else "")
                                        + ("  (ricominciato dalla fine)" if wrapped and direction < 0 else ""))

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
            self.find_dialog.status.setText("Nessuna occorrenza nelle colonne di testo")
            return
        self.model.push(ch, f"Sostituisci «{text}»")
        self.find_dialog.status.setText(f"Sostituite {fmt_int(n)} celle (Ctrl+Z per annullare)")

    # ---------------------------------------------------------- menu contestuali
    def header_menu(self, pos: QPoint):
        if self.store is None:
            return
        ci = self.view.horizontalHeader().logicalIndexAt(pos)
        m = QMenu(self)
        if ci >= 0:
            col = self.store.columns[ci]
            m.addSection(col.name)
            m.addAction("Ordina crescente ↑", lambda: self.sort_by(ci, Qt.SortOrder.AscendingOrder))
            m.addAction("Ordina decrescente ↓", lambda: self.sort_by(ci, Qt.SortOrder.DescendingOrder))
            m.addAction("Rimuovi ordinamento", lambda: self.sort_by(-1, Qt.SortOrder.AscendingOrder))
            m.addAction("Filtra su questa colonna…", lambda: (self.filterbar.set_filter(col.key, "contains", ""),
                                                             self.filterbar.value.setFocus()))
            m.addSeparator()
            m.addAction("Rinomina…", lambda: self.rename_column(ci))
            m.addAction("Cambia tipo…", lambda: self.cast_column(ci))
            m.addAction("Inserisci colonna a sinistra…", lambda: self.add_column(ci, after=False))
            m.addAction("Inserisci colonna a destra…", lambda: self.add_column(ci, after=True))
            m.addAction("Sposta a sinistra", lambda: self.move_column(ci, -1)).setEnabled(ci > 0)
            m.addAction("Sposta a destra", lambda: self.move_column(ci, +1)).setEnabled(ci < len(self.store.columns) - 1)
            m.addAction("Elimina colonna", lambda: self.delete_column(ci))
            m.addSeparator()
            m.addAction("Seleziona colonna", lambda: self.view.selectColumn(ci))
            m.addAction("Profilo colonna…", lambda: self.profile_column(ci))
        else:
            m.addAction(self.a_add_col)
        m.addAction(self.a_autosize)
        m.exec(self.view.horizontalHeader().mapToGlobal(pos))

    def row_header_menu(self, pos: QPoint):
        if self.store is None:
            return
        r = self.view.verticalHeader().logicalIndexAt(pos)
        if r >= 0 and r not in set(self.selected_rows().tolist()):
            self.view.selectRow(r)
        m = QMenu(self)
        for a in (self.a_ins_above, self.a_ins_below, self.a_dup, self.a_del_rows, None, self.a_copy, self.a_paste):
            m.addSeparator() if a is None else m.addAction(a)
        m.exec(self.view.verticalHeader().mapToGlobal(pos))

    def cell_menu(self, pos: QPoint):
        if self.store is None:
            return
        idx = self.view.indexAt(pos)
        m = QMenu(self)
        for a in (self.a_copy, self.a_copy_h, self.a_paste, self.a_null, self.a_edit_dlg):
            m.addAction(a)
        if idx.isValid():
            m.addSeparator()
            m.addAction("Filtra per questo valore", lambda: self.filter_by_cell(idx, False))
            m.addAction("Escludi questo valore", lambda: self.filter_by_cell(idx, True))
        m.addSeparator()
        for a in (self.a_ins_above, self.a_ins_below, self.a_dup, self.a_del_rows):
            m.addAction(a)
        m.exec(self.view.viewport().mapToGlobal(pos))

    # ---------------------------------------------------------- aiuto
    def show_shortcuts(self):
        rows = [("Ctrl+O / Ctrl+S / Ctrl+Shift+S", "Apri (Parquet o CSV) / Salva / Salva con nome"),
                ("Ctrl+Shift+O", "Importa CSV (nuovo file o righe in fondo al file aperto)"),
                ("Doppio clic, F2 o digitare", "Modifica la cella (Invio conferma e scende, Esc annulla)"),
                ("Ctrl+E", "Modifica in finestra (testi lunghi, JSON)"),
                ("Canc", "Imposta NULL nelle celle selezionate"),
                ("Ctrl+C / Ctrl+Shift+C / Ctrl+V", "Copia / copia con intestazioni / incolla (compatibile Excel)"),
                ("Ctrl+Z / Ctrl+Y", "Annulla / Ripeti (illimitato fino a 150 passi, anche dopo il salvataggio)"),
                ("Ctrl++ o Ins / Ctrl+Maiusc+Ins", "Inserisci righe sotto / sopra"),
                ("Ctrl+D", "Duplica righe"),
                ("Ctrl+- o Ctrl+Canc", "Elimina righe"),
                ("Clic sull'intestazione", "Ordina (crescente → decrescente → nessuno)"),
                ("Trascina l'intestazione", "Sposta la colonna"),
                ("F4", "Rinomina colonna"),
                ("Ctrl+L / Ctrl+Shift+L", "Filtro / rimuovi filtro e ordinamento"),
                ("Ctrl+F, F3, Shift+F3", "Trova e sostituisci, successivo, precedente"),
                ("Ctrl+G", "Vai alla riga"),
                ("Ctrl+P", "Profilo della colonna"),
                ("Ctrl+I", "Informazioni sul file (schema, compressione, metadati)"),
                ("Ctrl+Spazio / Maiusc+Spazio", "Seleziona colonna / riga")]
        txt = "<table cellpadding='4'>" + "".join(f"<tr><td><b>{html.escape(k)}</b></td><td>{html.escape(v)}</td></tr>"
                                                  for k, v in rows) + "</table>"
        txt += ("<p style='color:gray'>Colori: <span style='background:#ffd36b'>&nbsp;giallo&nbsp;</span> cella "
                "modificata non salvata, <span style='background:#9fd8a6'>&nbsp;verde&nbsp;</span> riga nuova, "
                "<i>NULL</i> in grigio corsivo. ● sull'intestazione: colonna modificata.</p>")
        QMessageBox.information(self, "Scorciatoie da tastiera", txt)

    def about(self):
        QMessageBox.about(self, APP_NAME,
                          f"<h3>{APP_NAME} {APP_VERSION}</h3><p>Editor di file Apache Parquet, con importazione CSV.</p>"
                          f"<p>Autore: <b>{APP_AUTHOR}</b><br>"
                          f"Sito professionale: <a href='{APP_SITE}'>Tangram.page</a></p>"
                          f"<p>Apache Arrow {pa.__version__} · Qt (PySide6), licenza LGPLv3</p>"
                          "<p>Il file viene riscritto per intero a ogni salvataggio, in modo atomico: "
                          "prima un file temporaneo verificato, poi la sostituzione.</p>")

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
        self.settings.setValue("geometry", self.saveGeometry())
        self.find_dialog.close()
        e.accept()


# --------------------------------------------------------------- avvio

def _excepthook(exc_type, exc, tb):
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    try:
        with open(os.path.join(tempfile.gettempdir(), "parquet-editor-errori.log"), "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError:
        pass
    sys.stderr.write(text)
    app = QApplication.instance()
    if app is not None:
        box = QMessageBox(QMessageBox.Icon.Critical, APP_NAME,
                          f"Si è verificato un errore imprevisto:\n{exc}\n\nI dati in memoria non sono stati persi: "
                          "se possibile salva con nome in un nuovo file.")
        box.setDetailedText(text)
        box.exec()


def main(argv=None):
    argv = sys.argv if argv is None else argv
    if "--selftest" in argv:
        from .selftest import run
        return run()
    QApplication.setApplicationName(APP_NAME)
    QApplication.setOrganizationName("ParquetEditor")
    app = QApplication(argv)
    app.setWindowIcon(app_icon())
    tr = QTranslator(app)       # pulsanti standard di Qt (OK, Annulla, Chiudi...) in italiano
    if tr.load(QLocale(QLocale.Language.Italian), "qtbase", "_",
               QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(tr)
    sys.excepthook = _excepthook
    win = MainWindow()
    win.show()
    if len(argv) > 1 and os.path.isfile(argv[1]):
        QTimer.singleShot(0, lambda: win.open_path(argv[1], ask=False))
    return app.exec()
