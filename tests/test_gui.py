"""Interface (étape G2) : flux d'événements, placement de la fenêtre, textes
FR/EN, notifications, et la fenêtre pilotant un vrai BotRunner sur une
fausse capture (observation : aucun clic)."""
from __future__ import annotations

import logging
import os
import string
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from app.bot import runner as runner_mod  # noqa: E402
from app.bot.calibration import Calibration  # noqa: E402
from app.bot.config import Config  # noqa: E402
from app.bot.flames import Flames  # noqa: E402
from app.bot.profiles import PROFILES  # noqa: E402
from app.bot.revive_learn import ReviveLearner  # noqa: E402
from app.bot.runner import BotRunner, Snapshot  # noqa: E402
from app.gui import i18n, placement  # noqa: E402
from app.gui.events import EventFeed, interpret  # noqa: E402
from app.gui.main_window import MainWindow, should_notify  # noqa: E402
from test_runner import FakeCapture  # noqa: E402

APP = QApplication.instance() or QApplication([])


class TestEvents(unittest.TestCase):
    def test_lignes_gardees_et_reecrites(self):
        cases = {
            "=== Tour 12 terminé. 40 min, 12 tours": ("Tour 12 terminé", "ok"),
            "PAUSE : cœur des ouvreurs illisible (F8 pour reprendre)":
                ("Pause : cœur des ouvreurs illisible", "warn"),
            "PAUSE : mini-jeu : curseur_fige (F8 pour reprendre)":
                ("Pause : mini-jeu : curseur figé", "warn"),
            "ARRÊT : touche d'arrêt": ("Arrêt : touche d'arrêt", "warn"),
            "Résurrection : reussi (1 clic(s) chronométré(s))": ("Résurrection réussie", "ok"),
            "Résurrection : pv_trop_bas (0 clic(s) chronométré(s))":
                ("Résurrection : PV trop bas", "warn"),
            "Mini-jeu : piege (2 clic(s))": ("Mini-jeu : piège déclenché", "warn"),
            "Poison soigné (case(s) 6).": ("Poison soigné (case(s) 6).", "ok"),
            "  attente (fortitude) : case 5 = 20, reprise dans ~12 min":
                ("Attente (fortitude) : case 5 = 20, reprise dans ~12 min", "info"),
        }
        for line, expected in cases.items():
            self.assertEqual(interpret(line), expected, line)

    def test_lignes_ignorees(self):
        for line in ("écran : exploration", "  clic « Who will open it? »",
                     "Mini-jeu : reussi (1 clic(s))", "--- 12 min, 3 tours"):
            self.assertIsNone(interpret(line), line)

    def test_capture_rattachee_a_la_pause(self):
        feed = EventFeed()
        log = logging.getLogger("test_events")
        log.setLevel(logging.INFO)
        log.addHandler(feed)
        try:
            log.warning("PAUSE : mini-jeu : curseur_fige (F8 pour reprendre)")
            log.info("  capture enregistrée : 20261213_182824_mini_jeu.jpg")
            log.info("écran : exploration")
        finally:
            log.removeHandler(feed)
        events = feed.since(0)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].capture, "20261213_182824_mini_jeu.jpg")
        self.assertEqual(feed.since(events[0].seq), [])


class TestPlacement(unittest.TestCase):
    LEFT, RIGHT = (0, 0, 2560, 1400), (2560, 0, 4480, 1040)
    GAME = (0, 0, 2560, 1440)

    def test_deux_ecrans_vers_l_autre(self):
        p = placement.plan((100, 100, 1020, 780), self.GAME, [self.LEFT, self.RIGHT])
        self.assertEqual((p.action, p.screen), ("move", 1))

    def test_deja_sur_l_autre_ecran(self):
        self.assertEqual(placement.plan((2700, 100, 3620, 780), self.GAME,
                                        [self.LEFT, self.RIGHT]).action, "ok")

    def test_un_seul_ecran(self):
        self.assertEqual(placement.plan((100, 100, 1020, 780), self.GAME, [self.LEFT]).action,
                         "minimize")

    def test_essai_un_seul_ecran(self):
        with mock.patch.dict(os.environ, {"BOTDAPHNE_UN_ECRAN": "1"}):
            p = placement.plan((100, 100, 1020, 780), self.GAME, [self.LEFT, self.RIGHT])
        self.assertEqual(p.action, "minimize")

    def test_ecrans_reels_lisibles(self):
        screens = placement.monitors()
        self.assertGreaterEqual(len(screens), 1)
        for s in screens:
            self.assertLess(s[0], s[2])


