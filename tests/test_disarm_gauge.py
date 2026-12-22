"""Reconnaissance de la jauge du mini-jeu de désamorçage."""
import sys
import unittest
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.layout import DISARM_BAR  # noqa: E402
from app.vision.disarm_gauge import read_gauge  # noqa: E402
from app.vision.screens import Screen, classify  # noqa: E402

REF = ROOT / "docs" / "reference-screens"


def gauge(name):
    im = cv2.imread(str(REF / name))
    h, w = im.shape[:2]
    l, t, r, b = DISARM_BAR.to_px(w, h)
    return im, read_gauge(im[t:b, l:r])


class TestJauge(unittest.TestCase):
    def test_zones_fines(self):
        for name in ("09_minijeu_desamorcage.webp", "14_coffre_drop_minijeu.webp"):
            im, g = gauge(name)
            self.assertTrue(g.active, name)
            self.assertEqual(classify(im).screen, Screen.DISARM, name)

    def test_zones_larges(self):
        # Coffre facile chez le frère : 2 grandes zones, ~20 % de rouge seulement.
        im, g = gauge("45_minijeu_zones_larges.webp")
        self.assertLess(g.red_ratio, 0.35)
        self.assertTrue(g.active)
        self.assertIsNotNone(g.cursor_x)
        self.assertEqual(classify(im).screen, Screen.DISARM)

    def test_defaite_a_4_flammes_n_est_pas_un_mini_jeu(self):
        # 19/12, frère : flammes jaunes sur écran tout rouge, prises pour la jauge.
        for name, flames in (("48_defaite_4_flammes_frere.jpg", 4),
                             ("49_defaite_3_flammes_sur_4_frere.jpg", 3)):
            im, g = gauge(name)
            self.assertFalse(g.active, name)
            st = classify(im)
            self.assertEqual((st.screen, st.flames), (Screen.DEFEAT, flames), name)

    def test_erreur_reseau(self):
        for name in ("50_erreur_reseau_retry_coffre.jpg", "51_erreur_reseau_retry_exploration.jpg"):
            self.assertEqual(classify(gauge(name)[0]).screen, Screen.NETWORK_ERROR, name)

    def test_pas_de_jauge_ailleurs(self):
        for name in ("34_mort_compagnon_gros_plan_rouge.jpg", "02_exploration_hud.webp",
                     "08_coffre_map_qui_ouvre.webp", "07_combat_auto_en_cours.webp"):
            self.assertFalse(gauge(name)[1].active, name)


if __name__ == "__main__":
    unittest.main()
