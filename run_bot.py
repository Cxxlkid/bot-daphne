"""Lance le bot.

Usage :
    .venv\\Scripts\\python run_bot.py                 (mode réel)
    .venv\\Scripts\\python run_bot.py --observation   (aucun clic : le bot dit ce qu'il ferait)

Touches : F8 = pause / reprise, F9 = arrêt (aussi Ctrl+C dans la console).
Réglages : config.json. Journal : logs/. Récap pour l'utilisateur :
logs/recap.txt. Ce que le bot apprend du mini-jeu : calibration.json.
Flammes utilisées (Rise again) : flammes.json.
"""
from __future__ import annotations

import argparse
import logging
import sys
import time
import unicodedata
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from app.bot import config as config_mod  # noqa: E402
from app.bot.calibration import Calibration  # noqa: E402
from app.bot import recap  # noqa: E402
from app.bot.disarm_runner import run_disarm  # noqa: E402
from app.bot.revive_learn import ReviveLearner  # noqa: E402
from app.bot.revive_runner import run_revive  # noqa: E402
from app.bot.flames import Flames  # noqa: E402
from app.bot.hotkeys import Hotkeys  # noqa: E402
from app.bot.machine import Bot  # noqa: E402
from app.bot.motion import MotionDetector  # noqa: E402
from app.bot.stats import Stats  # noqa: E402
from app.core.capture import GameCapture  # noqa: E402
from app.core.input import Mouse, key_press  # noqa: E402
from app.core.layout import Box  # noqa: E402
from app.core.window import bring_to_front, is_foreground, visible_fraction  # noqa: E402
from app.vision.hearts import read_hearts  # noqa: E402
from app.vision.screens import Screen, classify  # noqa: E402

LOOP_S = 0.1
STATUS_EVERY_S = 60.0
WINDOW_CHECK_S = 5.0
FOREGROUND_RETRY_S = 2.0

log = logging.getLogger("bot")


def setup_logging(log_dir: Path) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"bot_{time.strftime('%Y%m%d_%H%M%S')}.log"
    fmt = logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S")
    fh = logging.FileHandler(path, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    log.setLevel(logging.INFO)
    log.addHandler(fh)
    log.addHandler(sh)
    return path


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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--observation", action="store_true",
                    help="aucun clic, aucune touche : le bot note ce qu'il ferait")
    ap.add_argument("--tours", type=int, default=None,
                    help="s'arrêter après ce nombre de tours (remplace config.json)")
    ap.add_argument("--soin", action="store_true",
                    help="test : soigner le poison puis s'arrêter, sans déplacer le groupe")
    args = ap.parse_args()
    observe = args.observation

    log_dir = ROOT / "logs"
    log_path = setup_logging(log_dir)
    try:
        cfg = config_mod.load()
    except ValueError as e:
        log.error("Réglages invalides : %s", e)
        return
    if args.tours is not None:
        cfg.stop_after_runs = args.tours
    calib = Calibration()
    flames = Flames(recharge_h=cfg.flame_recharge_h, before_wait=cfg.flames_before_wait)
    stats = Stats()
    cap = GameCapture(cfg.game_window_title)
    mouse = Mouse(cap.window)
    act = GameActuator(cap, mouse, observe)
    motion = MotionDetector()
    hotkeys = Hotkeys(cfg.hotkeys)
    incidents = log_dir / "incidents"
    last_frame = None

    def save_incident(reason: str) -> None:
        if last_frame is None or not cfg.debug_save_screens:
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
        return res

    learner = ReviveLearner()

    def revive():
        res = run_revive(cap, mouse, cfg, learner, log_dir / "revive",
                         observe=observe or cfg.revive == "observe")
        log.info("  %s", learner.summary())
        return res

    def hearts(slots):
        return read_hearts(last_frame, slots)

    now = time.perf_counter()
    bot = Bot(cfg, act, stats, disarm, save_incident, motion.reset, now, read_hearts=hearts,
              flames=flames, revive=revive)
    bot.cure_only = args.soin
    recap_path = log_dir / "recap.txt"

    w, h = cap.size
    log.info("Bot lancé%s. Jeu %d×%d. Journal : %s", " en OBSERVATION (aucun clic)" if observe else "",
             w, h, log_path.name)
    log.info("Étage(s) %s, ouvreur(s) %s. %s = pause/reprise, %s = arrêt.",
             cfg.floors, cfg.chest_opener_slots, cfg.hotkeys["start_pause"], cfg.hotkeys["stop"])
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
        for i in (3, 2, 1):
            log.info("Départ dans %d s… (lâche la souris)", i)
            time.sleep(1)

    # En observation : chaque mesure de la minimap est notée (réglage du seuil
    # d'immobilité, voir app/bot/motion.py).
    motion_csv = None
    if observe:
        motion_csv = open(log_path.with_suffix(".minimap.csv"), "w", encoding="utf-8")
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
            for action in hotkeys.poll():
                if action == "stop":
                    bot.stop("touche d'arrêt")
                elif action == "start_pause":
                    if bot.paused:
                        mouse.last_set = None
                        bot.resume(t_loop)
                    else:
                        bot.pause("touche pause", t_loop, capture=False)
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
        text = recap.write(recap_path, stats, flames, finished=True)
        log.info("Récap (logs/recap.txt) :\n%s", text)


if __name__ == "__main__":
    main()