class TestI18n(unittest.TestCase):
    def tearDown(self):
        i18n.set_lang("fr")

    def test_toutes_les_langues_et_memes_champs(self):
        fields = lambda s: sorted(f for _, f, _, _ in string.Formatter().parse(s) if f)  # noqa: E731
        for key, entry in i18n.TEXTS.items():
            for lang in i18n.LANGS:
                self.assertTrue(entry.get(lang), f"{key} : {lang} manquant")
            self.assertEqual(fields(entry["fr"]), fields(entry["en"]), key)

    def test_anglais(self):
        i18n.set_lang("en")
        self.assertEqual(i18n.tr("btn_pause", key="F8"), "Pause (F8)")
        with self.assertRaises(ValueError):
            i18n.set_lang("de")


class TestNotification(unittest.TestCase):
    def snap(self, state, manual=False, error="", reason="x"):
        return Snapshot(state=state, reason=reason, manual=manual, error=error)

    def test_regles(self):
        run = self.snap("marche")
        self.assertIsNotNone(should_notify(run, self.snap("pause")))
        self.assertIsNone(should_notify(run, self.snap("pause", manual=True)))
        self.assertIsNone(should_notify(run, self.snap("attente")))
        self.assertIsNone(should_notify(self.snap("pause"), self.snap("pause")))
        self.assertIsNone(should_notify(run, self.snap("arret", manual=True)))
        self.assertIsNotNone(should_notify(run, self.snap("arret", error="Boom")))


