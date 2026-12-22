"""Lance le bot en ligne de commande (l'interface arrive en phase 5).

Usage :
    .venv\\Scripts\\python run_bot.py                 (mode réel)
    .venv\\Scripts\\python run_bot.py --observation   (aucun clic : le bot dit ce qu'il ferait)

Touches : F8 = pause / reprise, F9 = arrêt (aussi Ctrl+C dans la console),
F10 = arrêt à la fin du tour.
Réglages : config.json. Journal : logs/. Récap pour l'utilisateur :
logs/recap.txt. Ce que le bot apprend du mini-jeu : calibration.json.
Flammes utilisées (Rise again) : flammes.json. La boucle elle-même est dans
app/bot/runner.py.
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from app.bot import config as config_mod  # noqa: E402
from app.bot.runner import BotRunner, setup_logging  # noqa: E402

log = logging.getLogger("bot")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--observation", action="store_true",
                    help="aucun clic, aucune touche : le bot note ce qu'il ferait")
    ap.add_argument("--tours", type=int, default=None,
                    help="s'arrêter après ce nombre de tours (remplace config.json)")
    ap.add_argument("--minutes", type=float, default=None,
                    help="s'arrêter après ce nombre de minutes (remplace config.json)")
    ap.add_argument("--soin", action="store_true",
                    help="test : soigner le poison puis s'arrêter, sans déplacer le groupe")
    args = ap.parse_args()

    log_dir = ROOT / "logs"
    log_path = setup_logging(log_dir)
    try:
        cfg = config_mod.load()
    except ValueError as e:
        log.error("Réglages invalides : %s", e)
        return
    if args.tours is not None:
        cfg.stop_after_runs = args.tours
    if args.minutes is not None:
        cfg.stop_after_minutes = args.minutes
    BotRunner(cfg, log_dir, observe=args.observation, cure_only=args.soin,
              log_path=log_path).run()


if __name__ == "__main__":
    main()
