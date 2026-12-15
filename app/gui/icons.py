"""Icônes de l'interface, dessinées en code au trait fin (comme les
pictogrammes du jeu), dans les couleurs du thème. Aucune image à livrer,
aucune image du jeu.

Chaque icône est dessinée sur une grille de 24 × 24, puis mise à l'échelle.
`pixmap(nom, couleur, taille)` donne l'image ; `qicon(...)` un QIcon avec
une couleur par état (onglet choisi, bouton grisé). Les couleurs sont des
clés du thème (« title », « accent »…) ou des couleurs « #rrggbb ».
"""
from __future__ import annotations

import math
import re
from typing import Callable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QGuiApplication, QIcon, QPainter, QPainterPath, QPen,
                           QPixmap, QPolygonF)

from app.gui import themes

Draw = Callable[[QPainter], None]
ICONS: dict[str, Draw] = {}
_cache: dict[tuple, QPixmap] = {}


def _icon(name: str):
    def deco(fn: Draw) -> Draw:
        ICONS[name] = fn
        return fn
    return deco


def _P(*pts: float) -> QPolygonF:
    return QPolygonF([QPointF(pts[i], pts[i + 1]) for i in range(0, len(pts), 2)])


def _dot(p: QPainter, x: float, y: float, r: float) -> None:
    """Petit point plein (œil, trou de serrure…) dans la couleur du trait."""
    brush = p.brush()
    p.setBrush(p.pen().color())
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(brush)


def _fill(p: QPainter, poly: QPolygonF) -> None:
    brush = p.brush()
    p.setBrush(p.pen().color())
    p.drawPolygon(poly)
    p.setBrush(brush)


# ------------------------------------------------------------------ onglets
@_icon("dashboard")
def _compass(p):
    p.drawEllipse(QPointF(12, 12), 9, 9)
    p.drawPolygon(_P(12, 5.5, 14.2, 12, 12, 18.5, 9.8, 12))
    _fill(p, _P(12, 5.5, 14.2, 12, 9.8, 12))
    for a in (0, 90, 180, 270):
        x, y = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.drawLine(QPointF(12 + 9 * x, 12 + 9 * y), QPointF(12 + 10.8 * x, 12 + 10.8 * y))


@_icon("settings")
def _gear(p):
    pts = []
    for k in range(8):
        a = k * 45
        for da, r in ((-14, 6.8), (-8, 9.3), (8, 9.3), (14, 6.8)):
            t = math.radians(a + da)
            pts += [12 + r * math.cos(t), 12 + r * math.sin(t)]
    p.drawPolygon(_P(*pts))
    p.drawEllipse(QPointF(12, 12), 2.8, 2.8)


@_icon("recap")
def _scroll(p):
    p.drawLine(QPointF(7, 5), QPointF(7, 19))
    p.drawLine(QPointF(17, 5), QPointF(17, 19))
    for y in (5, 19):
        p.drawLine(QPointF(5, y), QPointF(19, y))
        p.drawEllipse(QPointF(4.6, y), 1.4, 1.4)
        p.drawEllipse(QPointF(19.4, y), 1.4, 1.4)
    for y, x2 in ((9.5, 14.5), (12.5, 14.5), (15.5, 12.5)):
        p.drawLine(QPointF(9.5, y), QPointF(x2, y))


@_icon("check")
def _loupe(p):
    p.drawEllipse(QPointF(10.5, 10.5), 6.2, 6.2)
    p.drawLine(QPointF(15.2, 15.2), QPointF(20.5, 20.5))
    p.drawArc(QRectF(6.8, 6.8, 7.4, 7.4), 100 * 16, 70 * 16)


# ---------------------------------------------------------------- compteurs
@_icon("runs")
def _loop(p):
    # Cercle parcouru dans le sens des aiguilles d'une montre, ouvert en haut
    # à gauche ; la pointe (à 150°) avance vers l'ouverture.
    head = 150
    p.drawArc(QRectF(5, 5, 14, 14), (head + 6) * 16, 310 * 16)
    a = math.radians(head)
    dx, dy = math.sin(a), math.cos(a)          # sens horaire, y de l'écran vers le bas
    nx, ny = -dy, dx
    base = QPointF(12 + 7 * math.cos(a), 12 - 7 * math.sin(a))
    tip = QPointF(base.x() + 4 * dx, base.y() + 4 * dy)
    _fill(p, _P(tip.x(), tip.y(), base.x() + 2.6 * nx, base.y() + 2.6 * ny,
                base.x() - 2.6 * nx, base.y() - 2.6 * ny))


