"""Profil Alabaster B1F → B2F (étape 5, revu le 15/12) : coffres de B1F,
escalier de GAUCHE vers la zone close de B2F par la grande carte (qu'il faut
parfois faire glisser), coffres de B2F jusqu'à « route introuvable » ou plus de
coffre, puis Sortie : le jeu ramène en B1F puis au Dungeon Select. Pas de cristal."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.bot.config import Config  # noqa: E402
from app.bot.machine import MAP_DRAGS_DOWN, MAP_DRAGS_UP  # noqa: E402
from app.core import layout as L  # noqa: E402
from app.vision.screens import Screen, classify  # noqa: E402
from test_machine import Sim  # noqa: E402

REC = ROOT / "captures/sessions/20261214_162723/screens"
STAIRS = {"stairs_b1f": L.STAIRS_B1F_AREA}
AUTO = {"stairs_b1f": L.STAIRS_B1F_AREA, "auto_move": L.MAP_AREA}
DOWN, UP = "glisser carte vers le bas", "glisser carte vers le haut"


def b1f_b2f() -> Sim:
    return Sim(Config(profile="alabaster_b1f_b2f"))


def to_stairs_map(s: Sim) -> None:
    """Départ, coffres de B1F finis, grande carte ouverte pour l'escalier."""
    s.run(Screen.DUNGEON_SELECT, 1)
    s.run(Screen.LOADING, 2)
    s.run(Screen.EXPLORATION, 3.5)
    assert s.act.names()[-1] == "icône coffre", s.act.names()
    s.run(Screen.NO_TREASURE, 1)
    s.run(Screen.EXPLORATION, 3.5)
    assert s.act.names()[-1] == "minimap", s.act.names()


class TestParcours(unittest.TestCase):
    def test_tour_complet(self):
        s = b1f_b2f()
        to_stairs_map(s)
        s.run(Screen.MAP, 2, map_title="map_alabaster_b1f")          # escalier hors écran
        self.assertEqual(s.act.names()[-1], DOWN)
        s.run(Screen.MAP, 1, map_title="map_alabaster_b1f", map_targets=STAIRS)
        self.assertEqual(s.act.names()[-1], "escalier")
        s.run(Screen.MAP, 1, map_title="map_alabaster_b1f", map_targets=AUTO)
        self.assertEqual(s.act.names()[-1], "Auto-Move")
        s.run(Screen.EXPLORATION, 4, moving=True)
        s.run(Screen.LOADING, 2)
        s.run(Screen.EXPLORATION, 3.5)                               # nouvel étage ?
        self.assertEqual(s.act.names()[-1], "minimap")
        s.run(Screen.MAP, 1, map_title="map_alabaster_b2f")
        self.assertEqual(s.bot.route.floor, "B2F")
        self.assertEqual(s.act.names()[-1], "touche esc")
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône coffre")
        s.run(Screen.NO_TREASURE, 1)
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône sortie")
        s.run(Screen.EXPLORATION, 4, moving=True)
        s.run(Screen.LOADING, 2)                     # remontée en B1F, toute seule
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône sortie")   # on continue vers la sortie
        self.assertNotIn("minimap", s.act.names()[-3:])       # pas de relecture d'étage
        s.run(Screen.LOADING, 2)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertNotIn("Return", s.act.names())
        self.assertEqual(s.stats.runs, 1)
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names()[-1], "étage")

    def test_b2f_route_introuvable_coffres_finis(self):
        s = b1f_b2f()
        to_stairs_map(s)
        s.run(Screen.MAP, 1, map_title="map_alabaster_b1f", map_targets=STAIRS)
        s.run(Screen.MAP, 1, map_title="map_alabaster_b1f", map_targets=AUTO)
        s.run(Screen.LOADING, 2)
        s.run(Screen.EXPLORATION, 3.5)
        s.run(Screen.MAP, 1, map_title="map_alabaster_b2f")
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône coffre")
        s.run(Screen.EXPLORATION, 0.5, route_error=True)   # coffres dans l'autre partie de B2F
        self.assertIsNone(s.bot.paused)
        self.assertIsNone(s.bot.stopped)
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône sortie")

    def test_escalier_visible_pas_de_glissement(self):
        s = b1f_b2f()
        to_stairs_map(s)
        s.run(Screen.MAP, 1, map_title="map_alabaster_b1f", map_targets=STAIRS)
        self.assertEqual(s.act.names()[-1], "escalier")
        self.assertFalse([n for n in s.act.names() if n.startswith("glisser")])

    def test_glisse_bas_puis_haut_puis_pause(self):
        s = b1f_b2f()
        to_stairs_map(s)
        s.run(Screen.MAP, 20, map_title="map_alabaster_b1f")
        drags = [n for n in s.act.names() if n.startswith("glisser")]
        self.assertEqual(drags, [DOWN] * MAP_DRAGS_DOWN + [UP] * MAP_DRAGS_UP)
        self.assertIn("escalier introuvable", s.bot.paused)

    def test_glissements_espaces(self):
        s = b1f_b2f()
        to_stairs_map(s)
        s.run(Screen.MAP, 1.4, map_title="map_alabaster_b1f")
        self.assertEqual(s.act.names().count(DOWN), 1)

    def test_chateau_ne_glisse_pas(self):
        s = Sim(Config(profile="ghost_castle"))
        s.bot.cleaned_run = 0
        s.run(Screen.DUNGEON_SELECT, 1)
        s.run(Screen.EXPLORATION, 3.5)
        s.run(Screen.MAP, 1, map_title="map_zone3")
        self.assertIn("escalier introuvable", s.bot.paused)
        self.assertFalse([n for n in s.act.names() if n.startswith("glisser")])


