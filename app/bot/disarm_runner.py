"""Mini-jeu de désamorçage, en production (appelé par la machine à états).

Différences avec l'outil de test tools/disarm_live.py (retiré le 15/12, historique git) :
- jusqu'à 2 essais (le bot n'appuie jamais sur « × », qui ferait disparaître
  un coffre lâché par un ennemi) ;
- coffre dur sans passage sûr : au bout de `disarm_bet_after_s`, on parie sur
  la réaction la plus fréquente (2e essai : `disarm_retry_bet_after_s`) ;
- entraînement : chaque clic est décalé de 0, 4, 8 ou 12 ms et la réaction
  obtenue est apprise (app/bot/calibration.py). Une fois la réaction
  maîtrisée, le bot vise l'arrêt exact dès le départ ;
- mode observation : le solveur tourne mais ne touche ni à la souris ni au
  clic ; il note ce qu'il aurait fait, et c'est toi qui joues.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

from app.bot.calibration import Calibration
from app.bot.config import Config
from app.bot.disarm_record import Recording, capture_phase, reaction_frames
from app.bot.disarm_solver import DisarmSolver, Phase
from app.core.capture import GameCapture
from app.core.input import Mouse
from app.core.layout import DISARM_BAR, DISARM_BUTTON
from app.vision.disarm_gauge import read_gauge

log = logging.getLogger("bot")

MAX_DURATION_S = 120.0       # au-delà : situation anormale
STUCK_CURSOR_S = 3.0         # curseur immobile sans clic du bot : anormal
SUCCESS_FREEZE_S = 2.0       # gel > 2 s puis disparition = réussite (2e raté : ~1,4 s)
GONE_CONFIRM_S = 1.0         # jauge absente depuis X s = mini-jeu fini


@dataclass
class DisarmResult:
    outcome: str                      # reussi, piege, jauge_disparue, observation,
    #                                   souris_bougee, curseur_fige, delai
    clicks: list[dict] = field(default_factory=list)
    duration_s: float = 0.0

    @property
    def needs_pause(self) -> bool:
        return self.outcome in ("souris_bougee", "curseur_fige", "delai")


def run_disarm(cap: GameCapture, mouse: Mouse, cfg: Config, calib: Calibration,
               log_dir: Path, observe: bool = False) -> DisarmResult:
    W, H = cap.size
    bar = DISARM_BAR.to_px(W, H)
    bx, by = DISARM_BUTTON.center_px(W, H)
    t0 = time.perf_counter()
    stamp = time.strftime("%Y%m%d_%H%M%S")

    mastered = calib.mastered()
    if not observe:
        mouse.move(bx, by)

    solver: DisarmSolver | None = None
    rec: Recording | None = None
    last_reading = None
    last_feed = 0.0
    attempt = 1
    attempt_start = t0
    offset_ms = 0
    clicks: list[dict] = []
    clicked_this_attempt = False
    observe_done = False
    gone_since: float | None = None
    outcome: str | None = None

    def new_attempt_settings() -> None:
        nonlocal offset_ms
        assert solver is not None
        if mastered is not None:
            offset_ms = mastered[0]
            solver.bet_reaction = mastered[1]       # réaction connue : on vise l'arrêt exact
        else:
            offset_ms = calib.choose_offset(cfg.disarm_training)
            solver.bet_reaction = None              # milieu des deux arrêts (sûr)

    def handle_events(events: list, now: float) -> str | None:
        nonlocal attempt, attempt_start, clicked_this_attempt
        assert solver is not None and rec is not None
        for e in events:
            if e.kind == "latency" and clicks:
                c = clicks[-1]
                p = solver._plan
                r = reaction_frames(rec, p.step, p.direction, len(rec.clicks) - 1) if p else None
                c.update(frozen_x=e.data["frozen_x"], error_px=e.data["error_px"], reaction=r,
                         capture_phase_ms=capture_phase(rec, len(rec.clicks) - 1))
                plausible = p is not None and abs(e.data["error_px"]) <= p.step + 10
                if r in (0, 1) and plausible:
                    calib.record_reaction(c["offset_ms"], r)
                    brake = (e.data["frozen_x"] - p.x_seen) * p.direction - r * p.step
                    calib.record_brake(p.step / solver.w, brake / solver.w)
                log.info("  mini-jeu : arrêt %.1f (écart %+.1f px), réaction %s",
                         e.data["frozen_x"], e.data["error_px"], r)
            elif e.kind == "fail":
                clicks[-1]["success"] = False
                err = clicks[-1].get("error_px")
                p = solver._plan
                if err is not None and p is not None and abs(err) > p.step + 10:
                    # Écart hors du modèle : le même se répète sur ce coffre.
                    solver.correction += err        # arrêt prévu d'autant plus loin
                    log.info("  mini-jeu : écart de %+.0f px, l'essai suivant vise d'autant plus tôt",
                             err)
                log.info("  mini-jeu : essai %d RATÉ (-1 fortitude)", attempt)
                attempt += 1
                attempt_start = now
                clicked_this_attempt = False
                new_attempt_settings()
            elif e.kind == "success":
                frozen_for = now - solver._frozen_since
                if attempt >= 2 and frozen_for < SUCCESS_FREEZE_S:
                    clicks[-1]["success"] = False
                    return "piege"
                clicks[-1]["success"] = True
                return "reussi"
            elif e.kind == "gone":
                return "jauge_disparue"
        return None

    try:
        while True:
            now = time.perf_counter()
            if now - t0 > MAX_DURATION_S:
                outcome = "delai"
                break
            img = cap.grab(region=bar, new_frame_only=True)
            if img is None and observe_done:
                # Écran figé après la fin du mini-jeu : la jauge reste absente.
                if gone_since is not None and now - gone_since > GONE_CONFIRM_S:
                    outcome = "observation"
                    break
                continue
            if img is None:
                # Écran inchangé : le solveur a besoin du temps qui passe pour
                # constater le gel du curseur.
                if solver is not None and last_reading is not None and now - last_feed > 0.01 \
                        and not observe_done:
                    n = len(solver.events)
                    solver.update(now, last_reading.active, last_reading.zones,
                                  last_reading.cursor_x)
                    last_feed = now
                    outcome = handle_events(solver.events[n:], now)
                    if outcome:
                        break
                continue
            reading = read_gauge(img)

            if observe_done:
                # On attend juste la fin du mini-jeu (c'est toi qui joues).
                if reading.active:
                    gone_since = None
                elif gone_since is None:
                    gone_since = now
                elif now - gone_since > GONE_CONFIRM_S:
                    outcome = "observation"
                    break
                continue

            if solver is None:
                solver = DisarmSolver(img.shape[1])
                rec = Recording(t0, img.shape[1])
                new_attempt_settings()
            assert rec is not None
            rec.add(now, reading, img)
            n = len(solver.events)
            action = solver.update(now, reading.active, reading.zones, reading.cursor_x)
            last_reading, last_feed = reading, now

            # Coffre dur : pas de passage sûr → pari sur la réaction la plus fréquente.
            if not clicked_this_attempt and solver.bet_reaction is None and \
                    solver.phase == Phase.TRACK:
                limit = calib.bet_after(cfg.disarm_bet_after_s if attempt == 1
                                        else cfg.disarm_retry_bet_after_s)
                if now - attempt_start > limit:
                    offset_ms, solver.bet_reaction, share = calib.best_bet()
                    log.info("  mini-jeu : pas de passage sûr en %.1f s, pari sur réaction %d "
                             "(décalage %d ms, ~%.0f %% de chances)",
                             limit, solver.bet_reaction, offset_ms, share * 100)

            # Curseur immobile alors que le bot n'a pas cliqué : anormal.
            if not observe and solver.phase in (Phase.WAIT_ZONES, Phase.TRACK) and \
                    solver._last_x is not None and now - solver._last_change_t > STUCK_CURSOR_S:
                outcome = "curseur_fige"
                break

            if action == "CLICK":
                p = solver._plan
                info = {"attempt": attempt, "offset_ms": offset_ms,
                        "bet": solver.bet_reaction, "t": round(now - t0, 3),
                        "step": round(p.step, 2) if p else None,
                        "zone": (p.zone.a, p.zone.b) if p else None,
                        "predicted_x": round(p.predicted_x, 1) if p else None}
                if observe:
                    log.info("  mini-jeu (observation) : le bot aurait cliqué à +%.2f s, "
                             "zone %s, arrêt visé %s", now - t0, info["zone"], info["predicted_x"])
                    clicks.append(info)
                    observe_done = True
                    continue
                if mouse.user_moved():
                    if cfg.pause_on_mouse_move:
                        outcome = "souris_bougee"
                        break
                    # Souris déplacée (chat, petit geste) : on la remet sur Disarm.
                    mouse.move(bx, by)
                    log.info("  mini-jeu : souris déplacée, remise sur le bouton avant le clic")
                if offset_ms:
                    target = now + offset_ms / 1000
                    while time.perf_counter() < target:
                        pass
                mouse.click_now()
                rec.clicks.append((time.perf_counter(), bx, by))
                clicks.append(info)
                clicked_this_attempt = True
                log.info("  mini-jeu : clic essai %d (décalage %d ms%s), zone %s",
                         attempt, offset_ms,
                         f", pari r={solver.bet_reaction}" if solver.bet_reaction is not None else "",
                         info["zone"])

            outcome = handle_events(solver.events[n:], now)
            if outcome:
                break
            if solver.phase == Phase.DONE:
                # Jauge disparue sans passer par un clic du bot (coffre fait à
                # la main en observation, ou fermé par le jeu).
                outcome = "observation" if observe else "jauge_disparue"
                break
    finally:
        duration = time.perf_counter() - t0
        if rec is not None and solver is not None:
            calib.save()
            try:
                rec.save(log_dir / f"{stamp}_disarm", solver.events,
                         {"outcome": outcome, "observe": observe, "clicks": clicks,
                          "mastered": mastered, "game_size": [W, H]})
            except OSError as e:
                log.warning("enregistrement du mini-jeu impossible : %s", e)

    return DisarmResult(outcome or "jauge_disparue", clicks, duration)