@_icon("battles")
def _swords(p):
    for sx in (1, -1):                         # deux épées en croix, symétriques
        def X(x):
            return 12 + sx * (x - 12)
        p.drawLine(QPointF(X(3.5), 3.5), QPointF(X(15.5), 15.5))      # lame
        p.drawLine(QPointF(X(13.4), 17.6), QPointF(X(17.6), 13.4))    # garde
        p.drawLine(QPointF(X(15.5), 15.5), QPointF(X(18.6), 18.6))    # poignée
        _dot(p, X(19.6), 19.6, 1.1)                                   # pommeau


@_icon("chests")
def _chest(p):
    p.drawRect(QRectF(4, 10, 16, 9.5))
    lid = QPainterPath(QPointF(4, 10))
    lid.lineTo(4, 8)
    lid.quadTo(4, 5, 7, 5)
    lid.lineTo(17, 5)
    lid.quadTo(20, 5, 20, 8)
    lid.lineTo(20, 10)
    p.drawPath(lid)
    p.drawLine(QPointF(8, 5.2), QPointF(8, 19.5))
    p.drawLine(QPointF(16, 5.2), QPointF(16, 19.5))
    p.drawRect(QRectF(10.6, 9, 2.8, 3.6))


@_icon("disarm")
def _lock(p):
    p.drawArc(QRectF(8, 4, 8, 10), 0, 180 * 16)
    p.drawLine(QPointF(8, 9), QPointF(8, 11))
    p.drawLine(QPointF(16, 9), QPointF(16, 11))
    p.drawRoundedRect(QRectF(5.5, 11, 13, 9.5), 1.5, 1.5)
    _dot(p, 12, 14.6, 1.2)
    p.drawLine(QPointF(12, 15.2), QPointF(12, 17.8))


@_icon("traps")
def _spikes(p):
    p.drawPolyline(_P(3.5, 17, 5.6, 10, 7.7, 17, 9.8, 10, 12, 17, 14.2, 10, 16.3, 17,
                      18.4, 10, 20.5, 17))
    p.drawLine(QPointF(2.5, 19.5), QPointF(21.5, 19.5))


@_icon("revives")
def _ankh(p):
    p.drawEllipse(QRectF(8.6, 2.8, 6.8, 8.4))
    p.drawLine(QPointF(12, 11.2), QPointF(12, 21))
    p.drawLine(QPointF(6.5, 13.4), QPointF(17.5, 13.4))


@_icon("poison")
def _drop(p):
    d = QPainterPath(QPointF(12, 3))
    d.cubicTo(15, 8, 18, 11, 18, 14.5)
    d.cubicTo(18, 18, 15.3, 20.8, 12, 20.8)
    d.cubicTo(8.7, 20.8, 6, 18, 6, 14.5)
    d.cubicTo(6, 11, 9, 8, 12, 3)
    p.drawPath(d)
    p.drawEllipse(QPointF(10.2, 15.6), 1.5, 1.5)
    _dot(p, 13.6, 12.6, 0.9)


@_icon("defeats")
def _skull(p):
    s = QPainterPath(QPointF(8.2, 19.5))
    s.lineTo(8.2, 16.2)
    s.cubicTo(5.6, 14.6, 5, 12.2, 5, 10)
    s.cubicTo(5, 6, 8, 3, 12, 3)
    s.cubicTo(16, 3, 19, 6, 19, 10)
    s.cubicTo(19, 12.2, 18.4, 14.6, 15.8, 16.2)
    s.lineTo(15.8, 19.5)
    s.closeSubpath()
    p.drawPath(s)
    _dot(p, 9.4, 10.2, 1.7)
    _dot(p, 14.6, 10.2, 1.7)
    p.drawPolygon(_P(12, 12.6, 11, 14.4, 13, 14.4))
    p.drawLine(QPointF(10.8, 17), QPointF(10.8, 19.5))
    p.drawLine(QPointF(13.2, 17), QPointF(13.2, 19.5))


