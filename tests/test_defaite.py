"""Défaite (« Rise again »), flammes et récap utilisateur.

Lancement :
    .venv\\Scripts\\python -m unittest discover -s tests -v
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.bot import recap  # noqa: E402
from app.bot.config import Config  # noqa: E402
from app.bot.flames import Flames  # noqa: E402
from app.bot.machine import EXIT  # noqa: E402
from app.bot.stats import Stats  # noqa: E402
from app.vision.screens import Screen, classify  # noqa: E402
from test_machine import T0, Sim  # noqa: E402

H = 3600.0
REF = ROOT / "docs" / "reference-screens"


def defeat(s: Sim, flames: int = 3, seconds: float = 1.0):
    """Combat perdu : combat, animation de mort (inconnu), menu Rise again."""
    s.run(Screen.BATTLE, 5, spd=True, auto=True)
    s.run(Screen.UNKNOWN, 20)
    s.run(Screen.DEFEAT, seconds, flames=flames)


def finish_run(s: Sim):
    """Fin du tour : combat refait, plus de coffre, sortie, sélection d'étage."""
    s.run(Screen.UNKNOWN, 1)
    s.run(Screen.BATTLE, 5, spd=True, auto=True)
    s.run(Screen.EXPLORATION, 2, moving=True)
    s.run(Screen.NO_TREASURE, 1)
    s.run(Screen.EXPLORATION, 4)
    s.run(Screen.LOADING, 1)
    s.run(Screen.DUNGEON_SELECT, 1)


class TestEcranDefaite(unittest.TestCase):
    def test_captures_de_reference(self):
        for name, screen, flames in [("21_defaite_message_mort", Screen.UNKNOWN, None),
                                     ("22_defaite_rise_again_texte", Screen.UNKNOWN, None),
                                     ("23_defaite_menu", Screen.DEFEAT, 3),
                                     ("24_defaite_menu_survol", Screen.DEFEAT, 3)]:
            img = cv2.imread(str(REF / f"{name}.webp"))
            for scale in (1.0, 0.96, 1.28):      # 2000×1125, 1080p, 1440p
                im = cv2.resize(img, None, fx=scale, fy=scale)
                st = classify(im)
                self.assertEqual(st.screen, screen, (name, scale))
                self.assertEqual(st.flames, flames, (name, scale))


