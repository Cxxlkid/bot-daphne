"""Onglet « Vérification » (étape G4 de docs/INTERFACE.md §3.4) : le bot
regarde le jeu et affiche l'écran reconnu en direct, sans jamais cliquer.
Premier test sur un autre PC (celui du frère), et base de l'assistant de
calibrage de la phase 6. Impossible pendant que le bot tourne (une seule
capture du jeu à la fois)."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QPushButton, QVBoxLayout, QWidget)

from app.gui import i18n, icons
from app.gui.i18n import tr
from app.gui.watcher import UNKNOWN, Watcher
from app.gui.widgets import GoldSeparator

POLL_MS = 200


def short(s: float) -> str:
    if s < 60:
        text = f"{s:.1f} s"
        return text.replace(".", ",") if i18n.lang() == "fr" else text
    return f"{int(s // 60)} min {int(s % 60):02d}"


class CheckTab(QWidget):
    def __init__(self, title: Callable[[], str], bot_running: Callable[[], bool],
                 make_watcher: Callable[[str], Watcher] = Watcher,
                 open_path: Callable[[Path], None] | None = None):
        super().__init__()
        self.title = title
        self.bot_running = bot_running
        self.make_watcher = make_watcher
        self.open_path = open_path or (lambda p: os.startfile(p))  # noqa: S606
        self.watcher: Watcher | None = None
        self._seen_changes = 0.0

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(8)
        pic = QLabel()
        pic.setObjectName("cardIcon")
        pic.setPixmap(icons.pixmap("check", "title", 20))
        head.addWidget(pic)
        t = QLabel(tr("check_title"))
        t.setObjectName("sectionTitle")
        head.addWidget(t)
        head.addStretch(1)
        self.btn = QPushButton(tr("btn_check_start"))
        self.btn.setObjectName("primary")
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.clicked.connect(self.toggle)
        head.addWidget(self.btn)
        lay.addLayout(head)
        lay.addWidget(GoldSeparator())
        help_ = QLabel(tr("check_help"))
        help_.setObjectName("fieldHelp")
        help_.setWordWrap(True)
        lay.addWidget(help_)

        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(2)
        cap = QLabel(tr("check_seen"))
        cap.setObjectName("cardLabel")
        box.addWidget(cap)
        self.screen = QLabel("—")
        self.screen.setObjectName("checkScreen")
        box.addWidget(self.screen)
        self.detail = QLabel(tr("check_idle"))
        self.detail.setObjectName("panelSub")
        box.addWidget(self.detail)
        self.warning = QLabel()
        self.warning.setObjectName("fieldError")
        self.warning.setWordWrap(True)
        self.warning.hide()
        box.addWidget(self.warning)
        lay.addWidget(card)

        row = QHBoxLayout()
        t = QLabel(tr("check_changes"))
        t.setObjectName("eventsTitle")
        row.addWidget(t)
        row.addStretch(1)
        self.btn_folder = QPushButton(tr("check_folder"))
        self.btn_folder.setIcon(icons.qicon("camera", "text"))
        self.btn_folder.setCursor(Qt.PointingHandCursor)
        self.btn_folder.clicked.connect(self.open_folder)
        self.btn_folder.setEnabled(False)
        row.addWidget(self.btn_folder)
        lay.addLayout(row)
        self.changes = QListWidget()
        self.changes.setIconSize(icons.pixmap("check", "title", 16).size())
        lay.addWidget(self.changes, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)
        self.poll()

    # ---------------------------------------------------------------- actions
    def toggle(self) -> None:
        if self.watcher is not None and self.watcher.running():
            self.watcher.stop()
            return
        if self.bot_running():
            return
        self.changes.clear()
        self._seen_changes = 0.0
        self.warning.hide()
        self.watcher = self.make_watcher(self.title())
        self.watcher.start()
        self.poll()

    def stop(self) -> None:
        if self.watcher is not None:
            self.watcher.stop()

    def open_folder(self) -> None:
        if self.watcher is not None and self.watcher.out_dir.exists():
            self.open_path(self.watcher.out_dir)

    # ------------------------------------------------------------- affichage
    def poll(self) -> None:
        busy = self.bot_running()
        w = self.watcher
        running = w is not None and w.running()
        self.btn.setText(tr("btn_check_stop" if running else "btn_check_start"))
        self.btn.setIcon(icons.qicon("stop" if running else "play", "primary_text"))
        self.btn.setEnabled(running or not busy)
        if w is None:
            self.detail.setText(tr("check_busy") if busy else tr("check_idle"))
            return
        st = w.state()
        if st.screen:
            self.screen.setText(st.screen)
            self.screen.setProperty("unknown", st.screen == UNKNOWN)
            self.screen.style().unpolish(self.screen)
            self.screen.style().polish(self.screen)
        if running:
            parts = [tr("check_for", t=short(time.time() - st.since))]
            if st.frames:
                parts.append(tr("check_frames", n=st.frames, w=st.size[0], h=st.size[1]))
            self.detail.setText("  ·  ".join(parts))
        else:
            self.detail.setText(tr("check_busy") if busy else tr("check_idle"))
        msgs = []
        if st.visible < 0.9:
            msgs.append(tr("check_covered", p=f"{100 * st.visible:.0f}"))
        if st.error:
            msgs.append(tr("check_error", e=st.error))
        self.warning.setText("\n".join(msgs))
        self.warning.setVisible(bool(msgs))
        for t, screen, prev in reversed(st.changes):
            if t <= self._seen_changes:
                continue
            self._seen_changes = t
            text = time.strftime("%H:%M:%S", time.localtime(t)) + "   " + (
                tr("check_change", s=screen, d=short(prev)) if prev else screen)
            item = QListWidgetItem(text)
            item.setIcon(icons.qicon("warning" if screen == UNKNOWN else "check",
                                     "warn" if screen == UNKNOWN else "title"))
            self.changes.insertItem(0, item)
        while self.changes.count() > 200:
            self.changes.takeItem(self.changes.count() - 1)
        self.btn_folder.setEnabled(bool(st.saved))