# ------------------------------------------------------- flammes, cœur, clé
def flame_paths() -> tuple[QPainterPath, QPainterPath]:
    """Flamme (contour, cœur de la flamme) sur la grille 24 × 24 : sert à
    l'icône et aux grandes flammes du tableau de bord."""
    f = QPainterPath(QPointF(12, 2.5))
    f.cubicTo(13, 7, 18.5, 9, 18.5, 14.5)
    f.cubicTo(18.5, 18.6, 15.6, 21.3, 12, 21.3)
    f.cubicTo(8.4, 21.3, 5.5, 18.6, 5.5, 14.8)
    f.cubicTo(5.5, 11.8, 7.4, 10.2, 8.8, 8.2)
    f.cubicTo(9.2, 10.2, 10.2, 11.4, 11.5, 11.6)
    f.cubicTo(10.8, 8.6, 11.2, 5.4, 12, 2.5)
    f.closeSubpath()
    g = QPainterPath(QPointF(12, 13))
    g.cubicTo(13.8, 15, 14.8, 16.4, 14.8, 17.8)
    g.cubicTo(14.8, 19.3, 13.5, 20.2, 12, 20.2)
    g.cubicTo(10.5, 20.2, 9.2, 19.3, 9.2, 17.8)
    g.cubicTo(9.2, 16.2, 10.6, 15, 12, 13)
    g.closeSubpath()
    return f, g


@_icon("flame")
def _flame(p):
    for path in flame_paths():
        p.drawPath(path)


@_icon("heart")
def _heart(p):
    h = QPainterPath(QPointF(12, 20.2))
    h.cubicTo(5.2, 15.4, 3, 11.4, 3, 8.6)
    h.cubicTo(3, 5.6, 5.4, 4, 7.6, 4)
    h.cubicTo(9.6, 4, 11, 5.1, 12, 7)
    h.cubicTo(13, 5.1, 14.4, 4, 16.4, 4)
    h.cubicTo(18.6, 4, 21, 5.6, 21, 8.6)
    h.cubicTo(21, 11.4, 18.8, 15.4, 12, 20.2)
    p.drawPath(h)


@_icon("key")
def _key(p):
    p.drawEllipse(QPointF(7, 12), 4, 4)
    _dot(p, 7, 12, 1.1)
    p.drawLine(QPointF(11, 12), QPointF(21, 12))
    p.drawLine(QPointF(17.2, 12), QPointF(17.2, 15.2))
    p.drawLine(QPointF(20.2, 12), QPointF(20.2, 14.6))


# ---------------------------------------------------- sections des réglages
@_icon("stairs")
def _stairs(p):
    p.drawPolyline(_P(3, 6.5, 8, 6.5, 8, 10.8, 12.8, 10.8, 12.8, 15, 17.6, 15, 17.6, 19.2,
                      21, 19.2))
    p.drawLine(QPointF(3, 6.5), QPointF(3, 20))
    p.drawLine(QPointF(3, 20), QPointF(21, 20))


@_icon("hourglass")
def _hourglass(p):
    p.drawLine(QPointF(5.5, 3), QPointF(18.5, 3))
    p.drawLine(QPointF(5.5, 21), QPointF(18.5, 21))
    p.drawPolyline(_P(7, 3, 7, 6.5, 11, 12, 7, 17.5, 7, 21))
    p.drawPolyline(_P(17, 3, 17, 6.5, 13, 12, 17, 17.5, 17, 21))
    _fill(p, _P(9, 20.2, 15, 20.2, 12, 16.6))


@_icon("keyboard")
def _keycap(p):
    p.drawRoundedRect(QRectF(3.5, 5, 17, 14), 3, 3)
    p.drawRoundedRect(QRectF(6, 7, 12, 8.6), 2, 2)


@_icon("monitor")
def _monitor(p):
    p.drawRoundedRect(QRectF(3, 4, 18, 12), 1.5, 1.5)
    p.drawLine(QPointF(12, 16), QPointF(12, 19.5))
    p.drawLine(QPointF(8, 20), QPointF(16, 20))


@_icon("sliders")
def _sliders(p):
    for y, knob in ((6, 15), (12, 9), (18, 16)):
        p.drawLine(QPointF(4, y), QPointF(knob - 2.2, y))
        p.drawEllipse(QPointF(knob, y), 2.2, 2.2)
        p.drawLine(QPointF(knob + 2.2, y), QPointF(20, y))


# ------------------------------------------------- boutons et événements
@_icon("play")
def _play(p):
    p.drawPolygon(_P(8, 5, 19, 12, 8, 19))


@_icon("pause")
def _pause(p):
    p.drawRoundedRect(QRectF(7, 5, 3.4, 14), 1, 1)
    p.drawRoundedRect(QRectF(13.6, 5, 3.4, 14), 1, 1)