class TestDefaite(unittest.TestCase):
    def test_rise_again(self):
        s = Sim()
        defeat(s)
        self.assertIsNone(s.bot.paused)               # 20 s d'animation : pas de pause
        self.assertEqual(s.act.names().count("Rise again"), 1)
        self.assertEqual(s.stats.defeats, 1)
        self.assertEqual(len(s.stats.flames_used), 1)
        self.assertEqual(len(s.flames.uses), 1)
        self.assertIn("defaite", s.incidents)
        finish_run(s)
        self.assertIsNone(s.bot.paused)               # 1 flamme : on continue
        self.assertEqual(s.act.names()[-1], "étage")

    def test_jamais_accept_death(self):
        s = Sim()
        for fl in (3, 2, 1, 0):
            defeat(s, flames=fl, seconds=10)
            if s.bot.paused:
                s.bot.resume(s.t)
        self.assertFalse([n for n in s.act.names() if "ccept" in n])

    def test_animation_de_mort_trop_longue(self):
        s = Sim()
        s.run(Screen.BATTLE, 5, spd=True, auto=True)
        s.run(Screen.UNKNOWN, 59)
        self.assertIsNone(s.bot.paused)
        s.run(Screen.UNKNOWN, 2)
        self.assertIn("inconnu", s.bot.paused)

    def test_menu_revu_juste_apres_le_clic(self):
        s = Sim()
        defeat(s)
        s.run(Screen.UNKNOWN, 0.5)                    # transition
        s.run(Screen.DEFEAT, 1, flames=3)             # clic pas encore pris : même défaite
        self.assertEqual(s.act.names().count("Rise again"), 2)
        self.assertEqual(s.stats.defeats, 1)
        self.assertEqual(len(s.flames.uses), 1)

    def test_clic_sans_effet(self):
        s = Sim()
        defeat(s, seconds=8)
        self.assertEqual(s.act.names().count("Rise again"), 3)
        self.assertIn("Rise again", s.bot.paused)
        self.assertEqual(len(s.flames.uses), 1)

    def test_pause_clic_sans_effet_puis_f8(self):
        s = Sim()
        defeat(s, seconds=8)                          # 3 clics sans effet : pause
        s.run(Screen.DEFEAT, 60, flames=3)            # l'utilisateur arrive 1 min après
        s.bot.resume(s.t)                             # F8
        s.run(Screen.DEFEAT, 1, flames=3)             # même menu, mêmes 3 flammes
        self.assertEqual(s.act.names().count("Rise again"), 4)
        self.assertEqual(s.stats.defeats, 1)
        self.assertEqual(len(s.flames.uses), 1)

    def test_deux_defaites_fin_du_tour_puis_attente(self):
        s = Sim()
        defeat(s)
        first = T0 + s.t
        s.run(Screen.UNKNOWN, 1)
        for _ in range(3):                            # 10 min plus tard (marche,
            s.run(Screen.EXPLORATION, 199, moving=True)   # chargements : pas de blocage)
            s.run(Screen.LOADING, 1)
        defeat(s, flames=2)
        self.assertEqual(s.act.names().count("Rise again"), 2)
        self.assertEqual(s.stats.defeats, 2)
        self.assertIsNone(s.bot.paused)               # on finit le tour
        finish_run(s)
        self.assertIn("flammes", s.bot.paused)
        self.assertNotEqual(s.act.names()[-1], "étage")
        eta = s.bot.resume_at - s.t
        self.assertAlmostEqual(T0 + s.t + eta, first + 3 * H, delta=2)
        s.run(Screen.DUNGEON_SELECT, eta - 5)
        self.assertIsNotNone(s.bot.paused)
        s.run(Screen.DUNGEON_SELECT, 10)
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names()[-1], "étage")
        self.assertGreater(s.stats.flame_wait_min, 150)

    def test_troisieme_defaite_pause_puis_f8(self):
        s = Sim()
        defeat(s)
        s.run(Screen.UNKNOWN, 1)
        s.run(Screen.EXPLORATION, 60, moving=True)
        defeat(s, flames=2)
        s.run(Screen.UNKNOWN, 1)
        s.run(Screen.EXPLORATION, 60, moving=True)
        defeat(s, flames=1)
        self.assertEqual(s.act.names().count("Rise again"), 2)
        self.assertIn("défaite", s.bot.paused)
        self.assertEqual(s.stats.defeats, 3)
        s.bot.resume(s.t)                             # F8 : l'utilisateur décide de continuer
        s.run(Screen.DEFEAT, 1, flames=1)
        self.assertEqual(s.act.names().count("Rise again"), 3)
        self.assertEqual(s.stats.defeats, 3)          # pas compté deux fois
        self.assertEqual(len(s.flames.uses), 3)

    def test_une_seule_flamme_allumee(self):
        s = Sim()                                     # flammes utilisées hors du bot
        defeat(s, flames=1)
        self.assertNotIn("Rise again", s.act.names())
        self.assertIn("1 flamme", s.bot.paused)

    def test_ne_jamais_s_arreter_derniere_flamme(self):
        s = Sim(Config(defeat_never_stop=True))
        defeat(s, flames=1)
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names().count("Rise again"), 1)

    def test_ne_jamais_s_arreter_limite_atteinte(self):
        fl = Flames(None)
        fl.uses = [T0 - 600, T0 - 300]                # 2 en recharge : pause d'habitude
        s = Sim(Config(defeat_never_stop=True), flames=fl)
        defeat(s, flames=2)
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names().count("Rise again"), 1)

    def test_ne_jamais_s_arreter_sans_flamme_attend(self):
        s = Sim(Config(defeat_never_stop=True))
        defeat(s, flames=0, seconds=600)
        self.assertIsNone(s.bot.paused)               # attend sur le menu
        self.assertNotIn("Rise again", s.act.names())
        s.run(Screen.DEFEAT, 2, flames=1)             # une flamme revient
        self.assertEqual(s.act.names().count("Rise again"), 1)
        self.assertFalse([n for n in s.act.names() if "ccept" in n])

    def test_ne_jamais_s_arreter_garde_fou(self):
        s = Sim(Config(defeat_never_stop=True))
        defeat(s, flames=0, seconds=3 * H + 960)
        self.assertIn("aucune flamme revenue", s.bot.paused)

    def test_option_desactivee_par_defaut(self):
        self.assertFalse(Config().defeat_never_stop)
        self.assertFalse(Config().revive_even_if_mc_dies)
        self.assertEqual(Config().flames_max, 3)

    def test_relance_du_bot_pendant_la_recharge(self):
        fl = Flames(None)
        fl.uses = [T0 - 2 * H, T0 - 1 * H]            # 2 flammes utilisées avant la relance
        s = Sim(flames=fl)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertIn("flammes", s.bot.paused)
        self.assertAlmostEqual((s.bot.resume_at - s.t) / 60, 60, delta=1)
        s.bot.resume(s.t)                             # F8 : on repart quand même
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names(), ["étage"])
        self.assertTrue(s.bot.flame_override)

    def test_attentes_cumulees(self):
        fl = Flames(None)
        fl.uses = [T0 - 2.5 * H, T0 - 0.5 * H]        # flammes : 30 min
        s = Sim(hearts={5: 20, 6: 10}, flames=fl)     # fortitude : 150 min
        s.run(Screen.CHEST_PROMPT, 0.5)
        s.run(Screen.WHO_OPENS, 1.5)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(sorted(s.bot.wait_kinds), ["flammes", "fortitude"])
        self.assertAlmostEqual((s.bot.resume_at - s.t) / 60, 150, delta=2)


