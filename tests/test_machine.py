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
from app.bot.flames import Flames  # noqa: E402
from app.bot.machine import CHEST, EXIT, Bot  # noqa: E402
from app.bot.stats import Stats  # noqa: E402
from app.core import layout as L  # noqa: E402
from app.vision.hearts import HeartReading  # noqa: E402
from app.vision.inventory import ItemRow  # noqa: E402
from app.vision.screens import Screen, ScreenState  # noqa: E402

DT = 0.1
T0 = 1_800_000_000.0         # heure « réelle » simulée au début (time.time())


class FakeActuator:
    def __init__(self):
        self.actions: list[tuple[float, str]] = []
        self.now = 0.0

    def click(self, name, box):
        self.actions.append((self.now, name))

    def key(self, name):
        self.actions.append((self.now, f"touche {name}"))

    def drag(self, name, start, end):
        self.actions.append((self.now, f"glisser {name}"))

    def scroll(self, name, box, notches):
        self.actions.append((self.now, f"molette {notches:+d}"))

    def names(self):
        return [n for _, n in self.actions]


class Sim:
    """Fait défiler des écrans simulés, une décision toutes les 0,1 s."""

    def __init__(self, cfg: Config | None = None, disarm_outcome="reussi", disarm_clicks=1,
                 hearts: dict[int, int | None] | None = None, flames: Flames | None = None):
        self.cfg = cfg or Config()
        self.flames = flames or Flames(None, self.cfg.flame_recharge_h, self.cfg.flames_before_wait)
        self.act = FakeActuator()
        self.stats = Stats()
        self.incidents: list[str] = []
        self.disarms = 0
        self.t = 0.0
        self.last_motion = -1e9
        self.disarm_outcome = disarm_outcome
        self.disarm_clicks = disarm_clicks
        self.hearts = hearts             # None : pas de lecteur de cœur
        self.uncertain = False
        self.bot = Bot(self.cfg, self.act, self.stats, self._disarm, self.incidents.append,
                       self._motion_reset, 0.0,
                       read_hearts=None if hearts is None else self._read_hearts,
                       flames=self.flames, clock=lambda: T0 + self.t)

    def _read_hearts(self, slots):
        return {s: HeartReading(self.hearts.get(s), self.uncertain, 0.9) for s in slots}

    def _disarm(self):
        self.disarms += 1
        return SimpleNamespace(outcome=self.disarm_outcome,
                               clicks=[{"bet": None}] * self.disarm_clicks,
                               needs_pause=self.disarm_outcome in ("souris_bougee", "delai"))

    def _motion_reset(self, now):
        pass   # comme le vrai détecteur : un changement d'écran n'est pas un mouvement

    def run(self, screen: Screen, seconds: float, moving: bool = False, **flags):
        dungeon = flags.get("dungeon", self.bot.profile.dungeon) \
            if screen == Screen.DUNGEON_SELECT else None
        st = ScreenState(screen, spd_on=flags.get("spd"), auto_on=flags.get("auto"),
                         flames=flags.get("flames"), poisoned=tuple(flags.get("poisoned", ())),
                         stoned=tuple(flags.get("stoned", ())),
                         route_error=flags.get("route_error", False),
                         reinikus_box=flags.get("reinikus_box"),
                         spell_box=flags.get("spell_box"), dungeon=dungeon,
                         map_title=flags.get("map_title"),
                         map_targets=dict(flags.get("map_targets", {})),
                         button=flags.get("button"), items=tuple(flags.get("items", ())))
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

    def test_bouton_du_profil(self):
        s = Sim(Config(profile="alabaster_b2f"))
        clicked = []
        s.act.click = lambda name, box: (clicked.append(box), s.act.actions.append((s.t, name)))
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(clicked, [L.FLOOR_BUTTONS[1]])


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

    def test_auto_sans_effet_pas_de_pause(self):
        # Vu le 13/12 : en embuscade, le jeu ignore Auto tant que l'ennemi agit.
        s = Sim()
        s.run(Screen.BATTLE, 20, spd=True, auto=False)
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names().count("Auto"), 10)     # toutes les 2 s
        s.run(Screen.BATTLE, 5, spd=True, auto=True)
        self.assertEqual(s.act.names().count("Auto"), 10)

    def test_combat_bloque_pause_quand_meme(self):
        s = Sim(Config(max_battle_duration_s=30))
        s.run(Screen.BATTLE, 32, spd=True, auto=False)
        self.assertIn("combat", s.bot.paused)

    def test_clignotement_ne_remet_pas_les_compteurs(self):
        s = Sim()
        for _ in range(5):
            s.run(Screen.BATTLE, 1.6, spd=False, auto=False)
            s.run(Screen.UNKNOWN, 0.5)
        times = [t for t, n in s.act.actions if n == "Spd"]
        self.assertTrue(all(b - a >= 2.0 - 1e-6 for a, b in zip(times, times[1:])), times)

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
        self.assertEqual(s.act.names()[:7], ["icône coffre"] * 5 + ["icône sortie", "icône coffre"])
        self.assertIsNone(s.bot.paused)
        s.run(Screen.EXPLORATION, 60)
        self.assertEqual(s.act.names().count("icône sortie"), 3)
        self.assertIn("sans mouvement", s.bot.paused)
        self.assertTrue(s.incidents)

    def test_image_gardee_apres_clics_coffre_sans_effet(self):
        s = Sim()
        s.run(Screen.EXPLORATION, 30)
        self.assertEqual(s.incidents.count("clic coffre sans effet"), 1)

    def test_message_plus_de_coffre_tres_bref(self):
        s = Sim()
        s.run(Screen.EXPLORATION, 3.5)
        s.run(Screen.NO_TREASURE, 0.2)
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône sortie")

    def detour(self):
        s = Sim()
        while "icône sortie" not in s.act.names():
            s.run(Screen.EXPLORATION, 0.1)
            self.assertLess(s.t, 30)
        return s

    def test_detour_puis_plus_de_coffre(self):
        s = self.detour()
        s.run(Screen.EXPLORATION, 2.5, moving=True)
        self.assertEqual(s.act.names()[-1], "icône sortie")
        s.run(Screen.EXPLORATION, 1, moving=True)          # reclique coffre en marchant
        self.assertEqual(s.act.names()[-1], "icône coffre")
        self.assertEqual(s.bot.m.objective, CHEST)
        s.run(Screen.NO_TREASURE, 0.5)
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.bot.m.objective, EXIT)
        self.assertEqual(s.act.names()[-1], "icône sortie")

    def test_detour_coupe_par_un_combat(self):
        s = self.detour()
        s.run(Screen.EXPLORATION, 1, moving=True)
        s.run(Screen.LOADING, 1)
        s.run(Screen.BATTLE, 5, spd=True, auto=True)
        s.run(Screen.EXPLORATION, 4, moving=True)          # le groupe repart vers la sortie
        self.assertEqual(s.act.names()[-1], "icône coffre")

    def test_detour_garde_si_le_jeu_perd_le_premier_plan(self):
        s = self.detour()
        s.bot.refresh(s.t)
        s.run(Screen.EXPLORATION, 4, moving=True)
        self.assertEqual(s.act.names()[-1], "icône coffre")

    def test_detour_arrive_a_la_sortie(self):
        s = self.detour()
        s.run(Screen.EXPLORATION, 1, moving=True)
        s.run(Screen.LOADING, 2)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.stats.runs, 1)
        self.assertEqual(s.act.names()[-1], "étage")
        self.assertEqual(s.bot.detours, 0)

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

    def test_retour_au_premier_plan(self):
        s = Sim()
        s.run(Screen.UNKNOWN, 10)
        s.bot.refresh(s.t)                       # jeu de nouveau devant après un moment
        s.run(Screen.UNKNOWN, 10)
        self.assertIsNone(s.bot.paused)          # le chrono de l'écran inconnu repart de zéro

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


