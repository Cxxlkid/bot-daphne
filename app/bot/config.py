"""Réglages du bot (config.json à la racine du projet).

Tout réglage absent du fichier prend sa valeur par défaut ci-dessous ; un
réglage inconnu ou mal typé est signalé au lancement au lieu d'être ignoré
en silence. Voir docs/CONCEPTION.md §6.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from app.core.window import DEFAULT_TITLE

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config.json"


@dataclass
class Config:
    game_window_title: str = DEFAULT_TITLE
    # Étages à farmer, dans l'ordre des boutons de l'écran de sélection
    # (« B1F » = 1er bouton, « B2F » = 2e…). Avec la rotation, on alterne.
    floors: list[str] = field(default_factory=lambda: ["B1F"])
    floor_rotation: bool = False
    # Ouvreurs, par ordre de préférence (cases 1 à 6, voir §6.2).
    chest_opener_slots: list[int] = field(default_factory=lambda: [5, 6])
    opener_min_heart: int = 40
    when_no_opener: str = "wait"            # "wait" ou "stop"
    reward_click_interval_s: float = 0.5
    idle_detect_s: float = 3.0              # immobile depuis X s = relancer le déplacement
    max_battle_duration_s: float = 300.0
    stop_after_runs: int = 0                # 0 = jamais
    stop_after_minutes: float = 0.0         # 0 = jamais
    pause_on_mouse_move: bool = True
    hotkeys: dict[str, str] = field(default_factory=lambda: {"start_pause": "F8", "stop": "F9"})
    debug_save_screens: bool = True
    # Mini-jeu de désamorçage.
    disarm_training: bool = True            # varier le moment du clic pour apprendre (§5.3 quater)
    disarm_bet_after_s: float = 4.0         # coffre dur : parier sur la réaction la plus fréquente après X s
    disarm_retry_bet_after_s: float = 20.0  # 2e essai : idem, plus prudent

    def floor_index(self, run: int) -> int:
        """Numéro du bouton d'étage (0 = premier) pour le tour `run`."""
        names = self.floors if self.floor_rotation else self.floors[:1]
        name = names[run % len(names)]
        m = re.fullmatch(r"B(\d+)F", name.strip().upper())
        if not m:
            raise ValueError(f"Étage « {name} » non reconnu (attendu B1F, B2F…).")
        return int(m.group(1)) - 1

    def validate(self) -> list[str]:
        errors = []
        if not self.floors:
            errors.append("floors est vide")
        for f in self.floors:
            try:
                Config(floors=[f]).floor_index(0)
            except ValueError as e:
                errors.append(str(e))
        if not self.chest_opener_slots:
            errors.append("chest_opener_slots est vide")
        if any(s not in range(1, 7) for s in self.chest_opener_slots):
            errors.append("chest_opener_slots : cases de 1 à 6 uniquement")
        if self.when_no_opener not in ("wait", "stop"):
            errors.append('when_no_opener : "wait" ou "stop"')
        return errors


def load(path: Path = CONFIG_PATH) -> Config:
    if not path.exists():
        return Config()
    raw = json.loads(path.read_text(encoding="utf-8"))
    known = {f.name: f for f in fields(Config)}
    unknown = sorted(set(raw) - set(known))
    if unknown:
        raise ValueError(f"Réglages inconnus dans {path.name} : {', '.join(unknown)}")
    defaults = Config()
    for k, v in raw.items():
        ref = getattr(defaults, k)
        ok = isinstance(v, type(ref)) or (isinstance(ref, float) and isinstance(v, int)
                                           and not isinstance(v, bool))
        if not ok:
            raise ValueError(f"{path.name} : « {k} » devrait être du type {type(ref).__name__}")
    cfg = Config(**{k: (float(v) if isinstance(getattr(defaults, k), float) else v)
                    for k, v in raw.items()})
    errors = cfg.validate()
    if errors:
        raise ValueError(f"{path.name} : " + " ; ".join(errors))
    return cfg


def write_default(path: Path = CONFIG_PATH) -> None:
    path.write_text(json.dumps(asdict(Config()), indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
