"""Résurrection d'un compagnon : écran, lecture de l'image, chronométrage,
apprentissage et réaction de la machine à états."""
from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.bot.config import Config  # noqa: E402
from app.bot.revive_learn import ReviveLearner  # noqa: E402
from app.bot.revive_runner import RingTimer  # noqa: E402
from app.vision.revive import orange_radius, read_mc_hp, ring_region, trend  # noqa: E402
from app.vision.screens import Screen, classify  # noqa: E402
from test_machine import Sim  # noqa: E402

REF = ROOT / "docs/reference-screens"
REC = ROOT / "captures/revive_20261213"


def ref(name: str):
    img = cv2.imread(str(next(REF.glob(name + "*"))))
    assert img is not None, name
    return img


class TestEcran(unittest.TestCase):
    def test_quatre_captures_reconnues(self):
        for n in ("31", "32", "33", "34"):
            self.assertEqual(classify(ref(n)).screen, Screen.REVIVE, n)

    def test_defaite_et_combat_pas_confondus(self):
        self.assertEqual(classify(ref("23")).screen, Screen.DEFEAT)
        self.assertEqual(classify(ref("07")).screen, Screen.BATTLE)


class TestLecture(unittest.TestCase):
    def test_pv_du_perso_principal(self):
        self.assertAlmostEqual(read_mc_hp(ref("32")), 278 / 652, delta=0.02)
        self.assertAlmostEqual(read_mc_hp(ref("34")), 104 / 652, delta=0.02)   # écran rouge
        self.assertGreater(read_mc_hp(ref("31")), 0.9)

    def test_pas_de_barre_ailleurs(self):
        self.assertIsNone(read_mc_hp(ref("23")))

    def test_cercle_orange(self):
        img = ref("31")
        l, t, r, b = ring_region(img.shape[1], img.shape[0])
        o = orange_radius(img[t:b, l:r], img.shape[0] / 1080)
        self.assertIsNotNone(o)
        self.assertTrue(35 <= o <= 65, o)
        img = ref("32")                                          # vue large : pas d'orange
        self.assertIsNone(orange_radius(img[t:b, l:r], img.shape[0] / 1080))


def cycles(speed: float, n: int = 4, start: float = 290, end: float = 10, period: float = 0.4,
           fps: float = 60, direction: int = -1) -> list[tuple[float, float]]:
    """Rayons d'un cercle qui va du bord au centre (ou l'inverse), en boucle."""
    out = []
    for c in range(n):
        t = c * period
        r = start if direction < 0 else end
        while (r > end if direction < 0 else r < start):
            out.append((round(t, 4), r))
            t += 1 / fps
            r += direction * speed / fps
    return out