def wait_until(cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        APP.processEvents()
        if cond():
            return True
        time.sleep(0.05)
    return False


class TestWindow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        for name, value in (("is_foreground", True), ("bring_to_front", True),
                            ("visible_fraction", 1.0)):
            p = mock.patch.object(runner_mod, name, return_value=value)
            p.start()
            self.addCleanup(p.stop)

        def factory(cfg, log_dir, log_path):
            return BotRunner(cfg, log_dir, observe=True, countdown=False, hotkeys=False,
                             capture_factory=FakeCapture,
                             calibration=Calibration(self.dir / "calibration.json"),
                             learner=ReviveLearner(self.dir / "revive.json"),
                             flames=Flames(self.dir / "flammes.json"), log_path=log_path)

        game = SimpleNamespace(client=SimpleNamespace(left=0, top=0, right=2560, bottom=1440))
        self.win = MainWindow(self.dir, observe=True, runner_factory=factory,
                              load_config=Config, save_config=lambda c: None,
                              find_game=lambda title: game,
                              manage_placement=False, tray=False)

    def tearDown(self):
        if self.win.running():
            self.win.stop()
            self.win.thread.join(5)
        self.win.timer.stop()
        logging.getLogger("bot").removeHandler(self.win.feed)
        for h in list(runner_mod._log_handlers):
            logging.getLogger("bot").removeHandler(h)
            h.close()
        runner_mod._log_handlers.clear()
        self.win.deleteLater()
        self.tmp.cleanup()

    def state(self):
        self.win.poll()
        return self.win.prev.state if self.win.prev else None

    def texts(self):
        return [self.win.events.item(i).text() for i in range(self.win.events.count())]

    def test_demarrer_pause_reprise_arret(self):
        w = self.win
        self.assertTrue(w.btn_start.isEnabled())
        self.assertFalse(w.btn_stop.isEnabled())
        w.start()
        self.assertTrue(wait_until(lambda: self.state() == "marche"))
        self.assertFalse(w.btn_start.isEnabled())
        self.assertTrue(w.btn_pause.isEnabled())

        w.toggle_pause()                                   # pause demandée : pas de notification
        self.assertTrue(wait_until(lambda: self.state() == "pause"))
        self.assertEqual(w.notifications, [])
        self.assertIn("F8", w.btn_pause.text())
        w.toggle_pause()
        self.assertTrue(wait_until(lambda: self.state() == "marche"))

        w.stop_after_run()                                 # demande, puis annulation
        self.assertTrue(wait_until(lambda: self.state() and w.prev.last_run))
        self.assertIn("arrêt à la fin du tour", w.state_detail.text())
        self.assertIn("Annuler", w.btn_last_run.text())
        self.assertEqual(w.messages, ["Bot : arrêt à la fin du tour"])
        w.stop_after_run()
        self.assertTrue(wait_until(lambda: self.state() and not w.prev.last_run))
        self.assertIn("Fin du tour (F10)", w.btn_last_run.text())
        self.assertEqual(len(w.messages), 2)
        self.assertIn("annulé", w.messages[1])

        w.runner.bot.pause("cœur des ouvreurs illisible", time.perf_counter())
        self.assertTrue(wait_until(lambda: self.state() == "pause"))
        self.assertEqual(len(w.notifications), 1)          # pause involontaire : notification
        self.assertIn("illisible", w.notifications[0][1])
        self.assertTrue(wait_until(lambda: any("illisible" in t for t in self.texts())))

        w.stop()
        self.assertTrue(wait_until(lambda: not w.running()))
        self.assertEqual(self.state(), "arret")
        self.assertEqual(len(w.notifications), 1)          # arrêt demandé : rien de plus
        self.assertTrue(w.btn_start.isEnabled())
        self.assertTrue((self.dir / "recap.txt").exists())
        self.assertTrue(any("Arrêt" in t for t in self.texts()))

    def test_profil_sur_le_tableau_de_bord(self):
        # 15/12 : la liste était grisée, en affichage seul. Bot arrêté, on
        # choisit ici ; seul le profil est enregistré, le reste du formulaire
        # des Réglages garde ses modifications en attente.
        w, saved = self.win, []
        w.settings._save_fn = saved.append
        w.load_config = lambda: saved[-1]                   # le bot relit ce qui est enregistré
        self.assertTrue(w.profile.isEnabled())
        self.assertEqual(w.profile.count(), len(PROFILES))
        spin = w.settings.rows["revive_max_attempts"].widget
        spin.setValue(5 if Config().revive_max_attempts != 5 else 4)  # modif. en cours
        i = w.profile.findData("alabaster_b1f_b2f")
        w.profile.setCurrentIndex(i)
        w.profile.activated.emit(i)
        self.assertEqual([c.profile for c in saved], ["alabaster_b1f_b2f"])
        self.assertEqual(saved[0].revive_max_attempts, Config().revive_max_attempts)
        self.assertEqual(w.settings.rows["profile"].widget.currentData(), "alabaster_b1f_b2f")
        self.assertTrue(w.settings.dirty())                 # la modif. en cours reste
        with mock.patch("app.gui.main_window.QMessageBox.question",
                        return_value=QMessageBox.No):       # « enregistrer avant ? » : non
            w.start()
        self.assertTrue(wait_until(lambda: self.state() == "marche"))
        self.assertFalse(w.profile.isEnabled())             # bot en marche : grisé
        self.assertEqual(w.runner.cfg.profile, "alabaster_b1f_b2f")

    def test_jeu_absent(self):
        self.win.find_game = lambda title: None
        with mock.patch("app.gui.main_window.QMessageBox.warning") as warn:
            self.win.start()
        warn.assert_called_once()
        self.assertFalse(self.win.running())


if __name__ == "__main__":
    unittest.main()
