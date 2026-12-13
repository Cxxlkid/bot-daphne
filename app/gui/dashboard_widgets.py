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


class PartyGrid(QWidget):
    """Le groupe en direct, disposé comme dans le jeu (cases 1-2-3 en haut,
    4-5-6 en bas). Pour chaque case, ce que le bot sait : cœur des ouvreurs
    (estimé avec la remontée, « ~ » si la lecture date), rang d'ouvreur
    (losange), ouvreur refusé (jusqu'à quelle heure), poison (violet).
    Le bot ne sait pas quel compagnon est mort : rien n'est grisé pour ça."""

    CARD = QSize(104, 70)
    GAP = 8
    OLD_READ_S = 120             # au-delà, le cœur affiché est une estimation

    def __init__(self, parent=None):
        super().__init__(parent)
        self.party: dict[int, dict] = {}
        self.openers: list[int] = []
        self.min_heart = 0
        self.setFixedSize(3 * self.CARD.width() + 2 * self.GAP + 2,
                          2 * self.CARD.height() + self.GAP + 2)

    def set_state(self, party: dict, openers: list[int], min_heart: int) -> None:
        self.party = {int(k): v for k, v in (party or {}).items()}
        self.openers = list(openers)
        self.min_heart = min_heart
        self.update()

    def rect_of(self, slot: int) -> QRectF:
        i = slot - 1
        return QRectF(1 + (i % 3) * (self.CARD.width() + self.GAP),
                      1 + (i // 3) * (self.CARD.height() + self.GAP),
                      self.CARD.width(), self.CARD.height())

    def heart_text(self, slot: int) -> str | None:
        d = self.party.get(slot, {})
        if "heart" not in d:
            return "—" if slot in self.openers else None
        old = d.get("heart_age", 0) > self.OLD_READ_S and d["heart"] != d.get("heart_read")
        return ("~" if old else "") + str(d["heart"])

    def caption(self, slot: int) -> tuple[str, str] | None:
        """(texte, couleur) en bas de la carte : poison, refus, perso principal."""
        d = self.party.get(slot, {})
        if d.get("poisoned"):
            return tr("slot_poisoned"), "poison"
        if d.get("refused_until"):
            h = time.strftime("%H:%M", time.localtime(d["refused_until"]))
            return tr("slot_refused", h=h), "muted"
        if slot == 2:
            return tr("slot_main"), "help"
        return None

    def paintEvent(self, _):  # noqa: N802
        from app.gui.widgets import diamond, serif
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for slot in range(1, 7):
            r = self.rect_of(slot)
            d = self.party.get(slot, {})
            poisoned = bool(d.get("poisoned"))
            opener = slot in self.openers
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            top = C("card_hi") if opener else C("card")
            if poisoned:
                tint = C("poison")
                tint.setAlpha(45)
                top = QColor(top)
                g.setColorAt(0, top)
                g.setColorAt(1, C("panel"))
                p.setBrush(g)
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(r, 4, 4)
                p.setBrush(tint)
            else:
                g.setColorAt(0, top)
                g.setColorAt(1, C("panel"))
                p.setBrush(g)
            border = C("poison") if poisoned else (C("line_hi") if opener else C("line"))
            p.setPen(QPen(border, 1.4 if poisoned else 1))
            p.drawRoundedRect(r, 4, 4)

            # Ligne du haut : « Case n », goutte de poison, losange d'ouvreur.
            p.setPen(C("text") if opener else C("muted"))
            p.setFont(serif(9, opener))
            p.drawText(r.adjusted(8, 4, 0, 0), Qt.AlignLeft | Qt.AlignTop, tr("slot_card", n=slot))
            right = r.right() - 13
            if opener:
                refused = bool(d.get("refused_until"))
                diamond(p, right, r.top() + 12, 8.5, C("muted").name() if refused
                        else themes.palette()["accent"], str(self.openers.index(slot) + 1))
                right -= 22
            if poisoned:
                p.drawPixmap(int(right - 8), int(r.top() + 4), icons.pixmap("poison", "poison", 16))

            # Milieu : cœur.
            text = self.heart_text(slot)
            if text is not None:
                value = d.get("heart")
                low = value is not None and self.min_heart > 0 and value < self.min_heart
                col = "error" if low else ("value" if value is not None else "help")
                font = serif(14, True)
                p.setFont(font)
                w = p.fontMetrics().horizontalAdvance(text)
                x0 = r.center().x() - (w + 18) / 2
                p.drawPixmap(int(x0), int(r.top() + 27), icons.pixmap("heart", col, 15))
                p.setPen(C(col))
                p.drawText(QRectF(x0 + 19, r.top() + 22, w + 4, 24), Qt.AlignLeft | Qt.AlignVCenter,
                           text)

            # Bas : poison, refus ou perso principal.
            cap = self.caption(slot)
            if cap:
                f = QFont(themes.palette()["body_font"])
                f.setPointSizeF(7.5)
                p.setFont(f)
                p.setPen(C(cap[1]))
                p.drawText(r.adjusted(4, 0, -4, -4), Qt.AlignHCenter | Qt.AlignBottom, cap[0])
        p.end()
