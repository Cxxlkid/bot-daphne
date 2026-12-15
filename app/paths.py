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
