"""Fenêtre principale (étape G2 de docs/INTERFACE.md) : tableau de bord en
direct, Démarrer / Pause / Arrêter, notification de pause involontaire.

Le bot tourne dans un fil à part (`BotRunner.run`) ; la fenêtre lit son état
(`snapshot()`) et ses événements (`EventFeed`) 2 fois par seconde. F8 / F9
restent actifs pendant que le bot tourne, même quand le jeu a le focus.
"""
from __future__ import annotations

import json
import os
import shutil
import threading
import time
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu,
                               QMessageBox, QPushButton, QSizePolicy, QSystemTrayIcon,
                               QTabWidget, QVBoxLayout, QWidget)

from app.bot import config as config_mod
from app.bot.config import Config
from app.bot.flames import FLAMES_PATH, Flames
from app.bot.profiles import PROFILES
from app.bot.runner import BotRunner, Snapshot, setup_logging
from app.core.window import get_game_window
from app.gui import icons, placement, themes
from app.gui.dashboard_widgets import (AlertBanner, FlameRow, PartyGrid, Sparkline, UpdateBanner,
                                      chest_rates)
from app import updater
from app.gui import update_check
from app.gui.events import Event, EventFeed, clock
from app.gui import i18n
from app.gui.i18n import tr
from app.gui.onscreen import OnScreenMessage
from app.gui.settings_tab import SettingsTab
from app.gui.recap_tab import RecapTab
from app.gui.install_tab import InstallTab
from app.gui.widgets import Vignette
from app.paths import DATA, GUI, LOGS
from app.version import VERSION

THEME = GUI / "theme.qss"
BANNER = DATA / "perso" / "banniere.png"     # personnalisation (mèmes) : plus tard, voir §2
POLL_MS = 500
SAMPLE_S = 30           # historique du rythme : un point toutes les 30 s

RunnerFactory = Callable[[Config, Path, Path], BotRunner]


def load_theme(name: str | None = None) -> str:
    """Feuille de style du thème (réglage « theme »)."""
    if name:
        themes.set_theme(name)
    return themes.stylesheet()


def app_icon_pixmap(size: int = 64) -> QPixmap:
    """Flamme ambre sur fond ardoise, à toute taille : fenêtre, barre des
    tâches et icône de BotDaphne.exe (tools/build_exe.py)."""
    pal = themes.palette()
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(size / 24, size / 24)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(pal["panel"]))
    p.drawRoundedRect(QRectF(0.5, 0.5, 23, 23), 5, 5)
    outer, core = icons.flame_paths()
    p.translate(12, 12)
    p.scale(1.12, 1.12)
    p.translate(-12, -12.4)
    p.setBrush(QColor(pal["accent"]))
    p.drawPath(outer)
    p.setBrush(QColor(pal["value"]))
    p.drawPath(core)
    p.end()
    return pm


def app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128):
        icon.addPixmap(app_icon_pixmap(size))
    return icon


# Icône de chaque compteur et de chaque onglet (app/gui/icons.py).
STAT_ICONS = {
    "stat_runs": "runs", "stat_battles": "battles", "stat_chests": "chests",
    "stat_disarm": "disarm", "stat_traps": "traps", "stat_revives": "revives",
    "stat_poison": "poison", "stat_defeats": "defeats",
}
TAB_ICONS = ["dashboard", "settings", "recap", "check"]     # le dernier : Installation


class StatCard(QFrame):
    """Compteur compact : icône, chiffre, puis libellé et détail empilés."""

    def __init__(self, label: str, icon: str | None = None):
        super().__init__()
        self.setObjectName("card")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 12, 6)
        row.setSpacing(10)
        if icon:
            self.icon = QLabel()
            self.icon.setObjectName("cardIcon")
            self.icon.setPixmap(icons.pixmap(icon, "title", 22))
            row.addWidget(self.icon)
        self.value = QLabel("0")
        self.value.setObjectName("cardValue")
        row.addWidget(self.value)
        lay = QVBoxLayout()
        lay.setSpacing(0)
        row.addLayout(lay, 1)
        self.label = QLabel(label)
        self.label.setObjectName("cardLabel")
        self.sub = QLabel("")
        self.sub.setObjectName("cardSub")
        self.sub.hide()                  # sans détail, le libellé reste centré
        lay.addStretch(1)
        lay.addWidget(self.label)
        lay.addWidget(self.sub)
        lay.addStretch(1)

    def set(self, value, sub: str = "") -> None:
        self.value.setText(str(value))
        self.sub.setText(sub)
        self.sub.setVisible(bool(sub))