class TestChronometrage(unittest.TestCase):
    def test_sens_des_cercles(self):
        self.assertEqual(trend(cycles(1100, n=2)).kind, "in")
        self.assertEqual(trend(cycles(600, n=2, direction=1)).kind, "out")
        noise = [(i / 60, r) for i, r in enumerate([12, 30, 14, 60, 20, 11, 15, 280, 13, 40] * 6)]
        self.assertIsNone(trend(noise).kind)

    def test_clic_au_bon_moment(self):
        timer = RingTimer(aim=20, latency_s=0.030)
        speed = 1100
        for t, r in cycles(speed, n=1):
            tc = timer.feed(t, r)
            if tc is not None:
                break
        self.assertIsNotNone(tc)
        expected = (290 - 20) / speed - 0.030          # instant où le cercle est à 20 px, moins la latence
        self.assertAlmostEqual(tc, expected, delta=0.004)
        self.assertLessEqual(tc - t, timer.horizon + 1e-9)

    def test_trou_de_capture_ne_fait_pas_cliquer_trop_tot(self):
        # 26/12 : trou de 40 ms, vitesse mesurée 1840 px/s pour ≈ 1100, raté.
        timer = RingTimer(aim=30, latency_s=0.030)
        for t, r in ((3.3512, 298.5), (3.3679, 289.5), (3.3844, 274.5), (3.402, 259.5),
                     (3.4224, 244.5), (3.438, 229.5), (3.4526, 214.5), (3.4687, 202.5),
                     (3.5091, 196.5), (3.5195, 163.5), (3.5343, 145.5), (3.5507, 115.5)):
            tc = timer.feed(t, r)
        self.assertGreater(timer.last_v, -1300)
        self.assertGreater(tc, 3.585)                  # le clic raté était à 3,579

    def test_image_repetee_et_nouveau_cercle(self):
        timer = RingTimer(aim=10, latency_s=0.03)
        self.assertIsNone(timer.feed(0.00, 280))
        self.assertIsNone(timer.feed(0.01, 280))       # image figée : ignorée
        timer.feed(0.02, 260)
        timer.feed(0.03, 300)                          # nouveau cercle : la suite repart
        self.assertEqual(len(timer.run), 1)

    @unittest.skipUnless((REC / "rec1/log.csv").exists(), "enregistrement du 13/12 absent")
    def test_essai_reussi_du_13_12(self):
        """Rejoue les rayons mesurés pendant l'essai réussi (2560×1440) : le
        bot clique pendant un passage du cercle, cercle prévu dans l'orange."""
        with open(REC / "rec1/log.csv", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        timer = RingTimer(aim=22, latency_s=0.030)
        for row in rows:
            if row[1] == "None":
                continue
            t, r = float(row[0]), float(row[1]) * 1080 / 1440
            tc = timer.feed(t, r)
            if tc is not None:
                break
        self.assertIsNotNone(tc)
        self.assertLess(tc, 1.0)                       # dès le 1er ou 2e passage
        r_click = r + timer.last_v * (tc + 0.030 - t)
        self.assertLess(abs(r_click - 22), 8)


class TestTrenteFps(unittest.TestCase):
    def test_un_cercle_par_seconde_a_30_fps(self):
        # PC du frère, 20/12 : mini-jeu déjà lancé, un seul passage par seconde.
        import csv
        rows = [(float(t), float(r)) for t, r in csv.reader(open(ROOT / "tests/data/revive_30fps_frere.csv"))]
        first = [x for x in rows if x[0] <= 3.4]
        t1 = trend(first)
        self.assertEqual((t1.inward, t1.outward, t1.kind), (1, 0, None))   # d'où l'observation en plus
        self.assertEqual(trend(rows).kind, "in")


class TestApprentissage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "revive.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_latence_de_depart(self):
        self.assertEqual(ReviveLearner(self.path).choose_latency(), 30)

    def test_change_de_latence_apres_des_rates(self):
        lr = ReviveLearner(self.path)
        for _ in range(2):
            lr.record({"latency_ms": 30, "result": "ko"})
        self.assertNotEqual(lr.choose_latency(), 30)
        lr.save()
        self.assertEqual(ReviveLearner(self.path).counts(30), (1, 2))    # gardé d'une séance à l'autre

    def test_orange_minuscule_n_apprend_rien(self):
        lr = ReviveLearner(self.path)
        lr.record({"latency_ms": 30, "result": "ko", "learn": False})
        self.assertEqual(lr.counts(30), (1, 0))
        self.assertEqual(len(lr.data["attempts"]), 1)


class TestMachine(unittest.TestCase):
    def sim(self, outcome: str | None, cfg: Config | None = None, ko: int | None = None) -> Sim:
        s = Sim(cfg)
        s.revives = 0
        if outcome is not None:
            def revive():
                s.revives += 1
                n = ko if ko is not None else (1 if outcome in ("rate", "perso_mort") else 0)
                return SimpleNamespace(outcome=outcome,
                                       attempts=[{"result": "ko"}] * n
                                       + ([{"result": "ok"}] if outcome == "reussi" else []))
            s.bot.revive = revive
        return s

    def test_reussite(self):
        s = self.sim("reussi")
        s.run(Screen.BATTLE, 1, spd=True, auto=True)
        s.run(Screen.REVIVE, 0.5)
        self.assertEqual(s.revives, 1)
        s.run(Screen.BATTLE, 2, spd=True, auto=True)
        s.run(Screen.EXPLORATION, 1)
        self.assertEqual(s.stats.revives, 1)
        self.assertEqual(s.stats.battles, 1)            # le combat continue : pas un nouveau
        self.assertIsNone(s.bot.paused)
        self.assertNotIn("Échap", s.act.names())

    def test_compagnon_reste_mort_pause_apres_combat(self):
        s = self.sim("pv_trop_bas")
        s.run(Screen.BATTLE, 1, spd=True, auto=True)
        s.run(Screen.REVIVE, 0.5)
        s.run(Screen.BATTLE, 2, spd=True, auto=True)
        self.assertIsNone(s.bot.paused)                 # pas de pause en plein combat
        s.run(Screen.EXPLORATION, 1)
        self.assertIn("compagnon resté mort", s.bot.paused or "")
        self.assertEqual(s.stats.revives_missed, 1)

    def _ouverte(self, outcome, cfg=None):
        s = self.sim(None, cfg)
        s.revives = 0

        def revive():
            s.revives += 1
            return SimpleNamespace(outcome=outcome, attempts=[], still_open=True)
        s.bot.revive = revive
        s.run(Screen.BATTLE, 1, spd=True, auto=True)
        s.run(Screen.REVIVE, 60)
        return s

    def test_interface_jamais_fermee_pause(self):
        # 26/12 : 110 attentes de 2 min d'affilée (3 h 40) sans pause.
        s = self._ouverte("pv_trop_bas")
        self.assertEqual(s.revives, 1)
        self.assertIn("toujours ouvert", s.bot.paused or "")
        self.assertEqual(s.stats.revives_missed, 1)
        self.assertEqual(s.act.names().count("touche esc"), 0)
        s.bot.resume(s.t if hasattr(s, "t") else 0)     # F8 sans rien changer : même compagnon
        s.run(Screen.REVIVE, 5)
        self.assertIsNotNone(s.bot.paused)
        self.assertEqual(s.stats.revives_missed, 1)

    def test_interface_ouverte_nouveaux_essais_bornes(self):
        self.assertEqual(self._ouverte("delai").revives, 4)
        self.assertEqual(self._ouverte("rate").revives, 1)
        s = self._ouverte("rate", Config(revive_even_if_mc_dies=True))
        self.assertEqual(s.revives, 4)
        self.assertIsNotNone(s.bot.paused)

    def test_interface_fermee_sans_rate_pas_de_pause(self):
        # 18/12, PC du frère : fermée 2 s après le clic de départ, personne de mort.
        s = self.sim("ferme")
        s.run(Screen.BATTLE, 1, spd=True, auto=True)
        s.run(Screen.REVIVE, 0.5)
        s.run(Screen.BATTLE, 2, spd=True, auto=True)
        s.run(Screen.EXPLORATION, 1)
        self.assertIsNone(s.bot.paused)
        self.assertEqual((s.stats.revives, s.stats.revives_missed), (0, 0))   # résultat inconnu

    def test_interface_fermee_apres_rate_pause(self):
        s = self.sim("ferme", ko=1)
        s.run(Screen.REVIVE, 0.5)
        s.run(Screen.EXPLORATION, 1)
        self.assertIn("compagnon resté mort", s.bot.paused or "")

    def test_sans_pause_si_reglage(self):
        s = self.sim("rate", Config(revive_pause_if_dead=False), ko=2)
        s.run(Screen.REVIVE, 0.5)
        s.run(Screen.EXPLORATION, 1)
        self.assertIsNone(s.bot.paused)

    def test_defaite_apres_rate_pas_de_pause(self):
        s = self.sim("perso_mort")
        s.run(Screen.REVIVE, 0.5)
        self.assertEqual(s.stats.revive_fails, 1)
        s.run(Screen.DEFEAT, 1, flames=3)
        self.assertIn("Rise again", s.act.names())
        s.run(Screen.BATTLE, 1, spd=True, auto=True)
        s.run(Screen.EXPLORATION, 1)
        self.assertIsNone(s.bot.paused)

    def test_desactive_pause_sans_rien_toucher(self):
        s = self.sim(None)
        s.run(Screen.REVIVE, 1)
        self.assertIn("résurrection désactivée", s.bot.paused or "")
        self.assertEqual(s.act.names(), [])

    def test_reglages(self):
        self.assertEqual(Config(revive="oui").validate(), ['revive : "auto", "observe" ou "off"'])
        self.assertTrue(Config(revive_min_hp=0).validate())


if __name__ == "__main__":
    unittest.main()
