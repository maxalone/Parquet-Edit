"""Pannello di lettura e controllo del dataset."""
from __future__ import annotations

import html
import json
from typing import Optional

import numpy as np
import pyarrow.compute as pc
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QHBoxLayout,
                               QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QTextBrowser,
                               QVBoxLayout, QWidget)

from . import core, quality
from .chatcheck import message_keys
from .fmt import fmt_int, fmt_num
from .i18n import tr

CELL_LIMIT = 500_000        # caratteri mostrati per una cella
ROW_LIMIT = 20_000          # caratteri per colonna quando si mostra la riga intera
PRE = "white-space: pre-wrap; margin: 0"


# ------------------------------------------------------------------ contenuto

def as_chat(value) -> Optional[list]:
    """[(ruolo, testo)] se il valore e' una conversazione: role/content (OpenAI), role/text oppure from/value (ShareGPT)."""
    if not isinstance(value, list) or not value:
        return None
    out = []
    for m in value:
        if not isinstance(m, dict):
            return None
        rk, ck = message_keys(m)
        role, content = m.get(rk), m.get(ck)
        if not isinstance(role, str):
            return None
        rest = {k: v for k, v in m.items() if k not in (rk, ck) and v not in (None, [], {})}
        if isinstance(content, list) and all(isinstance(p, dict) for p in content):
            content = "\n".join(p["text"] if isinstance(p.get("text"), str) else json.dumps(p, ensure_ascii=False)
                                for p in content)
        elif not isinstance(content, str):
            content = "" if content is None else json.dumps(content, ensure_ascii=False, indent=2)
        if rest:
            content += ("\n" if content else "") + json.dumps(rest, ensure_ascii=False, indent=2)
        out.append((role, content))
    return out


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "\n" + tr("… (altri {0} caratteri)", fmt_int(len(text) - limit))


def _marked(text: str, find: str) -> str:
    """Testo in HTML, con le parti uguali a find evidenziate."""
    out = html.escape(text)
    f = html.escape(find)
    return out.replace(f, f"<span style='background:#ffd36b; color:#000'>{f}</span>") if f else out


def render(arr, limit: int, mark: Optional[int] = None, find: str = "") -> tuple:
    """(HTML, riepilogo) del valore di una cella. Tutto il contenuto del file e' trattato come testo semplice.

    mark: posizione del messaggio da segnalare in una conversazione (ancora "mark"); find: testo da evidenziarvi."""
    if core.is_vector_type(arr.type) and arr.null_count == 0:
        return _render_vector(arr)
    text = core.format_array(arr)[0]
    if text is None:
        return f"<i style='color:gray'>{tr('NULL (nessun valore)')}</i>", "NULL"
    value = None
    if core.is_nested(core.storage(arr.type)) or (core.is_string(arr.type) and text.lstrip()[:1] in ("[", "{")):
        try:
            value = json.loads(text)
        except (ValueError, RecursionError):
            value = None
    chat = as_chat(value)
    if chat:
        body = ""
        for i, (role, content) in enumerate(chat[:max(500, (mark or 0) + 1)]):
            head = f"<b>{html.escape(role)}</b>"
            if i == mark:
                head = f"<a name='mark'></a><span style='background:#ffd36b; color:#000'>&nbsp;▶ {head}&nbsp;</span>"
            shown = _marked(_cut(content, limit), find if i == mark else "")
            body += f"<p style='margin: 0 0 2px 0'>{head}</p><p style='{PRE}; margin-bottom: 14px'>{shown}</p>"
        return body, tr("conversazione · {0} messaggi · {1} caratteri", fmt_int(len(chat)),
                        fmt_int(sum(len(c) for _, c in chat)))
    if isinstance(value, (dict, list)):
        shown = json.dumps(value, ensure_ascii=False, indent=2)
        return f"<pre style='{PRE}'>{html.escape(_cut(shown, limit))}</pre>", tr("{0} caratteri", fmt_int(len(text)))
    info = ""
    if core.is_string(arr.type):
        info = tr("{0} caratteri · {1} parole · {2} righe", fmt_int(len(text)), fmt_int(len(text.split())),
                  fmt_int(text.count("\n") + 1))
    return f"<p style='{PRE}'>{html.escape(_cut(text, limit))}</p>", info


