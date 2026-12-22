"""Lance l'interface du bot (phase 5, voir docs/INTERFACE.md).

Usage :
    .venv\\Scripts\\python run_gui.py                  (mode réel)
    .venv\\Scripts\\python run_gui.py --observation    (aucun clic)
    .venv\\Scripts\\python run_gui.py --langue en      (textes en anglais)

F8 = pause / reprise, F9 = arrêt, F10 = arrêt à la fin du tour, pendant que le bot tourne.
"""
from __future__ import annotations

import argparse
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import updater  # noqa: E402
from app.paths import DATA, FROZEN, LOGS, seed_learned  # noqa: E402

if FROZEN and len(sys.argv) == 4 and sys.argv[1] == updater.INSTALL_ARG:
    # Lancé par l'ancien bot depuis maj/nouveau/ : remplacer ses fichiers, sans
    # fenêtre, puis le relancer (voir app/updater.py).
    updater.install(DATA, Path(sys.argv[2]), int(sys.argv[3]))
    sys.exit(0)

if FROZEN:
    # Exe sans console : stdout / stderr n'existent pas. On les écrit dans
    # logs/console.txt pour garder les messages de Qt et de Python.
    LOGS.mkdir(parents=True, exist_ok=True)
    sys.stdout = sys.stderr = open(LOGS / "console.txt", "a", encoding="utf-8", buffering=1)
    seed_learned()

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from app.bot import config as config_mod  # noqa: E402
from app.gui import i18n  # noqa: E402
from app.gui.main_window import MainWindow, load_theme  # noqa: E402


def report_crash(kind, value, tb) -> None:
    """Erreur imprévue : écrite dans logs/erreur_<date>.txt et montrée dans
    une fenêtre, au lieu d'une fermeture sans un mot."""
    text = "".join(traceback.format_exception(kind, value, tb))
    path = LOGS / f"erreur_{time.strftime('%Y%m%d_%H%M%S')}.txt"
    try:
        LOGS.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    except OSError:
        pass
    print(text, file=sys.stderr)
    if QApplication.instance() is not None:
        QMessageBox.critical(None, i18n.tr("app_title"), i18n.tr("crash", path=path, e=value))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--observation", action="store_true", help="aucun clic, aucune touche")
    ap.add_argument("--langue", choices=i18n.LANGS, default=None,
                    help="remplace la langue choisie dans les réglages")
    ap.add_argument(updater.DONE_ARG, dest="maj_ok", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument(updater.FAILED_ARG, dest="maj_echec", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    sys.excepthook = report_crash
    first_run = not config_mod.CONFIG_PATH.exists()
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
    win = MainWindow(LOGS, observe=args.observation, first_run=first_run, check_updates=FROZEN)
    win.show()
    if FROZEN:
        updater.after_restart(DATA)      # fenêtre ouverte : l'installeur peut finir
        if args.maj_ok or args.maj_echec:
            win.update_result(args.maj_ok)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