class TestOuvreurs(unittest.TestCase):
    """Étape E : cœur (fortitude) des ouvreurs."""

    def chest(self, s, who_s=1.5):
        s.run(Screen.CHEST_PROMPT, 0.5)
        s.run(Screen.WHO_OPENS, who_s)

    def test_premier_ouvreur_assez_de_coeur(self):
        s = Sim(hearts={5: 25, 6: 80})          # seuil 30 par défaut
        self.chest(s)
        self.assertIn("ouvreur 6", s.act.names())
        self.assertNotIn("ouvreur 5", s.act.names())
        self.assertEqual(s.stats.hearts, {"5": 25, "6": 80})

    def test_attend_une_lecture_stable(self):
        s = Sim(hearts={5: 55, 6: 100})
        s.run(Screen.WHO_OPENS, 0.3)             # anti-rebond
        for v in (12, 47, 63, 80):               # fenêtre en animation : lectures changeantes
            s.hearts[5] = v
            s.run(Screen.WHO_OPENS, 0.2)
        self.assertEqual(s.act.names(), [])
        s.run(Screen.WHO_OPENS, 0.8)
        self.assertEqual(s.act.names(), ["ouvreur 5"])

    def test_seuil_desactive(self):
        s = Sim(Config(opener_min_heart=0), hearts={5: 3, 6: 100})
        self.chest(s)
        self.assertIn("ouvreur 5", s.act.names())

    def test_ouvreur_refuse(self):
        s = Sim(hearts={5: 60, 6: 90})
        self.chest(s, who_s=5)                   # l'écran reste : refus
        names = s.act.names()
        self.assertIn("ouvreur 5", names)
        self.assertIn("ouvreur 6", names)
        self.assertTrue(any("refusé" in i for i in s.incidents))
        self.assertIsNone(s.bot.paused)

    def test_coeur_douteux_capture(self):
        s = Sim(hearts={5: 72, 6: 90})
        s.uncertain = True
        self.chest(s)
        self.assertIn("coeur douteux", s.incidents)
        self.assertIn("ouvreur 5", s.act.names())

    def test_coeur_douteux_pendant_l_animation_seulement(self):
        # Vu le 13/12 : une capture « cœur douteux » à chaque coffre, alors que la
        # lecture stable était sûre (images de la fenêtre en train de s'ouvrir).
        s = Sim(hearts={5: 90, 6: 100})
        s.uncertain = True
        s.run(Screen.WHO_OPENS, 0.4)
        s.uncertain = False
        s.run(Screen.WHO_OPENS, 1.2)
        self.assertNotIn("coeur douteux", s.incidents)
        self.assertIn("ouvreur 5", s.act.names())

    def test_coeur_douteux_conforme_a_l_estimation(self):
        # PC du frère, 17/12 : 604 alertes en une nuit sur des lectures justes.
        s = Sim(hearts={5: 90, 6: 100})
        self.chest(s)                            # 1er coffre : rien à comparer
        s.incidents.clear()
        s.uncertain = True
        self.chest(s)
        self.assertNotIn("coeur douteux", s.incidents)

    def test_coeur_douteux_image_isolee(self):
        # Séance longue du 13/12 : 88 alertes sur 87 coffres, une image isolée
        # sous le seuil (bordure clignotante de la carte choisie) suffisait.
        for k in range(15):                      # l'image douteuse tombe à chaque instant possible
            s = Sim(hearts={5: 90, 6: 100})
            for i in range(15):
                s.uncertain = i == k
                s.run(Screen.WHO_OPENS, 0.1)
            self.assertNotIn("coeur douteux", s.incidents, k)
            self.assertIn("ouvreur 5", s.act.names())

    def test_coeur_illisible_pause(self):
        s = Sim(hearts={5: None, 6: None})
        s.run(Screen.WHO_OPENS, 6)
        self.assertIn("illisible", s.bot.paused)

    def test_un_ouvreur_illisible_l_autre_suffit(self):
        # 13/12 : icône de poison à la place du cœur de la case 6, case 5 à 90.
        s = Sim(hearts={5: 90, 6: None})
        s.run(Screen.WHO_OPENS, 1.5)
        self.assertIsNone(s.bot.paused)
        self.assertIn("ouvreur 5", s.act.names())

    def test_premier_ouvreur_illisible_le_second_ouvre(self):
        s = Sim(hearts={5: None, 6: 80})
        s.run(Screen.WHO_OPENS, 1.5)
        self.assertIsNone(s.bot.paused)
        self.assertIn("ouvreur 6", s.act.names())

    def test_plus_d_ouvreur_fin_du_tour_puis_attente(self):
        s = Sim(hearts={5: 20, 6: 10})
        s.run(Screen.EXPLORATION, 1, moving=True)
        self.chest(s)
        self.assertEqual(s.act.names()[-1], "Close")
        self.assertEqual(s.bot.m.objective, EXIT)
        self.assertEqual(s.stats.runs_without_opener, 1)
        s.run(Screen.EXPLORATION, 4)
        self.assertEqual(s.act.names()[-1], "icône sortie")
        s.run(Screen.CHEST_PROMPT, 1)            # coffre lâché sur le chemin
        self.assertEqual(s.act.names()[-1], "Do nothing")
        s.run(Screen.EXPLORATION, 4)
        s.run(Screen.LOADING, 1)
        s.run(Screen.DUNGEON_SELECT, 2)
        self.assertEqual(s.stats.runs, 1)
        self.assertIn("fortitude", s.bot.paused)
        self.assertNotEqual(s.act.names()[-1], "étage")
        # ouvreur 5 : 20 → 50 = 30 points × 5 min = 150 min
        eta = s.bot.resume_at - s.t
        self.assertAlmostEqual(eta / 60, 150, delta=2)
        s.run(Screen.DUNGEON_SELECT, eta - 5)
        self.assertIsNotNone(s.bot.paused)
        s.run(Screen.DUNGEON_SELECT, 10)
        self.assertIsNone(s.bot.paused)
        self.assertEqual(s.act.names()[-1], "étage")
        self.assertFalse(s.bot.no_opener)
        self.assertGreater(s.stats.heart_wait_min, 140)

    def test_plus_d_ouvreur_reprise_manuelle(self):
        s = Sim(hearts={5: 20, 6: 10})
        self.chest(s)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertIsNotNone(s.bot.paused)
        s.bot.resume(s.t)                        # F8
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names()[-1], "étage")

    def test_plus_d_ouvreur_arret(self):
        s = Sim(Config(when_no_opener="stop"), hearts={5: 20, 6: 10})
        self.chest(s)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertTrue(s.bot.stopped)

    def test_lecture_invraisemblable(self):
        # Vu le 12/12 : NoalshaDesu à 90 lue « 20 », le bot passait à Kyara-Meru.
        s = Sim(hearts={5: 90, 6: 100})
        self.chest(s)
        s.run(Screen.DISARM, 0.5)
        s.run(Screen.EXPLORATION, 1, moving=True)
        s.hearts[5] = 20
        s.run(Screen.CHEST_PROMPT, 0.5)
        s.run(Screen.WHO_OPENS, 6)
        self.assertNotIn("ouvreur 6", s.act.names())
        self.assertIn("coeur invraisemblable", s.incidents)
        self.assertIn("illisible", s.bot.paused)
        s.bot.resume(s.t)                        # F8 : l'utilisateur a vérifié
        s.run(Screen.WHO_OPENS, 1.5)
        self.assertEqual(s.act.names()[-1], "ouvreur 6")   # 20 < 30 : 6 prend le relais

    def test_noalshadesu_garde_la_main_jusqu_a_30(self):
        s = Sim(hearts={5: 31, 6: 100})
        self.chest(s)
        self.assertEqual(s.act.names()[-1], "ouvreur 5")
        s.run(Screen.EXPLORATION, 1, moving=True)
        s.hearts[5] = 29
        self.chest(s)
        self.assertEqual(s.act.names()[-1], "ouvreur 6")

    def test_cout_du_coffre_note(self):
        s = Sim(hearts={5: 80, 6: 100}, disarm_outcome="piege", disarm_clicks=2)
        self.chest(s)
        s.run(Screen.DISARM, 0.5)
        s.run(Screen.EXPLORATION, 1, moving=True)
        s.hearts[5] = 74
        self.chest(s)
        self.assertEqual(s.stats.heart_changes[-1],
                         {"slot": 5, "before": 80, "after": 74, "outcome": "piège"})


