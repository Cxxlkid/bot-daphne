"""Résurrection d'un compagnon mort en combat (appelé par la machine à états).

Déroulé (mesures du 13/12/2026, docs/CONCEPTION.md « Résurrection ») :
1. Écran repéré par le bouton « ⊗ » en bas à droite. Le bot ne touche
   JAMAIS à ce bouton ni à Échap : le perso resterait mort jusqu'au retour
   en ville. Il ne fait rien d'autre que les clics décrits ici.
2. PV du perso principal (barre du haut) : un raté lui coûte ≈ 180 PV. Sous
   `revive_min_hp` (part de la barre), le bot ne tente rien et attend que
   l'interface se ferme toute seule.
3. Vue large (sphère bleue autour du corps) : un clic sur le corps ouvre le
   gros plan. L'interface ne reste ouverte qu'un temps limité : on agit vite.
4. Gros plan : si les cercles s'éloignent du centre, un clic au centre lance
   le mini-jeu ; s'ils se resserrent, il est lancé.
5. Le bot suit le cercle qui se resserre (mouvement entre deux images : ça
   marche aussi quand l'écran vire au rouge), prédit l'instant où il sera
   dans l'orange et clique à cet instant moins la latence apprise.
6. Réussite : l'interface se ferme sans perte de PV. Raté : les PV baissent ;
   le bot retente si les PV le permettent encore (`revive_max_attempts`).
   Les cercles repartent seuls : sous `revive_min_hp`, il retente quand même
   si un raté de plus ne peut pas tuer le perso principal (l'entrée du
   mini-jeu, 163 PV, est déjà payée).
7. L'interface ne se ferme PAS forcément seule (26/12 : 3 h 40 à 30 % de PV) :
   `still_open` prévient la machine à états, qui met en pause.

Chaque passage est enregistré (logs/revive/<date>/ : images du gros plan,
rayons mesurés, clic, résultat) et la latence est apprise (revive_learn.py).
"""
from __future__ import annotations

import csv
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median

import cv2
import numpy as np

from app.bot.config import Config
from app.bot.revive_learn import ReviveLearner
from app.core.capture import GameCapture
from app.core.input import Mouse
from app.core.layout import REF_H, Box
from app.vision.revive import (RING_CENTER, motion_ring, orange_radius, read_mc_hp,
                               ring_region, trend)
from app.vision.templates import T, match

log = logging.getLogger("bot")

# Corps du compagnon dans la vue large (≈ 1285, 785 en 2560×1440, au cœur de
# la sphère bleue).
REVIVE_CORPSE = Box("center", -16, 29, 40, 40)

IDENTIFY_S = 1.0          # observation avant de décider vue large / gros plan
MAX_CORPSE_CLICKS = 2
MAX_START_CLICKS = 1      # un clic au mauvais moment = un essai raté : on ne recommence pas
TRACK_MAX_S = 6.0         # suivi d'un essai : au-delà, on réobserve
OUTCOME_MAX_S = 3.0       # attente du verdict après un clic
HP_DROP = 0.08            # baisse de la barre de PV = raté
GONE_CONFIRM_S = 0.6      # « ⊗ » absent depuis X s = interface fermée
WAIT_CLOSE_MAX_S = 120.0  # attente sans rien faire que l'interface se ferme
CHECK_EVERY_S = 0.25      # contrôle « ⊗ » + PV pendant le suivi
DEFAULT_AIM = 6.0         # rayon visé (px de référence) si l'orange n'est pas mesuré
LATE_S = 0.012            # clic prévu déjà passé de plus de X s : on attend le cercle suivant
MAX_UNCLEAR = 4           # observations ambiguës d'affilée avant d'abandonner
MISS_COST = 0.28          # PV perdus par raté (163 à 180 sur 652) tant qu'ils ne sont pas mesurés
MISS_MARGIN = 0.03        # PV à garder en plus après un raté
MAX_SPEEDUP = 1.4         # vitesse des 4 derniers points / vitesse de tout le passage, au plus
SAVE_EVERY = 2            # images du gros plan gardées (1 sur N)


@dataclass
class ReviveResult:
    outcome: str        # reussi, rate, pv_trop_bas, ferme, observation, perso_mort, delai
    attempts: list[dict] = field(default_factory=list)
    duration_s: float = 0.0
    still_open: bool = False    # l'interface est toujours là (attente dépassée)

    @property
    def revived(self) -> bool:
        return self.outcome == "reussi"


