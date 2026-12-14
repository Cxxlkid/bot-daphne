"""Tableau de bord dessiné : les 3 flammes (V2), prêtes ou en recharge, lues
depuis le bot en marche ou depuis flammes.json quand il est arrêté ; le
groupe en direct (V3), avec ce que le bot sait de chaque case ; le bandeau
d'alerte (V4), seulement pour une pause involontaire ou une erreur ; les
finitions (V5) : rythme de la session, polices embarquées, vignettage."""
from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.bot.config import Config  # noqa: E402
from app.bot.runner import Snapshot  # noqa: E402
from types import SimpleNamespace  # noqa: E402

from app.bot.openers import Heart, Openers  # noqa: E402
from app.bot.runner import party_view  # noqa: E402
from app.bot.stats import Stats  # noqa: E402
from app.gui.dashboard_widgets import (FlameRow, PartyGrid, Sparkline, chest_rates,  # noqa: E402
                                       remaining)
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


class TestGroupe(unittest.TestCase):
    def test_ce_que_le_bot_publie(self):
        openers = Openers(Config(), Stats())
        openers.hearts[5] = Heart(40, 1000.0)              # lu il y a 10 min : +2
        openers.refused_until[6] = 1000.0 + 3600
        bot = SimpleNamespace(openers=openers, seen_poisoned=(4,))
        party = party_view(bot, 1600.0)
        self.assertEqual(sorted(party), [1, 2, 3, 4, 5, 6])
        self.assertEqual(party[5]["heart"], 42)
        self.assertEqual(party[5]["heart_read"], 40)
        self.assertAlmostEqual(party[5]["heart_age"], 600)
        self.assertTrue(party[4]["poisoned"])
        self.assertAlmostEqual(party[6]["refused_until"], time.time() + 3000, delta=2)
        self.assertEqual(party[1], {})

    def test_refus_termine_pas_publie(self):
        openers = Openers(Config(), Stats())
        openers.refused_until[6] = 500.0
        party = party_view(SimpleNamespace(openers=openers, seen_poisoned=()), 1600.0)
        self.assertNotIn("refused_until", party[6])

    def test_grille(self):
        g = PartyGrid()
        g.set_state({5: {"heart": 92, "heart_read": 90, "heart_age": 600},
                     6: {"heart": 100, "heart_read": 100, "heart_age": 5},
                     4: {"poisoned": True}, 3: {"refused_until": NOW}},
                    [5, 6, 3], 30)
        self.assertEqual(g.heart_text(5), "~92")          # estimation : lecture ancienne
        self.assertEqual(g.heart_text(6), "100")
        self.assertEqual(g.heart_text(3), "—")            # ouvreur pas encore lu
        self.assertIsNone(g.heart_text(1))                # pas ouvreur : cœur pas lu
        self.assertEqual(g.caption(4)[1], "poison")
        self.assertEqual(g.caption(3)[1], "muted")
        self.assertEqual(g.caption(2)[1], "help")         # perso principal
        self.assertIsNone(g.caption(1))
        self.assertFalse(g.grab().isNull())

    def test_tableau_de_bord(self):
        w = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                       tray=False, flames_path=None)
        w.timer.stop()
        self.addCleanup(w.deleteLater)
        w.poll()                                           # bot arrêté : ouvreurs des réglages
        self.assertEqual(w.party_grid.openers, Config().chest_opener_slots)
        self.assertIn("→", w.party_label.text())
        w.cfg = Config(chest_opener_slots=[6])
        w._show_party(Snapshot(state="marche", party={6: {"heart": 55}}))
        self.assertEqual(w.party_grid.openers, [6])
        self.assertEqual(w.party_grid.heart_text(6), "55")