class TestProfils(unittest.TestCase):
    """Parcours du Ghost Castle (INTERFACE §13) : Zone 3 → escalier → Zone 4
    (coffres) → Sortie (escalier) → Sortie (cristal) → Return."""
    STAIRS = {"stairs_zone3": L.GHOST_ZONE3}
    AUTO = {"stairs_zone3": L.GHOST_ZONE3, "auto_move": L.GHOST_ZONE3}
    RETURN = L.CRYSTAL_MENU

    def ghost(self):
        s = Sim(Config(profile="ghost_castle"))
        s.bot.cleaned_run = 0          # vidage du lancement déjà fait (testé à part)
        return s

    def test_mauvais_donjon_arrete_le_bot(self):
        s = self.ghost()
        s.run(Screen.DUNGEON_SELECT, 1, dungeon="dungeon_alabaster")
        self.assertIn("Ghost Castle of the Northcleft", s.bot.stopped)
        self.assertIn("Alabaster Wolf Den", s.bot.stopped)
        self.assertEqual(s.act.names(), [])

    def test_titre_illisible_arrete_aussi(self):
        s = Sim()
        s.run(Screen.DUNGEON_SELECT, 1, dungeon=None)
        self.assertIn("non reconnu", s.bot.stopped)

    def test_tour_complet_ghost_castle(self):
        s = self.ghost()
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names(), ["étage"])
        s.run(Screen.LOADING, 2)
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "minimap")
        s.run(Screen.MAP, 1, map_title="map_zone3", map_targets=self.STAIRS)
        self.assertEqual(s.act.names()[-1], "escalier")
        s.run(Screen.MAP, 1, map_title="map_zone3", map_targets=self.AUTO)
        self.assertEqual(s.act.names()[-1], "Auto-Move")
        s.run(Screen.EXPLORATION, 4, moving=True)
        s.run(Screen.LOADING, 2)
        s.run(Screen.EXPLORATION, 3.5)              # nouvel étage : on lit la carte
        self.assertEqual(s.act.names()[-1], "minimap")
        s.run(Screen.MAP, 1, map_title="map_zone4")
        self.assertEqual(s.bot.route.floor, "Zone 4")
        self.assertEqual(s.act.names()[-1], "touche esc")
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône coffre")
        s.run(Screen.NO_TREASURE, 1)
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône sortie")
        s.run(Screen.LOADING, 2)                     # escalier qui redescend en Zone 3
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône sortie")
        s.run(Screen.CRYSTAL, 1, button=self.RETURN)
        self.assertEqual(s.act.names()[-1], "Return")
        s.run(Screen.LOADING, 2)
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.stats.runs, 1)
        self.assertEqual(s.act.names()[-1], "étage")
        self.assertEqual(s.bot.paused, None)

    def test_combat_sur_le_chemin_de_l_escalier(self):
        s = self.ghost()
        s.run(Screen.DUNGEON_SELECT, 1)
        s.run(Screen.EXPLORATION, 3.5)
        s.run(Screen.MAP, 1, map_title="map_zone3", map_targets=self.STAIRS)
        s.run(Screen.MAP, 1, map_title="map_zone3", map_targets=self.AUTO)
        s.run(Screen.EXPLORATION, 2, moving=True)
        s.run(Screen.LOADING, 1)                     # embuscade
        s.run(Screen.BATTLE, 3, spd=True, auto=True)
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "minimap")
        s.run(Screen.MAP, 1, map_title="map_zone3", map_targets=self.STAIRS)
        self.assertEqual(s.bot.route.floor, "Zone 3")
        self.assertEqual(s.act.names()[-1], "escalier")

    def test_escalier_introuvable_pause(self):
        s = self.ghost()
        s.run(Screen.DUNGEON_SELECT, 1)
        s.run(Screen.EXPLORATION, 3.5)
        s.run(Screen.MAP, 1, map_title="map_zone3")
        self.assertIn("escalier introuvable", s.bot.paused)

    def test_cristal_avant_la_fin_du_tour(self):
        s = self.ghost()
        s.run(Screen.DUNGEON_SELECT, 1)
        s.run(Screen.CRYSTAL, 1, button=self.RETURN)
        self.assertIn("cristal", s.bot.paused)
        self.assertNotIn("Return", s.act.names())

    def test_alabaster_b1f_ne_touche_pas_a_la_carte(self):
        s = Sim()
        s.run(Screen.DUNGEON_SELECT, 1)
        s.run(Screen.LOADING, 2)
        s.run(Screen.EXPLORATION, 3.5)
        self.assertEqual(s.act.names()[-1], "icône coffre")
        s.run(Screen.MAP, 1, map_title="map_alabaster_b1f")
        self.assertEqual(s.act.names()[-1], "touche esc")