def format_duration(s: float) -> str:
    m = int(s // 60)
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def should_notify(prev: Snapshot | None, snap: Snapshot) -> str | None:
    """Titre de la notification à envoyer, ou None. Seulement une pause que
    le bot a décidée seul, ou un arrêt sur une erreur ; jamais F8 / F9 /
    boutons, ni les attentes prévues (fortitude, flammes)."""
    was = prev.state if prev else None
    if snap.state == "pause" and not snap.manual and was != "pause":
        return tr("notif_pause")
    if snap.state == "arret" and snap.error and was != "arret":
        return tr("notif_error")
    return None


class MainWindow(QMainWindow):
    update_found = Signal(object)        # Release : depuis le fil de vérification
    update_progress = Signal(int, int)   # (octets reçus, total) : fil de téléchargement
    update_unpacked = Signal()           # téléchargé et vérifié : l'installeur se lance
    update_ready = Signal()              # l'installeur tourne : le bot peut se fermer
    update_error = Signal(str)           # code d'erreur, "" si annulé

    def __init__(self, log_dir: Path = LOGS, observe: bool = False,
                 runner_factory: RunnerFactory | None = None,
                 load_config: Callable[[], Config] = config_mod.load,
                 save_config: Callable[[Config], None] = config_mod.save,
                 find_game=get_game_window, feed: EventFeed | None = None,
                 manage_placement: bool = True, tray: bool = True,
                 flames_path: Path | None = FLAMES_PATH, first_run: bool = False,
                 check_updates: bool = False,
                 prefs_path: Path = DATA / "interface.json"):
        super().__init__()
        self.prefs_path = prefs_path
        self.flames_path = flames_path
        self.log_dir = log_dir
        self.observe = observe
        self.load_config = load_config
        self.save_config = save_config
        self.find_game = find_game
        self.manage_placement = manage_placement
        self.runner_factory = runner_factory or self._default_runner
        self.feed = feed or EventFeed()
        import logging
        logging.getLogger("bot").addHandler(self.feed)

        self.runner: BotRunner | None = None
        self.thread: threading.Thread | None = None
        self.cfg: Config | None = None
        self.prev: Snapshot | None = None
        self.last_seq = 0
        self.minimize_while_running = False
        self.closing = False
        self.notifications: list[tuple[str, str]] = []     # (titre, texte), pour les tests
        self.onscreen = OnScreenMessage()
        self.messages: list[str] = []           # messages affichés sur le jeu, pour les tests
        self.alert_since: float | None = None   # début de l'alerte affichée (time.time)
        self.alert_hidden = ""                  # erreur que l'utilisateur a masquée
        # Rythme de la session : (heure, coffres cumulés, cœur estimé par case).
        self.history: list[tuple[float, int, dict[int, int]]] = []

        self.new_version: update_check.Release | None = None
        self.update_cancelled = threading.Event()
        self.update_thread: threading.Thread | None = None
        self.update_found.connect(self._show_update)
        self.update_progress.connect(lambda d, t: self.update_banner.show_progress(d, t))
        self.update_unpacked.connect(lambda: self.update_banner.show_restarting())
        self.update_ready.connect(self.close)
        self.update_error.connect(self._update_failed)

        self.setWindowTitle(self._title())
        self.setWindowIcon(app_icon())
        self.resize(920, 760)
        self._build()
        if check_updates and self.settings.saved_cfg.check_updates:
            update_check.check_async(VERSION, self.update_found.emit)
        if first_run:                    # 1er lancement (pas de config.json) : installation
            self.tabs.setCurrentWidget(self.install)
        self.tray = self._build_tray() if tray and QSystemTrayIcon.isSystemTrayAvailable() else None

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(POLL_MS)
        self.poll()

    # ------------------------------------------------------------- construction
    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        outer = QVBoxLayout(root)
        outer.setContentsMargins(14, 12, 14, 14)
        tabs = self.tabs = QTabWidget()
        tabs.addTab(self._build_dashboard(), tr("tab_dashboard"))
        self.settings = SettingsTab(self.load_config, self.save_config)
        self.settings.saved.connect(self._settings_saved)
        tabs.addTab(self.settings, tr("tab_settings"))
        self.recap = RecapTab(self.log_dir)
        tabs.addTab(self.recap, tr("tab_recap"))
        old = getattr(self, "install", None)
        if old is not None:
            old.stop()                   # changement de langue : on repart à zéro
        self.install = InstallTab(lambda: self.settings.saved_cfg.game_window_title, self.running,
                                  gui_rect=lambda: placement.window_rect(int(self.winId())),
                                  move_window=self._move_beside_game,
                                  hide_for_capture=self._hide_for_capture,
                                  show_again=self._restore)
        tabs.addTab(self.install, tr("tab_install"))
        tabs.setIconSize(QSize(18, 18))
        for i, name in enumerate(TAB_ICONS):
            tabs.setTabIcon(i, icons.qicon(name, "muted", on="title"))
        outer.addWidget(tabs)
        self.setCentralWidget(root)
        self.vignette = Vignette(root)

    def _show_update(self, rel: update_check.Release) -> None:
        self.new_version = rel
        self.update_banner.show_version(rel.tag, rel.page, update_check.current_tag(VERSION),
                                        one_click=bool(rel.url))

    def updating(self) -> bool:
        return self.update_thread is not None

    def start_update(self) -> None:
        """Bouton « Mettre à jour » : télécharge en arrière-plan (updater.py)."""
        rel = self.new_version
        if rel is None or not rel.url or self.running() or self.updating() \
                or not self._save_if_dirty():
            return
        self.update_cancelled.clear()
        self.update_banner.show_progress(0, rel.size)

        def run():
            last = 0.0

            def progress(done: int, total: int) -> None:
                nonlocal last
                if time.monotonic() - last > 0.1:
                    last = time.monotonic()
                    self.update_progress.emit(done, total)
            try:
                new = updater.prepare(rel.url, rel.size, rel.sha256, DATA, progress=progress,
                                      cancelled=self.update_cancelled.is_set)
                if self.update_cancelled.is_set():        # annulé juste à la fin
                    raise updater.Cancelled
                self.update_unpacked.emit()
                updater.launch_installer(new, DATA)
            except updater.Cancelled:
                self.update_error.emit("")
            except updater.UpdateError as e:
                self.update_error.emit(str(e))
            except Exception:  # noqa: BLE001 — ne jamais rester bloqué sur la barre
                self.update_error.emit("ecriture")
            else:
                self.update_ready.emit()
        self.update_thread = threading.Thread(target=run, name="maj", daemon=True)
        self.update_thread.start()

    def _update_failed(self, code: str) -> None:
        self.update_thread = None
        shutil.rmtree(DATA / updater.WORK, ignore_errors=True)
        if self.new_version is not None:
            self._show_update(self.new_version)
        if code:
            self.update_banner.show_failed(tr("update_failed", e=tr(f"update_err_{code}")))

    def update_result(self, ok: bool) -> None:
        """Premier démarrage après une mise à jour : dire comment ça s'est passé."""
        text = tr("update_ok", v=update_check.current_tag(VERSION)) if ok else tr("update_rolled_back")
        self._add_event(Event(0, time.time(), text, "ok" if ok else "warn"))

    def _build_dashboard(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(14)

        self.banner = QLabel()
        self.banner.setObjectName("banner")
        self.banner.setAlignment(Qt.AlignCenter)
        if BANNER.exists():
            self.banner.setPixmap(QPixmap(str(BANNER)).scaledToHeight(110, Qt.SmoothTransformation))
        else:
            self.banner.hide()
        lay.addWidget(self.banner)

        top = QHBoxLayout()
        top.addWidget(QLabel(tr("profile")))
        # Bot arrêté : on change le profil ici (enregistré aussitôt, comme
        # dans Réglages). Bot en marche : grisé, montre le profil du bot.
        self.profile = QComboBox()
        for p in PROFILES.values():
            self.profile.addItem(p.name, p.id)
        self.profile.setMinimumWidth(360)
        self.profile.setToolTip(tr("profile_where"))
        self.profile.activated.connect(self._pick_profile)
        top.addWidget(self.profile)
        top.addStretch(1)
        if self.observe:
            badge = QLabel(tr("observation_badge"))
            badge.setObjectName("badge")
            top.addWidget(badge)
        lay.addLayout(top)

        self.alert = AlertBanner()
        self.alert.resume.connect(self.toggle_pause)
        self.alert.hide_requested.connect(self._hide_alert)
        self.alert.open_capture.connect(lambda path: os.startfile(path))  # noqa: S606
        lay.addWidget(self.alert)
        self.update_banner = UpdateBanner()
        self.update_banner.install.connect(self.start_update)
        self.update_banner.cancel.connect(self.update_cancelled.set)
        self.update_banner.open_page.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))
        if self.new_version is not None:          # interface reconstruite (langue)
            self._show_update(self.new_version)
        lay.addWidget(self.update_banner)

        status = QHBoxLayout()
        left = QVBoxLayout()
        left.setSpacing(2)
        self.state_label = QLabel()
        self.state_label.setObjectName("stateLabel")
        self.state_detail = QLabel()
        self.state_detail.setObjectName("stateDetail")
        self.state_detail.setWordWrap(True)
        left.addWidget(self.state_label)
        left.addWidget(self.state_detail)
        status.addLayout(left, 1)
        self.btn_start = QPushButton(tr("btn_start"))
        self.btn_start.setObjectName("primary")
        self.btn_pause = QPushButton()
        self.btn_last_run = QPushButton()
        self.btn_last_run.setToolTip(tr("tip_last_run"))
        self.btn_stop = QPushButton()
        self.btn_stop.setObjectName("danger")
        self.btn_start.clicked.connect(self.start)
        self.btn_pause.clicked.connect(self.toggle_pause)
        self.btn_last_run.clicked.connect(self.stop_after_run)
        self.btn_stop.clicked.connect(self.stop)
        self.btn_start.setIcon(icons.qicon("play", "primary_text"))
        self.btn_last_run.setIcon(icons.qicon("runs", "text"))
        self.btn_stop.setIcon(icons.qicon("stop", "error"))
        for b in (self.btn_start, self.btn_pause, self.btn_last_run, self.btn_stop):
            b.setIconSize(QSize(16, 16))
            b.setCursor(Qt.PointingHandCursor)
            status.addWidget(b)
        lay.addLayout(status)

        grid = QGridLayout()
        grid.setSpacing(10)
        self.cards = {k: StatCard(tr(k), STAT_ICONS[k]) for k in (
            "stat_runs", "stat_battles", "stat_chests", "stat_disarm",
            "stat_traps", "stat_revives", "stat_poison", "stat_defeats")}
        for i, card in enumerate(self.cards.values()):
            card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            grid.addWidget(card, i // 4, i % 4)
        lay.addLayout(grid)

        row = QHBoxLayout()
        row.setSpacing(10)
        flames_card, flames_body = self._panel("flame", tr("flames"))
        self.flame_row = FlameRow()
        flames_body.addWidget(self.flame_row, 0, Qt.AlignHCenter)
        self.flames_label = QLabel()
        self.flames_label.setObjectName("panelSub")
        self.flames_label.setAlignment(Qt.AlignHCenter)
        flames_body.addWidget(self.flames_label)
        row.addWidget(flames_card)
        party_card, party_body = self._panel("heart", tr("party"))
        self.party_grid = PartyGrid()
        party_body.addWidget(self.party_grid, 0, Qt.AlignHCenter)
        self.party_label = QLabel()
        self.party_label.setObjectName("panelSub")
        self.party_label.setAlignment(Qt.AlignHCenter)
        party_body.addWidget(self.party_label)
        row.addWidget(party_card)
        pace_card, pace_body = self._panel("chests", tr("pace"))
        self.chart_chests = Sparkline(tr("chart_chests"))
        self.chart_hearts = Sparkline(tr("chart_hearts"), y_max=100)
        pace_body.addWidget(self.chart_chests, 1)
        pace_body.addWidget(self.chart_hearts, 1)
        row.addWidget(pace_card, 1)
        lay.addLayout(row)

        head = QHBoxLayout()
        title = QLabel(tr("events"))
        title.setObjectName("eventsTitle")
        head.addWidget(title)
        head.addStretch(1)
        hint = QLabel(tr("see_capture"))
        hint.setObjectName("muted")
        head.addWidget(hint)
        lay.addLayout(head)
        self.events = QListWidget()
        self.events.setIconSize(QSize(16, 16))
        self.events.itemDoubleClicked.connect(self._open_capture)
        lay.addWidget(self.events, 1)
        return page

    @staticmethod
    def _panel(icon: str, title: str) -> tuple[QFrame, QVBoxLayout]:
        """Cadre du tableau de bord : icône et titre doré, puis le contenu."""
        card = QFrame()
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(6)
        head = QHBoxLayout()
        head.setSpacing(8)
        pic = QLabel()
        pic.setObjectName("cardIcon")
        pic.setPixmap(icons.pixmap(icon, "title", 18))
        head.addWidget(pic)
        label = QLabel(title)
        label.setObjectName("panelTitle")
        head.addWidget(label)
        head.addStretch(1)
        lay.addLayout(head)
        return card, lay

    def _build_tray(self) -> QSystemTrayIcon:
        tray = QSystemTrayIcon(app_icon(), self)
        tray.setToolTip(tr("app_title"))
        menu = QMenu()
        show = QAction(tr("tray_show"), menu)
        show.triggered.connect(self._restore)
        menu.addAction(show)
        tray.setContextMenu(menu)
        tray.activated.connect(lambda reason: self._restore()
                               if reason == QSystemTrayIcon.Trigger else None)
        tray.show()
        return tray

    # ----------------------------------------------------------------- actions
    def _default_runner(self, cfg: Config, log_dir: Path, log_path: Path) -> BotRunner:
        return BotRunner(cfg, log_dir, observe=self.observe, log_path=log_path)

    def _show_profile(self, alive: bool) -> None:
        cfg = self.cfg if alive and self.cfg else self.settings.saved_cfg
        i = self.profile.findData(cfg.profile)
        if i >= 0 and i != self.profile.currentIndex():
            self.profile.blockSignals(True)
            self.profile.setCurrentIndex(i)
            self.profile.blockSignals(False)
        self.profile.setEnabled(not alive)

    def _pick_profile(self, index: int) -> None:
        """Choix sur le tableau de bord, bot arrêté."""
        if not self.running():
            self.settings.save_profile(self.profile.itemData(index))
        self._show_profile(self.running())

    def running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def _settings_saved(self, cfg: Config) -> None:
        self._show_profile(self.running())
        changed = False
        if cfg.language != i18n.lang():
            i18n.set_lang(cfg.language)
            changed = True
        if cfg.theme != themes.current():
            app = QApplication.instance()
            if app is not None:
                app.setStyleSheet(load_theme(cfg.theme))
            else:
                themes.set_theme(cfg.theme)
            self.setWindowIcon(app_icon())
            changed = True
        if changed:
            self._rebuild()

    def _title(self) -> str:
        """Titre : nom, version de l'exe (pas en développement), mode observation."""
        return (tr("app_title") + ("" if VERSION == "dev" else f" ({VERSION})")
                + (" — observation" if self.observe else ""))

    def _rebuild(self) -> None:
        """Reconstruit la fenêtre (changement de langue), onglet courant gardé."""
        index = self.tabs.currentIndex()
        self.setWindowTitle(self._title())
        self._build()
        self.tabs.setCurrentIndex(index)
        self.last_seq = 0
        if self.tray is not None:
            self.tray.contextMenu().actions()[0].setText(tr("tray_show"))
        self.poll()

    def start(self) -> None:
        if self.running() or self.updating():     # mise à jour en cours : le bot va se fermer
            return
        self._stop_check()
        if not self._save_if_dirty():
            return
        try:
            cfg = self.load_config()
        except ValueError as e:
            QMessageBox.warning(self, tr("app_title"), tr("config_invalid", e=e))
            return
        game = self.find_game(cfg.game_window_title)
        if game is None:
            QMessageBox.warning(self, tr("app_title"), tr("game_missing"))
            return
        self.cfg = cfg
        if self.manage_placement:
            self._free_the_game(game)
        log_path = setup_logging(self.log_dir, console=False)
        self.feed.clear()
        self.events.clear()
        self.history.clear()
        self.last_seq = 0
        self.prev = None
        self.runner = self.runner_factory(cfg, self.log_dir, log_path)
        self.thread = threading.Thread(target=self.runner.run, name="bot", daemon=True)
        self.thread.start()
        self.poll()

    def _save_if_dirty(self) -> bool:
        """Réglages modifiés : proposer de les enregistrer. False = refusés (invalides)."""
        if self.settings.dirty():
            ans = QMessageBox.question(self, tr("app_title"), tr("save_before_start"))
            if ans == QMessageBox.Yes and not self.settings.save():
                self.tabs.setCurrentWidget(self.settings)
                return False
        return True

    def _stop_check(self) -> None:
        """Une seule capture du jeu à la fois : l'étape 2 de l'installation
        s'arrête avant que le bot démarre."""
        w = self.install.watcher
        if w is not None and w.running():
            w.stop()
            if w.thread is not None:
                w.thread.join(timeout=2)

    def toggle_pause(self) -> None:
        if not self.running() or self.runner is None:
            return
        if self.runner.snapshot().state in ("pause", "attente"):
            self.runner.request_resume()
        else:
            self.runner.request_pause()

    def stop(self) -> None:
        if self.running() and self.runner is not None:
            self.runner.request_stop()

    def stop_after_run(self) -> None:
        if self.running() and self.runner is not None:
            self.runner.request_stop_after_run()

    def _free_the_game(self, game) -> None:
        """La fenêtre ne doit pas recouvrir le jeu (la capture lit l'écran)."""
        c = game.client
        hwnd = int(self.winId())
        p = placement.plan(placement.window_rect(hwnd), (c.left, c.top, c.right, c.bottom),
                           screens := placement.monitors())
        self.minimize_while_running = p.action == "minimize"
        if p.action == "move" and p.screen is not None:
            ans = QMessageBox.question(self, tr("overlap_title"), tr("overlap_move"))
            if ans == QMessageBox.Yes:
                r = placement.window_rect(hwnd)
                placement.move_window(hwnd, screens[p.screen], (r[2] - r[0], r[3] - r[1]))
            else:
                self.minimize_while_running = True
        if self.minimize_while_running:
            if p.action == "minimize":
                self._single_screen_notice()
            self._add_event(Event(0, time.time(), tr("overlap_minimize"), "info"))
            self.showMinimized()

    def _single_screen_notice(self) -> None:
        """Un seul écran (PC portable) : expliquer une fois que la fenêtre va
        se réduire et comment la retrouver. « Ne plus afficher » est retenu
        dans interface.json, à côté des réglages."""
        prefs = self._prefs()
        if prefs.get("single_screen_notice_off"):
            return
        if self._show_notice(tr("single_title"), tr("single_text"), tr("single_never")):
            prefs["single_screen_notice_off"] = True
            try:
                self.prefs_path.write_text(json.dumps(prefs, indent=1), encoding="utf-8")
            except OSError:
                pass

    def _show_notice(self, title: str, text: str, never: str) -> bool:
        """Message avec une case « Ne plus afficher » ; True si cochée."""
        box = QMessageBox(QMessageBox.Information, title, text, QMessageBox.Ok, self)
        check = QCheckBox(never)
        box.setCheckBox(check)
        box.exec()
        return check.isChecked()

    def _prefs(self) -> dict:
        try:
            return json.loads(self.prefs_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _hide_for_capture(self) -> bool:
        """Installation sur un seul écran : la fenêtre recouvre le jeu et
        fausserait la capture. Elle se réduit (True), l'onglet la rappelle."""
        game = self.find_game(self.settings.saved_cfg.game_window_title)
        if game is None:
            return False
        c = game.client
        p = placement.plan(placement.window_rect(int(self.winId())),
                           (c.left, c.top, c.right, c.bottom), placement.monitors())
        if p.action != "minimize":
            return False
        self.showMinimized()
        return True

    def _move_beside_game(self) -> None:
        """Bouton de l'installation : fenêtre du bot sur l'écran sans le jeu."""
        game = self.find_game(self.settings.saved_cfg.game_window_title)
        if game is None:
            return
        c = game.client
        hwnd = int(self.winId())
        p = placement.plan(placement.window_rect(hwnd), (c.left, c.top, c.right, c.bottom),
                           screens := placement.monitors())
        if p.action == "move" and p.screen is not None:
            r = placement.window_rect(hwnd)
            placement.move_window(hwnd, screens[p.screen], (r[2] - r[0], r[3] - r[1]))

    def _restore(self) -> None:
        self.showNormal()
        self.raise_()

    def _open_capture(self, item: QListWidgetItem) -> None:
        name = item.data(Qt.UserRole)
        if name:
            path = self.log_dir / "incidents" / name
            if path.exists():
                os.startfile(path)  # noqa: S606 — ouvre l'image avec la visionneuse de Windows

    def notify(self, title: str, text: str) -> None:
        self.notifications.append((title, text))
        if self.tray is not None:
            self.tray.showMessage(title, text, app_icon(), 15000)

    def show_on_game(self, text: str) -> None:
        """Court message par-dessus le jeu (confirme F10, fenêtre réduite ou non)."""
        self.messages.append(text)
        if not self.manage_placement:
            return                        # tests : pas de vraie fenêtre de jeu
        game = self.find_game((self.cfg or self.settings.saved_cfg).game_window_title)
        if game is not None:
            self.onscreen.show_text(text, game.client.left, game.client.top)

    # ------------------------------------------------------------- mise à jour
    def poll(self) -> None:
        snap = self.runner.snapshot() if self.runner else None
        alive = self.running()
        if snap is not None and not alive and snap.state != "arret":
            snap.state = "arret"
        self._show_state(snap, alive)
        self._show_alert(snap)
        self._show_flames(snap if alive else None)
        self._show_party(snap if alive else None)
        if snap is not None and alive:
            self._sample(snap)
        self._show_pace()
        if snap is not None:
            self._show_stats(snap)
            title = should_notify(self.prev, snap)
            if title and (self.cfg is None or self.cfg.notify_involuntary_pause):
                text = snap.error or snap.reason
                if snap.auto_resume_at:
                    text += " — " + tr("auto_resume_around", h=time.strftime(
                        "%H:%M", time.localtime(snap.auto_resume_at)))
                self.notify(title, text)
            self._follow_window(self.prev, snap)
            if self.prev is not None and snap.last_run != self.prev.last_run \
                    and snap.state != "arret":
                self.show_on_game(tr("msg_last_run_on" if snap.last_run else "msg_last_run_off"))
            self.prev = snap
        self._pull_events()
        self.settings.set_locked(alive)
        if self.closing and not alive:
            self.close()

    def _follow_window(self, prev: Snapshot | None, snap: Snapshot) -> None:
        """Un seul écran : réduite pendant que le bot tourne, revient à chaque
        pause ou arrêt."""
        if not self.minimize_while_running or prev is None or prev.state == snap.state:
            return
        if snap.state == "pause" and snap.auto_resume_at is not None:
            return                  # la fenêtre cacherait l'écran que le bot doit relire
        if snap.state in ("pause", "arret"):
            self._restore()
        elif snap.state == "marche" and prev.state == "pause":
            self.showMinimized()

    def _show_state(self, snap: Snapshot | None, alive: bool) -> None:
        keys = self.cfg.hotkeys if alive and self.cfg else self.settings.saved_cfg.hotkeys
        state = snap.state if snap else "idle"
        self.state_label.setText("●  " + tr(f"state_{state}"))
        self.state_label.setProperty("state", state)
        self.state_label.style().unpolish(self.state_label)
        self.state_label.style().polish(self.state_label)
        if snap is None:
            detail = tr("idle_hint")
        elif snap.error:
            detail = tr("error_stop", e=snap.error)
        elif state == "marche":
            detail = tr("since", t=format_duration(time.time() - snap.started))
        elif state == "attente" and snap.resume_at:
            detail = f"{snap.reason} — " + tr("resume_around",
                                               h=time.strftime("%H:%M", time.localtime(snap.resume_at)))
        else:
            detail = snap.reason
        last_run = snap is not None and snap.last_run and state != "arret"
        if last_run:
            detail = f"{detail} — {tr('last_run_on')}"
        self.state_detail.setText(detail)
        paused = state in ("pause", "attente")
        self.btn_pause.setText(tr("btn_resume" if paused else "btn_pause", key=keys["start_pause"]))
        icon = "play" if paused else "pause"
        if self.btn_pause.property("icon_name") != icon:
            self.btn_pause.setProperty("icon_name", icon)
            self.btn_pause.setIcon(icons.qicon(icon, "text"))
        self.btn_stop.setText(tr("btn_stop", key=keys["stop"]))
        self.btn_last_run.setText(tr("btn_last_run_cancel" if last_run else "btn_last_run",
                                     key=keys["stop_after_run"]))
        self.btn_last_run.setEnabled(alive and state != "demarrage")
        self.btn_start.setEnabled(not alive and not self.updating())
        self.update_banner.set_running(alive)
        self._show_profile(alive)
        self.btn_pause.setEnabled(alive and state != "demarrage")
        self.btn_stop.setEnabled(alive)
        if self.tray is not None:
            self.tray.setToolTip(f"{tr('app_title')} — {tr(f'state_{state}')}")

    def _show_stats(self, snap: Snapshot) -> None:
        s = snap.stats
        if not s:
            return
        hours = max(1e-6, (time.time() - s.get("started", time.time())) / 3600)
        ok = s["disarm_ok_first"] + s["disarm_ok_second"]
        total = ok + s["disarm_traps"]
        rev_total = s["revives"] + s["revives_missed"]
        c = self.cards
        c["stat_runs"].set(s["runs"], tr("per_hour", n=f"{s['runs'] / hours:.1f}"))
        c["stat_battles"].set(s["battles"])
        c["stat_chests"].set(s["chests"])
        c["stat_disarm"].set(f"{ok}/{total}", f"{100 * ok / total:.0f} %" if total else "")
        c["stat_traps"].set(s["disarm_traps"])
        c["stat_revives"].set(f"{s['revives']}/{rev_total}" if rev_total else "0")
        c["stat_poison"].set(s["poison_cures"])
        c["stat_defeats"].set(s["defeats"])


    @staticmethod
    def alert_kind(snap: Snapshot | None) -> str | None:
        """« pause » (décidée par le bot seul), « error » (arrêt sur erreur)
        ou None : mêmes cas que la notification Windows."""
        if snap is None:
            return None
        if snap.state == "pause" and not snap.manual:
            return "pause"
        if snap.state == "arret" and snap.error:
            return "error"
        return None

    def _show_alert(self, snap: Snapshot | None) -> None:
        self._update_alert(snap)
        # Le bandeau dit déjà l'état et sa raison : pas de doublon dessous.
        alerting = not self.alert.isHidden()
        self.state_label.setVisible(not alerting)
        self.state_detail.setVisible(not alerting)

    def _update_alert(self, snap: Snapshot | None) -> None:
        kind = self.alert_kind(snap)
        if kind is None or (kind == "error" and snap.error == self.alert_hidden):
            self.alert.clear()
            if kind is None:
                self.alert_since = None
            return
        if self.alert.kind != kind or self.alert_since is None:
            self.alert_since = time.time()
        keys = self.cfg.hotkeys if self.cfg else self.settings.saved_cfg.hotkeys
        text = snap.error or snap.reason
        if snap.auto_resume_at:
            text += " — " + tr("auto_resume_around",
                               h=time.strftime("%H:%M", time.localtime(snap.auto_resume_at)))
        self.alert.show_alert(kind, text, self.alert_since,
                              keys["start_pause"])
        if not self.alert.capture:
            # Capture prise par le bot au moment de la pause (rattachée à
            # l'événement dans le fil des événements).
            for e in reversed(self.feed.since(0)):
                if e.t < self.alert_since - 15:
                    break
                if e.capture:
                    path = self.log_dir / "incidents" / e.capture
                    if path.exists():
                        self.alert.set_capture(str(path))
                    break

    def _hide_alert(self) -> None:
        snap = self.prev
        if snap is not None and snap.error:
            self.alert_hidden = snap.error
        self.alert.clear()
        self.state_label.show()
        self.state_detail.show()

    def _show_party(self, snap: Snapshot | None) -> None:
        """Groupe en direct (bot en marche) ; sinon les ouvreurs des réglages."""
        cfg = self.cfg if snap is not None and self.cfg else self.settings.saved_cfg
        self.party_grid.set_state(snap.party if snap is not None else {},
                                  cfg.chest_opener_slots, cfg.opener_min_heart)
        order = " → ".join(str(n) for n in cfg.chest_opener_slots) or "—"
        self.party_label.setText(tr("party_sub", order=order, n=cfg.opener_min_heart)
                                 if cfg.opener_min_heart else tr("party_sub_nocheck", order=order))

    def _sample(self, snap: Snapshot, now: float | None = None) -> None:
        """Note un point d'historique (toutes les SAMPLE_S, ou dès qu'un coffre
        de plus est ouvert)."""
        now = time.time() if now is None else now
        chests = snap.stats.get("chests", 0) if snap.stats else 0
        if self.history and now - self.history[-1][0] < SAMPLE_S \
                and chests == self.history[-1][1]:
            return
        hearts = {int(k): v["heart"] for k, v in snap.party.items() if "heart" in v}
        self.history.append((now, chests, hearts))
        del self.history[:-3000]

    def _show_pace(self) -> None:
        """Coffres / h (fenêtre glissante) et cœur des 2 premiers ouvreurs."""
        cfg = self.cfg or self.settings.saved_cfg
        rates = chest_rates([(t, c) for t, c, _ in self.history])
        self.chart_chests.set_data([("", "series1", rates)])
        series = []
        for i, slot in enumerate(cfg.chest_opener_slots[:2]):
            pts = [(t, h[slot]) for t, _, h in self.history if slot in h]
            series.append((str(slot), f"series{i + 1}", pts))
        self.chart_hearts.set_data(series, cfg.opener_min_heart or None,
                                   tr("chart_min", n=cfg.opener_min_heart))

    def _show_flames(self, snap: Snapshot | None) -> None:
        """Bot en marche : flammes de son état ; sinon, celles de flammes.json
        (lu seulement), pour voir la recharge avant de lancer le bot."""
        cfg = self.cfg if snap is not None and self.cfg else self.settings.saved_cfg
        now = time.time()
        if snap is not None:
            back = list(snap.flames_back)
        elif self.flames_path is not None:
            back = Flames(self.flames_path, recharge_h=cfg.flame_recharge_h).recharge_times(now)
        else:
            back = []
        self.flame_row.set_state(back, cfg.flame_recharge_h, now, cfg.flames_max)
        back = sorted(t for t in back if t > now)
        self.flames_label.setText(
            tr("flames_back", n=len(back), h=time.strftime("%H:%M", time.localtime(back[0])))
            if back else tr("flames_all"))

    def _pull_events(self) -> None:
        for e in self.feed.since(self.last_seq):
            self._add_event(e)
            self.last_seq = e.seq
        # Capture rattachée après coup à l'événement le plus récent.
        last = self.feed.last()
        if last and last.capture and self.events.count():
            item = self.events.item(0)
            if item.data(Qt.UserRole + 1) == last.seq and not item.data(Qt.UserRole):
                item.setData(Qt.UserRole, last.capture)
                item.setText(item.text() + "  📷")

    def _add_event(self, e: Event) -> None:
        item = QListWidgetItem(f"{clock(e.t)}   {e.text}" + ("  📷" if e.capture else ""))
        pal = themes.palette()
        color = pal.get({"info": "text"}.get(e.kind, e.kind), pal["text"])
        item.setForeground(QBrush(QColor(color)))
        item.setIcon(QIcon(icons.pixmap(icons.event_icon(e.text),
                                        "title" if e.kind == "info" else color, 16)))
        item.setData(Qt.UserRole, e.capture)
        item.setData(Qt.UserRole + 1, e.seq)
        self.events.insertItem(0, item)          # le plus récent en haut
        while self.events.count() > 200:
            self.events.takeItem(self.events.count() - 1)

    # -------------------------------------------------------------- fermeture
    def closeEvent(self, event) -> None:  # noqa: N802 — nom imposé par Qt
        if self.running():
            if not self.closing:
                ans = QMessageBox.question(self, tr("quit_title"), tr("quit_running"))
                if ans != QMessageBox.Yes:
                    event.ignore()
                    return
                self.closing = True
                self.stop()
            event.ignore()               # on ferme quand le bot a écrit son récap (poll)
            return
        self.update_cancelled.set()      # téléchargement en cours : abandonné
        self._stop_check()
        if self.tray is not None:
            self.tray.hide()
        import logging
        logging.getLogger("bot").removeHandler(self.feed)
        event.accept()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(920, 760)
