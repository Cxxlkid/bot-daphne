"""Bénédiction du jour (reset de 16 h / 17 h) : au cristal, le jeu demande de
choisir une bénédiction ; le bot clique « Do nothing » et prévient dans le récap."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.bot import recap  # noqa: E402
from app.bot.config import Config  # noqa: E402
from app.bot.machine import CHEST, EXIT  # noqa: E402
from app.core import layout as L  # noqa: E402
from app.gui.events import interpret  # noqa: E402
from app.vision.screens import Screen, classify  # noqa: E402
from app.vision.templates import T  # noqa: E402
from test_machine import Sim  # noqa: E402

SNAP = ROOT / "captures/snaps/20261215_162054_benediction.png"
NOTHING = T["chest_nothing"].box


def leaving() -> Sim:
    s = Sim(Config(profile="ghost_castle"))
    s.bot.cleaned_run = 0
    s.bot.m.objective = EXIT            # fin du tour : on sort par le cristal
    return s


class TestBenediction(unittest.TestCase):
    def test_do_nothing_puis_return(self):
        s = leaving()
        s.run(Screen.BLESSING, 1, button=NOTHING)
        self.assertEqual(s.act.names(), ["Do nothing"])
        s.run(Screen.CRYSTAL, 1, button=L.CRYSTAL_MENU)
        self.assertEqual(s.act.names()[-1], "Return")
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.stats.blessing_prompts, 1)

    def test_compte_chaque_passage(self):
        s = leaving()
        for _ in range(3):
            s.run(Screen.BLESSING, 1, button=NOTHING)
            s.run(Screen.CRYSTAL, 1, button=L.CRYSTAL_MENU)
        self.assertEqual(s.stats.blessing_prompts, 3)

    def test_pendant_le_tour_pause(self):
        s = Sim(Config(profile="ghost_castle"))
        s.bot.m.objective = CHEST
        s.run(Screen.BLESSING, 1, button=NOTHING)
        self.assertIn("bénédiction", s.bot.paused)
        self.assertEqual(s.act.names(), [])

    def test_avertissement_dans_le_recap(self):
        s = leaving()
        self.assertNotIn("BÉNÉDICTION", recap.build(s.stats, None))
        s.run(Screen.BLESSING, 1, button=NOTHING)
        text = recap.build(s.stats, None)
        self.assertIn("!!! CHOISIR UNE BÉNÉDICTION !!!", text)
        self.assertLess(text.index("BÉNÉDICTION"), text.index("Flammes"))

    def test_evenement_du_tableau_de_bord(self):
        text, kind = interpret("BÉNÉDICTION du jour à choisir (proposée 1 fois) : « Do nothing ».")
        self.assertEqual(kind, "warn")
        self.assertIn("Bénédiction", text)


@unittest.skipUnless(SNAP.exists(), "capture absente")
class TestEcran(unittest.TestCase):
    def test_reconnu(self):
        st = classify(cv2.imread(str(SNAP)))
        self.assertEqual(st.screen, Screen.BLESSING)
        self.assertEqual(st.button, NOTHING)


if __name__ == "__main__":
    unittest.main()
