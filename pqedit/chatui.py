"""Elenco dei problemi nelle conversazioni e finestra per correggerle messaggio per messaggio."""
from __future__ import annotations

import copy
import html
import json
from typing import Optional

import numpy as np
from PySide6.QtCore import QAbstractTableModel, QEvent, QItemSelectionModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics, QKeySequence, QPalette, QShortcut
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDockWidget, QFrame, QHBoxLayout,
                               QHeaderView, QLabel, QListWidget, QPlainTextEdit, QPushButton, QSplitter, QTableView,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QTextBrowser, QApplication)

from . import audit, chatcheck, core, guide, icons
from .chatcheck import Issue, kind_label, message_keys
from .fmt import fmt_int
from .i18n import tr
from .jsonl import LINE

AUTO_NEW_ROWS = 5000        # righe aggiunte ricontrollate da sole; oltre, si chiede di ripetere il controllo


def load_text(edit: QPlainTextEdit, text: Optional[str]):
    edit.setPlainText(text or "")
    edit.setProperty("loaded", edit.document().toRawText())


def is_changed(edit: QPlainTextEdit) -> bool:
    return edit.document().toRawText() != edit.property("loaded")


def exact_text(edit: QPlainTextEdit, original: Optional[str]) -> str:
    """Il testo dell'editor senza le conversioni di Qt, che cambia spazi unificatori e fine riga."""
    if not is_changed(edit):
        return original or ""
    text = edit.document().toRawText().replace("\u2029", "\n")
    if original and "\r\n" in original and "\n" not in original.replace("\r\n", ""):
        text = text.replace("\n", "\r\n")
    return text


def json_text(value) -> str:
    """JSON leggibile; i separatori di riga Unicode restano come sequenze, altrimenti Qt li cambierebbe."""
    return json.dumps(value, ensure_ascii=False, indent=2).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def dump_like(value, original: Optional[str]) -> str:
    """JSON scritto nello stesso stile del testo originale, per non cambiare altro."""
    styles = [dict(ensure_ascii=a, separators=s) for a in (False, True) for s in (None, (",", ":"))]
    styles += [dict(ensure_ascii=a, indent=n) for a in (False, True) for n in (2, 4)]
    if original:
        try:
            old = json.loads(original)
            for st in styles:
                if json.dumps(old, **st) == original:
                    return json.dumps(value, **st)
        except (ValueError, RecursionError):
            pass
    return json.dumps(value, ensure_ascii=False)


# ------------------------------------------------------------------ riquadri in evidenza

def is_dark() -> bool:
    return QApplication.palette().window().color().lightness() < 128


def main_button_css(dark: bool, pad: int = 6) -> str:
    """Il pulsante da premere adesso, nel colore d'accento."""
    main, over, on, off, off_text, ring = ("#4cc2ff", "#7dd3ff", "#000000", "#4a4a4a", "#b0b0b0", "#ffffff") if dark else \
        ("#0067c0", "#00539c", "#ffffff", "#d6d6d6", "#5f5f5f", "#1a1a1a")
    return (f"#main_button {{ background: {main}; color: {on}; border: 2px solid {main}; border-radius: 5px;"
            f" padding: {pad}px 16px; font-weight: bold; }}"
            f"#main_button:hover {{ background: {over}; }} #main_button:focus {{ border-color: {ring}; }}"
            f"#main_button:disabled {{ background: {off}; color: {off_text}; border-color: {off}; }}")


class HelpBox(QFrame):
    """Il problema scelto, in evidenza: che cosa non va, perche' e come si corregge; a destra il pulsante per farlo."""

    def __init__(self, button: Optional[QPushButton] = None, inside: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("help_box")
        self._dark, self.inside = None, inside      # inside: nella finestra aperta da «Correggi»
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 6, 10, 6)
        row.setSpacing(10)
        self.mark = QLabel()
        row.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(2)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        f = self.title.font()
        f.setBold(True)
        f.setPointSizeF(f.pointSizeF() + 1)
        self.title.setFont(f)
        self.text = QLabel()
        self.text.setTextFormat(Qt.TextFormat.RichText)
        for w in (self.title, self.text):
            w.setWordWrap(True)
            col.addWidget(w)
        row.addLayout(col, 1)
        self.button = button
        if button is not None:
            button.setObjectName("main_button")
            row.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        self._colors()

    def show_issue(self, issue: Optional[Issue], note: str = ""):
        if issue is not None:
            self.title.setText(issue.detail or guide.explain(issue.code)[0])
            self.text.setText((f"<b>{html.escape(note)}</b><br>" if note else "") + guide.short_html(issue.code, self.inside))
        self.setVisible(issue is not None)

    def _colors(self):
        dark = is_dark()
        if dark == self._dark:
            return
        self._dark = dark
        back, line, text = ("#3b3014", "#e0a526", "#ffffff") if dark else ("#fff4d1", "#b87900", "#1a1a1a")
        self.setStyleSheet(
            f"#help_box {{ background: {back}; border: 1px solid {line}; border-left: 5px solid {line}; border-radius: 6px; }}"
            f"#help_box QLabel {{ color: {text}; background: transparent; }}"
            + main_button_css(dark))
        ratio = self.devicePixelRatioF()
        pm = icons.pixmap("warning", round(28 * ratio), line, text)
        pm.setDevicePixelRatio(ratio)
        self.mark.setPixmap(pm)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange) and hasattr(self, "button"):
            self._colors()


