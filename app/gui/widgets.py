"""Petits composants de l'interface, dans le style du jeu : cadres sombres à
filet clair, séparateurs dorés qui s'estompent, losanges orange pour les
repères (comme les marqueurs de l'écran « Who will open it? »).

Les couleurs et la police des titres viennent du thème choisi
(app/gui/themes.py), comme celles de theme.qss.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF,
                           QRadialGradient)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

from app.gui import themes
from app.gui.i18n import tr



def C(key: str) -> str:
    """Couleur du thème courant."""
    return themes.palette()[key]


def serif(size: float, bold: bool = False) -> QFont:
    """Police des titres du thème (à empattements, sauf « graphite »)."""
    f = QFont(themes.palette()["title_font"])
    f.setPointSizeF(size)
    f.setBold(bold)
    return f


class GoldSeparator(QWidget):
    """Filet doré qui s'estompe aux deux bouts (sous les titres du jeu)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(9)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def paintEvent(self, _):  # noqa: N802
        p = QPainter(self)
        g = QLinearGradient(0, 0, self.width(), 0)
        c0, c1 = QColor(C("line_hi")), QColor(C("title"))
        c0.setAlpha(0)
        g.setColorAt(0.0, c0)
        g.setColorAt(0.5, c1)
        g.setColorAt(1.0, c0)
        p.setPen(QPen(g, 1))
        y = self.height() // 2
        p.drawLine(0, y, self.width(), y)
        p.end()


def diamond(p: QPainter, cx: float, cy: float, r: float, color: str, text: str = "") -> None:
    """Losange (repère orange du jeu), avec un chiffre éventuel."""
    poly = QPolygonF([QPointF(cx, cy - r), QPointF(cx + r, cy), QPointF(cx, cy + r),
                      QPointF(cx - r, cy)])
    p.setPen(QPen(QColor(C("on_accent")), 1))
    p.setBrush(QColor(color))
    p.drawPolygon(poly)
    if text:
        p.setPen(QColor(C("on_accent")))
        p.setFont(serif(r * 0.75, True))
        p.drawText(QRectF(cx - r, cy - r, 2 * r, 2 * r), Qt.AlignCenter, text)


class Section(QFrame):
    """Cadre d'un groupe de réglages : titre doré, filet, contenu."""

    def __init__(self, title: str, collapsible: bool = False, collapsed: bool = False,
                 icon: str | None = None):
        super().__init__()
        self.setObjectName("section")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 12, 18, 14)
        lay.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        if icon:
            from app.gui import icons
            pic = QLabel()
            pic.setObjectName("sectionIcon")
            pic.setPixmap(icons.pixmap(icon, "title", 20))
            head.addWidget(pic)
        self.title = QLabel(title)
        self.title.setObjectName("sectionTitle")
        head.addWidget(self.title)
        head.addStretch(1)
        self.toggle = None
        if collapsible:
            self.toggle = QToolButton()
            self.toggle.setObjectName("collapse")
            self.toggle.setCheckable(True)
            self.toggle.setChecked(not collapsed)
            self.toggle.setArrowType(Qt.DownArrow if not collapsed else Qt.RightArrow)
            self.toggle.toggled.connect(self._toggled)
            head.addWidget(self.toggle)
        lay.addLayout(head)
        lay.addWidget(GoldSeparator())
        self.body = QWidget()
        self.form = QVBoxLayout(self.body)
        self.form.setContentsMargins(0, 4, 0, 0)
        self.form.setSpacing(10)
        lay.addWidget(self.body)
        if collapsible and collapsed:
            self.body.hide()

    def _toggled(self, open_: bool) -> None:
        self.toggle.setArrowType(Qt.DownArrow if open_ else Qt.RightArrow)
        self.body.setVisible(open_)


