"""Onglet « Installation » (phase 6, docs/INTERFACE.md §15) : 3 étapes pour
savoir, sur un nouveau PC, si le bot va marcher. Remplace l'onglet
Vérification (son Watcher sert à l'étape 2). Ne clique jamais dans le jeu.
Impossible pendant que le bot tourne (une seule capture du jeu à la fois)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from app.gui import i18n, icons
from app.gui import install as inst
from app.gui.i18n import tr
from app.gui.watcher import UNKNOWN, Watcher
from app.gui.widgets import GoldSeparator
from app.paths import DATA

POLL_MS = 300
HIDE_SETTLE_MS = 700        # fenêtre réduite : le temps que Windows l'enlève de l'écran
ICON = {inst.OK: ("tick", "ok"), inst.WARN: ("warning", "warn"),
        inst.ERROR: ("cross", "error"), inst.INFO: ("monitor", "info")}


def _status_icon(status: str, size: int = 16) -> QLabel:
    name, color = ICON[status]
    pic = QLabel()
    pic.setPixmap(icons.pixmap(name, color, size))
    pic.setFixedWidth(size + 6)
    pic.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
    return pic


def _clear(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget() is not None:
            item.widget().hide()             # tout de suite, sans attendre deleteLater
            item.widget().setParent(None)
            item.widget().deleteLater()
        elif item.layout() is not None:
            _clear(item.layout())


class InstallTab(QWidget):
    def __init__(self, title: Callable[[], str], bot_running: Callable[[], bool],
                 gui_rect: Callable[[], tuple | None] = lambda: None,
                 move_window: Callable[[], None] = lambda: None,
                 hide_for_capture: Callable[[], bool] = lambda: False,
                 show_again: Callable[[], None] = lambda: None,
                 make_watcher: Callable[[str], Watcher] = Watcher,
                 checks: Callable[[str, int | None], list] = inst.run_checks,
                 data: Path = DATA, dest: Callable[[], Path] = inst.desktop,
                 open_path: Callable[[Path], None] | None = None):
        super().__init__()
        self.title, self.bot_running = title, bot_running
        self.gui_rect, self.move_window = gui_rect, move_window
        # Un seul écran : la fenêtre du bot recouvre le jeu. Elle se réduit le
        # temps du contrôle et pendant l'étape 2, puis revient d'elle-même.
        self.hide_for_capture, self.show_again = hide_for_capture, show_again
        self.hidden = False
        self.checking = False                    # contrôle en attente (fenêtre réduite)
        self.make_watcher, self.run_checks = make_watcher, checks
        self.data, self.dest = data, dest
        self.open_path = open_path or (lambda p: os.startfile(p))  # noqa: S606
        self.watcher: Watcher | None = None
        self.checks: list | None = None
        self.seen: dict[str, int] = {}
        self.unknown_saved = 0
        self.bundle: Path | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        inner = QWidget()
        inner.setObjectName("settingsInner")
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        head = QHBoxLayout()
        pic = QLabel()
        pic.setPixmap(icons.pixmap("check", "title", 20))
        head.addWidget(pic)
        t = QLabel(tr("inst_title"))
        t.setObjectName("sectionTitle")
        head.addWidget(t)
        head.addStretch(1)
        lay.addLayout(head)
        lay.addWidget(GoldSeparator())
        intro = QLabel(tr("inst_intro"))
        intro.setObjectName("fieldHelp")
        intro.setWordWrap(True)
        lay.addWidget(intro)

        # Étape 1 -------------------------------------------------------------
        card, box, self.btn_checks = self._card(lay, "inst_s1", "inst_s1_help", "inst_btn_check")
        self.btn_checks.clicked.connect(self.do_checks)
        self.checks_box = QVBoxLayout()
        self.checks_box.setSpacing(4)
        box.addLayout(self.checks_box)
        self.btn_move = QPushButton(tr("inst_btn_move"))
        self.btn_move.setIcon(icons.qicon("window", "text"))
        self.btn_move.clicked.connect(self._move)
        self.btn_move.hide()
        box.addWidget(self.btn_move, 0, Qt.AlignLeft)

        # Étape 2 -------------------------------------------------------------
        card, box, self.btn_watch = self._card(lay, "inst_s2", "inst_s2_help", "inst_btn_watch")
        self.btn_watch.clicked.connect(self.toggle_watch)
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(4)
        self.marks: dict[str, QLabel] = {}
        for col, (items, cap) in enumerate(((inst.REQUIRED, "inst_required"),
                                            (inst.OPTIONAL, "inst_optional"))):
            lab = QLabel(tr(cap))
            lab.setObjectName("cardLabel")
            grid.addWidget(lab, 0, 2 * col, 1, 2)
            for row, (key, fr, en) in enumerate(items, start=1):
                mark = QLabel()
                mark.setFixedWidth(22)
                self.marks[key] = mark
                grid.addWidget(mark, row, 2 * col)
                grid.addWidget(QLabel(en if i18n.lang() == "en" else fr), row, 2 * col + 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        box.addLayout(grid)
        self.watch_line = QLabel(tr("inst_watch_idle"))
        self.watch_line.setObjectName("panelSub")
        self.watch_line.setWordWrap(True)
        box.addWidget(self.watch_line)
        self.watch_warn = QLabel()
        self.watch_warn.setObjectName("fieldError")
        self.watch_warn.setWordWrap(True)
        self.watch_warn.hide()
        box.addWidget(self.watch_warn)

        # Étape 3 -------------------------------------------------------------
        card, box, self.btn_bundle = self._card(lay, "inst_s3", "inst_s3_help", "inst_btn_bundle")
        self.btn_bundle.setObjectName("")
        self.btn_bundle.clicked.connect(self.make_bundle)
        self.summary_box = QVBoxLayout()
        self.summary_box.setSpacing(4)
        box.addLayout(self.summary_box)
        remind = QLabel(tr("inst_remind"))
        remind.setObjectName("fieldHelp")
        remind.setWordWrap(True)
        box.addWidget(remind)
        self.bundle_line = QLabel()
        self.bundle_line.setObjectName("panelSub")
        self.bundle_line.setWordWrap(True)
        self.bundle_line.setTextInteractionFlags(Qt.TextSelectableByMouse)
        box.addWidget(self.bundle_line)
        lay.addStretch(1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)
        self.poll()

    def _card(self, lay, title: str, help_: str, button: str):
        card = QFrame()
        card.setObjectName("card")
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 12, 16, 12)
        box.setSpacing(6)
        row = QHBoxLayout()
        t = QLabel(tr(title))
        t.setObjectName("eventsTitle")
        row.addWidget(t)
        row.addStretch(1)
        btn = QPushButton(tr(button))
        btn.setObjectName("primary")
        btn.setCursor(Qt.PointingHandCursor)
        row.addWidget(btn)
        box.addLayout(row)
        h = QLabel(tr(help_))
        h.setObjectName("fieldHelp")
        h.setWordWrap(True)
        box.addWidget(h)
        lay.addWidget(card)
        return card, box, btn

    @staticmethod
    def _lines(layout, items: list[tuple[str, str]]) -> None:
        _clear(layout)
        for status, text in items:
            row = QHBoxLayout()
            row.addWidget(_status_icon(status))
            lab = QLabel(text)
            lab.setWordWrap(True)
            row.addWidget(lab, 1)
            layout.addLayout(row)

    # ---------------------------------------------------------------- étape 1
    def do_checks(self) -> None:
        if self.bot_running() or self.watching() or self.checking:
            return
        rect = self.gui_rect()                       # avant de réduire la fenêtre
        if self.hide_for_capture():
            self.checking = True
            self.btn_checks.setEnabled(False)
            QTimer.singleShot(HIDE_SETTLE_MS, lambda: self._checks(rect, again=True))
        else:
            self._checks(rect)

    def _checks(self, rect, again: bool = False) -> None:
        try:
            self.checks = self.run_checks(self.title(), rect)
        finally:
            self.checking = False
            if again:
                self.show_again()
        lang = i18n.lang()
        self._lines(self.checks_box, [(c.status, c.text(lang)) for c in self.checks])
        self.btn_move.setVisible(any(c.action == "move" for c in self.checks))
        self._summary()

    def _move(self) -> None:
        self.move_window()
        self.do_checks()

    # ---------------------------------------------------------------- étape 2
    def watching(self) -> bool:
        return self.watcher is not None and self.watcher.running()

    def toggle_watch(self) -> None:
        if self.watching():
            self.watcher.stop()
            return
        if self.bot_running():
            return
        self.watch_warn.hide()
        self.hidden = self.hide_for_capture()
        self.watcher = self.make_watcher(self.title())
        self.watcher.start()
        self.poll()

    def stop(self) -> None:
        if self.watcher is not None:
            self.watcher.stop()

    # ---------------------------------------------------------------- étape 3
    def _summary(self) -> None:
        s = inst.summary(self.checks, self.seen, self.unknown_saved)
        en = i18n.lang() == "en"
        self._lines(self.summary_box, [(st, en_ if en else fr) for st, fr, en_ in s.lines])

    def make_bundle(self) -> None:
        report = inst.report_text(self.checks, self.seen, self.unknown_saved)
        watch_dir = self.watcher.out_dir if self.watcher is not None else None
        try:
            self.bundle = inst.make_bundle(self.data, self.dest(), report, watch_dir)
        except OSError as e:
            self.bundle_line.setText(tr("inst_bundle_error", e=e))
            return
        self.bundle_line.setText(tr("inst_bundle_done", path=self.bundle))
        self.open_path(self.bundle.parent)

    # -------------------------------------------------------------- affichage
    def poll(self) -> None:
        busy = self.bot_running()
        running = self.watching()
        self.btn_checks.setEnabled(not busy and not running and not self.checking)
        self.btn_watch.setEnabled(running or not busy)
        self.btn_watch.setText(tr("inst_btn_watch_stop" if running else "inst_btn_watch"))
        self.btn_watch.setIcon(icons.qicon("stop" if running else "play", "primary_text"))
        if self.watcher is not None:
            st = self.watcher.state()
            changed = st.seen != self.seen or len(st.saved) != self.unknown_saved
            self.seen, self.unknown_saved = st.seen, len(st.saved)
            if running:
                done = sum(1 for k, *_ in inst.REQUIRED if self.seen.get(k))
                screen = st.screen or "—"
                self.watch_line.setText(tr("inst_watch_running", s=screen, n=done,
                                           t=len(inst.REQUIRED), u=self.unknown_saved))
                if done == len(inst.REQUIRED) and not st.error:
                    self.watcher.stop()             # tout l'obligatoire est vu : fini
            else:
                self.watch_line.setText(tr("inst_watch_done", u=self.unknown_saved))
            msgs = []
            if st.visible < 0.9:
                msgs.append(tr("check_covered", p=f"{100 * st.visible:.0f}"))
            if st.error:
                msgs.append(tr("check_error", e=st.error))
            self.watch_warn.setText("\n".join(msgs))
            self.watch_warn.setVisible(bool(msgs))
            if changed:
                self._summary()
        elif busy:
            self.watch_line.setText(tr("check_busy"))
        else:
            self.watch_line.setText(tr("inst_watch_idle"))
        if self.hidden and not running:
            self.hidden = False                      # étape 2 finie : la fenêtre revient
            self.show_again()
        for key, mark in self.marks.items():
            on = bool(self.seen.get(key))
            mark.setPixmap(icons.pixmap("tick" if on else "hourglass",
                                        "ok" if on else "text", 14))
        if self.checks is None and self.summary_box.count() == 0:
            self._summary()


__all__ = ["InstallTab", "UNKNOWN"]
