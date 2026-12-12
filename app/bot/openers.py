"""Choix de l'ouvreur selon son cœur (fortitude). Voir CONCEPTION
« Ouvreur de secours » et l'étape E.

- Les cœurs lus sur « Who will open it? » ne sont retenus que s'ils restent
  identiques pendant STABLE_S (la fenêtre s'anime en s'ouvrant).
- Ouvreur choisi : le premier de la liste dont le cœur est ≥ opener_min_heart
  (0 = pas de contrôle) et qui n'a pas été refusé par le jeu récemment.
- Entre deux lectures, le cœur est estimé : +1 point toutes les 5 minutes.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from app.bot.config import Config
from app.bot.stats import Stats

log = logging.getLogger("bot")

STABLE_S = 0.5               # cœurs identiques pendant ce temps avant de choisir
RECOVERY_S_PER_POINT = 300   # +1 point de cœur toutes les 5 min (confirmé par l'utilisateur)


@dataclass
class Heart:
    value: int
    t: float                 # moment de la lecture


class Openers:
    def __init__(self, cfg: Config, stats: Stats):
        self.cfg = cfg
        self.stats = stats
        self.hearts: dict[int, Heart] = {}
        self.refused_until: dict[int, float] = {}
        self._candidate: tuple | None = None
        self._candidate_since = 0.0
        self._last_choice: dict | None = None   # coffre en cours : ouvreur, cœur avant, résultat

    # ------------------------------------------------------------ lecture
    def reset_reading(self) -> None:
        self._candidate = None

    def observe(self, now: float, values: dict[int, int | None]) -> dict[int, int | None] | None:
        """Nouvelle lecture des cœurs. Renvoie les valeurs une fois stables
        depuis STABLE_S, sinon None."""
        key = tuple(sorted(values.items()))
        if key != self._candidate:
            self._candidate, self._candidate_since = key, now
            return None
        if now - self._candidate_since < STABLE_S:
            return None
        for slot, v in values.items():
            if v is not None:
                self.hearts[slot] = Heart(v, now)
                self.stats.hearts[str(slot)] = v
        self._report_change(values)
        return dict(values)

    def estimate(self, slot: int, now: float) -> float | None:
        h = self.hearts.get(slot)
        if h is None:
            return None
        return min(100.0, h.value + (now - h.t) / RECOVERY_S_PER_POINT)

    # ------------------------------------------------------------- choix
    def available(self, slot: int, now: float) -> bool:
        return now >= self.refused_until.get(slot, -1e9)

    def choose(self, now: float, values: dict[int, int | None],
               check_hearts: bool = True) -> int | None:
        floor = self.cfg.opener_min_heart if check_hearts else 0
        for slot in self.cfg.chest_opener_slots:
            if not self.available(slot, now):
                continue
            if floor <= 0:
                return slot
            v = values.get(slot)
            if v is not None and v >= floor:
                return slot
        return None

    def chose(self, slot: int, values: dict[int, int | None]) -> None:
        self._last_choice = {"slot": slot, "before": values.get(slot), "outcome": "ouvert"}

    def note_outcome(self, outcome: str) -> None:
        if self._last_choice:
            self._last_choice["outcome"] = outcome

    def refuse(self, slot: int, now: float) -> None:
        self.refused_until[slot] = now + self.cfg.opener_refused_cooldown_min * 60
        self._last_choice = None

    def _report_change(self, values: dict[int, int | None]) -> None:
        """Au coffre suivant : combien le coffre précédent a coûté."""
        c, self._last_choice = self._last_choice, None
        if not c or c["before"] is None or values.get(c["slot"]) is None:
            return
        after = values[c["slot"]]
        delta = after - c["before"]
        self.stats.heart_changes.append({"slot": c["slot"], "before": c["before"],
                                         "after": after, "outcome": c["outcome"]})
        del self.stats.heart_changes[:-200]
        if delta:
            log.info("  cœur ouvreur %d : %d → %d (%+d) depuis le coffre précédent (%s)",
                     c["slot"], c["before"], after, delta, c["outcome"])

    # ------------------------------------------------------------ attente
    def resume_eta(self, now: float) -> float:
        """Secondes avant qu'un ouvreur soit de nouveau utilisable
        (cœur estimé ≥ opener_resume_heart, et plus mis de côté)."""
        best = None
        for slot in self.cfg.chest_opener_slots:
            wait = max(0.0, self.refused_until.get(slot, 0.0) - now)
            if self.cfg.opener_min_heart > 0:
                est = self.estimate(slot, now)
                if est is None:
                    est = float(self.cfg.opener_resume_heart)   # jamais lu : on tentera
                wait = max(wait, (self.cfg.opener_resume_heart - est) * RECOVERY_S_PER_POINT)
            best = wait if best is None else min(best, wait)
        return best or 0.0

    def describe(self, now: float) -> str:
        parts = []
        for slot in self.cfg.chest_opener_slots:
            est = self.estimate(slot, now)
            txt = f"ouvreur {slot} ≈ {est:.0f}" if est is not None else f"ouvreur {slot} = ?"
            if not self.available(slot, now):
                txt += f" (mis de côté encore {(self.refused_until[slot] - now) / 60:.0f} min)"
            parts.append(txt)
        return ", ".join(parts)
