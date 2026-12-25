"""Barra a schede: le stesse funzioni dei menu, come pulsanti con il nome scritto."""
from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QButtonGroup, QFrame, QLayout, QMenu, QSizePolicy, QToolButton, QVBoxLayout, QWidget)


class FlowLayout(QLayout):
    """Mette gli elementi in fila e va a capo quando la finestra e' stretta: nessun pulsante resta nascosto."""

    def __init__(self, parent, gap: int = 2):
        super().__init__(parent)
        self.setContentsMargins(4, 2, 4, 2)
        self._items, self._gap = [], gap

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._place(QRect(0, 0, width, 0), False)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._place(rect, True)

    def minimumSize(self):
        m = self.contentsMargins()
        w = max((i.minimumSize().width() for i in self._items), default=0)
        h = max((i.minimumSize().height() for i in self._items), default=0)
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    sizeHint = minimumSize

    def _place(self, rect: QRect, move: bool) -> int:
        m = self.contentsMargins()
        left, right = rect.x() + m.left(), rect.right() - m.right()
        lines, line, x = [], [], left
        for it in self._items:
            w = it.sizeHint().width()
            if line and x + w - 1 > right:
                lines.append(line)
                line, x = [], left
            line.append((it, x))
            x += w + self._gap
        if line:
            lines.append(line)
        y = rect.y() + m.top()
        for line in lines:
            h = max(it.sizeHint().height() for it, _ in line)
            if move:
                for it, x in line:
                    it.setGeometry(QRect(QPoint(x, y), QSize(it.sizeHint().width(), h)))
            y += h + self._gap
        return y - (self._gap if lines else 0) + m.bottom() - rect.y()


class Ribbon(QWidget):
    """quick: azioni sempre visibili; tabs: (codice, titolo, voci), le stesse voci dei menu. None = separatore."""

    def __init__(self, parent, quick: list, tabs: list):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.top = QWidget()
        FlowLayout(self.top)
        lay.addWidget(self.top)
        for a in quick:
            self._button(self.top, a)
        self._line(self.top)
        self.tabs, self.pages, self.current = {}, {}, None
        self.group = QButtonGroup(self)
        for code, title, entries in tabs:
            t = QToolButton()
            t.setText(title.replace("&", ""))
            t.setCheckable(True)
            t.setAutoRaise(True)
            f = t.font()
            f.setBold(True)
            t.setFont(f)
            t.clicked.connect(lambda _=False, c=code: self.show_tab(c))
            self.group.addButton(t)
            self.top.layout().addWidget(t)
            page = QWidget()
            FlowLayout(page)
            for e in entries:
                if e is None:
                    self._line(page)
                elif isinstance(e, QMenu) or e.isVisible():
                    self._button(page, e)
            page.hide()
            lay.addWidget(page)
            self.tabs[code], self.pages[code] = t, page

    @staticmethod
    def _button(page: QWidget, what):
        b = QToolButton()
        b.setAutoRaise(True)
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        if isinstance(what, QMenu):
            b.setText(what.title().replace("&", ""))
            b.setMenu(what)
            b.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        else:
            b.setDefaultAction(what)
        page.layout().addWidget(b)

    @staticmethod
    def _line(page: QWidget):
        f = QFrame()
        f.setFrameShape(QFrame.Shape.VLine)
        f.setFrameShadow(QFrame.Shadow.Sunken)
        page.layout().addWidget(f)

    def show_tab(self, code: str):
        if code not in self.pages:
            code = next(iter(self.pages))
        self.current = code
        self.tabs[code].setChecked(True)
        for c, page in self.pages.items():
            page.setVisible(c == code)
        self._fit()

    def actions_shown(self) -> set:
        """Tutte le azioni e i menu che hanno un pulsante, anche nelle schede non aperte."""
        buttons = self.findChildren(QToolButton)
        return {b.defaultAction() for b in buttons if b.defaultAction()} | {b.menu() for b in buttons if b.menu()}

    def _fit(self):
        if self.current is None:
            return
        w = self.width()
        h = sum(p.layout().heightForWidth(w) for p in (self.top, self.pages[self.current]))
        if h != self.height():
            self.setFixedHeight(h)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()