@_icon("stop")
def _stop(p):
    p.drawRoundedRect(QRectF(6, 6, 12, 12), 2, 2)


@_icon("warning")
def _warning(p):
    p.drawPolygon(_P(12, 3.2, 21.5, 20, 2.5, 20))
    p.drawLine(QPointF(12, 9.2), QPointF(12, 14.2))
    _dot(p, 12, 17, 1)


@_icon("tick")
def _tick(p):
    p.drawPolyline(_P(4.5, 12.5, 9.8, 17.8, 19.5, 6.5))


@_icon("cross")
def _cross(p):
    p.drawLine(QPointF(6, 6), QPointF(18, 18))
    p.drawLine(QPointF(18, 6), QPointF(6, 18))


@_icon("window")
def _window(p):
    p.drawRoundedRect(QRectF(3, 5, 18, 14), 1.5, 1.5)
    p.drawLine(QPointF(3, 9), QPointF(21, 9))
    _dot(p, 5.6, 7, 0.7)
    _dot(p, 7.8, 7, 0.7)


@_icon("camera")
def _camera(p):
    p.drawRoundedRect(QRectF(3, 7, 18, 12.5), 2, 2)
    p.drawPolyline(_P(8, 7, 9.5, 4.5, 14.5, 4.5, 16, 7))
    p.drawEllipse(QPointF(12, 13.2), 3.4, 3.4)


# ---------------------------------------------------------------- rendu
def color_of(color: str | None) -> str:
    """Clé du thème (« title ») ou couleur directe (« #e3952b »)."""
    if not color:
        return themes.palette()["title"]
    return color if color.startswith("#") else themes.palette()[color]


def _dpr() -> float:
    screen = QGuiApplication.primaryScreen() if QGuiApplication.instance() else None
    return max(1.0, screen.devicePixelRatio()) if screen else 1.0


def pixmap(name: str, color: str | None = None, size: int = 18, weight: float = 1.5) -> QPixmap:
    """Icône `name` dans la couleur voulue, `size` pixels logiques de côté."""
    col = color_of(color)
    dpr = _dpr()
    key = (name, col, size, weight, dpr)
    if key in _cache:
        return _cache[key]
    pm = QPixmap(round(size * dpr), round(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24, size / 24)
    # Trait un peu plus épais en tout petit, pour rester lisible.
    w = weight * max(1.0, 18 / size) ** 0.5
    p.setPen(QPen(QColor(col), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    ICONS[name](p)
    p.end()
    _cache[key] = pm
    return pm


def qicon(name: str, color: str | None = None, size: int = 18, on: str | None = None,
          disabled: str = "help") -> QIcon:
    """QIcon : `color` au repos, `on` quand l'élément est choisi (onglet
    courant), `disabled` quand il est grisé."""
    icon = QIcon()
    icon.addPixmap(pixmap(name, color, size), QIcon.Normal, QIcon.Off)
    icon.addPixmap(pixmap(name, on or color, size), QIcon.Normal, QIcon.On)
    icon.addPixmap(pixmap(name, on or color, size), QIcon.Selected, QIcon.On)
    for state in (QIcon.Off, QIcon.On):
        icon.addPixmap(pixmap(name, disabled, size), QIcon.Disabled, state)
    return icon


# Icône de chaque événement du tableau de bord (premier motif qui correspond).
EVENT_ICONS: list[tuple[re.Pattern, str]] = [(re.compile(m, re.I), n) for m, n in (
    (r"^(Tour|Run) \d+", "runs"),
    (r"^Pause", "pause"),
    (r"^Reprise|^Resum", "play"),
    (r"^Arr[êe]t|^Stop", "stop"),
    (r"^Erreur|^Error", "warning"),
    (r"^D[ÉE]FAITE|^Defeat", "defeats"),
    (r"^Attente|^Fin de l'attente", "hourglass"),
    (r"flamme|flame", "flame"),
    (r"^Rise again|^R[ée]surrection|^Compagnon mort", "revives"),
    (r"poison", "poison"),
    (r"^Mini-jeu", "disarm"),
    (r"ouvreur", "key"),
    (r"premier plan|recouvert|Windows refuse", "window"),
    (r"^Bot lanc|^D[ée]part", "play"),
)]


def event_icon(text: str) -> str:
    for pattern, name in EVENT_ICONS:
        if pattern.search(text):
            return name
    return "dashboard"