def rows(equipped: int, free: int, selected: int = 0) -> tuple[ItemRow, ...]:
    """Lignes de l'Item List : `equipped` équipées puis `free` non équipées,
    dont les `selected` premières en orange."""
    out = [ItemRow(-300 + 58 * i, True, False) for i in range(equipped)]
    out += [ItemRow(-300 + 58 * (equipped + i), False, i < selected) for i in range(free)]
    return tuple(out)


class TestVidage(unittest.TestCase):
    """Vidage des inventaires au Ghost Castle (au lancement, puis tous les 5 tours)."""
    PUT = L.ITEM_LIST_CLOSE      # position quelconque : le bouton vient de l'écran

    def setUp(self):
        self.s = Sim(Config(profile="ghost_castle"))
        self.clicked = []
        act = self.s.act

        def click(name, box):
            self.clicked.append((name, box))
            act.actions.append((act.now, name))
        act.click = click

    def item_list(self, equipped, free, selected=0, seconds=1.0):
        put = self.PUT if selected else None
        self.s.run(Screen.ITEM_LIST, seconds, items=rows(equipped, free, selected), button=put)

    def ouvre_la_liste(self):
        s = self.s
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names(), ["perso 1"])
        s.run(Screen.CHAR_SHEET, 1)
        self.assertEqual(s.act.names()[-1], "onglet Inventory")
        s.run(Screen.INVENTORY, 1)
        self.assertEqual(s.act.names()[-1], "Item List")

    def test_vidage_au_lancement(self):
        s = self.s
        self.ouvre_la_liste()
        # Perso 1 : 2 objets à ranger, sélectionnés un par un.
        self.item_list(6, 2, 0)
        self.assertEqual(s.act.names()[-1], "objet")
        self.item_list(6, 2, 1)
        self.item_list(6, 2, 2)
        self.assertEqual(s.act.names()[-1], "Put in Storage")
        self.item_list(6, 0, 0, seconds=1)     # rangés : onglet du perso 2
        self.assertEqual(s.act.names()[-1], "onglet perso 2")
        self.item_list(6, 0, 0, seconds=1.6)   # perso 2 vide → perso 3
        self.assertEqual(s.act.names()[-1], "onglet perso 3")
        self.item_list(6, 0, 0, seconds=1.6)   # perso 3 vide aussi : 2 d'affilée, on ferme
        self.assertEqual(s.act.names()[-1], "Close")
        self.assertNotIn("onglet perso 4", s.act.names())
        s.run(Screen.INVENTORY, 1)
        self.assertEqual(s.act.names()[-1], "fermer la fiche")
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names()[-1], "étage")
        self.assertEqual((s.stats.inventory_cleanups, s.stats.items_stored), (1, 2))
        self.assertIsNone(s.bot.paused)

    def test_ne_clique_jamais_une_ligne_equipee(self):
        self.ouvre_la_liste()
        self.item_list(6, 3, 0)
        self.item_list(6, 3, 1)
        self.item_list(6, 3, 2)
        equipped = {r.click_box for r in rows(6, 3) if r.equipped}
        self.assertFalse([n for n, b in self.clicked if b in equipped])
        self.assertNotIn("Discard", self.s.act.names())

    def test_stockage_plein_arrete_le_bot(self):
        s = self.s
        self.ouvre_la_liste()
        self.item_list(6, 1, 1)
        self.assertEqual(s.act.names()[-1], "Put in Storage")
        self.item_list(6, 1, 1, seconds=5)    # rien ne bouge
        self.assertIn("stockage plein", s.bot.stopped)

    def test_vidage_tous_les_5_tours(self):
        s = self.s
        s.bot.cleaned_run = 0
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names(), ["étage"])
        s.stats.runs = 5
        s.bot.route.returning = True
        s.bot.m.objective = "SORTIE"
        s.run(Screen.LOADING, 1)
        s.stats.runs = 4                       # le 5e tour se termine en arrivant
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.stats.runs, 5)
        self.assertEqual(s.act.names()[-1], "perso 1")

    def test_alabaster_ne_vide_jamais(self):
        s = Sim()
        s.run(Screen.DUNGEON_SELECT, 1)
        self.assertEqual(s.act.names(), ["étage"])