class SlotGrid(QWidget):
    """Grille 3 × 2 du groupe, disposée comme dans le jeu (cases 1-2-3 en
    haut, 4-5-6 en bas ; la case 2 est le perso principal). On clique les
    cases dans l'ordre voulu ; un 2e clic retire la case."""

    changed = Signal(list)
    CARD = QSize(112, 58)
    GAP = 8

    def __init__(self, order: list[int] | None = None):
        super().__init__()
        self.order: list[int] = list(order or [])
        self.hover: int | None = None
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        w = 3 * self.CARD.width() + 2 * self.GAP + 2
        h = 2 * self.CARD.height() + self.GAP + 2
        self.setFixedSize(w, h)

    def set_order(self, order: list[int]) -> None:
        self.order = list(order)
        self.update()

    def _rect(self, slot: int) -> QRectF:
        i = slot - 1
        x = 1 + (i % 3) * (self.CARD.width() + self.GAP)
        y = 1 + (i // 3) * (self.CARD.height() + self.GAP)
        return QRectF(x, y, self.CARD.width(), self.CARD.height())

    def slot_at(self, pos) -> int | None:
        for s in range(1, 7):
            if self._rect(s).contains(pos):
                return s
        return None

    def mousePressEvent(self, e):  # noqa: N802
        if not self.isEnabled() or e.button() != Qt.LeftButton:
            return
        s = self.slot_at(e.position())
        if s is None:
            return
        if s in self.order:
            self.order.remove(s)
        else:
            self.order.append(s)
        self.update()
        self.changed.emit(list(self.order))

    def mouseMoveEvent(self, e):  # noqa: N802
        s = self.slot_at(e.position())
        if s != self.hover:
            self.hover = s
            self.update()

    def leaveEvent(self, _):  # noqa: N802
        self.hover = None
        self.update()

    def paintEvent(self, _):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        enabled = self.isEnabled()
        for s in range(1, 7):
            r = self._rect(s)
            chosen = s in self.order
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            top = QColor(C("card_hi") if (chosen or s == self.hover) and enabled
                         else C("card"))
            g.setColorAt(0, top)
            g.setColorAt(1, QColor(C("panel")))
            p.setBrush(g)
            border = C("title") if chosen else (C("line_hi") if s == self.hover
                                                       else C("line"))
            p.setPen(QPen(QColor(border), 1.4 if chosen else 1))
            p.drawRoundedRect(r, 4, 4)
            p.setPen(QColor(C("text") if enabled else C("muted")))
            p.setFont(serif(11, chosen))
            p.drawText(r.adjusted(0, -8, 0, -8), Qt.AlignCenter, tr("slot_card", n=s))
            if s == 2:
                p.setPen(QColor(C("muted")))
                p.setFont(serif(7.5))
                p.drawText(r.adjusted(0, 22, 0, 0), Qt.AlignHCenter | Qt.AlignVCenter,
                           tr("slot_main"))
            if chosen:
                diamond(p, r.right() - 12, r.top() + 12, 9,
                        C("accent") if enabled else C("muted"),
                        str(self.order.index(s) + 1))
        p.end()


class Diamond(QWidget):
    """Petit losange décoratif (repère de titre)."""

    def __init__(self, color: str | None = None, size: int = 10):
        super().__init__()
        self.color = color or C("accent")
        self.setFixedSize(size + 2, size + 2)

    def paintEvent(self, _):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.width() / 2 - 1
        diamond(p, self.width() / 2, self.height() / 2, r, self.color)
        p.end()


class Vignette(QWidget):
    """Léger assombrissement des bords (comme l'écran de sélection du donjon).
    Calque posé au-dessus de son parent, transparent aux clics, qui suit sa
    taille. Purement décoratif."""

    STRENGTH = 110               # opacité aux coins (0-255)

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setFocusPolicy(Qt.NoFocus)
        parent.installEventFilter(self)
        self.setGeometry(parent.rect())
        self.raise_()

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if obj is self.parent() and event.type() in (QEvent.Resize, QEvent.ChildAdded):
            self.setGeometry(self.parent().rect())
            self.raise_()
        return False

    def paintEvent(self, _):  # noqa: N802
        p = QPainter(self)
        w, h = self.width(), self.height()
        # Dégradé elliptique : on étire un dégradé rond à la forme de la fenêtre.
        p.translate(w / 2, h / 2)
        p.scale(w / 2, h / 2)
        g = QRadialGradient(QPointF(0, 0), 1.42)
        dark = QColor(C("bg")).darker(160)
        dark.setAlpha(0)
        g.setColorAt(0.0, dark)
        g.setColorAt(0.62, dark)
        dark.setAlpha(self.STRENGTH)
        g.setColorAt(1.0, dark)
        p.fillRect(QRectF(-1, -1, 2, 2), g)
        p.end()
