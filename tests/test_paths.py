"""Chemins des ressources et des données (phase 6, exe PyInstaller)."""
from __future__ import annotations

import importlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import app.paths as paths  # noqa: E402


class TestPaths(unittest.TestCase):
    def tearDown(self):
        importlib.reload(paths)

    def test_developpement(self):
        self.assertFalse(paths.FROZEN)
        self.assertEqual(paths.RES, ROOT)
        self.assertEqual(paths.DATA, ROOT)
        self.assertTrue((paths.TEMPLATES / "auto_move.png").exists())
        self.assertTrue((paths.GUI / "theme.qss").exists())
        self.assertTrue((paths.GUI / "fonts" / "Cinzel.ttf").exists())

    def test_exe(self):
        # Dans l'exe : ressources dans _internal, données à côté de BotDaphne.exe.
        base = Path(tempfile.gettempdir()) / "BotDaphne"
        with mock.patch.object(sys, "frozen", True, create=True), \
             mock.patch.object(sys, "_MEIPASS", str(base / "_internal"), create=True), \
             mock.patch.object(sys, "executable", str(base / "BotDaphne.exe")):
            importlib.reload(paths)
            self.assertTrue(paths.FROZEN)
            self.assertEqual(paths.RES, base / "_internal")
            self.assertEqual(paths.DATA, base.resolve())
            self.assertEqual(paths.TEMPLATES, base / "_internal" / "assets" / "templates")
            self.assertEqual(paths.LOGS, base.resolve() / "logs")

    def test_donnees_dans_data(self):
        from app.bot import calibration, config, flames, revive_learn
        for p in (config.CONFIG_PATH, flames.FLAMES_PATH, calibration.CALIBRATION_PATH,
                  revive_learn.REVIVE_PATH):
            self.assertEqual(p.parent, paths.DATA)

    def test_version_dev(self):
        from app.version import VERSION
        self.assertIsInstance(VERSION, str)


class TestApprentissagesDeDepart(unittest.TestCase):
    def test_copies_seulement_si_absents(self):
        with tempfile.TemporaryDirectory() as d:
            seed, data = Path(d) / "depart", Path(d) / "BotDaphne"
            seed.mkdir()
            (seed / "calibration.json").write_text("depart", encoding="utf-8")
            (seed / "revive.json").write_text("depart", encoding="utf-8")
            self.assertEqual(paths.seed_learned(seed, data), ["calibration.json", "revive.json"])
            # Le bot apprend, puis une nouvelle version est décompressée par-dessus.
            (data / "calibration.json").write_text("appris ici", encoding="utf-8")
            self.assertEqual(paths.seed_learned(seed, data), [])
            self.assertEqual((data / "calibration.json").read_text(encoding="utf-8"), "appris ici")


class TestCrash(unittest.TestCase):
    def test_erreur_ecrite_dans_un_fichier(self):
        import run_gui
        with tempfile.TemporaryDirectory() as d, \
             mock.patch.object(run_gui, "LOGS", Path(d)), \
             mock.patch.object(run_gui.QMessageBox, "critical") as box:   # sinon : fenêtre modale
            try:
                raise RuntimeError("boum")
            except RuntimeError:
                with mock.patch("sys.stderr"):
                    run_gui.report_crash(*sys.exc_info())
            files = list(Path(d).glob("erreur_*.txt"))
            self.assertEqual(len(files), 1)
            self.assertIn("boum", files[0].read_text(encoding="utf-8"))
            if run_gui.QApplication.instance() is not None:
                box.assert_called_once()


if __name__ == "__main__":
    unittest.main()