class TestFinDuTour(unittest.TestCase):
    """F10 : finir le tour, puis s'arrêter à la sélection du niveau."""

    def test_finit_le_tour_puis_s_arrete(self):
        s = Sim()
        s.run(Screen.BATTLE, 5, spd=True, auto=True)
        s.bot.toggle_last_run()
        s.run(Screen.BATTLE, 5, spd=True, auto=True)
        self.assertIsNone(s.bot.stopped)              # le combat continue
        finish_run(s)
        self.assertIn("fin du tour", s.bot.stopped)
        self.assertEqual(s.stats.runs, 1)             # le tour est compté
        self.assertNotIn("étage", s.act.names())      # pas de nouveau tour

    def test_deuxieme_appui_annule(self):
        s = Sim()
        s.bot.toggle_last_run()
        s.bot.toggle_last_run()
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertIsNone(s.bot.stopped)
        self.assertEqual(s.act.names(), ["étage"])

    def test_etage_tout_juste_clique(self):
        s = Sim()
        s.run(Screen.DUNGEON_SELECT, 1)               # clic « étage » : tour lancé
        s.bot.toggle_last_run()
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertIsNone(s.bot.stopped)
        s.run(Screen.LOADING, 3)
        s.run(Screen.DUNGEON_SELECT, 20)
        self.assertIn("fin du tour", s.bot.stopped)

    def test_pendant_l_attente_des_flammes(self):
        fl = Flames(None)
        fl.uses = [T0 - 2 * H, T0 - 1 * H]
        s = Sim(flames=fl)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertIn("flammes", s.bot.paused)
        s.bot.toggle_last_run()
        s.run(Screen.DUNGEON_SELECT, 0.5)
        self.assertIn("fin du tour", s.bot.stopped)   # tour déjà fini : arrêt immédiat

    def test_demande_gardee_apres_une_pause(self):
        s = Sim()
        s.run(Screen.BATTLE, 5, spd=True, auto=True)
        s.bot.toggle_last_run()
        s.bot.pause("touche pause", s.t)
        s.run(Screen.BATTLE, 2)
        self.assertIsNone(s.bot.stopped)
        s.bot.resume(s.t)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertIn("fin du tour", s.bot.stopped)


class TestErreurReseau(unittest.TestCase):
    def test_retry_puis_ca_repart(self):
        s = Sim()
        s.run(Screen.CHEST_PROMPT, 1)
        s.run(Screen.NETWORK_ERROR, 3)
        self.assertEqual(s.act.names().count("Retry"), 1)
        s.run(Screen.EXPLORATION, 70, moving=True)
        self.assertIsNone(s.bot.paused)
        s.run(Screen.NETWORK_ERROR, 3)                # bien plus tard : on repart de zéro
        self.assertEqual(s.act.names().count("Retry"), 2)
        self.assertEqual(s.bot.network_clicks, 1)

    def test_pause_apres_dix_echecs(self):
        s = Sim()
        for _ in range(10):                           # le message disparaît puis revient
            s.run(Screen.NETWORK_ERROR, 61)
            s.run(Screen.UNKNOWN, 1)
        self.assertEqual(s.act.names().count("Retry"), 10)
        s.run(Screen.NETWORK_ERROR, 61)
        self.assertIn("erreur réseau", s.bot.paused)
        self.assertEqual(s.act.names().count("Retry"), 10)

    def test_ne_perd_pas_le_tour(self):
        s = Sim()
        s.bot.m.objective = EXIT
        s.run(Screen.NETWORK_ERROR, 3)
        self.assertEqual(s.bot.m.objective, EXIT)