def _render_vector(arr) -> tuple:
    flat = core.storage(arr.type) and (arr.storage if hasattr(arr, "storage") else arr).flatten()
    n = len(flat)
    info = tr("vettore · {0} valori", fmt_int(n))
    if not n:
        return "[]", info
    v = np.asarray(pc.fill_null(flat, float("nan")).to_numpy(zero_copy_only=False), dtype=np.float64)
    bad = int((~np.isfinite(v)).sum())
    ok = v[np.isfinite(v)]
    rows = [(tr("Valori"), fmt_int(n))]
    if len(ok):
        rows += [(tr("Norma"), fmt_num(float(np.linalg.norm(ok)))), (tr("Minimo"), fmt_num(float(ok.min()))),
                 (tr("Massimo"), fmt_num(float(ok.max()))), (tr("Media"), fmt_num(float(ok.mean())))]
    if bad:
        rows.append((tr("NULL, NaN o infiniti"), fmt_int(bad)))
    table = "".join(f"<tr><td>{a}</td><td align='right'><b>{b}</b></td></tr>" for a, b in rows)
    first = ", ".join(s or "null" for s in core.format_array(flat.slice(0, 50))) + (", …" if n > 50 else "")
    return (f"<table cellpadding='3'>{table}</table><p style='color:gray; margin-bottom: 2px'>"
            f"{tr('Primi valori')}</p><p style='{PRE}'>[{first}]</p>"), info


class ReadingPanel(QDockWidget):
    editRequested = Signal()

    def __init__(self, parent):
        super().__init__(tr("Lettura"), parent)
        self.setObjectName("reading_panel")
        self.setAllowedAreas(Qt.DockWidgetArea.RightDockWidgetArea | Qt.DockWidgetArea.BottomDockWidgetArea)
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(8, 6, 8, 8)
        top = QHBoxLayout()
        self.scope = QComboBox()
        self.scope.addItem(tr("Cella"), "cell")
        self.scope.addItem(tr("Riga intera"), "row")
        self.edit = QPushButton(tr("Modifica…"))
        self.edit.clicked.connect(self.editRequested)
        top.addWidget(self.scope)
        top.addStretch(1)
        top.addWidget(self.edit)
        lay.addLayout(top)
        self.head = QLabel()
        self.head.setTextFormat(Qt.TextFormat.RichText)
        self.head.setWordWrap(True)
        lay.addWidget(self.head)
        self.body = QTextBrowser()
        self.body.setOpenLinks(False)
        font = self.body.font()
        font.setPointSizeF(font.pointSizeF() + 1)
        self.body.setFont(font)
        lay.addWidget(self.body, 1)
        self.setWidget(box)
        self.setMinimumWidth(260)

    def show_cell(self, store: Optional[core.DataStore], row: int, col: int, mark: Optional[tuple] = None):
        if store is None or not (0 <= row < len(store.view) and 0 <= col < len(store.columns)):
            self.head.clear()
            self.body.clear()
            self.edit.setEnabled(False)
            return
        rid = int(store.view[row])
        self.edit.setEnabled(not store.read_only)
        place = tr("riga {0}", fmt_int(row + 1))
        if store.source and rid in store.source.broken:
            self.head.setText(f"<b>{html.escape(tr('Riga non valida'))}</b> · {place}")
            text = store.source.raw(rid).decode("utf-8", "replace").rstrip("\r\n")
            self.body.setPlainText(text[:CELL_LIMIT] + ("…" if len(text) > CELL_LIMIT else ""))
            return
        if self.scope.currentData() == "cell":
            c = store.columns[col]
            body, info = render(store.cell(rid, c), CELL_LIMIT, *(mark or ()))
            self.head.setText(f"<b>{html.escape(c.name)}</b> · {place}<br><span style='color:gray'>{info}</span>")
            self.body.setHtml(body)
            if mark:
                self.body.scrollToAnchor("mark")
            return
        parts = []
        for i, c in enumerate(store.columns):
            body, info = render(store.cell(rid, c), ROW_LIMIT)
            mark = " bgcolor='#dbe7ff'" if i == col else ""
            parts.append(f"<table width='100%' cellpadding='3'><tr><td{mark}><b>{html.escape(c.name)}</b> "
                         f"<span style='color:gray'>{info}</span></td></tr></table>{body}<p style='margin: 0 0 6px 0'></p>")
        self.head.setText(f"<b>{place[:1].upper() + place[1:]}</b>")
        self.body.setHtml("".join(parts))


# ------------------------------------------------------------------ controllo del dataset

