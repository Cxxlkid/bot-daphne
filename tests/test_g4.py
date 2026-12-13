"""Onglets Récap et Vérification (G4) : liste et lecture des récaps, Copier,
ce que le bot a appris ; boucle de vérification sur un faux jeu (écrans
reconnus, écran inconnu enregistré, jeu recouvert), bloquée pendant que le
bot tourne."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.bot.calibration import Calibration  # noqa: E402
from app.bot.config import Config  # noqa: E402
from app.bot.revive_learn import ReviveLearner  # noqa: E402
from app.gui.check_tab import CheckTab  # noqa: E402
from app.gui.main_window import MainWindow  # noqa: E402
from app.gui.recap_tab import RecapTab, learned_lines, recap_files  # noqa: E402
from app.gui.watcher import UNKNOWN, Watcher  # noqa: E402

APP = QApplication.instance() or QApplication([])


def wait_until(cond, timeout=3.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        APP.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return cond()


class TestRecap(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.opened: list[Path] = []

    def tearDown(self):
        self.tmp.cleanup()

    def tab(self):
        t = RecapTab(self.dir, open_path=self.opened.append,
                     calibration=lambda: Calibration(self.dir / "calibration.json"),
                     revive=lambda: ReviveLearner(self.dir / "revive.json"))
        self.addCleanup(t.deleteLater)
        return t

    def test_pas_encore_de_recap(self):
        t = self.tab()
        self.assertIn("Pas encore", t.text.toPlainText())
        self.assertFalse(t.btn_copy.isEnabled())
        self.assertFalse(t.btn_log.isEnabled())

    def test_liste_et_lecture(self):
        (self.dir / "recap.txt").write_text("RÉCAP en cours", encoding="utf-8")
        (self.dir / "recap_20261213_1537.txt").write_text("vieux", encoding="utf-8")
        (self.dir / "recap_20261213_2053.txt").write_text("hier soir", encoding="utf-8")
        files = recap_files(self.dir)
        self.assertEqual([p.name for _, p in files],
                         ["recap.txt", "recap_20261213_2053.txt", "recap_20261213_1537.txt"])
        self.assertIn("13/12/2026", files[1][0])
        self.assertIn("20:53", files[1][0])
        t = self.tab()
        self.assertEqual(t.text.toPlainText(), "RÉCAP en cours")
        t.choice.setCurrentIndex(1)
        self.assertEqual(t.text.toPlainText(), "hier soir")

    def test_relu_quand_le_bot_le_reecrit(self):
        path = self.dir / "recap.txt"
        path.write_text("minute 1", encoding="utf-8")
        t = self.tab()
        path.write_text("minute 2", encoding="utf-8")
        os.utime(path, (time.time() + 5, time.time() + 5))
        t.refresh()
        self.assertEqual(t.text.toPlainText(), "minute 2")

    def test_copier_et_ouvrir(self):
        (self.dir / "recap.txt").write_text("à envoyer", encoding="utf-8")
        (self.dir / "bot_20261213_153733.log").write_text("", encoding="utf-8")
        (self.dir / "bot_20261213_164942.log").write_text("", encoding="utf-8")
        t = self.tab()
        t.copy()
        self.assertEqual(QGuiApplication.clipboard().text(), "à envoyer")
        t.open_captures()
        t.open_log()
        self.assertEqual(self.opened, [self.dir / "incidents", self.dir / "bot_20261213_164942.log"])
        self.assertTrue((self.dir / "incidents").is_dir())

    def test_appris(self):
        (self.dir / "calibration.json").write_text(json.dumps(
            {"reactions": {"0": {"0": 20, "1": 16}, "12": {"1": 22, "0": 4}}}), encoding="utf-8")
        (self.dir / "revive.json").write_text(json.dumps(
            {"latency": {"30": {"ok": 2, "ko": 1}}}), encoding="utf-8")
        lines = learned_lines(Calibration(self.dir / "calibration.json"),
                              ReviveLearner(self.dir / "revive.json"))
        self.assertIn("62 essais", lines[0])
        self.assertIn("2 réussie(s) sur 3", lines[1])


class FakeCapture:
    size = (1920, 1080)
    window = None

    def __init__(self, frames):
        self.frames = list(frames)
        self.closed = False

    def grab(self):
        return self.frames.pop(0) if self.frames else None

    def close(self):
        self.closed = True


class TestVerification(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved: list[Path] = []

    def tearDown(self):
        self.tmp.cleanup()

    def watcher(self, frames, visible=1.0):
        self.cap = FakeCapture(frames)
        t = [1000.0]

        def clock():
            t[0] += 0.5                       # chaque image : 0,5 s plus tard
            return t[0]
        return Watcher("jeu", out_root=Path(self.tmp.name), capture=lambda title: self.cap,
                       classify=lambda f: f, visible=lambda cap: visible,
                       save=lambda path, frame: self.saved.append(path), clock=clock,
                       pause_s=0)

    def test_ecrans_et_inconnu_enregistre(self):
        w = self.watcher(["exploration", "exploration", UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN,
                          "combat (Spd ON, Auto ON)"])
        w.start()
        self.assertTrue(wait_until(lambda: w.state().frames == 7))
        w.stop()
        self.assertTrue(wait_until(lambda: not w.running()))
        st = w.state()
        self.assertEqual(st.screen, "combat (Spd ON, Auto ON)")
        self.assertEqual([c[1] for c in st.changes],
                         ["combat (Spd ON, Auto ON)", UNKNOWN, "exploration"])
        self.assertEqual(len(self.saved), 1)               # une image par apparition
        self.assertEqual(st.saved, [self.saved[0].name])
        self.assertTrue(self.cap.closed)
        self.assertFalse(st.running)

    def test_jeu_introuvable(self):
        def missing(title):
            raise RuntimeError("Fenêtre du jeu introuvable")
        w = Watcher("jeu", out_root=Path(self.tmp.name), capture=missing, pause_s=0)
        w.start()
        self.assertTrue(wait_until(lambda: not w.running()))
        self.assertIn("introuvable", w.state().error)

    def test_onglet(self):
        busy = [False]
        tab = CheckTab(lambda: "jeu", lambda: busy[0],
                       make_watcher=lambda title: self.watcher(["exploration"] * 3, visible=0.5))
        self.addCleanup(tab.deleteLater)
        tab.toggle()
        self.assertTrue(wait_until(lambda: tab.watcher.state().frames == 3))
        tab.poll()
        self.assertEqual(tab.screen.text(), "exploration")
        self.assertEqual(tab.changes.count(), 1)
        tab.toggle()                                         # arrêter
        self.assertTrue(wait_until(lambda: not tab.watcher.running()))
        busy[0] = True
        tab.poll()
        self.assertFalse(tab.btn.isEnabled())                # le bot tourne : pas de vérification
        tab.toggle()
        self.assertFalse(tab.watcher.running())

    def test_demarrer_le_bot_arrete_la_verification(self):
        w = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                       tray=False, flames_path=None, find_game=lambda title: None)
        w.timer.stop()
        self.addCleanup(w.deleteLater)
        w.check.make_watcher = lambda title: self.watcher(["exploration"] * 100000)
        w.check.toggle()
        self.assertTrue(w.check.watcher.running())
        from unittest import mock
        with mock.patch("app.gui.main_window.QMessageBox.warning"):
            w.start()                                        # jeu absent, mais vérification arrêtée
        self.assertFalse(w.check.watcher.running())


if __name__ == "__main__":
    unittest.main()
