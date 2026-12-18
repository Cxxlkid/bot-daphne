"""Onglet « Récap » (étape G4 de docs/INTERFACE.md §3.3).

Le récap écrit par le bot (logs/recap.txt, réécrit chaque minute pendant la
session, et une copie datée recap_AAAAMMJJ_HHMM.txt à chaque arrêt), un
bouton « Copier » pour l'envoyer, l'accès au dossier des captures et au
journal complet, et ce que le bot a appris (mini-jeu, résurrection), en
phrases simples. Rien n'est écrit ici : on lit seulement.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)

from app.bot.calibration import OFFSETS_MS, Calibration
from app.bot.revive_learn import LATENCIES_MS, ReviveLearner
from app.gui import icons
from app.gui.i18n import tr
from app.gui.widgets import GoldSeparator

DATED = re.compile(r"^recap_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})\.txt$")
REFRESH_MS = 5000


def recap_files(log_dir: Path) -> list[tuple[str, Path]]:
    """(libellé, fichier) : recap.txt d'abord, puis les copies datées, la
    plus récente en premier."""
    out: list[tuple[str, Path]] = []
    if (log_dir / "recap.txt").exists():
        out.append((tr("recap_last"), log_dir / "recap.txt"))
    dated = []
    for p in log_dir.glob("recap_*.txt"):
        m = DATED.match(p.name)
        if m:
            y, mo, d, h, mi = m.groups()
            dated.append((p.name, tr("recap_dated", d=f"{d}/{mo}/{y}", h=f"{h}:{mi}"), p))
    for _, label, p in sorted(dated, reverse=True):
        out.append((label, p))
    return out


def latest_log(log_dir: Path) -> Path | None:
    logs = sorted(log_dir.glob("bot_*.log"))
    return logs[-1] if logs else None


def learned_lines(calib: Calibration, revive: ReviveLearner) -> list[str]:
    """Ce que le bot a appris, en deux phrases."""
    lines = []
    n = sum(sum(calib.counts(off)) for off in OFFSETS_MS)     # 30 dernières par décalage
    state = tr("learn_disarm_ok" if calib.mastered() else "learn_disarm_wip")
    lines.append(tr("learn_disarm", state=state, n=n))
    ok = ko = 0
    for lat in LATENCIES_MS:
        a, b = revive.counts(lat)
        ok, ko = ok + a, ko + b
    lines.append(tr("learn_revive", ok=ok, n=ok + ko, lat=revive.choose_latency())
                 if ok + ko else tr("learn_revive_none"))
    return lines


class RecapTab(QWidget):
    def __init__(self, log_dir: Path, open_path: Callable[[Path], None] | None = None,
                 calibration: Callable[[], Calibration] = Calibration,
                 revive: Callable[[], ReviveLearner] = ReviveLearner):
        super().__init__()
        self.log_dir = log_dir
        self.open_path = open_path or (lambda p: os.startfile(p))  # noqa: S606
        self.make_calibration = calibration
        self.make_revive = revive
        self._shown: tuple[Path, float] | None = None     # fichier affiché et sa date

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        pic = QLabel()
        pic.setObjectName("cardIcon")
        pic.setPixmap(icons.pixmap("recap", "title", 20))
        head.addWidget(pic)
        title = QLabel(tr("recap_title"))
        title.setObjectName("sectionTitle")
        head.addWidget(title)
        head.addSpacing(10)
        self.choice = QComboBox()
        self.choice.setMinimumWidth(280)
        self.choice.currentIndexChanged.connect(lambda _: self.show_selected(force=True))
        head.addWidget(self.choice)
        head.addStretch(1)
        self.btn_copy = QPushButton(tr("btn_copy"))
        self.btn_copy.setObjectName("primary")
        self.btn_copy.setIcon(icons.qicon("recap", "primary_text"))
        self.btn_copy.clicked.connect(self.copy)
        head.addWidget(self.btn_copy)
        lay.addLayout(head)
        lay.addWidget(GoldSeparator())

        self.text = QPlainTextEdit()
        self.text.setObjectName("recapText")
        self.text.setReadOnly(True)
        mono = QFont("Consolas")
        mono.setPointSizeF(9.5)
        self.text.setFont(mono)
        lay.addWidget(self.text, 1)

        bar = QHBoxLayout()
        self.status = QLabel(tr("recap_hint"))
        self.status.setObjectName("muted")
        bar.addWidget(self.status, 1)
        self.btn_captures = QPushButton(tr("btn_captures"))
        self.btn_captures.setIcon(icons.qicon("camera", "text"))
        self.btn_captures.clicked.connect(self.open_captures)
        self.btn_log = QPushButton(tr("btn_log"))
        self.btn_log.setIcon(icons.qicon("recap", "text"))
        self.btn_log.clicked.connect(self.open_log)
        for b in (self.btn_copy, self.btn_captures, self.btn_log):
            b.setCursor(Qt.PointingHandCursor)
        bar.addWidget(self.btn_captures)
        bar.addWidget(self.btn_log)
        lay.addLayout(bar)

        learned = QFrame()
        learned.setObjectName("card")
        box = QVBoxLayout(learned)
        box.setContentsMargins(14, 10, 14, 10)
        box.setSpacing(4)
        h = QHBoxLayout()
        h.setSpacing(8)
        pic = QLabel()
        pic.setObjectName("cardIcon")
        pic.setPixmap(icons.pixmap("disarm", "title", 18))
        h.addWidget(pic)
        t = QLabel(tr("learned_title"))
        t.setObjectName("panelTitle")
        h.addWidget(t)
        h.addStretch(1)
        box.addLayout(h)
        self.learned = QLabel()
        self.learned.setObjectName("panelSub")
        self.learned.setWordWrap(True)
        box.addWidget(self.learned)
        lay.addWidget(learned)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.refresh()

    # ----------------------------------------------------------------- lecture
    def refresh(self) -> None:
        """Liste des récaps, texte affiché (relu s'il a changé), apprentissage."""
        files = recap_files(self.log_dir)
        current = self.choice.currentData()
        paths = [str(p) for _, p in files]
        if paths != [self.choice.itemData(i) for i in range(self.choice.count())]:
            self.choice.blockSignals(True)
            self.choice.clear()
            for label, p in files:
                self.choice.addItem(label, str(p))
            if current in paths:
                self.choice.setCurrentIndex(paths.index(current))
            self.choice.blockSignals(False)
        self.choice.setEnabled(bool(files))
        self.btn_copy.setEnabled(bool(files))
        self.btn_log.setEnabled(latest_log(self.log_dir) is not None)
        self.show_selected()
        try:
            self.learned.setText("\n".join(learned_lines(self.make_calibration(),
                                                         self.make_revive())))
        except Exception:  # noqa: BLE001 — fichier d'apprentissage abîmé : on n'affiche rien
            self.learned.setText("")

    def show_selected(self, force: bool = False) -> None:
        data = self.choice.currentData()
        if not data:
            self._shown = None
            self.text.setPlainText(tr("recap_none"))
            return
        path = Path(data)
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return
        if not force and self._shown == (path, mtime):
            return
        self._shown = (path, mtime)
        bar = self.text.verticalScrollBar()
        pos = bar.value()
        self.text.setPlainText(path.read_text(encoding="utf-8", errors="replace"))
        bar.setValue(pos)

    # ----------------------------------------------------------------- actions
    def copy(self) -> None:
        if self._shown is None:
            return
        QGuiApplication.clipboard().setText(self.text.toPlainText())
        self.status.setText(tr("copied"))
        QTimer.singleShot(4000, lambda: self.status.setText(tr("recap_hint")))

    def open_captures(self) -> None:
        folder = self.log_dir / "incidents"
        folder.mkdir(parents=True, exist_ok=True)
        self.open_path(folder)

    def open_log(self) -> None:
        log = latest_log(self.log_dir)
        if log is not None:
            self.open_path(log)

    def showEvent(self, e):  # noqa: N802
        self.refresh()
        self.timer.start(REFRESH_MS)
        super().showEvent(e)

    def hideEvent(self, e):  # noqa: N802
        self.timer.stop()
        super().hideEvent(e)
