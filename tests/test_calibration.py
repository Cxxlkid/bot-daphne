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
        c.data["reactions"] = {k: dict(v) for k, v in reactions.items()}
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


if __name__ == "__main__":
    unittest.main()
