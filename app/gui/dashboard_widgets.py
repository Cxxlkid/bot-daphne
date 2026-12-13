"""Composants dessinés du tableau de bord (V2 et suivantes de INTERFACE §11).

`FlameRow` : les 3 flammes de résurrection. Une flamme prête est pleine
(ambre, cœur clair, halo fixe). Une flamme en recharge est un contour gris
qui se remplit de bas en haut à mesure qu'elle revient, avec son heure de
retour et le temps restant. Pas d'animation (choix de l'utilisateur).
"""
from __future__ import annotations

import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from app.gui import icons, themes
from app.gui.i18n import tr

FLAMES_TOTAL = 3


def C(key: str) -> QColor:
    return QColor(themes.palette()[key])


def remaining(s: float) -> str:
    """Temps restant lisible : « 1 h 12 », « 23 min », « < 1 min »."""
    m = int(max(0, s) // 60)
    if m < 1:
        return "< 1 min"
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


class FlameRow(QWidget):
    CELL = QSize(78, 92)
    FLAME = 40                       # hauteur de la flamme (px)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.back: list[float] = []          # heures de retour (time.time)
        self.recharge_s = 3 * 3600.0
        self.now = time.time()
        self.setFixedSize(FLAMES_TOTAL * self.CELL.width(), self.CELL.height())
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def set_state(self, back: list[float], recharge_h: float, now: float | None = None) -> None:
        self.now = time.time() if now is None else now
        self.back = sorted(t for t in back if t > self.now)[:FLAMES_TOTAL]
        self.recharge_s = max(1.0, recharge_h * 3600)
        self.update()

    def cells(self) -> list[float | None]:
        """Pour chaque flamme, de gauche à droite : None si prête, sinon
        l'heure de retour (les prêtes d'abord, puis la plus proche du retour)."""
        lit = FLAMES_TOTAL - len(self.back)
        return [None] * lit + list(self.back)

    def progress(self, back: float) -> float:
        """Part de la recharge déjà faite (0 → 1)."""
        return min(1.0, max(0.0, 1 - (back - self.now) / self.recharge_s))

    # ------------------------------------------------------------------ dessin
    def paintEvent(self, _):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i, back in enumerate(self.cells()):
            x = i * self.CELL.width()
            self._flame(p, QPointF(x + self.CELL.width() / 2, 4), back)
            self._caption(p, QRectF(x, self.FLAME + 12, self.CELL.width(), 36), back)
        p.end()

    def _flame(self, p: QPainter, top: QPointF, back: float | None) -> None:
        outer, inner = icons.flame_paths()
        k = self.FLAME / 24
        p.save()
        p.translate(top.x() - 12 * k, top.y())
        p.scale(k, k)
        if back is None:
            halo = QRadialGradient(QPointF(12, 15), 13)
            glow = C("accent")
            glow.setAlpha(70)
            halo.setColorAt(0, glow)
            glow.setAlpha(0)
            halo.setColorAt(1, glow)
            p.setPen(Qt.NoPen)
            p.setBrush(halo)
            p.drawEllipse(QPointF(12, 15), 13, 13)
            body = QLinearGradient(QPointF(12, 2), QPointF(12, 21))
            body.setColorAt(0, C("value"))
            body.setColorAt(0.55, C("accent"))
            body.setColorAt(1, C("slider_from"))
            p.setBrush(body)
            p.setPen(QPen(C("title"), 0.7))
            p.drawPath(outer)
            core = QColor(C("value"))
            core.setAlpha(230)
            p.setBrush(core)
            p.setPen(Qt.NoPen)
            p.drawPath(inner)
        else:
            level = self.progress(back)
            if level > 0:
                fill = C("accent")
                fill.setAlpha(90)
                p.save()
                p.setClipPath(outer)
                top_y = 21.3 - level * (21.3 - 2.5)
                p.fillRect(QRectF(0, top_y, 24, 24), fill)
                p.restore()
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(C("help"), 1.1, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(outer)
            p.drawPath(inner)
        p.restore()

    def _caption(self, p: QPainter, r: QRectF, back: float | None) -> None:
        body = themes.palette()["body_font"]
        small = QFont(body)
        small.setPointSizeF(8.5)
        if back is None:
            p.setFont(small)
            p.setPen(C("muted"))
            p.drawText(r, Qt.AlignHCenter | Qt.AlignTop, tr("flame_ready"))
            return
        h = time.strftime("%H:%M", time.localtime(back))
        p.setFont(small)
        p.setPen(C("muted"))
        p.drawText(r, Qt.AlignHCenter | Qt.AlignTop, tr("flame_back_at", h=h))
        strong = QFont(body)
        strong.setPointSizeF(9)
        strong.setBold(True)
        p.setFont(strong)
        p.setPen(C("text"))
        p.drawText(r.adjusted(0, 16, 0, 0), Qt.AlignHCenter | Qt.AlignTop,
                   remaining(back - self.now))
