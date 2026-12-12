"""Statistiques de la session (affichées dans la console et le journal,
écrites dans logs/stats.json)."""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Stats:
    started: float = field(default_factory=time.time)
    runs: int = 0
    battles: int = 0
    chests: int = 0                 # ouvertures lancées (« Who will open it? »)
    disarm_ok_first: int = 0        # réussis du 1er coup
    disarm_ok_second: int = 0       # réussis au 2e essai
    disarm_traps: int = 0           # 2 ratés : piège déclenché
    disarm_bets: int = 0            # clics « pari » (coffres durs)
    rewards_clicks: int = 0
    pauses: int = 0
    hearts: dict[str, int] = field(default_factory=dict)       # dernier cœur lu, par case
    heart_changes: list[dict] = field(default_factory=list)    # cœur avant/après chaque coffre
    runs_without_opener: int = 0    # tours finis sans ouvrir (cœur trop bas)
    heart_wait_min: float = 0.0     # minutes passées à attendre que le cœur remonte
    last_errors: list[str] = field(default_factory=list)

    def error(self, msg: str) -> None:
        self.last_errors.append(f"{time.strftime('%H:%M:%S')} {msg}")
        del self.last_errors[:-10]

    def summary(self) -> str:
        h = max(1e-6, (time.time() - self.started) / 3600)
        disarms = self.disarm_ok_first + self.disarm_ok_second + self.disarm_traps
        return (f"{(time.time() - self.started) / 60:.0f} min, {self.runs} tours "
                f"({self.runs / h:.1f}/h), {self.battles} combats, {self.chests} coffres, "
                f"mini-jeux {self.disarm_ok_first} du 1er coup / {self.disarm_ok_second} au 2e / "
                f"{self.disarm_traps} pièges sur {disarms} ({self.disarm_bets} paris)"
                + (", cœurs " + " ".join(f"{k}={v}" for k, v in sorted(self.hearts.items()))
                   if self.hearts else ""))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
