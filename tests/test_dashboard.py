"""Tableau de bord dessiné (V2) : les 3 flammes, prêtes ou en recharge, lues
depuis le bot en marche ou depuis flammes.json quand il est arrêté."""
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

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.bot.config import Config  # noqa: E402
from app.bot.runner import Snapshot  # noqa: E402
from app.gui.dashboard_widgets import FlameRow, remaining  # noqa: E402
from app.gui.main_window import MainWindow  # noqa: E402

APP = QApplication.instance() or QApplication([])
NOW = 1_800_000_000.0


class TestFlameRow(unittest.TestCase):
    def test_toutes_pretes(self):
        r = FlameRow()
        r.set_state([], 3, NOW)
        self.assertEqual(r.cells(), [None, None, None])

    def test_recharge_triee_et_passee_ignoree(self):
        r = FlameRow()
        r.set_state([NOW + 9000, NOW - 10, NOW + 3000], 3, NOW)
        self.assertEqual(r.cells(), [None, NOW + 3000, NOW + 9000])

    def test_remplissage(self):
        r = FlameRow()
        r.set_state([NOW + 2.25 * 3600], 3, NOW)       # 45 min écoulées sur 3 h
        self.assertAlmostEqual(r.progress(NOW + 2.25 * 3600), 0.25)
        self.assertEqual(r.progress(NOW + 10 * 3600), 0.0)

    def test_temps_restant(self):
        self.assertEqual(remaining(30), "< 1 min")
        self.assertEqual(remaining(23 * 60 + 5), "23 min")
        self.assertEqual(remaining(72 * 60), "1 h 12")

    def test_dessin(self):
        r = FlameRow()
        r.set_state([NOW + 3000], 3, NOW)
        self.assertFalse(r.grab().isNull())


class TestFlammesDuTableauDeBord(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "flammes.json"

    def tearDown(self):
        self.tmp.cleanup()

    def window(self, path):
        w = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                       tray=False, flames_path=path)
        w.timer.stop()
        self.addCleanup(w.deleteLater)
        return w

    def test_bot_arrete_lit_flammes_json(self):
        used = time.time() - 3600                      # recharge 3 h : retour dans 2 h
        self.path.write_text(json.dumps({"uses": [used]}), encoding="utf-8")
        w = self.window(self.path)
        w.poll()
        cells = w.flame_row.cells()
        self.assertEqual(cells[:2], [None, None])
        self.assertAlmostEqual(cells[2], used + 3 * 3600, delta=1)
        self.assertIn("1", w.flames_label.text())

    def test_sans_fichier(self):
        w = self.window(self.path)
        w.poll()
        self.assertEqual(w.flame_row.cells(), [None, None, None])

    def test_bot_en_marche_suit_son_etat(self):
        w = self.window(None)
        w.cfg = Config()
        back = [time.time() + 600, time.time() + 4000]
        w._show_flames(Snapshot(state="marche", flames_back=back))
        self.assertEqual(w.flame_row.cells()[0], None)
        self.assertEqual(w.flame_row.cells()[1:], sorted(back))


if __name__ == "__main__":
    unittest.main()