class RingTimer:
    """Prédit l'instant du clic à partir des rayons (px de référence) du cercle
    qui se resserre. Fonction pure : testée sur les enregistrements."""

    def __init__(self, aim: float, latency_s: float, horizon_s: float = 0.045,
                 vmin: float = -3000.0, vmax: float = -250.0):
        self.aim = aim
        self.latency = latency_s
        self.horizon = horizon_s
        self.vmin, self.vmax = vmin, vmax
        self.run: list[tuple[float, float]] = []
        self.last_v: float | None = None

    def feed(self, t: float, r: float) -> float | None:
        """Renvoie l'heure du clic quand elle tombe dans les `horizon_s` qui
        viennent, sinon None (on attend l'image suivante)."""
        if self.run:
            last = self.run[-1][1]
            if r > last + 30:            # nouveau cercle au bord : nouvelle suite
                self.run = []
            elif r > last - 3:           # image répétée ou bruit
                return None
        self.run.append((t, r))
        pts = self.run[-4:]
        if len(pts) < 3 or r < self.aim + 12:
            return None
        ts = np.array([p[0] for p in pts])
        rs = np.array([p[1] for p in pts])
        if ts[-1] - ts[0] <= 0:
            return None
        v = float(np.polyfit(ts - ts[0], rs, 1)[0])
        if not self.vmin <= v <= self.vmax:
            return None
        if len(self.run) > 4:
            # Trou de capture : une vieille image puis des images rapprochées font
            # croire à un cercle bien plus rapide (26/12 : 1840 px/s mesurés pour
            # ≈ 1100, clic trop tôt, raté). On borne par la vitesse du passage.
            t8, r8 = np.array(self.run[-8:]).T
            v = max(v, MAX_SPEEDUP * float(np.polyfit(t8 - t8[0], r8, 1)[0]))
            if v > self.vmax:
                return None
        self.last_v = v
        t_click = t + (r - self.aim) / -v - self.latency
        return t_click if t_click - t <= self.horizon else None


def _close_button(frame: np.ndarray) -> bool:
    tpl = T["revive_close"]
    return match(frame, tpl)[0] >= tpl.threshold


