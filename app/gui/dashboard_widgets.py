"""Composants du tableau de bord (V2 et suivantes de INTERFACE §11).

`FlameRow` : les 3 flammes de résurrection. Une flamme prête est pleine
(ambre, cœur clair, halo fixe). Une flamme en recharge est un contour gris
qui se remplit de bas en haut à mesure qu'elle revient, avec son heure de
retour et le temps restant. Pas d'animation (choix de l'utilisateur).
"""
from __future__ import annotations

import time

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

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
    CELL = QSize(72, 92)
    FLAME = 40                       # hauteur de la flamme (px)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.back: list[float] = []          # heures de retour (time.time)
        self.recharge_s = 3 * 3600.0
        self.now = time.time()
        self.total = FLAMES_TOTAL
        self.setFixedSize(FLAMES_TOTAL * self.CELL.width(), self.CELL.height())
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def set_state(self, back: list[float], recharge_h: float, now: float | None = None,
                  total: int = FLAMES_TOTAL) -> None:
        if total != self.total:
            self.total = total
            self.setFixedSize(total * self.CELL.width(), self.CELL.height())
        self.now = time.time() if now is None else now
        self.back = sorted(t for t in back if t > self.now)[:self.total]
        self.recharge_s = max(1.0, recharge_h * 3600)
        self.update()

    def cells(self) -> list[float | None]:
        """Pour chaque flamme, de gauche à droite : None si prête, sinon
        l'heure de retour (les prêtes d'abord, puis la plus proche du retour)."""
        lit = self.total - len(self.back)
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


class AlertBanner(QFrame):
    """Bandeau rouge sombre en haut du tableau de bord (comme les bandeaux
    « Trait » du jeu), seulement pour une pause que le bot a décidée seul
    ou un arrêt sur erreur : raison, heure, capture en miniature (clic pour
    l'ouvrir), bouton Reprendre (pause) ou Masquer (erreur)."""

    resume = Signal()
    hide_requested = Signal()
    open_capture = Signal(str)
    THUMB = QSize(168, 95)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("alert")
        self.kind: str | None = None          # "pause" ou "error"
        self.capture = ""
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(14)
        self.icon = QLabel()
        self.icon.setObjectName("alertIcon")
        self.icon.setPixmap(icons.pixmap("warning", "error", 30))
        self.icon.setAlignment(Qt.AlignTop)
        row.addWidget(self.icon)
        text = QVBoxLayout()
        text.setSpacing(3)
        self.title = QLabel()
        self.title.setObjectName("alertTitle")
        self.reason = QLabel()
        self.reason.setObjectName("alertReason")
        self.reason.setWordWrap(True)
        self.when = QLabel()
        self.when.setObjectName("alertWhen")
        for w in (self.title, self.reason, self.when):
            text.addWidget(w)
        text.addStretch(1)
        self.button = QPushButton()
        self.button.setObjectName("primary")
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.setIconSize(QSize(16, 16))
        self.button.clicked.connect(self._button)
        buttons = QHBoxLayout()
        buttons.addWidget(self.button)
        buttons.addStretch(1)
        text.addLayout(buttons)
        row.addLayout(text, 1)
        self.thumb = QLabel()
        self.thumb.setObjectName("alertThumb")
        self.thumb.setFixedSize(self.THUMB)
        self.thumb.setAlignment(Qt.AlignCenter)
        self.thumb.mousePressEvent = self._thumb_clicked
        row.addWidget(self.thumb, 0, Qt.AlignTop)
        self.hide()

    def show_alert(self, kind: str, reason: str, since: float, resume_key: str = "F8") -> None:
        if kind != self.kind:
            self.capture = ""
            self.set_capture(None)
        self.kind = kind
        self.title.setText(tr("alert_pause" if kind == "pause" else "alert_error"))
        self.reason.setText(reason)
        self.when.setText(tr("alert_since", h=time.strftime("%H:%M:%S", time.localtime(since))))
        if kind == "pause":
            self.button.setText(tr("btn_resume", key=resume_key))
            self.button.setIcon(icons.qicon("play", "primary_text"))
        else:
            self.button.setText(tr("alert_hide"))
            self.button.setIcon(QIcon())
        self.show()

    def clear(self) -> None:
        self.kind = None
        self.capture = ""
        self.hide()

    def set_capture(self, path: str | None) -> None:
        """Miniature de la capture (chemin complet), ou « pas de capture »."""
        pm = QPixmap(path) if path else QPixmap()
        if pm.isNull():
            self.capture = ""
            self.thumb.setPixmap(QPixmap())
            self.thumb.setText(tr("alert_no_capture"))
            self.thumb.setCursor(Qt.ArrowCursor)
            self.thumb.setToolTip("")
            return
        self.capture = path
        self.thumb.setText("")
        self.thumb.setPixmap(pm.scaled(self.THUMB - QSize(4, 4), Qt.KeepAspectRatio,
                                       Qt.SmoothTransformation))
        self.thumb.setCursor(Qt.PointingHandCursor)
        self.thumb.setToolTip(tr("alert_open"))

    def _thumb_clicked(self, _event) -> None:
        if self.capture:
            self.open_capture.emit(self.capture)

    def _button(self) -> None:
        if self.kind == "pause":
            self.resume.emit()
        else:
            self.hide_requested.emit()