class TestBandeau(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.w = MainWindow(log_dir=self.dir, load_config=Config, save_config=lambda c: None,
                            manage_placement=False, tray=False, flames_path=None)
        self.w.timer.stop()
        logging.getLogger("bot").setLevel(logging.INFO)

    def tearDown(self):
        self.w.close()
        self.w.deleteLater()
        self.tmp.cleanup()

    def test_quand_afficher(self):
        kind = MainWindow.alert_kind
        self.assertIsNone(kind(None))
        self.assertEqual(kind(Snapshot(state="pause", reason="x")), "pause")
        self.assertIsNone(kind(Snapshot(state="pause", reason="F8", manual=True)))
        self.assertIsNone(kind(Snapshot(state="attente", reason="flammes")))
        self.assertIsNone(kind(Snapshot(state="arret", reason="F9", manual=True)))
        self.assertEqual(kind(Snapshot(state="arret", error="boum")), "error")
        self.assertIsNone(kind(Snapshot(state="marche")))

    def test_pause_involontaire_avec_capture(self):
        from PySide6.QtGui import QPixmap
        (self.dir / "incidents").mkdir()
        pm = QPixmap(320, 180)
        pm.fill()
        pm.save(str(self.dir / "incidents" / "pause_1.png"))
        log = logging.getLogger("bot")
        log.warning("PAUSE : cœur des ouvreurs illisible (F8 pour reprendre)")
        log.info("capture enregistrée : pause_1.png")
        w = self.w
        w._show_alert(Snapshot(state="pause", reason="cœur des ouvreurs illisible"))
        self.assertFalse(w.alert.isHidden())
        self.assertIn("illisible", w.alert.reason.text())
        self.assertTrue(w.alert.capture.endswith("pause_1.png"))
        self.assertFalse(w.alert.thumb.pixmap().isNull())
        self.assertIn("F8", w.alert.button.text())
        with mock.patch.object(w, "toggle_pause") as toggle:
            w.alert.resume.disconnect()
            w.alert.resume.connect(w.toggle_pause)
            w.alert.button.click()
        toggle.assert_called_once()
        w._show_alert(Snapshot(state="marche"))             # reprise : le bandeau part
        self.assertTrue(w.alert.isHidden())

    def test_pause_manuelle_rien(self):
        self.w._show_alert(Snapshot(state="pause", reason="pause (F8)", manual=True))
        self.assertTrue(self.w.alert.isHidden())

    def test_erreur_masquee(self):
        w = self.w
        snap = Snapshot(state="arret", error="ValueError : boum")
        w.prev = snap
        w._show_alert(snap)
        self.assertFalse(w.alert.isHidden())
        self.assertEqual(w.alert.thumb.text(), "pas de capture")
        w.alert.button.click()                              # « Masquer »
        w._show_alert(snap)
        self.assertTrue(w.alert.isHidden())
        w._show_alert(Snapshot(state="arret", error="autre"))   # nouvelle erreur : revient
        self.assertFalse(w.alert.isHidden())


class TestFinitions(unittest.TestCase):
    def window(self):
        w = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                       tray=False, flames_path=None)
        w.timer.stop()
        self.addCleanup(w.deleteLater)
        return w

    def test_coffres_par_heure(self):
        hist = [(i * 60.0, i) for i in range(41)]          # 1 coffre / min pendant 40 min
        rates = chest_rates(hist)
        self.assertEqual(rates[0][0], 300.0)               # rien avant 5 min de recul
        for _, r in rates:
            self.assertAlmostEqual(r, 60.0)
        self.assertEqual(chest_rates([]), [])

    def test_historique(self):
        w = self.window()
        snap = Snapshot(state="marche", stats={"chests": 3},
                        party={5: {"heart": 80}, 6: {}})
        w._sample(snap, now=1000.0)
        w._sample(snap, now=1010.0)                        # trop tôt, rien de neuf
        self.assertEqual(len(w.history), 1)
        w._sample(Snapshot(state="marche", stats={"chests": 4}), now=1012.0)   # nouveau coffre
        w._sample(snap, now=1050.0)
        self.assertEqual(len(w.history), 3)
        self.assertEqual(w.history[0], (1000.0, 3, {5: 80}))
        w._show_pace()
        self.assertEqual([s[0] for s in w.chart_hearts.series], ["5"])

    def test_courbe(self):
        c = Sparkline("test", y_max=100)
        c.resize(240, 70)
        self.assertIsNone(c.values_at(10))
        c.set_data([("5", "series1", [(0.0, 40.0), (600.0, 90.0)])], 30, "min 30")
        t, vals = c.values_at(c._plot().right())
        self.assertAlmostEqual(t, 600.0)
        self.assertEqual(vals, [("5", 90.0)])
        self.assertFalse(c.grab().isNull())

    def test_pas_de_doublon_avec_le_bandeau(self):
        w = self.window()
        w._show_alert(Snapshot(state="pause", reason="x"))
        self.assertTrue(w.state_label.isHidden())
        w._show_alert(Snapshot(state="marche"))
        self.assertFalse(w.state_label.isHidden())

    def test_police_cinzel_embarquee(self):
        from PySide6.QtGui import QFontDatabase
        from app.gui import themes
        themes.load_fonts()
        self.assertIn("Cinzel", QFontDatabase.families())
        self.assertEqual(themes.THEMES["daphne"]["title_font"], "Cinzel")
        self.assertTrue((themes.FONTS_DIR / "OFL-Cinzel.txt").exists())

    def test_vignettage_ne_bloque_pas_les_clics(self):
        from PySide6.QtCore import Qt as QtNS
        w = self.window()
        self.assertTrue(w.vignette.testAttribute(QtNS.WA_TransparentForMouseEvents))
        self.assertEqual(w.vignette.geometry(), w.centralWidget().rect())


class TestProfilAffiche(unittest.TestCase):
    """Le profil en haut du tableau de bord suit les réglages enregistrés
    (14/12 : il restait sur « Alabaster B1F » alors que le bot farmait le château)."""

    def test_suit_les_reglages(self):
        w = MainWindow(load_config=lambda: Config(profile="ghost_castle"), save_config=lambda c: None,
                       manage_placement=False, tray=False, flames_path=None)
        w.timer.stop()
        self.addCleanup(w.deleteLater)
        w.poll()
        self.assertIn("Ghost Castle", w.profile.currentText())
        rows = w.settings.rows
        combo = rows["profile"].widget
        combo.setCurrentIndex(combo.findData("alabaster_b1f"))
        self.assertTrue(w.settings.save())
        self.assertIn("Alabaster", w.profile.currentText())


if __name__ == "__main__":
    unittest.main()
