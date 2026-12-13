"""Lance l'interface du bot (phase 5, voir docs/INTERFACE.md).

Usage :
    .venv\\Scripts\\python run_gui.py                  (mode réel)
    .venv\\Scripts\\python run_gui.py --observation    (aucun clic)
    .venv\\Scripts\\python run_gui.py --langue en      (textes en anglais)

F8 = pause / reprise, F9 = arrêt, pendant que le bot tourne.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.bot import config as config_mod  # noqa: E402
from app.gui import i18n  # noqa: E402
from app.gui.main_window import MainWindow, load_theme  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--observation", action="store_true", help="aucun clic, aucune touche")
    ap.add_argument("--langue", choices=i18n.LANGS, default=None,
                    help="remplace la langue choisie dans les réglages")
    args = ap.parse_args()
    try:
        cfg = config_mod.load()
        lang, theme = cfg.language, cfg.theme
    except ValueError:
        lang, theme = "fr", "daphne"
    i18n.set_lang(args.langue or lang)

    app = QApplication(sys.argv)
    app.setApplicationName(i18n.tr("app_title"))
    app.setStyleSheet(load_theme(theme))
    app.setQuitOnLastWindowClosed(True)
    win = MainWindow(ROOT / "logs", observe=args.observation)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
