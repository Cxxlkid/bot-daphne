"""Boucle principale du bot, utilisable depuis la ligne de commande
(run_bot.py) ou depuis l'interface (phase 5, voir docs/INTERFACE.md).

`BotRunner.run()` bloque jusqu'à l'arrêt : l'interface l'appelle dans un fil
d'exécution à part. Les commandes venues d'un autre fil (`request_pause`,
`request_resume`, `request_stop`) sont déposées dans une file et traitées
au tour de boucle suivant, exactement comme F8 / F9. `snapshot()` renvoie
une copie de l'état (marche, pause, raison, statistiques) lisible depuis
n'importe quel fil.
"""
from __future__ import annotations

import logging
import queue
import threading
import time
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

import cv2

from app.bot import recap
from app.bot.calibration import Calibration
from app.bot.config import Config
from app.bot.disarm_runner import run_disarm
from app.bot.flames import Flames
from app.bot.hotkeys import Hotkeys
from app.bot.machine import Bot
from app.bot.profiles import PROFILES
from app.bot.motion import MotionDetector
from app.bot.revive_learn import ReviveLearner
from app.bot.revive_runner import run_revive
from app.bot.stats import Stats
from app.core.capture import GameCapture
from app.core.input import Mouse, key_press
from app.core.layout import Box
from app.core.window import bring_to_front, is_foreground, visible_fraction
from app.vision.hearts import read_hearts
from app.vision.screens import Screen, classify

LOOP_S = 0.1
STATUS_EVERY_S = 60.0
WINDOW_CHECK_S = 5.0
FOREGROUND_RETRY_S = 2.0
MANUAL_PAUSE = "touche pause"     # raison d'une pause demandée (F8 ou bouton)

log = logging.getLogger("bot")


_log_handlers: list[logging.Handler] = []


def setup_logging(log_dir: Path, console: bool = True) -> Path:
    """Journal du bot dans logs/bot_<date>.log (et la console si demandé).

    Peut être rappelée (l'interface ouvre un journal par session) : les
    fichiers ouverts par l'appel précédent sont fermés. Les autres
    destinations du journal (flux d'événements de l'interface) restent.
    """
    import sys
    for h in _log_handlers:
        log.removeHandler(h)
        h.close()
    _log_handlers.clear()
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"bot_{time.strftime('%Y%m%d_%H%M%S')}.log"
    fmt = logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S")
    fh = logging.FileHandler(path, encoding="utf-8")
    fh.setFormatter(fmt)
    _log_handlers.append(fh)
    if console:
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        _log_handlers.append(sh)
    log.setLevel(logging.INFO)
    for h in _log_handlers:
        log.addHandler(h)
    return path



# Veille : tant que le bot est démarré (même en pause ou en attente de flammes),
# ni le PC ni l'écran ne s'endorment — la capture a besoin de l'écran. PC du
# frère, nuit du 17/12 : 2 h 11 puis 1 h 17 de veille pendant des pauses.
# L'état est attaché au fil qui l'a demandé : on le rend à l'arrêt.
_ES_CONTINUOUS, _ES_SYSTEM_REQUIRED, _ES_DISPLAY_REQUIRED = 0x80000000, 0x1, 0x2


def keep_awake(on: bool) -> bool:
    try:
        import ctypes
        flags = _ES_CONTINUOUS | ((_ES_SYSTEM_REQUIRED | _ES_DISPLAY_REQUIRED) if on else 0)
        return bool(ctypes.windll.kernel32.SetThreadExecutionState(flags))
    except (AttributeError, OSError):
        return False

INCIDENT_MAX = 3            # captures par motif d'incident et par séance

