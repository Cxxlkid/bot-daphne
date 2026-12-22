"""Reconnaissance de la jauge du mini-jeu de désamorçage."""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.layout import DISARM_BAR  # noqa: E402
from app.vision.disarm_gauge import read_gauge  # noqa: E402
from app.vision.screens import AUTO_BOX, Screen, classify, orange_ratio

REF = ROOT / "docs" / "reference-screens"


def gauge(name):
    im = cv2.imread(str(REF / name))
    h, w = im.shape[:2]
    l, t, r, b = DISARM_BAR.to_px(w, h)
    return im, read_gauge(im[t:b, l:r])


def red_tint(im, t=1.0):
    """Écran rouge à 16 % de PV (t = 1) : blanc 234 → (133, 131, 162),
    noir → (5, 0, 32) environ (captures 33 et 34)."""
    out = im * (1 - t * np.array([.43, .44, .44])) + t * np.array([5, 0, 32.])
    return np.clip(out, 0, 255).astype(np.uint8)


class TestJauge(unittest.TestCase):
    def test_ecran_rouge(self):
        for name in ("09_minijeu_desamorcage.webp", "14_coffre_drop_minijeu.webp",
                     "45_minijeu_zones_larges.webp"):
            im, g = gauge(name)
            h, w = im.shape[:2]
            l, t, r, b = DISARM_BAR.to_px(w, h)
            for t0 in (.5, .75, 1.0, 1.2):
                red = red_tint(im, t0)
                g2 = read_gauge(red[t:b, l:r])
                self.assertEqual(classify(red).screen, Screen.DISARM, (name, t0))
                self.assertEqual(len(g2.zones), len(g.zones), (name, t0))
                if not name.startswith("14"):      # curseur collé au bord de la jauge
                    self.assertAlmostEqual(g2.cursor_x, g.cursor_x, delta=2)

    def test_vraie_jauge_ecran_rouge(self):
        """Coffre du 22/12 à 24 % de PV : jauge perdue à partir de la 6e bande."""
        z = np.load(REF.parent.parent / "tests" / "data" / "jauge_ecran_rouge.npz")
        for strip, cursor in zip(z["strips"], z["cursor"]):
            g = read_gauge(strip)
            self.assertTrue(g.active, g)
            self.assertEqual(len(g.zones), 1)
            self.assertAlmostEqual(g.cursor_x, float(cursor), delta=2)

    def test_vrai_ecran_rouge(self):
        st = classify(cv2.imread(str(REF / "52_coffre_ecran_rouge_reel.jpg")))
        self.assertEqual((st.poisoned, st.stoned, st.scores["ecran_rouge"]), ((), (), 1.0))

    def test_auto_ecran_rouge(self):
        """Combats du 22/12, écran rouge : Auto actif pris pour éteint."""
        for name, on in (("53_combat_ecran_rouge_auto_actif.jpg", True),
                         ("54_combat_ecran_rouge_auto_eteint.jpg", False)):
            im = cv2.imread(str(REF / name))
            st = classify(im)
            self.assertEqual((st.screen, st.spd_on, st.auto_on), (Screen.BATTLE, True, on), name)
            self.assertEqual(orange_ratio(im, AUTO_BOX) > 0.2, on)

    def test_poison_ecran_rouge(self):
        for name, slots in (("27_poison_exploration.jpg", (5,)), ("47_poison_case3_frere.jpg", (3,)),
                            ("42_fortitude_basse_cadre_violet.jpg", ()), ("46_terreur_case5.jpg", ())):
            im = cv2.imread(str(REF / name))
            self.assertFalse(classify(im).scores["ecran_rouge"], name)
            st = classify(red_tint(im))
            self.assertEqual((st.poisoned, st.scores["ecran_rouge"]), (slots, 1.0), name)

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