# ------------------------------------------------------------------ rythme
RATE_WINDOW_S = 20 * 60      # coffres / h : sur les 20 dernières minutes
RATE_MIN_S = 5 * 60          # pas de taux avant 5 min de recul


def chest_rates(history: list[tuple[float, int]]) -> list[tuple[float, float]]:
    """Coffres par heure au fil de la session, sur une fenêtre glissante.
    `history` : (heure, coffres cumulés), dans l'ordre."""
    out: list[tuple[float, float]] = []
    j = 0
    for t, c in history:
        while history[j][0] < t - RATE_WINDOW_S:
            j += 1
        t0, c0 = history[j]
        if t - t0 >= RATE_MIN_S:
            out.append((t, (c - c0) * 3600 / (t - t0)))
    return out


class Sparkline(QWidget):
    """Petite courbe au trait fin (une échelle, jamais deux) : ligne de base,
    ligne de référence pointillée éventuelle, pastille et valeur au bout de
    chaque courbe, infobulle au survol (heure et valeurs)."""

    LABEL_W = 46                 # place à droite pour les valeurs en bout de courbe
    MIN_SPAN_S = 10 * 60

    def __init__(self, title: str, y_max: float | None = None, unit: str = ""):
        super().__init__()
        self.title = title
        self.y_max = y_max       # None : échelle selon les données
        self.unit = unit
        self.series: list[tuple[str, str, list[tuple[float, float]]]] = []
        self.ref: float | None = None
        self.ref_label = ""
        self.hover_x: float | None = None
        self.setMinimumSize(190, 64)
        self.setMouseTracking(True)

    def set_data(self, series, ref: float | None = None, ref_label: str = "") -> None:
        """series : [(étiquette, clé de couleur du thème, [(heure, valeur)])]."""
        self.series = [s for s in series if s[2]]
        self.ref, self.ref_label = ref, ref_label
        self.update()

    def _plot(self) -> QRectF:
        return QRectF(4, 18, max(10, self.width() - 8 - self.LABEL_W), self.height() - 24)

    def _range(self) -> tuple[float, float, float]:
        ts = [t for _, _, pts in self.series for t, _ in pts]
        t1 = max(ts)
        t0 = min(min(ts), t1 - self.MIN_SPAN_S)
        top = self.y_max or max(1.0, 1.15 * max(v for _, _, pts in self.series for _, v in pts))
        return t0, t1, top

    def _xy(self, r: QRectF, t: float, v: float, t0: float, t1: float, top: float) -> QPointF:
        x = r.left() + (t - t0) / max(1.0, t1 - t0) * r.width()
        y = r.bottom() - min(v, top) / top * r.height()
        return QPointF(x, y)

    @staticmethod
    def _fmt(v: float) -> str:
        return f"{v:.0f}"

    def paintEvent(self, _):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        small = QFont(themes.palette()["body_font"])
        small.setPointSizeF(8)
        p.setFont(small)
        p.setPen(C("muted"))
        p.drawText(QRectF(4, 0, self.width(), 16), Qt.AlignLeft | Qt.AlignVCenter, self.title)
        r = self._plot()
        p.setPen(QPen(C("line"), 1))
        p.drawLine(r.bottomLeft(), r.bottomRight())
        if not self.series:
            p.setPen(C("help"))
            p.drawText(r, Qt.AlignCenter, tr("chart_empty"))
            p.end()
            return
        t0, t1, top = self._range()
        if self.ref is not None and 0 < self.ref < top:
            y = self._xy(r, t0, self.ref, t0, t1, top).y()
            p.setPen(QPen(C("help"), 1, Qt.DashLine))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(C("help"))
            p.drawText(QRectF(r.left() + 2, y - 14, 80, 13), Qt.AlignLeft | Qt.AlignBottom,
                       self.ref_label)
        ends = []
        for label, color, pts in self.series:
            path = QPainterPath(self._xy(r, *pts[0], t0, t1, top))
            for t, v in pts[1:]:
                path.lineTo(self._xy(r, t, v, t0, t1, top))
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(C(color), 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawPath(path)
            end = self._xy(r, *pts[-1], t0, t1, top)
            ends.append((end, label, color, pts[-1][1]))
        # Valeurs au bout des courbes (texte en couleur de texte, pastille en
        # couleur de série), écartées si elles se chevauchent.
        ends.sort(key=lambda e: e[0].y())
        last_y = -1e9
        for end, label, color, v in ends:
            p.setPen(QPen(C("card"), 2))
            p.setBrush(C(color))
            p.drawEllipse(end, 4, 4)
            y = max(end.y(), last_y + 13)
            last_y = y
            p.setPen(C("text"))
            text = (f"{label} {self._fmt(v)}" if label else self._fmt(v)) + self.unit
            p.drawText(QRectF(r.right() + 8, y - 7, self.LABEL_W, 14),
                       Qt.AlignLeft | Qt.AlignVCenter, text)
        if self.hover_x is not None and r.left() <= self.hover_x <= r.right():
            p.setPen(QPen(C("line_hi"), 1))
            p.drawLine(QPointF(self.hover_x, r.top()), QPointF(self.hover_x, r.bottom()))
        p.end()

    def values_at(self, x: float) -> tuple[float, list[tuple[str, float]]] | None:
        """Heure et valeurs les plus proches de l'abscisse x (pour l'infobulle)."""
        if not self.series:
            return None
        r = self._plot()
        t0, t1, _ = self._range()
        t = t0 + (x - r.left()) / max(1.0, r.width()) * (t1 - t0)
        vals = []
        for label, _, pts in self.series:
            tp, v = min(pts, key=lambda pv: abs(pv[0] - t))
            vals.append((label, v))
        return t, vals

    def mouseMoveEvent(self, e):  # noqa: N802
        from PySide6.QtWidgets import QToolTip
        found = self.values_at(e.position().x())
        if found is None:
            return
        self.hover_x = e.position().x()
        t, vals = found
        lines = [time.strftime("%H:%M", time.localtime(t))]
        lines += [f"{label} : {self._fmt(v)}{self.unit}" if label else f"{self._fmt(v)}{self.unit}"
                  for label, v in vals]
        QToolTip.showText(e.globalPosition().toPoint(), "\n".join(lines), self)
        self.update()

    def leaveEvent(self, _):  # noqa: N802
        self.hover_x = None
        self.update()


class UpdateBanner(QFrame):
    """Bandeau « nouvelle version » en haut du tableau de bord : version,
    bouton Mettre à jour (télécharge et installe, avec la progression), lien
    vers la page GitHub et Plus tard (masque jusqu'au prochain démarrage).
    Sans zip vérifiable, ou après un échec, il reste la page GitHub."""

    install = Signal()
    cancel = Signal()
    open_page = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("update")
        self.url = ""
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 14, 10)
        row.setSpacing(14)
        icon = QLabel()
        icon.setPixmap(icons.pixmap("flame", "accent", 28))
        icon.setAlignment(Qt.AlignTop)
        icon.setStyleSheet("background: transparent;")
        row.addWidget(icon)
        text = QVBoxLayout()
        text.setSpacing(3)
        self.title = QLabel()
        self.title.setObjectName("updateTitle")
        self.text = QLabel()
        self.text.setObjectName("updateText")
        self.text.setWordWrap(True)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        text.addWidget(self.title)
        text.addWidget(self.text)
        text.addWidget(self.bar)
        buttons = QHBoxLayout()          # sous le texte : un message long reste entier
        text.addLayout(buttons)
        row.addLayout(text, 1)
        self.get = QPushButton(tr("update_get"))
        self.get.setObjectName("primary")
        self.get.clicked.connect(self.install)
        self.page = QPushButton(tr("update_page"))
        self.page.clicked.connect(lambda: self.open_page.emit(self.url))
        self.later = QPushButton(tr("update_later"))
        self.later.clicked.connect(self._later)
        for b in (self.get, self.page, self.later):
            buttons.addWidget(b)
        buttons.addStretch(1)
        self.busy = False
        self.one_click = False
        self.hide()

    def _later(self) -> None:
        if self.busy:
            self.cancel.emit()
        else:
            self.hide()

    def show_version(self, tag: str, url: str, current: str, one_click: bool = True) -> None:
        self.url, self.one_click = url, one_click
        self.title.setText(tr("update_title", v=tag))
        self.text.setText(tr("update_text" if one_click else "update_text_page", c=current))
        self._set_busy(False)
        self.show()

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        self.bar.setVisible(busy)
        self.get.setVisible(self.one_click and not busy)
        self.page.setVisible(not busy)
        self.later.setEnabled(True)
        self.later.setText(tr("update_cancel" if busy else "update_later"))

    def show_progress(self, done: int, total: int) -> None:
        self._set_busy(True)
        self.bar.setRange(0, 1000)
        self.bar.setValue(int(1000 * done / max(1, total)))
        self.text.setText(tr("update_progress", d=f"{done / 1e6:.0f}", t=f"{total / 1e6:.0f}"))

    def show_restarting(self) -> None:
        self._set_busy(True)
        self.bar.setRange(0, 0)
        self.later.setEnabled(False)
        self.text.setText(tr("update_restarting"))

    def show_failed(self, message: str) -> None:
        self._set_busy(False)
        self.text.setText(message)
        self.show()

    def set_running(self, running: bool) -> None:
        """Bot en marche : pas de mise à jour (elle le fermerait)."""
        self.get.setEnabled(not running)
        self.get.setToolTip(tr("update_tip_running") if running else "")
