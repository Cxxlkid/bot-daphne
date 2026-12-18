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
    disarm_ok_second: int = 0       # réussis après un ou plusieurs ratés
    disarm_traps: int = 0           # 2 ratés : piège déclenché
    disarm_bets: int = 0            # clics « pari » (coffres durs)
    rewards_clicks: int = 0
    pauses: int = 0
    hearts: dict[str, int] = field(default_factory=dict)       # dernier cœur lu, par case
    heart_changes: list[dict] = field(default_factory=list)    # cœur avant/après chaque coffre
    runs_without_opener: int = 0    # tours finis sans ouvrir (cœur trop bas)
    chests_skipped: int = 0         # coffres laissés fermés (« Do nothing », pas d'ouvreur)
    heart_wait_min: float = 0.0     # minutes passées à attendre que le cœur remonte
    defeats: int = 0
    revives: int = 0                # compagnons ressuscités
    revive_fails: int = 0           # clics ratés (≈ 180 PV du perso principal chacun)
    revives_missed: int = 0         # compagnons restés morts
    poison_cures: int = 0           # persos soignés du poison (LATUMOFIS)
    stone_cures: int = 0            # persos soignés de la pétrification (REINIKUS)
    inventory_cleanups: int = 0     # vidages des inventaires (Ghost Castle)
    items_stored: int = 0           # objets rangés dans le Storage
    blessing_prompts: int = 0       # choix de bénédiction refusés (« Do nothing ») au cristal
    flames_used: list[str] = field(default_factory=list)       # heure de chaque Rise again
    flame_wait_min: float = 0.0     # minutes passées à attendre le retour d'une flamme
    stop_reason: str = ""
    last_errors: list[str] = field(default_factory=list)       # 10 derniers (console)
    problems: list[str] = field(default_factory=list)          # tous (récap utilisateur)

    def error(self, msg: str) -> None:
        line = f"{time.strftime('%H:%M:%S')} {msg}"
        self.last_errors.append(line)
        del self.last_errors[:-10]
        self.problems.append(line)
        del self.problems[:-500]

    def summary(self) -> str:
        h = max(1e-6, (time.time() - self.started) / 3600)
        disarms = self.disarm_ok_first + self.disarm_ok_second + self.disarm_traps
        return (f"{(time.time() - self.started) / 60:.0f} min, {self.runs} tours "
                f"({self.runs / h:.1f}/h), {self.battles} combats, {self.chests} coffres, "
                f"mini-jeux {self.disarm_ok_first} du 1er coup / {self.disarm_ok_second} après raté / "
                f"{self.disarm_traps} pièges sur {disarms} ({self.disarm_bets} paris)"
                + (f", {self.defeats} défaite(s), {len(self.flames_used)} flamme(s)"
                   if self.defeats or self.flames_used else "")
                + (f", {self.items_stored} objet(s) rangé(s) en {self.inventory_cleanups} vidage(s)"
                   if self.inventory_cleanups else "")
                + (f", résurrections {self.revives} réussie(s) / {self.revives_missed} manquée(s)"
                   if self.revives or self.revives_missed else "")
                + (", cœurs " + " ".join(f"{k}={v}" for k, v in sorted(self.hearts.items()))
                   if self.hearts else ""))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False), encoding="utf-8")