class QualityDialog(QDialog):
    showRows = Signal(object, str)          # id di riga, descrizione
    deleteRows = Signal(object)

    def __init__(self, parent, store: core.DataStore, run_task):
        super().__init__(parent)
        self.store, self.run_task, self.report = store, run_task, None
        self.setWindowTitle(tr("Controllo del dataset"))
        self.resize(860, 520)
        lay = QVBoxLayout(self)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)
        hint = QLabel(tr("Due righe sono duplicate se coincidono in tutte le colonne spuntate. Togli la spunta, per "
                         "esempio, a un identificativo."))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray")
        lay.addWidget(hint)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([tr("Colonna"), "NULL", tr("Testi vuoti"), tr("Valori distinti"),
                                              tr("Lunghezza (min / mediana / max)"), tr("95% entro")])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        self.b_again = QPushButton(tr("Ricalcola duplicati"))
        self.b_show = QPushButton(tr("Mostra righe duplicate"))
        self.b_delete = QPushButton(tr("Elimina duplicati (tieni la prima)"))
        self.b_missing = QPushButton(tr("Mostra NULL e vuoti della colonna"))
        for b in (self.b_again, self.b_show, self.b_delete, self.b_missing):
            b.setAutoDefault(False)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.b_again.clicked.connect(self.refresh)
        self.b_show.clicked.connect(self._show_duplicates)
        self.b_delete.clicked.connect(self._delete)
        self.b_missing.clicked.connect(self._show_missing)
        self.table.itemSelectionChanged.connect(self._sync)

    def checked(self) -> Optional[list]:
        if self.report is None:
            return None
        return [self.report.columns[i].key for i in range(self.table.rowCount())
                if self.table.item(i, 0).checkState() == Qt.CheckState.Checked]

    def refresh(self) -> bool:
        keys = self.checked()
        ok, rep = self.run_task(tr("Controllo del dataset…"), lambda p: quality.analyze(self.store, keys, p))
        if not ok:
            return False
        self.report = rep
        self.fill(keys)
        return True

    def fill(self, keys: Optional[list]):
        rep = self.report
        self.table.setRowCount(len(rep.columns))
        for i, c in enumerate(rep.columns):
            name = QTableWidgetItem(c.name)
            name.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
            name.setCheckState(Qt.CheckState.Checked if keys is None or c.key in keys else Qt.CheckState.Unchecked)
            self.table.setItem(i, 0, name)
            size = c.lengths
            for j, text in enumerate((self._share(c.nulls), self._share(c.blanks), fmt_int(c.distinct),
                                      " / ".join(fmt_int(size[k]) for k in (0, 1, 3)) if size else "—",
                                      fmt_int(size[2]) if size else "—"), 1):
                it = QTableWidgetItem(text)
                it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(i, j, it)
        self.table.resizeColumnsToContents()
        for j in range(1, self.table.columnCount()):      # con lo stile di Windows 11 il margine calcolato non basta
            self.table.setColumnWidth(j, self.table.columnWidth(j) + 14)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        extra = len(rep.extra_ids)
        text = tr("<b>{0}</b> righe. ", fmt_int(rep.rows))
        if extra == 1:
            text += tr("<b>1</b> è la ripetizione di un'altra.")
        elif extra and rep.groups == 1:
            text += tr("<b>{0}</b> sono ripetizioni di altre, in 1 gruppo.", fmt_int(extra))
        elif extra:
            text += tr("<b>{0}</b> sono ripetizioni di altre, in {1} gruppi.", fmt_int(extra), fmt_int(rep.groups))
        else:
            text += tr("Nessuna riga duplicata.")
        self.summary.setText(text)
        self.b_show.setEnabled(extra > 0)
        self.b_delete.setEnabled(extra > 0 and not self.store.read_only)
        self._sync()

    def _share(self, n: int) -> str:
        return "0" if not n else f"{fmt_int(n)} ({fmt_num(round(n * 100 / max(self.report.rows, 1), 1))}%)"

    def _selected(self):
        rows = self.table.selectionModel().selectedRows()
        return self.report.columns[rows[0].row()] if rows and self.report else None

    def _sync(self):
        c = self._selected()
        self.b_missing.setEnabled(c is not None and len(c.missing_ids) > 0)

    def _show_duplicates(self):
        self.showRows.emit(self.report.duplicate_ids, tr("righe duplicate"))
        self.accept()

    def _show_missing(self):
        c = self._selected()
        if c is not None:
            self.showRows.emit(c.missing_ids, tr("NULL o vuoti in «{0}»", c.name))
            self.accept()

    def _delete(self):
        self.deleteRows.emit(self.report.extra_ids)
        self.accept()