class NoticeBar(QFrame):
    """Fascia sopra la griglia: propone il controllo senza fermare il lavoro."""
    check = Signal()
    never = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("notice_bar")
        self._dark = None
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 5, 10, 5)
        self.text = QLabel()
        self.text.setWordWrap(True)
        row.addWidget(self.text, 1)
        self.b_check = QPushButton(tr("Controlla adesso"))
        self.b_check.setObjectName("main_button")
        self.b_never = QPushButton(tr("Non mostrare più"))
        self.b_close = QPushButton(tr("Chiudi"))
        for b in (self.b_check, self.b_never, self.b_close):
            row.addWidget(b)
        self.b_check.clicked.connect(self.check)
        self.b_never.clicked.connect(self.never)
        self.b_close.clicked.connect(self.hide)
        self._colors()
        self.hide()

    def offer(self, chats: bool, vectors: bool, broken: int = 0):
        self.b_never.setVisible(not broken)
        if broken:
            self.text.setText(tr("Righe non valide in questo file: {0}. Restano nel file come sono finché non le correggi o le elimini.",
                                 fmt_int(broken)))
        elif chats or vectors:
            self.text.setText(tr("Questo file contiene conversazioni ed embedding: vuoi cercare i problemi?") if chats and vectors
                              else tr("Questo file contiene conversazioni: vuoi cercare i problemi?") if chats
                              else tr("Questo file contiene embedding: vuoi cercare i problemi?"))
        self.setVisible(bool(chats or vectors or broken))

    def _colors(self):
        dark = is_dark()
        if dark == self._dark:
            return
        self._dark = dark
        back, line, text = ("#12344a", "#4cc2ff", "#ffffff") if dark else ("#e2f1fd", "#0067c0", "#1a1a1a")
        self.setStyleSheet(f"#notice_bar {{ background: {back}; border: none; border-left: 5px solid {line}; }}"
                           f"#notice_bar QLabel {{ color: {text}; background: transparent; }}" + main_button_css(dark, 3))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange) and hasattr(self, "b_close"):
            self._colors()


# ------------------------------------------------------------------ elenco

class IssueModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.items: list = []
        self.rows: dict = {}            # id di riga -> riga mostrata nella griglia
        self.names: dict = {}
        self.places: dict = {}

    def set(self, items: list, rows: dict, names: dict, places: Optional[dict] = None):
        self.beginResetModel()
        self.places = places or {}      # id di riga -> dove si trova nel file, se il numero non e' lo stesso
        self.items, self.rows, self.names = items, rows, names
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.items)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else 5

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return [tr("Riga"), tr("Colonna"), tr("Messaggio"), tr("Problema"), tr("Dettaglio")][section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        it, c = self.items[index.row()], index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            if c == 0:
                row = self.rows.get(it.row_id)
                return "—" if row is None else fmt_int(row + 1)
            return [None, self.names.get(it.col_key, ""), "—" if it.message is None else fmt_int(it.message + 1),
                    kind_label(it.kind), it.detail][c]
        if role == Qt.ItemDataRole.ToolTipRole and c == 0:
            return tr("Riga nascosta dal filtro: selezionandola il filtro viene tolto") if it.row_id not in self.rows \
                else self.places.get(it.row_id)
        if role == Qt.ItemDataRole.TextAlignmentRole and c in (0, 2):
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        return None


def compare_tip() -> str:
    return tr("Trova le conversazioni di questo file che ci sono anche in un altro: file di addestramento e file di test non devono averne in comune.\n"
              "Per i doppioni dentro questo file usa «{0}».", icons.name("quality"))


class Tiles(QWidget):
    """Trovati, corretti, eliminati, ignorati, rimasti: i numeri dell'audit."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tiles")
        self._dark, self.numbers, self.frames = None, [], []
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        for name, tip in ((tr("Trovati"), ""), (tr("Corretti"), ""), (tr("Eliminati"), tr("Andati via con la loro riga o la loro colonna")),
                          (tr("Ignorati"), tr("Visti e lasciati come sono")), (tr("Rimasti"), "")):
            box, n, text = QFrame(), QLabel(), QLabel(name.lower())
            box.setObjectName("tile")
            box.setToolTip(tip)
            lay = QHBoxLayout(box)
            lay.setContentsMargins(10, 2, 10, 2)
            f = n.font()
            f.setPointSizeF(f.pointSizeF() * 1.6)
            f.setBold(True)
            n.setFont(f)
            lay.addWidget(n)
            lay.addWidget(text)
            row.addWidget(box)
            self.numbers.append(n)
        self._colors()

    def show_counts(self, counts: Optional[list]):
        self.setVisible(counts is not None)
        for label, n in zip(self.numbers, counts or [0] * 5):
            label.setText(fmt_int(n))

    def _colors(self):
        dark = is_dark()
        if dark == self._dark:
            return
        self._dark = dark
        self.setStyleSheet("#tile { background: palette(base); border: 1px solid palette(mid); border-radius: 6px; }")
        green, brown, red = ("#5fcf92", "#e3b341", "#ff8a80") if dark else ("#1b7f3b", "#8a6100", "#b3261e")
        for label, color in zip(self.numbers, ("", green, green, brown, red)):
            label.setStyleSheet(f"color: {color}" if color else "")

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange) and self.numbers:
            self._colors()


class IssuesPanel(QDockWidget):
    goTo = Signal(object)
    fix = Signal(object)
    deleteRow = Signal(object)
    synced = Signal()           # cambiati problema scelto o contenuto: i menu si aggiornano

    def __init__(self, parent):
        super().__init__(tr("Problemi del file"), parent)
        self.setObjectName("issues_panel")
        self.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea)
        self.checker: Optional[chatcheck.Checker] = None
        self.found: dict = {}
        self.ignored: set = set()
        self.quiet: set = set()     # (codice, colonna) ignorati in tutto il file
        self.common: dict = {}      # (codice, colonna) -> righe, se il problema riguarda piu' di meta' del file
        self.touched = 0            # righe con problemi, comprese quelle riassunte in una voce sola
        self.checked = np.zeros(0, dtype=np.int64)
        self.stale = False
        self._quiet = False
        self._visited = False       # vero dopo che un problema e' stato mostrato nella griglia
        self.tab, self.copies = audit.Table(), None
        self.tally, self.present = audit.Tally(), []
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(8, 6, 8, 8)
        self.tiles = Tiles()
        self.summary = QLabel()
        self.summary.setTextFormat(Qt.TextFormat.PlainText)
        self.summary.setWordWrap(True)
        head = QHBoxLayout()
        head.setSpacing(16)
        head.addWidget(self.tiles)
        head.addWidget(self.summary, 1)
        lay.addLayout(head)
        self.b_fix = QPushButton(tr("Correggi…"))
        body = QHBoxLayout()
        self.kinds = QTableWidget(0, 3)         # un controllo per riga: sceglierlo filtra l'elenco dei problemi
        self.kinds.setHorizontalHeaderLabels([tr("Controllo"), tr("Trovati"), tr("Rimasti")])
        self.kinds.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.kinds.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.kinds.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.kinds.setShowGrid(False)
        self.kinds.setTabKeyNavigation(False)
        self.kinds.setAccessibleName(tr("Controllo"))
        self.kinds.verticalHeader().hide()
        self.kinds.verticalHeader().setDefaultSectionSize(self.fontMetrics().height() + 6)
        self.kinds.horizontalHeader().setHighlightSections(False)
        self.kinds.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.kinds.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.kinds.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # larghezze calcolate dai testi: lo stile di Windows 11 chiede meno spazio di quello che usa e taglia «non eseguito»
        bold = QFont(self.font())
        bold.setBold(True)
        bold = QFontMetrics(bold)
        wide = [max(map(bold.horizontalAdvance, texts)) + 28 for texts in (
            [tr("Controllo"), tr("Tutti i problemi"), *map(kind_label, audit.KINDS)],
            [tr("Trovati"), tr("non eseguito"), fmt_int(9_999_999)], [tr("Rimasti"), fmt_int(9_999_999)])]
        self.kinds.setColumnWidth(1, wide[1])
        self.kinds.setColumnWidth(2, wide[2])
        bar = self.kinds.verticalScrollBar().sizeHint().width()
        self.kinds.setFixedWidth(sum(wide) + bar + 2 * self.kinds.frameWidth())
        body.addWidget(self.kinds)
        side = QVBoxLayout()
        body.addLayout(side, 1)
        lay.addLayout(body, 1)
        self.help = HelpBox(self.b_fix)         # che cosa non va nel problema scelto e come si risolve
        side.addWidget(self.help)
        self.table = QTableView()
        self.model = IssueModel(self)
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(self.fontMetrics().height() + 8)
        hh = self.table.horizontalHeader()
        hh.setStretchLastSection(True)
        hh.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        kinds = max(self.fontMetrics().horizontalAdvance(kind_label(k)) for k in chatcheck.KINDS) + 24
        for i, w in enumerate((80, 130, 90, max(180, kinds))):
            self.table.setColumnWidth(i, max(w, hh.sectionSizeHint(i) + 12))
        side.addWidget(self.table, 1)
        self.setWidget(box)
        self.kinds.currentCellChanged.connect(lambda *_: self._quiet or self.refresh())
        self.table.selectionModel().currentRowChanged.connect(self._moved)
        self.table.clicked.connect(lambda _: self._go())        # anche se la riga era gia' quella corrente
        self.table.doubleClicked.connect(lambda _: self._emit(self.fix))
        self.b_fix.clicked.connect(lambda: self._emit(self.fix))
        sc = QShortcut(QKeySequence("Return"), self.table)
        sc.setContext(Qt.ShortcutContext.WidgetShortcut)
        sc.activated.connect(lambda: self._emit(self.fix))
        self.refresh()

    # ---- contenuto
    def clear(self):
        """Un altro documento: si ricomincia da capo, conteggi compresi."""
        self.checker, self.found, self.ignored, self.quiet, self.stale = None, {}, set(), set(), False
        self.tab, self.copies, self.tally, self.present = audit.Table(), None, audit.Tally(), []
        self.checked = np.zeros(0, dtype=np.int64)
        self.refresh()

    def set_result(self, checker, found: dict, tab: audit.Table, keep: bool = False):
        """keep: il controllo serve al report e non deve cambiare cio' che si sta guardando."""
        self.checker, self.found, self.tab = checker, found, tab
        self.copies = audit.Copies(tab.copies, audit.reader(checker.store, tab.without),
                                   self.copies, set(checker.store.rows.tolist()))
        self.checked = checker.store.rows.copy()
        if keep:
            self.refresh()
            return
        self.ignored, self.quiet = set(), set()
        self._quiet = True
        self.kinds.setCurrentCell(0, 0)
        self._quiet = False
        self.table.setCurrentIndex(QModelIndex())
        self.refresh()
        self._visited = False
        if self.model.items:            # il primo e' gia' scelto: «Correggi…» si puo' premere subito
            self._quiet = True
            self._select(0)
            self._quiet = False

    def on_change(self, change: core.Change):
        """Dopo ogni modifica, Annulla compreso: ricontrolla le righe toccate."""
        if self.checker is None:
            return
        st, keys = self.checker.store, {*self.checker.keys, LINE}
        rows = {r for r, k in change.cells() if k in keys} if hasattr(change, "cells") else set()
        if change.structural:
            new = st.rows[~np.isin(st.rows, self.checked)]
            if len(new) <= AUTO_NEW_ROWS:
                rows.update(int(r) for r in new)
                self.checked = np.concatenate([self.checked, new])
        rows = sorted(rows)
        if rows:
            for r in rows:
                for k in keys:
                    self.found.pop((r, k), None)
            present = np.asarray(rows, dtype=np.int64)
            present = present[np.isin(present, st.rows)]
            self.found.update(self.checker.run(present))
        touched = {r for r, _ in change.cells()} if hasattr(change, "cells") else set()
        if touched and self.copies.was:
            here = np.asarray(sorted(touched), dtype=np.int64)
            self.copies.touch([int(x) for x in here[np.isin(here, st.rows)]])
        if rows or touched or change.structural:
            self.refresh()

    def visible_issues(self) -> list:
        """Problemi ancora presenti, nell'ordine delle righe del file. Quelli comuni a quasi tutto il file compaiono una volta."""
        self.common, self.touched, self.present = {}, 0, []
        if self.checker is None:
            return []
        st = self.checker.store
        copies = self.copies.now(set(st.rows.tolist())) if self.copies.was else {}
        found = {**self.found, **audit.copy_issues(copies, self._number())}
        cells = [c for c in found if c[1] == LINE or st.col(c[1]) is not None]
        if not cells:
            return []
        pos = st.data_positions([r for r, _ in cells])
        order = sorted((int(p), st.col_index(c[1]), c) for p, c in zip(pos, cells) if p >= 0)
        issues = self.present = [i for _, _, c in order for i in found[c]]
        self.common = chatcheck.common_issues(issues, len(st.rows))
        out, shown, touched = [], set(), set()
        for i in issues:
            k = i.code, i.col_key
            if k in self.quiet or i.ident() in self.ignored:
                continue
            touched.add(i.row_id)
            if k in self.common:
                if k in shown:
                    continue
                shown.add(k)
            out.append(i)
        self.touched = len(touched)
        return out

    def _number(self):
        """Il numero di riga che si vede adesso nella griglia senza filtri."""
        rows = self.checker.store.rows
        where = np.zeros(self.checker.store.next_row_id, dtype=np.int64)
        where[rows] = np.arange(1, len(rows) + 1)
        return lambda r: int(where[r])

    def outcomes(self) -> list:
        """Che fine ha fatto ogni problema visto da quando il file e' aperto."""
        st = self.checker.store
        names = {c.key: c.name for c in st.columns}
        self.tally.see(self.present, names)
        self.tally.drop_columns(names)
        return self.tally.outcomes(self.present, lambda ident, code: ident in self.ignored or (code, ident[1]) in self.quiet,
                                   set(st.rows.tolist()))

    def skipped(self) -> dict:
        c = self.checker
        return audit.not_run(bool(c.chats), bool(c.dims), bool(c.reference))

    def kind(self) -> Optional[str]:
        """Il controllo scelto; None = tutti."""
        it = self.kinds.item(self.kinds.currentRow(), 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def same_note(self, issue: Optional[Issue]) -> str:
        n = self.common.get((issue.code, issue.col_key)) if issue else None
        return tr("Succede in {0} righe su {1}: forse il file è fatto così apposta. Compare una volta sola; «Ignora» vale per "
                  "tutte.", fmt_int(n), fmt_int(len(self.checker.store.rows))) if n else ""

    def refresh(self):
        """Ricostruisce l'elenco senza spostare la griglia; resta selezionato lo stesso problema o quello che segue."""
        old, at = self.current(), self.table.currentIndex().row()
        issues = self.visible_issues()
        st = self.checker.store if self.checker else None
        self.stale = bool(st) and (any(st.col(k) is None for k in self.checker.keys)
                                   or not np.isin(st.rows, self.checked).all())
        self._fill_kinds()
        kind = self.kind()
        items = [i for i in issues if kind is None or i.kind == kind]
        rows = {}
        if items:
            view = np.full(st.next_row_id, -1, dtype=np.int64)
            view[st.view] = np.arange(len(st.view))
            rows = {i.row_id: int(view[i.row_id]) for i in items if view[i.row_id] >= 0}
        self._quiet = True
        self.model.set(items, rows, {LINE: tr("(riga intera)"), **{c.key: c.name for c in st.columns}} if st else {},
                       {i.row_id: tr("Riga {0} del file originale", fmt_int(st.source.number(i.row_id))) for i in items
                        if i.row_id < st.n_base} if st and st.source and st.source.gaps else None)
        if old is not None and items:
            same = next((n for n, i in enumerate(items) if i.ident() == old.ident()), min(at, len(items) - 1))
            self._select(same)
        self._quiet = False
        self._describe(issues)
        self._sync()

    def _fill_kinds(self):
        now, top = self.kind(), self.kinds.verticalScrollBar().value()
        self._quiet = True
        count, rows = None, []
        if self.checker:
            count, skipped = audit.totals(self.outcomes()), self.skipped()
            rows = [(None, tr("Tutti i problemi"), fmt_int(count[""][0]), fmt_int(count[""][4]), True, "")]
            for k in audit.KINDS:
                n = count[k]
                if k in skipped and not n[0]:
                    rows.append((k, kind_label(k), tr("non eseguito"), "", False, skipped[k]))
                else:
                    rows.append((k, kind_label(k), fmt_int(n[0]), fmt_int(n[4]), n[0] > 0, ""))
            rows.append(("empty_cells", tr("Celle vuote"), fmt_int(sum(n for _, n in self.tab.empty)), "", False,
                         "\n".join([tr("Da sapere: non sono contate come problemi."),
                                    *(f"{n}: {fmt_int(c)}" for n, c in self.tab.empty[:20])])))
        self.tiles.show_counts(count[""] if count else None)
        self.kinds.setRowCount(len(rows))
        faint = self.palette().color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
        for r, (k, *texts, strong, tip) in enumerate(rows):
            for c, text in enumerate(texts):
                it = QTableWidgetItem(text)
                it.setData(Qt.ItemDataRole.UserRole, k)
                it.setToolTip(tip)
                if c:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if not strong:
                    it.setForeground(faint)
                if r == 0:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                self.kinds.setItem(r, c, it)
        if rows:
            self.kinds.setCurrentCell(next((r for r, x in enumerate(rows) if x[0] == now), 0), 0)
        self.kinds.verticalScrollBar().setValue(top)
        self._quiet = False

    def _describe(self, issues: list):
        if self.checker is None:
            self.summary.setText(tr("Nessun controllo eseguito."))
            return
        text = tr("Righe con problemi: {0} su {1}.", fmt_int(self.touched), fmt_int(len(self.checker.store.rows))) if issues \
            else tr("Nessun problema trovato dai controlli.")
        if self.checker.reference:
            text += " " + tr("Confronto con «{0}».", self.checker.reference.name)
        if self.stale:
            text += " " + tr("I dati sono cambiati: premi «Controlla tutto».")
        self.summary.setText(text)

    # ---- selezione
    def current(self) -> Optional[Issue]:
        r = self.table.currentIndex().row()
        return self.model.items[r] if 0 <= r < len(self.model.items) else None

    def _select(self, row: int):
        idx = self.model.index(row, 0)
        self.table.selectionModel().setCurrentIndex(idx, QItemSelectionModel.SelectionFlag.ClearAndSelect
                                                    | QItemSelectionModel.SelectionFlag.Rows)
        self.table.scrollTo(idx)

    def step(self, delta: int):
        """Problema successivo o precedente."""
        n = len(self.model.items)
        if not n:
            return
        r = self.table.currentIndex().row() if self._visited else -1
        new = (0 if delta > 0 else n - 1) if r < 0 else min(max(r + delta, 0), n - 1)
        if new == self.table.currentIndex().row():
            self._go()
        else:
            self._select(new)

    def _moved(self, *_):
        self._sync()
        if not self._quiet:
            self._go()

    def _go(self):
        self._visited = True
        self._emit(self.goTo)

    def _emit(self, signal):
        it = self.current()
        if it is not None:
            signal.emit(it)

    def ignore(self):
        it = self.current()
        if it is not None:
            if (it.code, it.col_key) in self.common:
                self.quiet.add((it.code, it.col_key))
            else:
                self.ignored.add(it.ident())
            self.refresh()
            self._go()

    def why_not(self) -> dict:
        """Per ogni comando il motivo per cui non si puo' usare adesso; vuoto se si puo'."""
        it, st = self.current(), self.checker.store if self.checker else None
        if st is None:
            return dict.fromkeys(("fix", "ignore", "delete", "step", "check", "compare"),
                                 tr("Prima premi «{0}» nella scheda Controlli.", icons.name("audit")))
        choose = "" if it else tr("Prima scegli un problema nell'elenco in basso.")
        edit = choose or (tr("Il file è in sola lettura: usa «Modifica una copia».") if st.read_only else "")
        why = {"overlap": tr("La conversazione è anche nell'altro file: si può eliminare la riga."),
               "duplicate": tr("La riga è uguale a un'altra: si può eliminare.")}.get(it.kind, "") if it else ""
        return {"fix": edit or why,
                "ignore": choose, "delete": edit, "check": "",
                "step": "" if self.model.items else tr("Nessun problema nell'elenco."),
                "compare": "" if self.checker.chats else tr("Nel file non ci sono conversazioni da confrontare.")}

    def _sync(self):
        why, it = self.why_not(), self.current()
        self.help.show_issue(it, self.same_note(it))
        self.b_fix.setEnabled(not why["fix"])
        self.b_fix.setToolTip(why["fix"])
        self.synced.emit()


# ------------------------------------------------------------------ correzione

class ConversationDialog(QDialog):
    """Modifica una conversazione un messaggio alla volta. parse(testo JSON) valida e converte il risultato."""

    def __init__(self, parent, title: str, value: list, original: Optional[str], index: int, find: str, parse,
                 problem: str = "", issue: Optional[Issue] = None, column: str = ""):
        super().__init__(parent)
        self.msgs, self.original, self.parse = copy.deepcopy(value), original, parse
        self.result_arr, self.at, self._loading = None, -1, False
        self.setWindowTitle(title)
        self.resize(920, 600)
        lay = QVBoxLayout(self)
        if problem and issue is None:
            p = QLabel(problem)
            p.setTextFormat(Qt.TextFormat.PlainText)
            p.setWordWrap(True)
            f = p.font()
            f.setBold(True)
            p.setFont(f)
            lay.addWidget(p)
        self.issue, self.column, self.b_propose = issue, column, None
        if issue is not None:
            plan = guide.propose(self.msgs, column, issue.code, issue.detail, issue.find, issue.message)
            if plan:
                self.b_propose = QPushButton(tr("Togli la correzione proposta"))
                self.b_propose.setAutoDefault(False)
                self.b_propose.clicked.connect(self.drop_proposal)
                self.propose_note = QLabel(f"<b>{html.escape(plan.label)}</b>: " + html.escape(
                    tr("la correzione è già qui sotto. Controllala e premi OK. Con Annulla non cambia niente.")))
                self.propose_note.setTextFormat(Qt.TextFormat.RichText)
                self.propose_note.setWordWrap(True)
                self._before, self.msgs, index, find = (self.msgs, index), plan.value, plan.index, ""
            self.help = HelpBox(inside=True)
            self.help.show_issue(issue)
            lay.addWidget(self.help)
            if plan:
                row = QHBoxLayout()
                row.addWidget(self.propose_note, 1)
                row.addWidget(self.b_propose)
                lay.addLayout(row)
        split = QSplitter()
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        ll.addWidget(self.list, 1)
        self.b_add, self.b_del = QPushButton(tr("Aggiungi sotto")), QPushButton(tr("Elimina messaggio"))
        self.b_up, self.b_down = QPushButton(tr("Sposta su")), QPushButton(tr("Sposta giù"))
        for pair in ((self.b_add, self.b_del), (self.b_up, self.b_down)):
            row = QHBoxLayout()
            for b in pair:
                b.setAutoDefault(False)
                row.addWidget(b)
            ll.addLayout(row)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.addWidget(QLabel(tr("Ruolo:")))
        self.role = QComboBox()
        self.role.setEditable(True)
        self.role.setMinimumWidth(180)
        used = [m[k] for m in self.msgs for k in message_keys(m)[:1] if isinstance(m.get(k), str)]
        usual = ["system", "human", "gpt", "function_call", "observation"] if message_keys(self.msgs[0])[0] == "from" \
            else ["system", "user", "assistant", "tool"]
        self.role.addItems(usual + sorted(set(used) - set(usual)))
        top.addWidget(self.role)
        top.addStretch(1)
        rl.addLayout(top)
        self.text = QPlainTextEdit()
        rl.addWidget(self.text, 3)
        rl.addWidget(QLabel(tr("Altri campi del messaggio (JSON):")))
        self.rest = QPlainTextEdit()
        rl.addWidget(self.rest, 1)
        split.addWidget(right)
        split.setSizes([300, 620])
        lay.addWidget(split, 1)
        self.err = QLabel()
        self.err.setTextFormat(Qt.TextFormat.PlainText)
        self.err.setWordWrap(True)
        self.err.setStyleSheet("color: #ff8a80" if self.palette().window().color().lightness() < 128 else "color: #c62828")
        lay.addWidget(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setToolTip(tr("Ctrl+Invio"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        for keys in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(keys), self, activated=self.accept)
        self.list.currentRowChanged.connect(self._moved)
        self.b_add.clicked.connect(self.add)
        self.b_del.clicked.connect(self.remove)
        self.b_up.clicked.connect(lambda: self.move_by(-1))
        self.b_down.clicked.connect(lambda: self.move_by(1))
        self._fill(min(max(index, 0), len(self.msgs) - 1))
        for box in (self.text, self.rest):
            if find and box.find(find):
                break
        self.text.setFocus()

    def _label(self, i: int) -> str:
        rk, ck = message_keys(self.msgs[i])
        c = self.msgs[i].get(ck)
        c = c if isinstance(c, str) else "" if c is None else json.dumps(c, ensure_ascii=False)
        return f"{i + 1}. {self.msgs[i].get(rk)}: {' '.join(c[:200].split())[:60]}"

    def _fill(self, at: int):
        self._loading = True
        self.list.clear()
        self.list.addItems([self._label(i) for i in range(len(self.msgs))])
        self.list.setCurrentRow(at)
        self._loading = False
        self._load(at)

    def _load(self, i: int):
        self.at, m = i, self.msgs[i]
        rk, ck = message_keys(m)
        content = m.get(ck)
        plain = content is None or isinstance(content, str)
        self.role.setCurrentText(m[rk] if isinstance(m.get(rk), str) else "")
        load_text(self.text, content if plain else "")
        self.text.setEnabled(plain)
        self.text.setPlaceholderText("" if plain else tr("Contenuto in più parti: si modifica qui sotto come JSON."))
        rest = {k: v for k, v in m.items() if v is not None and k != rk and (k != ck or not plain)}
        self._rest_shown = json_text(rest) if rest else ""
        load_text(self.rest, self._rest_shown)
        self.b_del.setEnabled(len(self.msgs) > 1)
        self.b_up.setEnabled(i > 0)
        self.b_down.setEnabled(i < len(self.msgs) - 1)

    def store_current(self) -> bool:
        """Riporta nella conversazione il messaggio mostrato; falso, con il motivo, se non e' valido."""
        m = self.msgs[self.at]
        rk, ck = message_keys(m)
        old = m.get(ck)
        rest = {k: v for k, v in m.items() if v is not None and k != rk and (k != ck or not (old is None or isinstance(old, str)))}
        if is_changed(self.rest):
            try:
                rest = json.loads(exact_text(self.rest, self._rest_shown).strip() or "{}")
                if not isinstance(rest, dict):
                    raise ValueError(tr("serve un oggetto JSON, per esempio {0}", '{"name": "…"}'))
            except (ValueError, RecursionError) as e:
                self.err.setText(tr("JSON non valido: {0}", core.json_error(e)))
                return False
        role = self.role.currentText().strip()
        if not role:
            self.err.setText(tr("Scegli il ruolo del messaggio."))
            return False
        self.err.clear()
        new = {}
        for k, v in m.items():          # stesso ordine dei campi; quelli NULL restano NULL
            if k == rk:
                new[k] = role
            elif k in rest:
                new[k] = rest[k]
            elif k == ck and self.text.isEnabled():
                new[k] = exact_text(self.text, old) if is_changed(self.text) else old
            elif v is None or k == ck:
                new[k] = None
        new.update((k, v) for k, v in rest.items() if k not in new)
        new.setdefault(rk, role)
        new.setdefault(ck, exact_text(self.text, None) if self.text.isEnabled() else None)
        self.msgs[self.at] = new
        return True

    def _moved(self, row: int):
        if self._loading or row < 0 or row == self.at:
            return
        if not self.store_current():
            self._loading = True
            self.list.setCurrentRow(self.at)
            self._loading = False
            return
        self.list.item(self.at).setText(self._label(self.at))
        self._load(row)

    def drop_proposal(self):
        """Torna alla conversazione com'era, per correggerla a mano."""
        self.msgs, at = self._before
        self.err.clear()
        self.b_propose.setEnabled(False)
        self.propose_note.setText(html.escape(tr("Correzione tolta: la conversazione è di nuovo com'era. Correggila qui sotto.")))
        self._fill(min(max(at, 0), len(self.msgs) - 1))
        self.text.setFocus()

    def add(self):
        if not self.store_current():
            return
        m = self.msgs[self.at]
        rk, ck = message_keys(m)
        names = {"user": "assistant", "human": "gpt", "assistant": "user", "gpt": "human", "tool": "assistant",
                 "observation": "gpt", "system": "human" if rk == "from" else "user"}
        self.msgs.insert(self.at + 1, {rk: names.get(m[rk], "user"), ck: ""})
        self._fill(self.at + 1)
        self.text.setFocus()

    def remove(self):
        if len(self.msgs) > 1:
            del self.msgs[self.at]
            self._fill(min(self.at, len(self.msgs) - 1))

    def move_by(self, delta: int):
        to = self.at + delta
        if 0 <= to < len(self.msgs) and self.store_current():
            self.msgs.insert(to, self.msgs.pop(self.at))
            self._fill(to)

    def accept(self):
        if not self.store_current():
            return
        try:
            self.result_arr = self.parse(dump_like(self.msgs, self.original))
        except core.ParseError as e:
            self.err.setText(str(e))
            return
        super().accept()


class LineDialog(QDialog):
    """Corregge una riga JSONL che non si legge. check(testo) solleva EditorError se non va ancora bene."""

    def __init__(self, parent, title: str, text: str, issue: Optional[Issue], check):
        super().__init__(parent)
        self.check, self.original, self.result_text = check, text, None
        self.setWindowTitle(title)
        self.resize(820, 460)
        lay = QVBoxLayout(self)
        if issue is not None:
            self.help = HelpBox(inside=True)
            self.help.show_issue(issue)
            lay.addWidget(self.help)
        self.edit = QPlainTextEdit()
        self.edit.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        load_text(self.edit, text)
        lay.addWidget(self.edit, 1)
        self.err = QLabel()
        self.err.setTextFormat(Qt.TextFormat.PlainText)
        self.err.setWordWrap(True)
        self.err.setStyleSheet("color: #ff8a80" if is_dark() else "color: #c62828")
        lay.addWidget(self.err)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.button(QDialogButtonBox.StandardButton.Ok).setToolTip(tr("Ctrl+Invio"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        for keys in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(keys), self, activated=self.accept)
        self._show_error()
        self.edit.setFocus()

    def _show_error(self) -> Optional[str]:
        """Dice che cosa non va e porta il cursore in quel punto."""
        text = exact_text(self.edit, self.original)
        try:
            self.check(text)
        except core.EditorError as e:
            self.err.setText(str(e))
            at = getattr(e.__context__, "pos", None)
            if at is not None:
                at += len(text) - len(text.lstrip())
                cur = self.edit.textCursor()        # Qt conta in unita' UTF-16
                cur.setPosition(min(len(text[:at].encode("utf-16-le", "surrogatepass")) // 2, self.edit.document().characterCount() - 1))
                self.edit.setTextCursor(cur)
                self.edit.centerCursor()
            return None
        return text

    def accept(self):
        self.result_text = self._show_error()
        if self.result_text is not None:
            super().accept()


# ------------------------------------------------------------------ guida

class GuideDialog(QDialog):
    """Tutti i problemi possibili, con spiegazione ed esempio."""

    def __init__(self, parent, code: Optional[str] = None):
        super().__init__(parent)
        self.setWindowTitle(tr("Guida ai problemi"))
        self.resize(900, 560)
        lay = QVBoxLayout(self)
        split = QSplitter()
        self.list, self.body = QListWidget(), QTextBrowser()
        self.codes = list(guide.TEXTS)
        self.list.addItems([guide.explain(c)[0] for c in self.codes])
        split.addWidget(self.list)
        split.addWidget(self.body)
        width = self.list.sizeHintForColumn(0) + self.list.verticalScrollBar().sizeHint().width() + 12
        self.list.setMinimumWidth(width)
        split.setSizes([width, max(900 - width, 400)])
        lay.addWidget(split, 1)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.list.currentRowChanged.connect(lambda r: self.body.setHtml(guide.full_html(self.codes[r])))
        self.list.setCurrentRow(self.codes.index(code) if code in self.codes else 0)
