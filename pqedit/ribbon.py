"""Il menu dell'app: una fila di schede e, sotto, i pulsanti della scheda scelta."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QMenu, QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from . import icons

STYLE = Qt.ToolButtonStyle


class Ribbon(QWidget):
    """quick: azioni sempre visibili, solo icona; tabs: (codice, titolo, voci). None = separatore.

    Ogni azione o menu ha un nome in keys, che indica icona ed etichetta breve in icons."""
    leave = Signal()            # Esc: la tastiera torna alla griglia

    def __init__(self, parent, quick: list, tabs: list, keys: dict):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.keys, self.buttons = keys, []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 2, 4, 2)
        lay.setSpacing(3)
        top = QHBoxLayout()
        top.setSpacing(2)
        lay.addLayout(top)
        for a in quick:
            b = self._button(a)
            b.setToolButtonStyle(STYLE.ToolButtonIconOnly)
            b.setIconSize(QSize(20, 20))
            b.setAccessibleName(a.text().replace("&", ""))
            top.addWidget(b)
        top.addWidget(self._line())
        self.tabs, self.pages, self.current, self._wide = {}, {}, None, {}
        self.group = QButtonGroup(self)
        for code, title, entries in tabs:
            t = QToolButton()
            t.setText(title)                    # la lettera sottolineata funziona con Alt
            t.setCheckable(True)
            t.setAutoRaise(True)
            f = t.font()
            f.setPointSizeF(f.pointSizeF() + 1)
            t.setFont(f)
            t.clicked.connect(lambda _=False, c=code: self.show_tab(c))
            t.installEventFilter(self)
            self.group.addButton(t)
            top.addWidget(t)
            page = QWidget()
            row = QHBoxLayout(page)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(2)
            for e in entries:
                if e is None:
                    row.addWidget(self._line())
                elif isinstance(e, QMenu) or e.isVisible():
                    row.addWidget(self._button(e, page))
            row.addStretch(1)
            page.hide()
            lay.addWidget(page)
            self.tabs[code], self.pages[code] = t, page
        top.addStretch(1)
        self._style_icons()
        self._measure()

    def _button(self, what, page=None):
        b = QToolButton()
        b.setAutoRaise(True)
        if isinstance(what, QMenu):
            b.setMenu(what)
            b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
            b.setToolTip(what.title().replace("&", ""))
        else:
            b.setDefaultAction(what)
        if page is not None:
            b.setProperty("page", True)
            b.setIconSize(QSize(24, 24))
            f = b.font()
            f.setPointSizeF(max(f.pointSizeF() - 0.5, 8))
            b.setFont(f)
            text = icons.label(self.keys[what], b.fontMetrics()).replace("&", "&&")
            b.setAccessibleName(text.replace("\n", " "))
            if isinstance(what, QMenu):
                b.setText(text)
            else:
                what.setIconText(text)
            b.setToolButtonStyle(STYLE.ToolButtonTextUnderIcon)
        b.installEventFilter(self)
        self.buttons.append((b, what))
        return b

    @staticmethod
    def _line():
        f = QFrame()
        f.setFrameShape(QFrame.Shape.VLine)
        f.setFrameShadow(QFrame.Shadow.Sunken)
        return f

    def _style_icons(self):
        """Le icone seguono il tema chiaro o scuro."""
        made = {}
        for b, what in self.buttons:
            key = self.keys[what]
            ic = made.setdefault(key, None) or icons.icon(key, self.palette())
            made[key] = ic
            b.setIcon(ic) if isinstance(what, QMenu) else what.setIcon(ic)

    def _measure(self):
        """Stessa altezza per tutte le schede e larghezza che serve a ognuna con le etichette."""
        big = [b for b, _ in self.buttons if b.property("page")]
        for b in big:
            b.setMinimumHeight(0)
            b.setToolButtonStyle(STYLE.ToolButtonTextUnderIcon)
        height = max(b.sizeHint().height() for b in big)
        for b in big:
            b.setFixedHeight(height)
        for code, page in self.pages.items():
            self._wide[code] = page.layout().sizeHint().width()

    def show_tab(self, code: str):
        if code not in self.pages:
            code = next(iter(self.pages))
        self.current = code
        self.tabs[code].setChecked(True)
        for c, page in self.pages.items():
            page.setVisible(c == code)
        self._fit()

    def _fit(self):
        """Se la finestra e' troppo stretta restano le icone, con il nome nel suggerimento: nessun pulsante sparisce."""
        m = self.layout().contentsMargins()
        for code, page in self.pages.items():
            style = STYLE.ToolButtonTextUnderIcon if self._wide[code] <= self.width() - m.left() - m.right() \
                else STYLE.ToolButtonIconOnly
            for b in page.findChildren(QToolButton):
                b.setToolButtonStyle(style)

    def minimumSizeHint(self):
        small = [sum(max(b.iconSize().width() + 14, 38) for b in p.findChildren(QToolButton)) + 40 for p in self.pages.values()]
        return QSize(max(small + [self.layout().itemAt(0).minimumSize().width() + 8]), super().minimumSizeHint().height())

    def actions_shown(self) -> set:
        """Tutte le azioni e i menu che hanno un pulsante, anche nelle schede non aperte."""
        return {what for _, what in self.buttons}

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.Type.PaletteChange and getattr(self, "buttons", None):
            self._style_icons()

    def eventFilter(self, b, e):
        """Alt+lettera sceglie la scheda, le frecce girano fra schede e pulsanti, Esc torna alla griglia."""
        if e.type() == QEvent.Type.KeyPress:
            if e.key() == Qt.Key.Key_Escape:
                self.leave.emit()
                return True
            if e.key() == Qt.Key.Key_Down and b in self.tabs.values():
                first = next((x for x in self.pages[self.current].findChildren(QToolButton) if x.isEnabled()), None)
                if first:
                    first.setFocus(Qt.FocusReason.TabFocusReason)
                return True
            if e.key() == Qt.Key.Key_Up and b.property("page"):
                self.tabs[self.current].setFocus(Qt.FocusReason.BacktabFocusReason)
                return True
            if e.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right) and b.property("page"):
                row = [x for x in self.pages[self.current].findChildren(QToolButton) if x.isEnabled()]
                step = 1 if e.key() == Qt.Key.Key_Right else -1
                row[(row.index(b) + step) % len(row)].setFocus(Qt.FocusReason.TabFocusReason)
                return True
            if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                b.showMenu() if b.menu() else b.click()
                return True
        return super().eventFilter(b, e)