class TestRepriseAutomatique(unittest.TestCase):
    CFG = dict(auto_resume=True)

    def paused(self, reason="écran inconnu", **cfg):
        s = Sim(Config(**(cfg or self.CFG)))
        s.run(Screen.BATTLE, 1, spd=True, auto=True)
        s.bot.pause(reason, s.t)
        return s

    def test_decochee_par_defaut(self):
        self.assertFalse(Config().auto_resume)
        s = self.paused(auto_resume=False)
        s.run(Screen.BATTLE, 400, spd=True, auto=True)
        self.assertIsNotNone(s.bot.paused)

    def test_repart_apres_cinq_minutes(self):
        s = self.paused()
        s.run(Screen.BATTLE, 290, spd=True, auto=True)
        self.assertIsNotNone(s.bot.paused)
        s.run(Screen.BATTLE, 15, spd=True, auto=True)
        self.assertIsNone(s.bot.paused)

    def test_attend_un_ecran_reconnu(self):
        s = self.paused()
        s.run(Screen.UNKNOWN, 400)
        self.assertIsNotNone(s.bot.paused)
        s.run(Screen.EXPLORATION, 3)
        self.assertIsNone(s.bot.paused)

    def test_jamais_apres_f8_defaite_ou_compagnon_mort(self):
        for reason in ("touche pause", "souris bougée", "défaite avec 1 flamme allumée",
                       "compagnon resté mort (essais ratés)"):
            s = self.paused(reason)
            s.run(Screen.BATTLE, 400, spd=True, auto=True)
            self.assertIsNotNone(s.bot.paused, reason)

    def test_trois_fois_par_tour(self):
        s = self.paused()
        for _ in range(3):
            s.run(Screen.BATTLE, 303, spd=True, auto=True)
            self.assertIsNone(s.bot.paused)
            s.bot.pause("écran inconnu", s.t)
        s.run(Screen.BATTLE, 400, spd=True, auto=True)
        self.assertIsNotNone(s.bot.paused)
        s.bot.resume(s.t)                             # F8, puis fin du tour : compteur à zéro
        s.bot.m.objective = EXIT
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.bot.auto_resumes, 0)


class TestFlammes(unittest.TestCase):
    def test_regle_par_defaut(self):
        f = Flames(None, 3.0, 2)
        self.assertEqual(f.wait_s(T0), 0)
        f.use(T0)
        self.assertEqual(f.wait_s(T0 + 60), 0)
        f.use(T0 + 600)
        self.assertAlmostEqual(f.wait_s(T0 + 600), 3 * H - 600)
        self.assertEqual(f.wait_s(T0 + 3 * H + 1), 0)  # la 1re est revenue

    def test_trois_flammes_en_recharge(self):
        f = Flames(None, 3.0, 2)
        for dt in (0, 600, 1200):
            f.use(T0 + dt)
        # il faut que les 2 plus anciennes reviennent
        self.assertAlmostEqual(f.wait_s(T0 + 1200), 3 * H + 600 - 1200)

    def test_historique_garde_entre_deux_sessions(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "flammes.json"
            Flames(path).use(T0)
            again = Flames(path)
            self.assertEqual(again.uses, [T0])
            path.write_text("pas du json", encoding="utf-8")
            self.assertEqual(Flames(path).uses, [])    # fichier abîmé : ignoré, pas de plantage

    def test_reglages(self):
        self.assertTrue(Config(flames_before_wait=3).validate())
        self.assertFalse(Config(flames_before_wait=3, flames_max=4).validate())
        self.assertTrue(Config(flames_max=5).validate())
        self.assertTrue(Config(flame_recharge_h=0).validate())
        self.assertFalse(Config().validate())


class TestRecap(unittest.TestCase):
    def test_sans_flamme(self):
        st = Stats(started=T0)
        txt = recap.build(st, Flames(None), now=T0 + 3700)
        self.assertIn("aucune utilisée", txt)
        self.assertIn("1 h 01", txt)
        self.assertIn("Problèmes rencontrés : aucun", txt)

    def test_avec_flamme_et_problemes(self):
        st = Stats(started=T0, runs=10, battles=25, chests=20, disarm_ok_first=17,
                   disarm_ok_second=2, disarm_traps=1, defeats=1, flames_used=["14:22"])
        st.error("pause : souris bougée")
        st.stop_reason = "touche d'arrêt"
        fl = Flames(None)
        fl.uses = [T0 + 600]
        txt = recap.build(st, fl, now=T0 + 3600, finished=True)
        self.assertIn("!! FLAMMES UTILISÉES", txt)
        self.assertIn("14:22", txt)
        self.assertIn("En recharge : 1 flamme", txt)
        self.assertIn("ratés (piège)        : 1", txt)
        self.assertIn("95 %", txt)
        self.assertIn("souris bougée", txt)
        self.assertIn("arrêté (touche d'arrêt)", txt)

    def test_fichier_et_copie(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "recap.txt"
            recap.write(path, Stats(), None, finished=True)
            self.assertTrue(path.exists())
            self.assertEqual(len(list(Path(d).glob("recap_*.txt"))), 1)


if __name__ == "__main__":
    unittest.main()
