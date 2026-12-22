"""Ce que le bot apprend du mini-jeu au fil des coffres (calibration.json).

Après un clic, le jeu réagit à l'image suivante (r = 0) ou une image plus
tard (r = 1), sans qu'on sache encore pourquoi (§5.3 quater). En mode
entraînement, le bot décale volontairement son clic de 0, 4, 8 ou 12 ms
après l'image vue, et note la réaction obtenue pour chaque décalage. Si un
décalage donne toujours la même réaction, la réaction est « maîtrisée » :
le bot vise alors l'arrêt exact, et les coffres les plus durs deviennent sûrs.

Le fichier est propre à chaque PC (non versionné).
"""
from __future__ import annotations

import json
import os
import random
from pathlib import Path
from app.paths import DATA

CALIBRATION_PATH = DATA / "calibration.json"

OFFSETS_MS = (0, 4, 8, 12)
MASTER_MIN_SAMPLES = 12      # clics minimum sur un décalage avant de lui faire confiance
MASTER_MIN_SHARE = 0.95      # part minimale de la même réaction : on vise l'arrêt exact d'office
# Presque maîtrisé (28 sur 30 au mieux chez le frère, 67 paris après 4 s en une
# séance) : le bot cherche d'abord un clic sûr (2 % de ratés), mais parie plus
# tôt. Viser d'office à 90 % coûterait jusqu'à 10 % de ratés sur les zones
# moyennes, là où un clic sûr existe.
QUICK_BET_SHARE = 0.90
QUICK_BET_S = 1.5
BRAKE_KEEP = 50              # mesures de freinage gardées par vitesse
REACTION_KEEP = 30           # réactions gardées par décalage (les plus récentes). Avant
                             # le 18/12 tout s'additionnait : chez le frère, 31 vieux « r1 »
                             # bloquaient à 76 % alors que 142 mesures d'affilée disaient r0
                             # → jamais « maîtrisée », 97 paris et ~1 h 40 d'attente par nuit.

# Point de départ : les 8 clics du bot du 12/12 (sans décalage).
# Réactions : liste des dernières mesures (0 ou 1) par décalage.
SEED = {"reactions": {"0": [0, 0, 0, 0, 0, 1, 1, 1]}, "brake": {}}


class Calibration:
    def __init__(self, path: Path = CALIBRATION_PATH, rng: random.Random | None = None):
        self.path = path
        self.rng = rng or random.Random()
        self.data = json.loads(json.dumps(SEED))
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                for off, v in loaded.get("reactions", {}).items():
                    # Ancien format (totaux depuis le début) : oublié, on réapprend.
                    if isinstance(v, list):
                        self.data["reactions"][off] = [int(r) for r in v if r in (0, 1)][-REACTION_KEEP:]
                    elif isinstance(v, dict):
                        self.data["reactions"].pop(off, None)
                self.data["brake"].update(loaded.get("brake", {}))
            except (OSError, ValueError):
                pass   # fichier abîmé : on repart du point de départ

    # --------------------------------------------------------------- réaction
    def counts(self, offset_ms: int) -> tuple[int, int]:
        lst = self.data["reactions"].get(str(offset_ms), [])
        return lst.count(0), lst.count(1)

    def record_reaction(self, offset_ms: int, r: int) -> None:
        if r not in (0, 1):
            return   # 2 images ou plus : mesure douteuse, on ne l'apprend pas
        lst = self.data["reactions"].setdefault(str(offset_ms), [])
        lst.append(r)
        del lst[:-REACTION_KEEP]

    def bet_after(self, limit_s: float) -> float:
        """Attente d'un clic sûr avant de parier : raccourcie si une réaction
        est presque maîtrisée."""
        return min(limit_s, QUICK_BET_S) if self.mastered(QUICK_BET_SHARE) else limit_s

    def mastered(self, min_share: float = MASTER_MIN_SHARE) -> tuple[int, int] | None:
        """(décalage, réaction) si un décalage donne toujours la même réaction."""
        best = None
        for off in OFFSETS_MS:
            n0, n1 = self.counts(off)
            n = n0 + n1
            if n < MASTER_MIN_SAMPLES:
                continue
            r, k = (0, n0) if n0 >= n1 else (1, n1)
            share = k / n
            if share >= min_share and (best is None or share > best[2]):
                best = (off, r, share)
        return (best[0], best[1]) if best else None

    def preferred_reaction(self, offset_ms: int) -> int:
        """Réaction la plus fréquente pour ce décalage (0 si on ne sait pas)."""
        n0, n1 = self.counts(offset_ms)
        return 1 if n1 > n0 else 0

    def best_bet(self) -> tuple[int, int, float]:
        """Pari sur un coffre dur : (décalage, réaction, part estimée) avec la
        réaction la plus prévisible connue. On ne parie jamais sur un
        décalage d'entraînement jamais mesuré (vu le 12/12 : pari à 8 ms,
        0 mesure, raté)."""
        best = None
        for off in OFFSETS_MS:
            n0, n1 = self.counts(off)
            r, k = (0, n0) if n0 >= n1 else (1, n1)
            score = k / (n0 + n1 + 2)          # pénalise les petits nombres de mesures
            if best is None or score > best[3]:
                best = (off, r, (k + 1) / (n0 + n1 + 2), score)
        return best[:3]

    def choose_offset(self, training: bool) -> int:
        m = self.mastered()
        if m is not None and not training:
            return m[0]
        if training:
            return self.rng.choice(OFFSETS_MS)
        return 0

    # --------------------------------------------------------------- freinage
    def record_brake(self, step_frac: float, brake_frac: float) -> None:
        key = f"{step_frac:.4f}"
        lst = self.data["brake"].setdefault(key, [])
        lst.append(round(brake_frac, 5))
        del lst[:-BRAKE_KEEP]

    # ----------------------------------------------------------------- disque
    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def summary(self) -> str:
        parts = []
        for off in OFFSETS_MS:
            n0, n1 = self.counts(off)
            if n0 + n1:
                parts.append(f"{off} ms : {n0}×r0 / {n1}×r1")
        m = self.mastered()
        state = f"maîtrisée ({m[0]} ms → r={m[1]})" if m else "pas encore maîtrisée"
        return f"réaction {state} ; " + ", ".join(parts)
