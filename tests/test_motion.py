"""Détection de mouvement sur la minimap, et garde-fou anti-blocage.

Le 15/12 (séance longue G6), une torche animée derrière la minimap
semi-transparente a fait croire au bot que le groupe bougeait encore :
27 min d'attente sans rien dire. On vérifie que seul le tracé de la carte
(le sol noir opaque) compte, et que le garde-fou met en pause.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.bot.machine import STALL_S  # noqa: E402
from app.bot.motion import DEFAULT_THRESHOLD, MotionDetector, map_diff, map_sample  # noqa: E402
from app.core import layout as L  # noqa: E402
from app.vision.screens import Screen  # noqa: E402
from test_machine import Sim  # noqa: E402

REC = ROOT / "captures/sessions"


def frame_with_map(dx: int = 0, fire: bool = False, seed: int = 0) -> np.ndarray:
    """Image 1080p : minimap = décor gris vu à travers, pièce et couloir
    noirs bordés de murs clairs, flèche jaune. `dx` décale la carte (le
    groupe a avancé) ; `fire` ajoute des flammes orange sur le décor."""
    rng = np.random.default_rng(seed)
    img = np.full((1080, 1920, 3), 90, np.uint8)
    l, t, r, b = L.MINIMAP.to_px(1920, 1080)
    mm = img[t:b, l:r]
    mm[:] = rng.integers(60, 110, mm.shape, dtype=np.uint8)      # décor flou
    room = (30 + dx, 20, 100 + dx, 90)
    cv2.rectangle(mm, room[:2], room[2:], (215, 215, 215), 2)   # murs
    cv2.rectangle(mm, (room[0] + 2, room[1] + 2), (room[2] - 2, room[3] - 2), (18, 18, 18), -1)
    cv2.rectangle(mm, (room[2], 50), (room[2] + 40, 60), (18, 18, 18), -1)   # couloir
    cv2.fillPoly(mm, [np.array([[70, 60], [80, 55], [80, 65]])], (0, 220, 240))   # flèche
    if fire:
        for _ in range(6):
            c = (int(rng.integers(0, 30)), int(rng.integers(95, 145)))
            cv2.circle(mm, c, int(rng.integers(5, 15)), (40, 140, 250), -1)
            cv2.circle(mm, c, 4, (180, 240, 255), -1)
    return img


class TestMapDiff(unittest.TestCase):
    def test_torche_derriere_la_carte_ne_compte_pas(self):
        still = map_sample(frame_with_map(seed=1))
        for k in range(5):
            burning = map_sample(frame_with_map(fire=True, seed=10 + k))
            self.assertLess(map_diff(still, burning), DEFAULT_THRESHOLD)

    def test_ancienne_mesure_aurait_vu_un_mouvement(self):
        a, b = frame_with_map(seed=1), frame_with_map(fire=True, seed=2)
        roi = lambda f: cv2.cvtColor(f[L.MINIMAP.to_px(1920, 1080)[1]:, :], cv2.COLOR_BGR2GRAY)  # noqa: E731
        self.assertGreater(np.abs(roi(a).astype(int) - roi(b).astype(int)).mean(), 0)

    def test_deplacement_de_quelques_pixels(self):
        for dx in (2, 4, 8):
            d = map_diff(map_sample(frame_with_map(seed=1)), map_sample(frame_with_map(dx, seed=1)))
            self.assertGreater(d, DEFAULT_THRESHOLD, dx)

    def test_carte_en_fondu_sans_sol(self):
        img = np.full((1080, 1920, 3), 120, np.uint8)
        self.assertEqual(map_diff(map_sample(img), map_sample(img)), 0.0)

    def test_detecteur_reste_immobile_devant_la_torche(self):
        m = MotionDetector()
        for i in range(40):                                  # 10 s de flammes
            m.update(frame_with_map(fire=True, seed=100 + i), i * 0.25)
        self.assertGreater(m.idle_for(10.0), 9.0)
        m.update(frame_with_map(dx=5, fire=True, seed=999), 10.0)
        self.assertEqual(m.idle_for(10.0), 0.0)


@unittest.skipUnless((REC / "20261214_162502").exists(), "enregistrements absents")
class TestEnregistrements(unittest.TestCase):
    """Paires réelles du château (14/12) et d'Alabaster (12/12), en JPEG."""

    @staticmethod
    def diff(sess: str, a: str, b: str) -> float:
        img = lambda n: cv2.imread(str(next((REC / sess / "screens").glob(f"{n}_*.jpg"))))  # noqa: E731
        return map_diff(map_sample(img(a)), map_sample(img(b)))

    def test_en_marche(self):
        for sess, a, b in [("20261214_162502", "00009", "00013"),
                           ("20261214_162502", "00013", "00015"),
                           ("20261214_162502", "00058", "00059"),
                           ("20261214_162723", "00037", "00047"),
                           ("20261212_165054", "00031", "00032")]:
            self.assertGreater(self.diff(sess, a, b), DEFAULT_THRESHOLD, (sess, a, b))

    def test_immobile_decor_qui_change(self):
        # Même place, décor différent derrière la carte (écart brut 9–12).
        # Seul le JPEG fait bouger un peu le sol.
        for sess, a, b in [("20261214_162502", "00004", "00005"),
                           ("20261214_162502", "00015", "00016"),
                           ("20261214_162502", "00026", "00027")]:
            self.assertLess(self.diff(sess, a, b), DEFAULT_THRESHOLD, (sess, a, b))


class TestGardeFou(unittest.TestCase):
    def test_bloque_en_exploration_pause(self):
        # « Le groupe bouge » sans fin : 3 relances (une toutes les 45 s, minimap
        # qui change sans que le groupe bouge), puis le garde-fou des 5 min.
        from app.bot.machine import MOVING_MAX_RELAUNCH, MOVING_MAX_S
        s = Sim()
        last = MOVING_MAX_RELAUNCH * MOVING_MAX_S
        s.run(Screen.EXPLORATION, last + STALL_S - 10, moving=True)
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names().count("icône coffre"), MOVING_MAX_RELAUNCH)
        s.run(Screen.EXPLORATION, 20, moving=True)
        self.assertIn("bloqué", s.bot.paused)
        self.assertIn("exploration", s.bot.paused)

    def test_f8_repart_pour_5_min(self):
        s = Sim()
        s.run(Screen.EXPLORATION, STALL_S + 5, moving=True)
        s.bot.resume(s.t)
        s.run(Screen.EXPLORATION, STALL_S - 5, moving=True)
        self.assertIsNone(s.bot.paused)

    def test_clics_reguliers_pas_de_pause(self):
        s = Sim()
        s.run(Screen.EXPLORATION, STALL_S * 3)               # immobile : le bot reclique
        self.assertNotIn("bloqué", s.bot.paused or "")

    def test_changements_d_ecran_pas_de_pause(self):
        s = Sim()
        for _ in range(4):
            s.run(Screen.EXPLORATION, STALL_S - 20, moving=True)
            s.run(Screen.LOADING, 2)
        self.assertIsNone(s.bot.paused)


if __name__ == "__main__":
    unittest.main()