def run_revive(cap: GameCapture, mouse: Mouse, cfg: Config, learner: ReviveLearner,
               log_dir: Path, observe: bool = False) -> ReviveResult:
    W, H = cap.size
    s = H / REF_H
    region = ring_region(W, H)
    cx, cy = RING_CENTER.center_px(W, H)
    t0 = time.perf_counter()
    out_dir = log_dir / time.strftime("%Y%m%d_%H%M%S")
    attempts: list[dict] = []
    trace: list[tuple] = []          # (t, événement, rayon, force)
    frames: list[tuple[float, np.ndarray]] = []
    n_frames = 0

    def now() -> float:
        return time.perf_counter() - t0

    def note(event: str, r=None, f=None) -> None:
        trace.append((round(now(), 4), event, r, None if f is None else round(f, 2)))

    def full() -> np.ndarray:
        while True:
            img = cap.grab()
            if img is not None:
                return img

    def ring_img() -> np.ndarray | None:
        nonlocal n_frames
        img = cap.grab(region=region, new_frame_only=True)
        if img is not None:
            n_frames += 1
            if n_frames % SAVE_EVERY == 0 and len(frames) < 600:
                frames.append((now(), img))
        return img

    def check() -> tuple[bool, float | None]:
        f = full()
        return _close_button(f), read_mc_hp(f)

    def wait_closed(reason: str) -> str:
        """Ne rien faire jusqu'à la fermeture de l'interface (jamais Échap / ⊗)."""
        nonlocal still_open
        log.info("  résurrection : %s, le bot attend que l'interface se ferme seule", reason)
        gone_since = None
        while now() < WAIT_CLOSE_MAX_S:
            f = full()
            if _close_button(f):
                gone_since = None
            elif gone_since is None:
                gone_since = now()
            elif now() - gone_since > GONE_CONFIRM_S:
                return "ferme"
            time.sleep(0.2)
        still_open = True
        return "delai"

    def observe_rings(seconds: float) -> tuple[list[tuple[float, float]], list[float]]:
        samples, oranges = [], []
        prev = None
        end = now() + seconds
        while now() < end:
            img = ring_img()
            if img is None:
                continue
            o = orange_radius(img, s)
            if o is not None:
                oranges.append(o)
            if prev is not None:
                r, fr = motion_ring(prev, img, s)
                note("obs", r, fr)
                if r is not None:
                    samples.append((now(), r))
            prev = img
        return samples, oranges

    outcome: str | None = None
    still_open = False
    miss_cost = MISS_COST
    corpse_clicks = start_clicks = unclear = 0
    started = False           # cercles vers le centre vus : entrée du mini-jeu payée
    try:
        visible, hp = check()
        note(f"debut hp={hp}")
        log.info("  résurrection : PV du perso principal %s",
                 "illisibles" if hp is None else f"{hp:.0%}")
        if not visible:
            outcome = "ferme"
        while outcome is None:
            low = (hp is None or hp < cfg.revive_min_hp) and not cfg.revive_even_if_mc_dies
            # Mini-jeu déjà payé et un raté de plus ne tue pas : on continue.
            if low and not (started and hp is not None and hp > miss_cost + MISS_MARGIN):
                outcome = "pv_trop_bas"
                log.warning("Résurrection pas tentée : PV du perso principal %s, minimum "
                            "réglé %.0f %% (un raté coûte ≈ 180 PV). Le bot attend que "
                            "l'interface se ferme seule (jusqu'à ~2 min) ; réglage : "
                            "Réglages → « PV minimum du perso principal ».",
                            "illisibles" if hp is None else f"{hp:.0%}", cfg.revive_min_hp * 100)
                wait_closed(f"PV {'illisibles' if hp is None else f'{hp:.0%}'} "
                            f"(minimum {cfg.revive_min_hp:.0%})")
                break
            if len([a for a in attempts if a.get("result") == "ko"]) >= cfg.revive_max_attempts:
                outcome = "rate"
                wait_closed(f"{cfg.revive_max_attempts} essai(s) ratés")
                break

            samples, oranges = observe_rings(IDENTIFY_S)
            tr = trend(samples)
            if tr.kind is None and tr.inward >= 1 and tr.outward == 0:
                # Un seul cercle vers le centre : à 30 fps (PC du frère, 19-20/12) un
                # passage dure ~0,5 s et la 1re seconde n'en montre qu'un. Une seconde
                # de plus avant de décider ; sinon le « clic de départ » tombe en plein
                # mini-jeu (= essai raté, PV 100 → 50 → 25 %).
                more, more_o = observe_rings(IDENTIFY_S)
                samples, oranges = samples + more, oranges + more_o
                tr = trend(samples)
                if tr.kind is None and tr.inward >= 1 and tr.outward == 0:
                    tr.inward = max(tr.inward, 2)       # cercles vers le centre seulement
            orange = median(oranges) if len(oranges) >= 5 else None
            note(f"vue {tr.kind} in={tr.inward} out={tr.outward} orange={orange}")
            visible, hp_now = check()
            if not visible:
                outcome = "ferme"
                break
            if hp_now is not None:
                hp = hp_now

            if tr.kind != "in":
                if low or (tr.inward > 0 and tr.kind != "out"):
                    # Cercles vers le centre mêlés à du bruit : jamais de clic de
                    # départ en plein mini-jeu, on réobserve (borné). PV bas : on ne
                    # paie pas une nouvelle entrée non plus.
                    unclear += 1
                    if unclear > MAX_UNCLEAR:
                        outcome = "delai"
                        wait_closed("cercles illisibles")
                        break
                    continue
                if orange is not None or tr.kind == "out":
                    # Gros plan en attente : un clic au centre lance le mini-jeu.
                    if start_clicks >= MAX_START_CLICKS:
                        outcome = "delai"
                        wait_closed("le mini-jeu ne démarre pas")
                        break
                    start_clicks += 1
                    log.info("  résurrection : gros plan, clic de départ au centre")
                    if observe:
                        outcome = "observation"
                        break
                    mouse.click(cx, cy)
                    note("clic_depart")
                else:
                    # Vue large : clic sur le corps pour ouvrir le gros plan.
                    if corpse_clicks >= MAX_CORPSE_CLICKS:
                        outcome = "delai"
                        wait_closed("le gros plan ne s'ouvre pas")
                        break
                    corpse_clicks += 1
                    log.info("  résurrection : vue large, clic sur le corps")
                    if observe:
                        outcome = "observation"
                        break
                    mouse.click(*REVIVE_CORPSE.center_px(W, H))
                    note("clic_corps")
                continue

            # Mini-jeu lancé : on chronomètre le clic.
            started = True
            lat_ms = learner.choose_latency()
            aim = max(4.0, min(30.0, orange * 0.5)) if orange is not None else DEFAULT_AIM
            timer = RingTimer(aim, lat_ms / 1000)
            info = {"attempt": len(attempts) + 1, "latency_ms": lat_ms, "aim": round(aim, 1),
                    "orange": orange, "hp_before": None if hp is None else round(hp, 3),
                    "learn": orange is None or orange >= 15}
            log.info("  résurrection : essai %d, cercle orange %s, visée %.0f px, latence %d ms",
                     info["attempt"], "non mesuré" if orange is None else f"≈{orange:.0f} px",
                     aim, lat_ms)
            if not observe:
                mouse.move(cx, cy)
            prev, t_click, last_check = None, None, now()
            track_end = now() + TRACK_MAX_S
            while now() < track_end:
                img = ring_img()
                if img is None:
                    continue
                if prev is not None:
                    r, fr = motion_ring(prev, img, s)
                    note("suivi", r, fr)
                    if r is not None:
                        t_click = timer.feed(now(), r)
                        if t_click is not None and now() > t_click + LATE_S:
                            note("trop_tard", r)        # image arrivée trop tard : cercle suivant
                            timer.run, t_click = [], None
                        if t_click is not None:
                            info.update(r_seen=r, v=round(timer.last_v or 0), t=round(now(), 3))
                            break
                prev = img
                # Contrôle « ⊗ » (capture complète, plus lente) seulement loin du clic.
                approaching = timer.run and timer.run[-1][1] < 150
                if now() - last_check > CHECK_EVERY_S and not approaching:
                    last_check = now()
                    visible, _ = check()
                    if not visible:
                        break
            if t_click is None:
                visible, _ = check()
                if not visible:
                    outcome = "ferme"
                    break
                log.info("  résurrection : pas de passage net du cercle, nouvelle observation")
                continue

            if observe:
                log.info("  résurrection (observation) : le bot aurait cliqué à +%.3f s "
                         "(cercle à %.0f px, %.0f px/s)", t_click, info["r_seen"], info["v"])
                info["result"] = "observation"
                attempts.append(info)
                outcome = "observation"
                break
            while now() < t_click:
                pass
            mouse.click_now()
            note("clic", info["r_seen"])
            info["clicked"] = round(now(), 4)

            # Verdict : interface fermée sans perte de PV = réussite ; PV en baisse = raté.
            result, gone_since = None, None
            end = now() + OUTCOME_MAX_S
            while now() < end and result is None:
                ring_img()                          # images juste après le clic
                visible, hp_after = check()
                if hp is not None and hp_after is not None and hp_after < hp - HP_DROP:
                    result = "ko"
                    miss_cost = max(0.2, hp - hp_after)
                    info["hp_after"] = round(hp_after, 3)
                    hp = hp_after
                elif visible:
                    gone_since = None
                elif gone_since is None:
                    gone_since = now()
                elif now() - gone_since > GONE_CONFIRM_S:
                    result = "ok"
            if result is None:
                result = "ko?"                      # ni fermé ni PV en baisse : on réobserve
            info["result"] = result
            attempts.append(info)
            learner.record(info)
            log.info("  résurrection : essai %d %s", info["attempt"],
                     {"ok": "RÉUSSI", "ko": "RATÉ (PV du perso principal en baisse)",
                      "ko?": "sans effet visible"}[result])
            if result == "ok":
                outcome = "reussi"
            elif hp is not None and hp <= 0.02:
                outcome = "perso_mort"
    finally:
        duration = now()
        learner.save()
        _save(out_dir, trace, frames, {"outcome": outcome, "attempts": attempts,
                                       "game_size": [W, H], "observe": observe})

    return ReviveResult(outcome or "ferme", attempts, duration, still_open)


def _save(out_dir: Path, trace: list, frames: list, info: dict) -> None:
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "trace.csv", "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(trace)
        (out_dir / "info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False),
                                           encoding="utf-8")
        for t, img in frames:
            cv2.imwrite(str(out_dir / f"{t:07.3f}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    except OSError as e:
        log.warning("enregistrement de la résurrection impossible : %s", e)
