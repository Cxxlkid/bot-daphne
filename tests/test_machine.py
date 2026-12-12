"""Tests de la machine à états sur des écrans simulés (sans le jeu).

Lancement :
    .venv\\Scripts\\python -m unittest discover -s tests -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.bot.config import Config  # noqa: E402
from app.bot.machine import CHEST, EXIT, Bot  # noqa: E402
from app.bot.stats import Stats  # noqa: E402
from app.core import layout as L  # noqa: E402
from app.vision.screens import Screen, ScreenState  # noqa: E402

DT = 0.1


class FakeActuator:
    def __init__(self):
        self.actions: list[tuple[float, str]] = []
        self.now = 0.0

    def click(self, name, box):
        self.actions.append((self.now, name))

    def key(self, name):
        self.actions.append((self.now, f"touche {name}"))

    def names(self):
        return [n for _, n in self.actions]


class Sim:
    """Fait défiler des écrans simulés, une décision toutes les 0,1 s."""

    def __init__(self, cfg: Config | None = None, disarm_outcome="reussi", disarm_clicks=1):
        self.cfg = cfg or Config()
        self.act = FakeActuator()
        self.stats = Stats()
        self.incidents: list[str] = []
        self.disarms = 0
        self.t = 0.0
        self.last_motion = -1e9
        self.disarm_outcome = disarm_outcome
        self.disarm_clicks = disarm_clicks
        self.bot = Bot(self.cfg, self.act, self.stats, self._disarm, self.incidents.append,
                       self._motion_reset, 0.0)

    def _disarm(self):
        self.disarms += 1
        return SimpleNamespace(outcome=self.disarm_outcome,
                               clicks=[{"bet": None}] * self.disarm_clicks,
                               needs_pause=self.disarm_outcome in ("souris_bougee", "delai"))

    def _motion_reset(self, now):
        pass   # comme le vrai détecteur : un changement d'écran n'est pas un mouvement

    def run(self, screen: Screen, seconds: float, moving: bool = False, **flags):
        st = ScreenState(screen, spd_on=flags.get("spd"), auto_on=flags.get("auto"))
        end = self.t + seconds
        while self.t < end - 1e-9:
            if moving:
                self.last_motion = self.t
            self.act.now = self.t
            self.bot.step(self.t, st, self.t - self.last_motion)
            self.t = round(self.t + DT, 3)
        return self


class TestCycle(unittest.TestCase):
    def test_tour_complet(self):
        s = Sim()
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names(), ["étage"])
        s.run(Screen.LOADING, 2)
        s.run(Screen.EXPLORATION, 2.0)            # immobile depuis < 3 s : on attend
        self.assertEqual(s.act.names(), ["étage"])
        s.run(Screen.EXPLORATION, 1.5)            # 3 s d'immobilité : clic coffre
        self.assertEqual(s.act.names()[-1], "icône coffre")
        s.run(Screen.EXPLORATION, 5, moving=True)  # le groupe marche : rien
        self.assertEqual(s.act.names().count("icône coffre"), 1)
        s.run(Screen.CHEST_PROMPT, 1)
        s.run(Screen.WHO_OPENS, 1)
        s.run(Screen.DISARM, 0.5)
        self.assertEqual(s.disarms, 1)
        s.run(Screen.REWARD, 2.0)
        n_reward = s.act.names().count("récompense")
        self.assertTrue(3 <= n_reward <= 4, n_reward)   # toutes les 0,5 s
        s.run(Screen.EXPLORATION, 4)
        s.run(Screen.NO_TREASURE, 1)
        self.assertEqual(s.bot.m.objective, EXIT)
        s.run(Screen.EXPLORATION, 4)
        self.assertEqual(s.act.names()[-1], "icône sortie")
        s.run(Screen.LOADING, 2)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.stats.runs, 1)
        self.assertEqual(s.bot.m.objective, CHEST)
        self.assertEqual(s.act.names()[-1], "étage")
        self.assertEqual(s.stats.chests, 1)
        self.assertEqual(s.stats.disarm_ok_first, 1)
        self.assertIsNone(s.bot.paused)
        names = s.act.names()
        self.assertIn("Open", names)
        self.assertIn("ouvreur 5", names)

    def test_anti_rebond(self):
        s = Sim()
        s.run(Screen.EXPLORATION, 1, moving=True)
        s.run(Screen.BATTLE, 0.2, spd=False, auto=False)   # faux combat de 0,2 s
        s.run(Screen.EXPLORATION, 1, moving=True)
        self.assertEqual(s.act.names(), [])
        self.assertEqual(s.stats.battles, 0)

    def test_etage_selon_rotation(self):
        s = Sim(Config(floors=["B2F", "B1F"], floor_rotation=True))
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.actions[-1][1], "étage")
        # 1er tour : 2e bouton (B2F)
        self.assertEqual(s.cfg.floor_index(0), 1)


class TestCombat(unittest.TestCase):
    def test_allume_spd_puis_auto(self):
        s = Sim()
        s.run(Screen.BATTLE, 1, spd=False, auto=False)
        self.assertEqual(s.act.names(), ["Spd"])
        s.run(Screen.BATTLE, 1, spd=True, auto=False)
        self.assertEqual(s.act.names(), ["Spd", "Auto"])
        s.run(Screen.BATTLE, 20, spd=True, auto=True)
        self.assertEqual(s.act.names(), ["Spd", "Auto"])
        self.assertEqual(s.stats.battles, 1)

    def test_spd_sans_effet_pause(self):
        s = Sim()
        s.run(Screen.BATTLE, 10, spd=False, auto=False)
        self.assertEqual(s.act.names().count("Spd"), 3)
        self.assertIn("Spd", s.bot.paused)

    def test_clignotement_ne_remet_pas_les_compteurs(self):
        s = Sim()
        for _ in range(5):
            s.run(Screen.BATTLE, 1.6, spd=False, auto=False)
            s.run(Screen.UNKNOWN, 0.5)
        self.assertLessEqual(s.act.names().count("Spd"), 3)

    def test_combats_rapproches_comptes(self):
        # Vu en jeu : combat, exploration 3 s, chargement, combat (moins de 10 s).
        s = Sim()
        for _ in range(3):
            s.run(Screen.BATTLE, 5, spd=True, auto=True)
            s.run(Screen.UNKNOWN, 1)
            s.run(Screen.EXPLORATION, 3, moving=True)
            s.run(Screen.LOADING, 1)
        self.assertEqual(s.stats.battles, 3)

    def test_combat_trop_long(self):
        s = Sim(Config(max_battle_duration_s=10))
        s.run(Screen.BATTLE, 12, spd=True, auto=True)
        self.assertIn("combat", s.bot.paused)


class TestGardeFous(unittest.TestCase):
    def test_clics_deplacement_sans_mouvement(self):
        s = Sim()
        s.run(Screen.EXPLORATION, 30)
        self.assertEqual(s.act.names().count("icône coffre"), 5)
        self.assertIn("sans mouvement", s.bot.paused)
        self.assertTrue(s.incidents)

    def test_mouvement_remet_le_compteur(self):
        s = Sim()
        for _ in range(4):
            s.run(Screen.EXPLORATION, 3.5)
            s.run(Screen.EXPLORATION, 2, moving=True)
        self.assertIsNone(s.bot.paused)

    def test_ecran_inconnu(self):
        s = Sim()
        s.run(Screen.UNKNOWN, 14)
        self.assertIsNone(s.bot.paused)
        s.run(Screen.UNKNOWN, 2)
        self.assertIn("inconnu", s.bot.paused)
        self.assertEqual(len(s.incidents), 1)

    def test_grande_carte_fermee(self):
        s = Sim()
        s.run(Screen.MAP, 1)
        self.assertEqual(s.act.names(), ["touche esc"])
        s.run(Screen.EXPLORATION, 1, moving=True)
        self.assertIsNone(s.bot.paused)

    def test_open_sans_effet(self):
        s = Sim()
        s.run(Screen.CHEST_PROMPT, 8)
        self.assertEqual(s.act.names().count("Open"), 3)
        self.assertIn("Open", s.bot.paused)

    def test_pause_puis_reprise(self):
        s = Sim()
        s.bot.pause("test", s.t, capture=False)
        s.run(Screen.DUNGEON_SELECT, 2)
        self.assertEqual(s.act.names(), [])
        s.bot.resume(s.t)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names(), ["étage"])

    def test_arret_apres_n_tours(self):
        s = Sim(Config(stop_after_runs=1))
        s.bot.m.objective = EXIT
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertTrue(s.bot.stopped)

    def test_arret_sans_clic_etage(self):
        # Vu en jeu : le bot cliquait encore « étage » juste après l'arrêt.
        s = Sim(Config(stop_after_runs=1))
        s.bot.m.objective = EXIT
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertNotIn("étage", s.act.names())

    def test_mini_jeu_piege_et_pause(self):
        s = Sim(disarm_outcome="piege", disarm_clicks=2)
        s.run(Screen.DISARM, 0.5)
        self.assertEqual(s.stats.disarm_traps, 1)
        self.assertIsNone(s.bot.paused)
        s2 = Sim(disarm_outcome="souris_bougee")
        s2.run(Screen.DISARM, 0.5)
        self.assertIsNotNone(s2.bot.paused)


class TestPositions(unittest.TestCase):
    def test_cases_ouvreurs(self):
        self.assertEqual(sorted(L.OPENER_SLOTS), [1, 2, 3, 4, 5, 6])
        # case 5 : là où tu cliquais pendant les enregistrements (~986, 903 en 1080p)
        x, y = L.OPENER_SLOTS[5].center_px(1920, 1080)
        self.assertLess(abs(x - 986), 60)
        self.assertLess(abs(y - 903), 20)


if __name__ == "__main__":
    unittest.main()
