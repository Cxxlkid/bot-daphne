"""Pétrification (« Full-Stone ») : détection sur l'enregistrement du 14/12
et soin par REINIKUS ; si personne ne peut soigner, sortie puis arrêt.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.bot.config import Config  # noqa: E402
from app.core.layout import Box  # noqa: E402
from app.vision.screens import Screen, classify  # noqa: E402
from test_machine import Sim  # noqa: E402

REC = ROOT / "captures/sessions/20261214_162723/screens"
REINIKUS = Box("center", 48, -8, 88, 22)
SPELL = Box("center", -240, -158, 112, 22)


@unittest.skipUnless(REC.exists(), "enregistrement Alabaster du 14/12 absent")
class TestDetection(unittest.TestCase):
    def frame(self, n):
        return cv2.imread(str(next(REC.glob(f"{n:05d}_*.jpg"))))

    def test_barre_du_bas(self):
        self.assertEqual(classify(self.frame(98)).stoned, (4, 5, 6))
        self.assertEqual(classify(self.frame(113)).stoned, ())     # soignés

    def test_fenetre_du_sort(self):
        for n, want in ((105, (4, 5, 6)), (107, (5, 6)), (109, (5,)), (110, ())):
            st = classify(self.frame(n))
            self.assertEqual((st.screen, st.stoned), (Screen.SPELL_TARGET, want), n)

    def test_reinikus_dans_la_liste(self):
        self.assertIsNotNone(classify(self.frame(112)).reinikus_box)


def stoned_explo(s: Sim, slots=(4,), seconds=4.0, **kw):
    s.run(Screen.EXPLORATION, seconds, stoned=slots, **kw)


class TestSoin(unittest.TestCase):
    def test_soin_complet(self):
        s = Sim()
        stoned_explo(s, (4, 5))
        self.assertEqual(s.act.names(), ["carte healer 2"])
        self.assertIn("pétrification", s.incidents)
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)       # LATUMOFIS visible : ignoré
        self.assertNotIn("LATUMOFIS", s.act.names())
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL, reinikus_box=REINIKUS)
        self.assertEqual(s.act.names()[-1], "REINIKUS")
        s.run(Screen.SPELL_TARGET, 2, stoned=(4, 5))
        s.run(Screen.SPELL_TARGET, 2, stoned=(5,))
        s.run(Screen.SPELL_TARGET, 2)
        names = s.act.names()
        self.assertIn("soigner case 4", names)
        self.assertIn("soigner case 5", names)
        s.run(Screen.SPELL_LIST, 1, reinikus_box=REINIKUS)
        s.run(Screen.EXPLORATION, 4)
        self.assertEqual(s.stats.stone_cures, 2)
        self.assertEqual(s.act.names()[-1], "icône coffre")
        self.assertIsNone(s.bot.paused)
        self.assertIsNone(s.bot.stopped)

    def test_pierre_avant_poison(self):
        s = Sim()
        s.run(Screen.EXPLORATION, 4, stoned=(4,), poisoned=(5,))
        self.assertEqual(s.bot.cure.kind, "pétrification")

    def test_personne_ne_soigne_sortie_puis_arret(self):
        s = Sim(Config(healer_slots=[2, 3]))
        for _ in range(2):                    # REINIKUS grisé (MP) chez les deux healers
            stoned_explo(s)
            s.run(Screen.CHAR_SHEET, 1)
            s.run(Screen.SPELL_LIST, 6, reinikus_box=REINIKUS)
            s.run(Screen.SPELL_LIST, 2)
        self.assertIsNone(s.bot.paused)
        self.assertTrue(s.bot.stone_exit)
        self.assertEqual(s.bot.m.objective, "SORTIE")
        n = len(s.act.names())
        stoned_explo(s)                       # on ne retente pas de soin : on sort
        self.assertEqual(s.act.names()[n:], ["icône sortie"])
        s.run(Screen.CRYSTAL, 1, button=REINIKUS)
        self.assertEqual(s.act.names()[-1], "Return")
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertIn("pétrification", s.bot.stopped)
        self.assertNotIn("étage", s.act.names()[n:])


if __name__ == "__main__":
    unittest.main()