class GameActuator:
    """Clics et touches dans le jeu ; en observation, on ne fait que les noter."""

    def __init__(self, cap: GameCapture, mouse: Mouse, observe: bool):
        self.cap, self.mouse, self.observe = cap, mouse, observe

    def click(self, name: str, box: Box) -> None:
        w, h = self.cap.size
        x, y = box.center_px(w, h)
        if self.observe:
            log.info("  (observation) clic « %s » en (%d, %d)", name, x, y)
            return
        if not is_foreground(self.cap.window.hwnd):
            bring_to_front(self.cap.window.hwnd)
            time.sleep(0.2)
        log.info("  clic « %s »", name)
        self.mouse.click(x, y)

    def drag(self, name: str, start: Box, end: Box) -> None:
        w, h = self.cap.size
        (x1, y1), (x2, y2) = start.center_px(w, h), end.center_px(w, h)
        if self.observe:
            log.info("  (observation) glisser « %s »", name)
            return
        log.info("  glisser « %s »", name)
        self.mouse.drag(x1, y1, x2, y2)

    def scroll(self, name: str, box: Box, notches: int) -> None:
        w, h = self.cap.size
        x, y = box.center_px(w, h)
        if self.observe:
            log.info("  (observation) molette « %s » %+d", name, notches)
            return
        log.info("  molette « %s » %+d", name, notches)
        self.mouse.wheel(x, y, notches)

    def key(self, name: str) -> None:
        if self.observe:
            log.info("  (observation) touche %s", name)
            return
        log.info("  touche %s", name)
        key_press(name)


@dataclass
class Snapshot:
    """État du bot à un instant, pour l'interface."""
    state: str = "demarrage"          # demarrage, marche, pause, attente, arret
    reason: str = ""                  # raison de la pause / de l'attente / de l'arrêt
    manual: bool = False              # pause ou arrêt demandés (F8 / F9 / boutons)
    stats: dict = field(default_factory=dict)
    flames_back: list[float] = field(default_factory=list)   # heures de retour (time.time)
    resume_at: float | None = None    # attente : reprise prévue (time.time)
    started: float = field(default_factory=time.time)
    error: str = ""                   # arrêt sur une erreur du programme
    # Groupe, par case (1 à 6), pour l'interface : ce que le bot sait déjà,
    # rien de plus. Clés possibles : heart (cœur estimé, remontée comprise),
    # heart_read (dernière lecture), heart_age (s depuis la lecture),
    # refused_until (time.time), poisoned (True).
    party: dict = field(default_factory=dict)
    last_run: bool = False            # arrêt demandé à la fin du tour (F10)
    auto_resume_at: float | None = None   # pause : nouvel essai prévu (time.time)


def party_view(bot: Bot, now: float) -> dict[int, dict]:
    """État du groupe vu par le bot (lecture seule, horloge du bot `now`)."""
    wall = time.time()
    party: dict[int, dict] = {}
    for slot in range(1, 7):
        d: dict = {}
        h = bot.openers.hearts.get(slot)
        if h is not None:
            d["heart"] = round(bot.openers.estimate(slot, now))
            d["heart_read"] = h.value
            d["heart_age"] = max(0.0, now - h.t)
        r = bot.openers.refused_until.get(slot)
        if r is not None and r > now:
            d["refused_until"] = wall + (r - now)
        if slot in bot.seen_poisoned:
            d["poisoned"] = True
        party[slot] = d
    return party


