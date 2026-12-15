"""Où le bot lit ses ressources et écrit ses données.

- RES : ressources en lecture seule livrées avec le programme (images de
  reconnaissance, thème, polices). En développement : la racine du dépôt ;
  dans l'exe (PyInstaller) : le dossier `_internal` décompressé.
- DATA : données propres à chaque PC, créées au besoin (config.json,
  flammes.json, apprentissages, logs/, captures/). En développement : la
  racine du dépôt ; dans l'exe : le dossier qui contient BotDaphne.exe.
"""
from __future__ import annotations

import sys
from pathlib import Path

FROZEN = bool(getattr(sys, "frozen", False))
REPO = Path(__file__).resolve().parents[1]

RES = Path(getattr(sys, "_MEIPASS", REPO)) if FROZEN else REPO
DATA = Path(sys.executable).resolve().parent if FROZEN else REPO

TEMPLATES = RES / "assets" / "templates"
GUI = RES / "app" / "gui"
LOGS = DATA / "logs"

# Apprentissages livrés avec l'exe (mini-jeu, résurrection) : point de départ
# rangé dans _internal/depart/, copié à côté de l'exe seulement s'il n'y a
# rien. Décompresser une nouvelle version par-dessus l'ancienne n'écrase donc
# jamais ce que le bot a appris sur ce PC.
LEARNED = ("calibration.json", "revive.json")
SEED = RES / "depart"


def seed_learned(seed: Path = SEED, data: Path = DATA) -> list[str]:
    """Copie les apprentissages de départ absents ; renvoie les noms copiés."""
    import shutil
    copied = []
    for name in LEARNED:
        src, dst = seed / name, data / name
        if src.exists() and not dst.exists():
            data.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied.append(name)
    return copied
