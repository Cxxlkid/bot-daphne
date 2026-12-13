"""Flammes de résurrection (« Rise again ») utilisées par le bot.

Chaque flamme utilisée est notée avec son heure dans flammes.json : le bot
s'en souvient d'une session à l'autre (relancer le bot pendant la recharge ne
remet pas le compteur à zéro). Heures en secondes depuis 1970 (time.time()).

Règle (décidée par l'utilisateur, voir CONCEPTION « Défaite ») : une flamme
se recharge `flame_recharge_h` heures après son utilisation. Quand
`flames_before_wait` flammes sont en recharge, le bot finit le tour en cours
puis attend à la sélection d'étage qu'il n'en reste plus que
`flames_before_wait - 1` en recharge (avec les réglages par défaut : 2e
défaite → attente jusqu'à 3 h après la 1re flamme).
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

log = logging.getLogger("bot")

ROOT = Path(__file__).resolve().parents[2]
FLAMES_PATH = ROOT / "flammes.json"
KEEP = 50                    # on garde l'historique des 50 dernières flammes


class Flames:
    def __init__(self, path: Path | None = FLAMES_PATH, recharge_h: float = 3.0,
                 before_wait: int = 2):
        self.path = path
        self.recharge_s = recharge_h * 3600
        self.before_wait = before_wait
        self.uses: list[float] = []
        if path is not None and path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                self.uses = sorted(float(t) for t in data.get("uses", []))
            except (ValueError, TypeError, AttributeError) as e:
                log.warning("flammes.json illisible (%s) : historique des flammes ignoré", e)

    def use(self, t: float) -> None:
        self.uses.append(t)
        del self.uses[:-KEEP]
        self._save()

    def recharging(self, t: float) -> list[float]:
        """Heures d'utilisation des flammes encore en recharge à l'instant t."""
        return [u for u in self.uses if t - u < self.recharge_s]

    def recharge_times(self, t: float) -> list[float]:
        """Heures (time.time()) où les flammes en recharge reviendront."""
        return [u + self.recharge_s for u in self.recharging(t)]

    def limit_reached(self, t: float) -> bool:
        return len(self.recharging(t)) >= self.before_wait

    def wait_s(self, t: float) -> float:
        """Secondes à attendre avant de relancer un tour (0 = pas d'attente)."""
        r = self.recharging(t)
        excess = len(r) - self.before_wait
        if excess < 0:
            return 0.0
        # Il faut que excess + 1 flammes (les plus anciennes) soient revenues.
        return max(0.0, r[excess] + self.recharge_s - t)

    def _save(self) -> None:
        if self.path is None:
            return
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"uses": self.uses}, indent=2), encoding="utf-8")
        tmp.replace(self.path)