@unittest.skipUnless(REC.exists(), "enregistrement absent")
class TestEnregistrement(unittest.TestCase):
    """Grande carte de B1F du 14/12. L'escalier de gauche (zone close de B2F)
    est celui du profil ; celui de droite, identique, ne compte pas."""

    @staticmethod
    def state(n: str):
        return classify(cv2.imread(str(next(REC.glob(f"{n}_*.jpg")))))

    def test_escalier_de_gauche(self):
        for n in ("00038", "00040", "00041", "00042", "00043"):
            st = self.state(n)
            self.assertEqual(st.map_title, "map_alabaster_b1f", n)
            self.assertIn("stairs_b1f", st.map_targets, n)
            self.assertLess(st.map_targets["stairs_b1f"].x, -300, n)   # jamais celui de droite

    def test_auto_move_apres_le_clic(self):
        # Image du 14/12 après le clic sur l'escalier de droite : « Auto-Move »
        # est reconnu par son image, quelle que soit la case.
        self.assertIn("auto_move", self.state("00043").map_targets)

    def test_bot_sur_les_images(self):
        s = b1f_b2f()
        to_stairs_map(s)
        st = self.state("00038")                     # ouverture : gauche déjà visible
        s.run(st.screen, 1, map_title=st.map_title, map_targets=st.map_targets)
        self.assertEqual(s.act.names()[-1], "escalier")
        self.assertNotIn(DOWN, s.act.names())


class TestEssaiEnJeu(unittest.TestCase):
    """Essai du 15/12 : clic sur l'escalier de gauche, « Auto-Move » apparaît
    au-dessus, sur les cases sombres (score 0,62, sous l'ancien seuil 0,7 :
    3 clics puis pause). Sa position ne compte pas, seule son image."""

    def test_auto_move_roche_claire(self):
        # 2e tour : même bouton sur un fond plus clair, 0,42 en gris brut.
        self.auto_move_clique("44_carte_b1f_auto_move_roche_claire.jpg")

    def test_auto_move_au_dessus_sur_cases_sombres(self):
        self.auto_move_clique("43_carte_b1f_auto_move_gauche.jpg")

    def auto_move_clique(self, name):
        img = cv2.imread(str(ROOT / "docs/reference-screens" / name))
        st = classify(img)
        self.assertEqual(st.map_title, "map_alabaster_b1f")
        self.assertIn("auto_move", st.map_targets)
        self.assertLess(st.map_targets["stairs_b1f"].x, -300)
        s = b1f_b2f()
        to_stairs_map(s)
        s.run(Screen.MAP, 1, map_title=st.map_title, map_targets={"stairs_b1f": L.STAIRS_B1F_AREA})
        s.run(st.screen, 1, map_title=st.map_title, map_targets=st.map_targets)
        self.assertEqual(s.act.names()[-1], "Auto-Move")
        self.assertIsNone(s.bot.paused)


if __name__ == "__main__":
    unittest.main()