class TestRouteIntrouvable(unittest.TestCase):
    """« The route to the destination cannot be found. » (Zone 4, 14/12)."""

    def zone4(self):
        s = Sim(Config(profile="ghost_castle"))
        s.bot.cleaned_run = 0
        s.run(Screen.DUNGEON_SELECT, 1)
        s.run(Screen.LOADING, 1)
        s.run(Screen.EXPLORATION, 4)
        s.run(Screen.MAP, 1, map_title="map_zone4")
        s.run(Screen.EXPLORATION, 4)
        self.assertEqual(s.act.names()[-1], "icône coffre")
        return s

    def test_zone4_route_introuvable_coffres_finis(self):
        s = self.zone4()
        s.run(Screen.EXPLORATION, 1, route_error=True)
        self.assertEqual(s.bot.m.objective, "SORTIE")
        s.run(Screen.EXPLORATION, 4)
        self.assertEqual(s.act.names()[-1], "icône sortie")
        self.assertIsNone(s.bot.paused)

    def test_zone4_deux_clics_sans_bouger(self):
        s = self.zone4()
        s.run(Screen.EXPLORATION, 3.5)               # 2e clic coffre
        self.assertEqual(s.act.names().count("icône coffre"), 2)
        s.run(Screen.EXPLORATION, 3.5)               # toujours immobile : coffres finis
        self.assertEqual(s.bot.m.objective, "SORTIE")
        self.assertEqual(s.act.names()[-1], "icône sortie")

    def test_ailleurs_deux_essais_puis_detour(self):
        s = Sim()                                    # Alabaster B1F
        s.run(Screen.EXPLORATION, 4)
        self.assertEqual(s.act.names(), ["icône coffre"])
        s.run(Screen.EXPLORATION, 0.5, route_error=True)
        s.run(Screen.EXPLORATION, 1.5)               # nouvel essai 1,5 s après
        self.assertEqual(s.act.names().count("icône coffre"), 2)
        s.run(Screen.EXPLORATION, 0.5, route_error=True)
        s.run(Screen.EXPLORATION, 1.5)
        self.assertEqual(s.act.names().count("icône coffre"), 3)
        self.assertIsNone(s.bot.stopped)
        s.run(Screen.EXPLORATION, 0.5, route_error=True)
        self.assertIsNone(s.bot.stopped)
        self.assertEqual(s.act.names()[-1], "icône sortie")
        s.run(Screen.EXPLORATION, 3.5, moving=True)
        self.assertEqual(s.act.names()[-1], "icône coffre")

    def test_vers_la_sortie_deux_essais_puis_arret(self):
        s = Sim()
        s.run(Screen.EXPLORATION, 4)
        s.run(Screen.NO_TREASURE, 0.5)
        s.run(Screen.EXPLORATION, 3.5)
        for _ in range(3):
            s.run(Screen.EXPLORATION, 0.5, route_error=True)
            s.run(Screen.EXPLORATION, 1.5)
        self.assertIn("route introuvable", s.bot.stopped)