class BotRunner:
    def __init__(self, cfg: Config, log_dir: Path, observe: bool = False,
                 cure_only: bool = False, countdown: bool = True, hotkeys: bool = True,
                 capture_factory: Callable[[str], GameCapture] = GameCapture,
                 calibration: Calibration | None = None, learner: ReviveLearner | None = None,
                 flames: Flames | None = None, log_path: Path | None = None):
        self.cfg = cfg
        self.log_dir = log_dir
        self.observe = observe
        self.cure_only = cure_only
        self.countdown = countdown
        self.use_hotkeys = hotkeys
        self.capture_factory = capture_factory
        self.calib = calibration or Calibration()
        self.learner = learner or ReviveLearner()
        self.log_path = log_path
        self.flames = flames or Flames(recharge_h=cfg.flame_recharge_h,
                                       before_wait=cfg.flames_before_wait)
        self.stats = Stats()
        self.bot: Bot | None = None
        self._commands: queue.Queue[str] = queue.Queue()
        self._lock = threading.Lock()
        self._snap = Snapshot()
        self._manual = False
        self.recap_text = ""

    # ----------------------------------------------------- commandes (tout fil)
    def request_pause(self) -> None:
        self._commands.put("pause")

    def request_resume(self) -> None:
        self._commands.put("resume")

    def request_stop(self) -> None:
        self._commands.put("stop")

    def request_stop_after_run(self) -> None:
        """Arrêt à la fin du tour ; annule la demande si elle est déjà faite."""
        self._commands.put("stop_after_run")

    def snapshot(self) -> Snapshot:
        with self._lock:
            s = self._snap
            return Snapshot(s.state, s.reason, s.manual, dict(s.stats), list(s.flames_back),
                            s.resume_at, s.started, s.error, dict(s.party), s.last_run, s.auto_resume_at)

    # ------------------------------------------------------------------ boucle
    def _handle(self, action: str, t: float, mouse: Mouse) -> None:
        bot = self.bot
        assert bot is not None
        if action == "stop":
            self._manual = True
            bot.stop("touche d'arrêt")
        elif action == "stop_after_run":
            bot.toggle_last_run()
        elif action in ("start_pause", "pause", "resume"):
            if bot.paused and action != "pause":
                mouse.last_set = None
                self._manual = False
                bot.resume(t)
            elif not bot.paused and action != "resume":
                self._manual = True
                bot.pause(MANUAL_PAUSE, t, capture=False)

    def _publish(self, now: float) -> None:
        bot = self.bot
        if bot is None:
            return
        if bot.stopped:
            state, reason = "arret", bot.stopped
        elif bot.paused and bot.resume_at is not None:
            state, reason = "attente", bot.paused
        elif bot.paused:
            state, reason = "pause", bot.paused
        else:
            state, reason = "marche", ""
        if state == "marche":
            self._manual = False
        resume_at = None
        if state == "attente" and bot.resume_at is not None:
            resume_at = time.time() + (bot.resume_at - now)
        snap = Snapshot(state, reason, self._manual and state in ("pause", "arret"),
                        asdict(self.stats), self.flames.recharge_times(time.time()),
                        resume_at, self._snap.started, self._snap.error,
                        party_view(bot, now), bot.last_run,
                        time.time() + (bot.auto_resume_at - now)
                        if state == "pause" and bot.auto_resume_at is not None else None)
        with self._lock:
            self._snap = snap

    def run(self) -> str:
        """Lance le bot et bloque jusqu'à son arrêt. Renvoie le texte du récap."""
        keep_awake(True)
        try:
            self._run()
        except Exception as e:  # noqa: BLE001 — affiché à l'utilisateur, détaillé dans le journal
            log.exception("Erreur du programme : %s", e)
            with self._lock:
                self._snap.error = f"{type(e).__name__} : {e}"
            if not self.stats.stop_reason:
                self.stats.stop_reason = "erreur du programme (voir le journal)"
        finally:
            keep_awake(False)
            with self._lock:
                self._snap.state = "arret"
                if self.bot is not None and self.bot.stopped:
                    self._snap.reason = self.bot.stopped
                elif self._snap.error:
                    self._snap.reason = "erreur du programme"
        return self.recap_text

    def _run(self) -> None:
        cfg, observe, log_dir = self.cfg, self.observe, self.log_dir
        calib, learner, flames, stats = self.calib, self.learner, self.flames, self.stats
        cap = self.capture_factory(cfg.game_window_title)
        mouse = Mouse(cap.window)
        act = GameActuator(cap, mouse, observe)
        motion = MotionDetector()
        hotkeys = Hotkeys(cfg.hotkeys) if self.use_hotkeys else None
        incidents = log_dir / "incidents"
        last_frame = None

        incident_counts: dict[str, int] = {}

        def save_incident(reason: str) -> None:
            if last_frame is None or not cfg.debug_save_screens:
                return
            # Au plus INCIDENT_MAX captures par motif et par séance : ~50 « cœur
            # douteux » par nuit remplissaient le rapport de dépannage (18/12).
            incident_counts[reason] = incident_counts.get(reason, 0) + 1
            if incident_counts[reason] > INCIDENT_MAX:
                return
            incidents.mkdir(parents=True, exist_ok=True)
            # Nom sans accents : OpenCV écrit mal les noms non ASCII sous Windows.
            ascii_reason = unicodedata.normalize("NFKD", reason).encode("ascii", "ignore").decode()
            safe = "".join(ch if ch.isalnum() else "_" for ch in ascii_reason).strip("_")[:40]
            path = incidents / f"{time.strftime('%Y%m%d_%H%M%S')}_{safe}.jpg"
            cv2.imwrite(str(path), last_frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            log.info("  capture enregistrée : %s", path.name)

        def disarm():
            res = run_disarm(cap, mouse, cfg, calib, log_dir / "disarm", observe=observe)
            log.info("  %s", calib.summary())
            if res.outcome in ("curseur_fige", "delai") and not res.clicks:
                # Rien ne bougeait et le bot n'a jamais cliqué : était-ce bien un
                # mini-jeu ? Sinon, pas de pause, le bot relit l'écran.
                frame = cap.grab()
                if frame is not None and classify(frame).screen != Screen.DISARM:
                    log.warning("  ce n'était pas le mini-jeu : le bot relit l'écran.")
                    res.outcome = "jauge_disparue"
            return res

        def revive():
            res = run_revive(cap, mouse, cfg, learner, log_dir / "revive",
                             observe=observe or cfg.revive == "observe")
            log.info("  %s", learner.summary())
            return res

        def hearts(slots):
            return read_hearts(last_frame, slots)

        now = time.perf_counter()
        bot = self.bot = Bot(cfg, act, stats, disarm, save_incident, motion.reset, now,
                             read_hearts=hearts, flames=flames, revive=revive)
        bot.cure_only = self.cure_only
        recap_path = log_dir / "recap.txt"
        self._publish(now)

        w, h = cap.size
        log.info("Bot lancé%s. Jeu %d×%d.%s", " en OBSERVATION (aucun clic)" if observe else "",
                 w, h, f" Journal : {self.log_path.name}" if self.log_path else "")
        log.info("Profil « %s », ouvreur(s) %s. %s = pause/reprise, %s = arrêt, "
                 "%s = arrêt à la fin du tour.",
                 PROFILES[cfg.profile].name, cfg.chest_opener_slots, cfg.hotkeys["start_pause"],
                 cfg.hotkeys["stop"], cfg.hotkeys["stop_after_run"])
        log.info("Cœur : %s ; plus d'ouvreur → fin du tour puis %s.",
                 f"pas d'ouverture sous {cfg.opener_min_heart}, reprise à {cfg.opener_resume_heart}"
                 if cfg.opener_min_heart else "contrôle désactivé",
                 "attente" if cfg.when_no_opener == "wait" else "arrêt")
        log.info("Mini-jeu : %s", calib.summary())
        in_recharge = flames.recharge_times(time.time())
        log.info("Flammes : %s ; attente après %d flamme(s) en recharge (%g h chacune).",
                 f"{len(in_recharge)} en recharge, retour vers "
                 + ", ".join(time.strftime("%H:%M", time.localtime(b)) for b in in_recharge)
                 if in_recharge else "aucune en recharge",
                 cfg.flames_before_wait, cfg.flame_recharge_h)
        if cfg.stop_after_runs:
            log.info("Arrêt prévu après %d tour(s).", cfg.stop_after_runs)
        if not observe:
            if not bring_to_front(cap.window.hwnd):
                log.warning("Windows refuse de mettre le jeu devant : clique une fois dans le jeu.")
            if self.countdown:
                for i in (3, 2, 1):
                    log.info("Départ dans %d s… (lâche la souris)", i)
                    time.sleep(1)

        # En observation : chaque mesure de la minimap est notée (réglage du seuil
        # d'immobilité, voir app/bot/motion.py).
        motion_csv = None
        if observe and self.log_path is not None:
            motion_csv = open(self.log_path.with_suffix(".minimap.csv"), "w", encoding="utf-8")
            motion_csv.write("t,ecart\n")
        last_sample_t = 0.0

        last_status = last_window_check = time.perf_counter()
        # Jeu passé derrière une autre fenêtre : le bot ne clique plus et le remet
        # devant toutes les FOREGROUND_RETRY_S. Ce n'est pas une pause (seules
        # F8 / F9 en font une) : il repart tout seul dès que le jeu est devant.
        background_since: float | None = None
        last_fg_try = 0.0
        try:
            while not bot.stopped:
                t_loop = time.perf_counter()
                actions = hotkeys.poll() if hotkeys else []
                while not self._commands.empty():
                    actions.append(self._commands.get_nowait())
                for action in actions:
                    self._handle(action, t_loop, mouse)
                if bot.stopped:
                    break

                if t_loop - last_window_check > WINDOW_CHECK_S:
                    last_window_check = t_loop
                    try:
                        cap.refresh_window()
                        mouse.window = cap.window
                    except RuntimeError as e:
                        bot.pause(str(e), t_loop, capture=False)
                    if not bot.paused and visible_fraction(cap.window) < 0.9:
                        log.warning("  le jeu est en partie recouvert par une autre fenêtre")

                if not observe and not bot.paused:
                    if cfg.pause_on_mouse_move and mouse.user_moved():
                        mouse.last_set = None
                        bot.pause("souris bougée", t_loop, capture=False)
                    elif not is_foreground(cap.window.hwnd):
                        if background_since is None:
                            background_since = t_loop
                            log.warning("Le jeu n'est plus au premier plan : je le remets devant "
                                        "(F8 = pause si tu veux utiliser le PC).")
                            stats.error("jeu passé derrière une autre fenêtre")
                        if t_loop - last_fg_try >= FOREGROUND_RETRY_S:
                            last_fg_try = t_loop
                            bring_to_front(cap.window.hwnd)
                        if not is_foreground(cap.window.hwnd):
                            self._publish(t_loop)
                            time.sleep(LOOP_S)
                            continue
                    if background_since is not None and is_foreground(cap.window.hwnd):
                        log.info("Jeu de nouveau au premier plan (après %.0f s).",
                                 t_loop - background_since)
                        background_since = None
                        mouse.last_set = None
                        bot.refresh(t_loop)

                frame = cap.grab()
                if frame is None:
                    time.sleep(0.01)
                    continue
                last_frame = frame
                st = classify(frame)
                now = time.perf_counter()
                if st.screen == Screen.EXPLORATION:
                    motion.update(frame, now)
                    if motion_csv and motion.prev_t != last_sample_t:
                        last_sample_t = motion.prev_t
                        motion_csv.write(f"{time.time():.2f},{motion.last_diff:.2f}\n")
                bot.step(now, st, motion.idle_for(now))
                self._publish(now)

                if now - last_status > STATUS_EVERY_S:
                    last_status = now
                    log.info("--- %s | minimap : écart max %.1f (seuil %.1f)%s", stats.summary(),
                             motion.take_max_diff(), motion.threshold,
                             f" | EN PAUSE : {bot.paused}" if bot.paused else "")
                    stats.save(log_dir / "stats.json")
                    recap.write(recap_path, stats, flames)

                spent = time.perf_counter() - t_loop
                if spent < LOOP_S:
                    time.sleep(LOOP_S - spent)
        except KeyboardInterrupt:
            self._manual = True
            bot.stop("Ctrl+C")
        finally:
            cap.close()
            if motion_csv:
                motion_csv.close()
            stats.save(log_dir / "stats.json")
            log.info("Fin. %s", stats.summary())
            log.info("Mini-jeu : %s", calib.summary())
            if not stats.stop_reason:
                stats.stop_reason = "erreur du programme (voir le journal)"
            self.recap_text = recap.write(recap_path, stats, flames, finished=True)
            log.info("Récap (logs/recap.txt) :\n%s", self.recap_text)
            self._publish(time.perf_counter())
