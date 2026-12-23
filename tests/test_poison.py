"""Poison : détection sur les captures et soin par LATUMOFIS (écrans simulés).

Lancement :
    .venv\\Scripts\\python -m unittest discover -s tests -v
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

REF = ROOT / "docs" / "reference-screens"
SPELL = Box("center", -240, -158, 112, 22)


class TestCaptures(unittest.TestCase):
    def test_reference(self):
        cases = [("25_sort_cible_empoisonne", Screen.SPELL_TARGET, (2,)),
                 ("26_sort_cible_soigne", Screen.SPELL_TARGET, ()),
                 ("27_poison_exploration", Screen.EXPLORATION, (5,)),
                 ("28_fiche_perso_stats", Screen.CHAR_SHEET, ()),
                 ("29_liste_sorts_sans_latumofis", Screen.SPELL_LIST, ()),
                 ("30_liste_sorts_latumofis", Screen.SPELL_LIST, ()),
                 ("02_exploration_hud", Screen.EXPLORATION, ()),
                 # Joan Darku, fortitude basse (41) : cadre bleu-violet, PAS du poison (15/12).
                 ("42_fortitude_basse_cadre_violet", Screen.EXPLORATION, ()),
                 # Abenius chez le frère, fortitude 49 : 2 pauses à tort le 22/12.
                 ("55_fortitude_basse_cadre_violet_frere", Screen.EXPLORATION, ()),
                 # Terreur sur la case 5 (fantôme violet, visage blanc) : PAS du poison (16/12).
                 ("46_terreur_case5", Screen.EXPLORATION, ()),
                 # Vrai poison chez le frère (case 3, 17/12).
                 ("47_poison_case3_frere", Screen.EXPLORATION, (3,))]
        for name, screen, poisoned in cases:
            path = next(REF.glob(f"{name}.*"))
            img = cv2.imread(str(path))
            for scale in (1.0, 0.75):               # 1440p et 1080p
                st = classify(cv2.resize(img, None, fx=scale, fy=scale,
                                         interpolation=cv2.INTER_AREA))
                self.assertEqual(st.screen, screen, (name, scale))
                self.assertEqual(st.poisoned, poisoned, (name, scale))
                if name.startswith("29"):
                    self.assertIsNone(st.spell_box, (name, scale))
                if name.startswith("30"):                # LATUMOFIS Lv3 : écarté
                    self.assertIsNone(st.spell_box, (name, scale))


class TestNiveau1(unittest.TestCase):
    """« LATUMOFIS Lv3 » est écarté : niveau 1 seulement (demande du 13/12)."""

    def test_lv3_ecarte(self):
        from app.vision.spells import find_spell
        img = cv2.imread(str(REF / "30_liste_sorts_latumofis.jpg"))   # AlicUwU : LATUMOFIS Lv3
        self.assertIsNone(find_spell(img)[1])
        self.assertIsNotNone(find_spell(img, level1_only=False)[1])


def poisoned_explo(s: Sim, slots=(2,), seconds=4.0):
    s.run(Screen.EXPLORATION, seconds, poisoned=slots)


class TestSoin(unittest.TestCase):
    def test_soin_complet(self):
        s = Sim()
        s.run(Screen.EXPLORATION, 2, moving=True, poisoned=(2,))   # groupe en marche : rien
        self.assertEqual(s.act.names(), [])
        poisoned_explo(s)
        self.assertEqual(s.act.names(), ["carte healer 2"])
        self.assertIn("poison", s.incidents)
        s.run(Screen.UNKNOWN, 0.5)                    # animation d'ouverture de la fiche
        s.run(Screen.CHAR_SHEET, 1)
        self.assertEqual(s.act.names()[-1], "onglet Spells")
        s.run(Screen.SPELL_LIST, 2)                   # LATUMOFIS pas visible : molette
        self.assertTrue(s.act.names()[-1].startswith("molette +2"))
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        self.assertEqual(s.act.names()[-1], "LATUMOFIS")
        s.run(Screen.SPELL_TARGET, 1, poisoned=(2,))
        self.assertEqual(s.act.names()[-1], "soigner case 2")
        s.run(Screen.SPELL_TARGET, 1, poisoned=(2,))  # l'icône met un instant à partir
        self.assertEqual(s.act.names().count("soigner case 2"), 1)
        s.run(Screen.SPELL_TARGET, 2)
        self.assertEqual(s.act.names()[-1], "touche esc")
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        self.assertEqual(s.act.names()[-1], "touche esc")
        self.assertNotIn("LATUMOFIS", s.act.names()[-1:])
        s.run(Screen.EXPLORATION, 4)
        self.assertEqual(s.stats.poison_cures, 1)
        self.assertIsNone(s.bot.cure)
        self.assertEqual(s.act.names()[-1], "icône coffre")   # le tour reprend
        self.assertIsNone(s.bot.paused)

    def test_deux_empoisonnes(self):
        s = Sim()
        poisoned_explo(s, (2, 5))
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        s.run(Screen.SPELL_TARGET, 2, poisoned=(2, 5))
        s.run(Screen.SPELL_TARGET, 2, poisoned=(5,))
        s.run(Screen.SPELL_TARGET, 2)
        names = s.act.names()
        self.assertIn("soigner case 2", names)
        self.assertIn("soigner case 5", names)
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        s.run(Screen.EXPLORATION, 1)
        self.assertEqual(s.stats.poison_cures, 2)

    def test_poison_pas_soigne_pause(self):
        s = Sim()
        poisoned_explo(s)
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        s.run(Screen.SPELL_TARGET, 6, poisoned=(2,))  # MP épuisés : rien ne change
        self.assertEqual(s.act.names().count("soigner case 2"), 2)
        self.assertIn("MP", s.bot.paused)

    def test_latumofis_introuvable(self):
        s = Sim()
        poisoned_explo(s)
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 60)
        names = s.act.names()
        self.assertEqual(names.count("molette +2"), 40)   # d'abord vers le haut
        self.assertEqual(names.count("molette -2"), 40)
        self.assertLess(names.index("molette +2"), names.index("molette -2"))
        self.assertIn("LATUMOFIS", s.bot.paused)

    def test_healer_suivant_si_mp_epuises(self):
        s = Sim(Config(healer_slots=[2, 3]))
        poisoned_explo(s)
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        s.run(Screen.SPELL_TARGET, 6, poisoned=(2,))  # le sort ne fait rien : plus de MP
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names()[-1], "touche esc")
        s.run(Screen.SPELL_LIST, 2)
        s.run(Screen.EXPLORATION, 4, poisoned=(2,))
        self.assertEqual(s.act.names()[-1], "carte healer 3")
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        s.run(Screen.SPELL_TARGET, 1, poisoned=(2,))
        s.run(Screen.SPELL_TARGET, 3.5)
        s.run(Screen.SPELL_LIST, 1)
        s.run(Screen.EXPLORATION, 1)
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.stats.poison_cures, 1)
        self.assertTrue(any("healer case 2" in p for p in s.stats.problems))

    def test_sort_grise_healer_suivant(self):
        s = Sim(Config(healer_slots=[2, 3]))
        poisoned_explo(s)
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 6, spell_box=SPELL)  # cliqué, pas de fenêtre de cible
        self.assertEqual(s.act.names().count("LATUMOFIS"), 2)
        self.assertEqual(s.act.names()[-1], "touche esc")
        s.run(Screen.EXPLORATION, 4, poisoned=(2,))
        self.assertEqual(s.act.names()[-1], "carte healer 3")

    def test_introuvable_healer_suivant(self):
        s = Sim(Config(healer_slots=[2, 3]))
        poisoned_explo(s)
        s.run(Screen.CHAR_SHEET, 1)
        for _ in range(140):                          # 80 coups de molette, puis Échap
            s.run(Screen.SPELL_LIST, 0.5)
            if "touche esc" in s.act.names():
                break
        self.assertEqual(s.act.names().count("molette +2") + s.act.names().count("molette -2"), 80)
        self.assertEqual(s.act.names()[-1], "touche esc")
        self.assertIsNone(s.bot.paused)
        s.run(Screen.EXPLORATION, 4, poisoned=(2,))
        self.assertEqual(s.act.names()[-1], "carte healer 3")

    def test_tous_les_healers_a_sec_pause(self):
        s = Sim(Config(healer_slots=[2, 3]))
        for _ in range(2):
            poisoned_explo(s)
            s.run(Screen.CHAR_SHEET, 1)
            s.run(Screen.SPELL_LIST, 6, spell_box=SPELL)
            s.run(Screen.SPELL_LIST, 2)
        self.assertIn("plus de healer", s.bot.paused)

    def test_combat_pas_de_soin(self):
        s = Sim()
        s.run(Screen.BATTLE, 5, spd=True, auto=True, poisoned=(2,))
        self.assertNotIn("carte healer 2", s.act.names())

    def test_desactive(self):
        s = Sim(Config(cure_poison=False))
        poisoned_explo(s)
        self.assertEqual(s.act.names(), ["icône coffre"])

    def test_healer_reglable(self):
        s = Sim(Config(healer_slots=[4]))
        poisoned_explo(s)
        self.assertEqual(s.act.names(), ["carte healer 4"])

    def test_fiche_ouverte_sans_raison_fermee(self):
        s = Sim()
        s.run(Screen.CHAR_SHEET, 1)
        self.assertEqual(s.act.names(), ["touche esc"])

    def test_poison_qui_reste_pause(self):
        s = Sim()
        for _ in range(2):                        # soin « réussi » mais le poison est toujours là
            poisoned_explo(s)
            s.run(Screen.CHAR_SHEET, 1)
            s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
            s.run(Screen.SPELL_TARGET, 2, poisoned=(2,))
            s.run(Screen.SPELL_TARGET, 2)
            s.run(Screen.SPELL_LIST, 1)
        poisoned_explo(s)
        self.assertIn("poison toujours là", s.bot.paused)

    def _soin(self, s, vus, reels):
        poisoned_explo(s, vus)
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        if reels:
            s.run(Screen.SPELL_TARGET, 2, poisoned=reels)
        s.run(Screen.SPELL_TARGET, 2)
        s.run(Screen.SPELL_LIST, 1)

    def test_fausse_alerte_pas_de_pause(self):
        s = Sim()                                 # 22/12 : cadre violet pris pour du poison
        self._soin(s, (1,), ())
        n = s.act.names().count("carte healer 2")
        for _ in range(3):
            poisoned_explo(s, (1,))               # toujours « vu » : ignoré, on continue
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names().count("carte healer 2"), n)
        self.assertEqual(s.bot.seen_poisoned, ())
        self.assertEqual(s.stats.poison_cures, 0)
        self._soin(s, (1, 3), (3,))               # un vrai poison sur une autre case : soigné
        s.run(Screen.EXPLORATION, 1, moving=True)
        self.assertEqual(s.stats.poison_cures, 1)
        self.assertIsNone(s.bot.paused)

    def test_fenetre_lente_pas_une_fausse_alerte(self):
        s = Sim()
        poisoned_explo(s)
        s.run(Screen.CHAR_SHEET, 1)
        s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
        s.run(Screen.SPELL_TARGET, 0.5)           # icône pas encore affichée
        s.run(Screen.SPELL_TARGET, 2, poisoned=(2,))
        self.assertIn("soigner case 2", s.act.names())
        self.assertEqual(s.bot.false_poison, {})

    def test_plusieurs_poisons_dans_la_session(self):
        s = Sim()
        for _ in range(3):
            poisoned_explo(s)
            s.run(Screen.CHAR_SHEET, 1)
            s.run(Screen.SPELL_LIST, 1, spell_box=SPELL)
            s.run(Screen.SPELL_TARGET, 2, poisoned=(2,))
            s.run(Screen.SPELL_TARGET, 2)
            s.run(Screen.SPELL_LIST, 1)
            s.run(Screen.EXPLORATION, 4, moving=True)   # plus de poison
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.stats.poison_cures, 3)

    def test_soin_trop_long(self):
        s = Sim()
        poisoned_explo(s)
        s.run(Screen.UNKNOWN, 14)
        s.run(Screen.CHAR_SHEET, 0.5)
        s.run(Screen.UNKNOWN, 14)
        s.run(Screen.CHAR_SHEET, 0.5)
        for _ in range(9):
            s.run(Screen.UNKNOWN, 14)
            s.run(Screen.CHAR_SHEET, 0.5)
        self.assertIsNotNone(s.bot.paused)


if __name__ == "__main__":
    unittest.main()
