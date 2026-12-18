"""Solveur du mini-jeu : cas des grandes zones (coffre facile, PC du frère)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bot.disarm_solver import FRAME_S, DisarmSolver, Phase  # noqa: E402

W = 572
ZONES = [(43, 225), (346, 528)]          # capture du 16/12 : ~65 % de la barre


def cursor(i, speed=6.0):
    """Curseur qui rebondit entre 0 et W, `speed` px par image."""
    x = (i * speed) % (2 * W)
    return x if x <= W else 2 * W - x


class TestGrandesZones(unittest.TestCase):
    def run_solver(self, inactive=lambda i: False, frames=600):
        s = DisarmSolver(W)
        for i in range(frames):
            t = i * FRAME_S
            x = cursor(i)
            if s.update(t, not inactive(i), ZONES, x) == "CLICK":
                return s, t
        return s, None

    def test_clic_rapide(self):
        s, t = self.run_solver()
        self.assertIsNotNone(t)
        self.assertLess(t, 4.0)                       # avant : jusqu'à 80 s
        p = s._plan
        self.assertLessEqual(abs(p.predicted_x - p.zone.center) + p.spread + p.step, p.zone.half)

    def test_une_image_mal_lue_ne_finit_pas(self):
        # Zone illuminée sous le curseur : quelques images « sans jauge ».
        s, t = self.run_solver(inactive=lambda i: i % 40 in (5, 6, 7))
        self.assertIsNotNone(t)
        self.assertNotEqual(s.phase, Phase.DONE)

    def test_jauge_vraiment_partie(self):
        s = DisarmSolver(W)
        for i in range(30):
            s.update(i * FRAME_S, True, ZONES, cursor(i))
        t0 = 30 * FRAME_S
        s.update(t0, False, [], None)
        self.assertNotEqual(s.phase, Phase.DONE)
        s.update(t0 + 0.6, False, [], None)
        self.assertEqual(s.phase, Phase.DONE)


if __name__ == "__main__":
    unittest.main()
