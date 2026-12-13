"""Ce que le bot apprend de la résurrection d'un compagnon (revive.json).

Le clic doit tomber quand le cercle bleu est dans le cercle orange. Entre le
moment où le bot décide et celui où le jeu prend le clic, il s'écoule une
latence (capture, affichage, traitement du jeu) qu'on ne connaît pas
exactement : 30 ms a marché le 13/12. Le bot essaie plusieurs latences
(20, 30, 40 ms) et garde celle qui réussit le mieux ; chaque essai, réussi ou
raté, est noté avec sa mesure (vitesse des cercles, rayon visé, taille de
l'orange) pour qu'on puisse le rejouer plus tard (logs/revive/).

Le fichier est propre à chaque PC (non versionné).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REVIVE_PATH = ROOT / "revive.json"

LATENCIES_MS = (20, 30, 40)
DEFAULT_LATENCY_MS = 30
KEEP_ATTEMPTS = 200

# Point de départ : l'essai réussi du 13/12 (30 ms) et le raté du même jour
# (30 ms aussi, mais cercle orange minuscule : il ne dit rien sur la latence).
SEED = {"latency": {"30": {"ok": 1, "ko": 0}}, "attempts": []}


class ReviveLearner:
    def __init__(self, path: Path = REVIVE_PATH):
        self.path = path
        self.data = json.loads(json.dumps(SEED))
        if path.exists():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                self.data["latency"].update(loaded.get("latency", {}))
                self.data["attempts"] = list(loaded.get("attempts", []))
            except (OSError, ValueError):
                pass   # fichier abîmé : on repart du point de départ

    def counts(self, lat_ms: int) -> tuple[int, int]:
        c = self.data["latency"].get(str(lat_ms), {})
        return int(c.get("ok", 0)), int(c.get("ko", 0))

    def choose_latency(self) -> int:
        """Latence au meilleur taux de réussite estimé ((réussis + 1) / (essais + 2)) :
        une latence jamais essayée vaut 50 %, elle sera donc tentée dès que la
        meilleure rate. À égalité, la plus proche de 30 ms."""
        def score(lat: int) -> tuple[float, int]:
            ok, ko = self.counts(lat)
            return (ok + 1) / (ok + ko + 2), -abs(lat - DEFAULT_LATENCY_MS)
        return max(LATENCIES_MS, key=score)

    def record(self, attempt: dict) -> None:
        """Note un essai. Seuls les essais au cercle orange assez grand
        apprennent la latence : sur un orange minuscule, rater ne prouve rien."""
        attempt = dict(attempt, when=time.strftime("%Y-%m-%d %H:%M:%S"))
        self.data["attempts"].append(attempt)
        del self.data["attempts"][:-KEEP_ATTEMPTS]
        if attempt.get("result") in ("ok", "ko") and attempt.get("learn", True):
            c = self.data["latency"].setdefault(str(attempt["latency_ms"]), {})
            c[attempt["result"]] = int(c.get(attempt["result"], 0)) + 1

    def save(self) -> None:
        try:
            self.path.write_text(json.dumps(self.data, indent=1, ensure_ascii=False),
                                 encoding="utf-8")
        except OSError:
            pass

    def summary(self) -> str:
        parts = []
        for lat in LATENCIES_MS:
            ok, ko = self.counts(lat)
            if ok or ko:
                parts.append(f"{lat} ms : {ok}/{ok + ko}")
        best = self.choose_latency()
        return (f"résurrection : latence choisie {best} ms"
                + (f" (réussites par latence : {', '.join(parts)})" if parts else ""))