if __name__ == "__main__":
    unittest.main()


class TestAutoQuiClignote(unittest.TestCase):
    """PC du frère (17/12) : l'Auto allumé passait parfois pour éteint une
    image, le bot recliquait et l'éteignait."""

    def test_eteint_un_instant_pas_de_clic(self):
        s = Sim()
        s.run(Screen.BATTLE, 1, spd=True, auto=True)
        for _ in range(5):
            s.run(Screen.BATTLE, 0.2, spd=True, auto=False)
            s.run(Screen.BATTLE, 0.5, spd=True, auto=True)
        self.assertNotIn("Auto", s.act.names())

    def test_vraiment_eteint_clic(self):
        s = Sim()
        s.run(Screen.BATTLE, 1.5, spd=True, auto=False)
        self.assertEqual(s.act.names().count("Auto"), 1)


class TestMinimapQuiBougeSansArret(unittest.TestCase):
    def test_relance_apres_45_s(self):
        # PC du frère, 16/12 : minimap « en mouvement » 5 min, groupe à l'arrêt.
        s = Sim()
        s.run(Screen.EXPLORATION, 40, moving=True)
        self.assertNotIn("icône coffre", s.act.names())
        s.run(Screen.EXPLORATION, 10, moving=True)
        self.assertIn("icône coffre", s.act.names())
        self.assertIn("minimap bouge sans arret", s.incidents)
        self.assertIsNone(s.bot.paused)
