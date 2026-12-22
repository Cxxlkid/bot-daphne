"""Pari du mini-jeu sur les coffres durs (app/bot/calibration.py)."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bot.calibration import Calibration  # noqa: E402


class TestPari(unittest.TestCase):
    def calib(self, reactions):
        c = Calibration(Path(tempfile.mkdtemp()) / "calib.json")
        c.data["reactions"] = {k: [0] * v.get("0", 0) + [1] * v.get("1", 0)
                               for k, v in reactions.items()}
        return c

    def test_pas_de_pari_sur_un_decalage_peu_mesure(self):
        # 12/12 : 8 ms n'avait qu'une mesure, le bot y a parié et a raté.
        c = self.calib({"0": {"0": 6, "1": 4}, "4": {"0": 2, "1": 1}, "8": {"1": 1}})
        off, r, _ = c.best_bet()
        self.assertEqual((off, r), (0, 0))

    def test_decalage_bien_mesure_et_regulier(self):
        c = self.calib({"0": {"0": 6, "1": 4}, "8": {"1": 9}})
        off, r, share = c.best_bet()
        self.assertEqual((off, r), (8, 1))
        self.assertGreater(share, 0.85)



class TestFenetreDesReactions(unittest.TestCase):
    def test_vieilles_mesures_oubliees(self):
        # PC du frère : 31 vieux r1 à 12 ms, puis r0 à chaque fois.
        c = Calibration(Path(tempfile.mkdtemp()) / "calib.json")
        for _ in range(31):
            c.record_reaction(12, 1)
        for _ in range(10):
            c.record_reaction(12, 0)
        self.assertIsNone(c.mastered())               # 20 r1 / 10 r0 dans la fenêtre
        for _ in range(30):
            c.record_reaction(12, 0)
        self.assertEqual(c.counts(12), (30, 0))
        self.assertEqual(c.mastered(), (12, 0))

    def test_seuil_de_maitrise(self):
        # Frère, 20/12 : 28 r0 / 2 r1 à 12 ms, assez régulier ; 26 / 4 ne l'est pas.
        for bad, expected in ((2, (12, 0)), (3, (12, 0)), (4, None)):
            c = Calibration(Path(tempfile.mkdtemp()) / "calib.json")
            c.data["reactions"] = {"12": [1] * bad + [0] * (30 - bad)}
            self.assertEqual(c.mastered(), expected)

    def test_ancien_fichier_oublie_le_reste_garde(self):
        import json
        path = Path(tempfile.mkdtemp()) / "calib.json"
        path.write_text(json.dumps({"reactions": {"12": {"0": 100, "1": 31}, "8": [0, 0, 1]},
                                    "brake": {"0.0100": [0.02]}}), encoding="utf-8")
        c = Calibration(path)
        self.assertEqual(c.counts(12), (0, 0))
        self.assertEqual(c.counts(8), (2, 1))
        self.assertEqual(c.data["brake"], {"0.0100": [0.02]})
        c.save()
        self.assertEqual(Calibration(path).counts(8), (2, 1))


if __name__ == "__main__":
    unittest.main()
