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

from app.gui import i18n  # noqa: E402
from app.gui.main_window import THEME, MainWindow  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--observation", action="store_true", help="aucun clic, aucune touche")
    ap.add_argument("--langue", choices=i18n.LANGS, default="fr")
    args = ap.parse_args()
    i18n.set_lang(args.langue)

    app = QApplication(sys.argv)
    app.setApplicationName(i18n.tr("app_title"))
    app.setStyleSheet(THEME.read_text(encoding="utf-8"))
    app.setQuitOnLastWindowClosed(True)
    win = MainWindow(ROOT / "logs", observe=args.observation)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
