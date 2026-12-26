"""Mini-jeu de résurrection joué en entier contre un faux jeu (temps réel, ~10 s)."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from app.bot import revive_runner as R
from app.bot.config import Config
from app.bot.revive_learn import ReviveLearner

PERIOD, SPEED = 0.45, 1100       # un cercle toutes les 0,45 s, 290 px → centre


class FakeGame:
    """Gros plan déjà ouvert, cercles vers le centre. `results` : verdict de
    chaque clic (True = réussi : l'interface se ferme). Un raté coûte 25 %."""
    size = (1920, 1080)

    def __init__(self, hp, results, rings=True):
        self.hp, self.results, self.rings = hp, list(results), rings
        self.open, self.clicks = True, 0
        self.t0 = time.perf_counter()

    def grab(self, region=None, new_frame_only=False):
        time.sleep(1 / 60)
        return np.zeros((4, 4, 3), np.uint8)

    def ring(self, *_a):
        r = 290 - SPEED * ((time.perf_counter() - self.t0) % PERIOD)
        return (r, 3.0) if self.rings and r > 10 else (None, 0.0)

    def move(self, *_a): pass

    def click_now(self):
        self.clicks += 1
        if self.results.pop(0):
            self.open = False
        else:
            self.hp -= 0.25

    def click(self, *_a):
        self.clicks += 1
        self.hp -= 0.25


def play(hp, results, rings=True, **cfg):
    g = FakeGame(hp, results, rings)
    with tempfile.TemporaryDirectory() as d, \
            mock.patch.object(R, "WAIT_CLOSE_MAX_S", 1.0), \
            mock.patch.object(R, "motion_ring", g.ring), \
            mock.patch.object(R, "orange_radius", lambda *_a: 60.0), \
            mock.patch.object(R, "read_mc_hp", lambda _f: g.hp), \
            mock.patch.object(R, "_close_button", lambda _f: g.open), \
            mock.patch.object(R.log, "info"), mock.patch.object(R.log, "warning"):
        res = R.run_revive(g, g, Config(**cfg), ReviveLearner(Path(d) / "r.json"), Path(d))
    return g, res


class TestPartie(unittest.TestCase):
    def test_rate_puis_reussi_sous_le_minimum(self):
        # 26/12 : 55 % puis raté → 30 % : un raté de plus ne tue pas, on retente.
        g, res = play(0.55, [False, True])
        self.assertEqual((res.outcome, g.clicks, res.still_open), ("reussi", 2, False))

    def test_s_arrete_si_un_rate_peut_tuer(self):
        g, res = play(0.51, [False, True], revive_max_attempts=5)      # 26 % après le raté
        self.assertEqual((res.outcome, g.clicks, res.still_open), ("pv_trop_bas", 1, True))

    def test_pv_bas_au_depart_aucun_clic(self):
        g, res = play(0.40, [True])
        self.assertEqual((res.outcome, g.clicks, res.still_open), ("pv_trop_bas", 0, True))

    def test_pv_bas_ne_repaie_pas_l_entree(self):
        g = play(0.40, [], rings=False)[0]
        self.assertEqual(g.clicks, 0)


if __name__ == "__main__":
    unittest.main()
