"""Onglet Réglages (étape G3) : chaque réglage fait l'aller-retour
fenêtre → config.json → Config, les valeurs fausses sont refusées, l'onglet
est verrouillé pendant que le bot tourne, la langue change toute la fenêtre."""
from __future__ import annotations

import logging
import os
import json
import sys
import tempfile
import unittest
from dataclasses import asdict, fields
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from app.bot import config as config_mod  # noqa: E402
from app.bot.config import Config  # noqa: E402
from app.gui import i18n  # noqa: E402
from app.gui.main_window import MainWindow  # noqa: E402
from app.gui.settings_tab import SettingsTab  # noqa: E402

APP = QApplication.instance() or QApplication([])

# Un réglage différent de la valeur par défaut pour chaque champ.
CUSTOM = Config(
    game_window_title="Daphne (test)", profile="ghost_castle",
    chest_opener_slots=[6, 4, 5], opener_min_heart=40, opener_resume_heart=70,
    when_no_opener="stop", opener_refused_cooldown_min=90.0, flame_recharge_h=2.5,
    flames_before_wait=3, flames_max=4, defeat_never_stop=True, auto_resume=True, revive_even_if_mc_dies=True, cure_poison=False, healer_slots=[3, 2], reward_click_interval_s=0.7,
    idle_detect_s=4.5, max_battle_duration_s=420.0, stop_after_runs=25,
    stop_after_minutes=90.0, pause_on_mouse_move=True,
    hotkeys={"start_pause": "F6", "stop": "F7", "stop_after_run": "F5"}, debug_save_screens=False,
    disarm_training=False, disarm_bet_after_s=3.5, disarm_retry_bet_after_s=6.0,
    revive="observe", revive_min_hp=0.65, revive_max_attempts=3, revive_pause_if_dead=False,
    language="en", theme="abysse", notify_involuntary_pause=False,
    check_updates=False)


class TestSettings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "config.json"
        self.tab = SettingsTab(load=lambda: config_mod.load(self.path),
                               save=lambda c: config_mod.save(c, self.path))

    def tearDown(self):
        self.tab.deleteLater()
        self.tmp.cleanup()
        i18n.set_lang("fr")

    def test_chaque_champ_a_un_controle(self):
        self.assertEqual(Config().validate(), [])
        self.assertEqual(CUSTOM.validate(), [])
        for f in fields(Config):
            self.assertNotEqual(getattr(CUSTOM, f.name), getattr(Config(), f.name), f.name)

    def test_aller_retour_fenetre_fichier_config(self):
        self.tab.set_form(CUSTOM)
        self.assertEqual(asdict(self.tab.from_form()), asdict(CUSTOM))
        self.assertTrue(self.tab.btn_save.isEnabled())
        self.assertTrue(self.tab.save())
        self.assertEqual(asdict(config_mod.load(self.path)), asdict(CUSTOM))
        self.assertFalse(self.tab.dirty())
        self.assertFalse(self.tab.btn_save.isEnabled())       # rien à enregistrer

    def test_coeur_de_reprise_sous_le_minimum(self):
        self.tab.rows["opener_resume_heart"].widget.spin.setValue(20)   # minimum 30
        self.assertFalse(self.tab.btn_save.isEnabled())
        self.assertIn("30", self.tab.rows["opener_resume_heart"].error.text())
        self.assertFalse(self.tab.save())
        self.assertFalse(self.path.exists())
        self.tab.rows["opener_resume_heart"].widget.spin.setValue(30)
        self.assertTrue(self.tab.btn_save.isEnabled())
        self.assertEqual(self.tab.rows["opener_resume_heart"].error.text(), "")

    def test_cases_de_la_grille(self):
        grid = self.tab.rows["chest_opener_slots"].widget
        grid.set_order([])
        grid.changed.emit([])
        self.assertFalse(self.tab.btn_save.isEnabled())       # aucun ouvreur
        for slot in (6, 5):
            QTest.mouseClick(grid, Qt.LeftButton, pos=grid._rect(slot).center().toPoint())
        self.assertEqual(self.tab.from_form().chest_opener_slots, [6, 5])
        self.assertTrue(self.tab.btn_save.isEnabled())

    def test_soigneurs_vides(self):
        self.tab.rows["healer_slots"].widget.set_order([])
        self.tab.refresh()
        self.assertFalse(self.tab.btn_save.isEnabled())
        self.tab.rows["cure_poison"].widget.setChecked(False)  # plus de soin : plus d'erreur
        self.assertTrue(self.tab.btn_save.isEnabled())

    def test_meme_touche_pour_deux_actions(self):
        self.tab.rows["key_stop"].widget.setCurrentText("F8")
        self.assertFalse(self.tab.btn_save.isEnabled())
        self.assertTrue(self.tab.rows["key_stop"].error.isVisible() or
                        self.tab.rows["key_stop"].error.text())

    def test_anciens_reglages_sans_touche_fin_de_tour(self):
        # config.json d'avant la v1.5 : deux touches seulement.
        for old, new in ((("F8", "F9"), "F10"), (("F10", "F9"), "F11"), (("F10", "F11"), "F7")):
            self.path.write_text(json.dumps({"hotkeys": {"start_pause": old[0], "stop": old[1]}}),
                                 encoding="utf-8")
            self.assertEqual(config_mod.load(self.path).hotkeys,
                             {"start_pause": old[0], "stop": old[1], "stop_after_run": new})

    def test_verrouille_pendant_que_le_bot_tourne(self):
        self.tab.set_form(CUSTOM)
        self.tab.set_locked(True)
        self.assertFalse(self.tab.btn_save.isEnabled())
        self.assertFalse(self.tab.rows["profile"].widget.isEnabled())
        self.assertFalse(self.tab.save())
        self.tab.set_locked(False)
        self.assertTrue(self.tab.btn_save.isEnabled())

    def test_valeurs_par_defaut(self):
        self.tab.set_form(CUSTOM)
        with mock.patch("app.gui.settings_tab.QMessageBox.question",
                        return_value=QMessageBox.Yes):
            self.tab.defaults()
        self.assertEqual(asdict(self.tab.from_form()), asdict(Config()))

    def test_fichier_illisible(self):
        self.path.write_text('{"revive": "oui"}', encoding="utf-8")
        tab = SettingsTab(load=lambda: config_mod.load(self.path),
                          save=lambda c: config_mod.save(c, self.path))
        self.assertIn("revive", tab.status.text())
        self.assertEqual(asdict(tab.from_form()), asdict(Config()))


class TestConfigRules(unittest.TestCase):
    def test_nouvelles_regles(self):
        self.assertTrue(Config(chest_opener_slots=[5, 5]).validate())
        def keys(a, b, c):
            return Config(hotkeys={"start_pause": a, "stop": b, "stop_after_run": c}).validate()
        self.assertFalse(keys("F8", "F9", "F10"))
        self.assertTrue(keys("F8", "F8", "F10"))
        self.assertTrue(keys("F8", "F9", "F9"))
        self.assertTrue(keys("F13", "F9", "F10"))
        self.assertTrue(Config(language="de").validate())
        self.assertTrue(Config(idle_detect_s=0).validate())
        self.assertTrue(Config(game_window_title=" ").validate())

    def test_save_refuse_une_config_fausse(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            with self.assertRaises(ValueError):
                config_mod.save(Config(revive="oui"), path)
            self.assertFalse(path.exists())

    def test_ancien_fichier_sans_les_nouveaux_reglages(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            path.write_text('{"floors": ["B1F"]}', encoding="utf-8")
            cfg = config_mod.load(path)
            self.assertEqual((cfg.language, cfg.notify_involuntary_pause), ("fr", True))

    def test_migration_des_etages_vers_un_profil(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            old = '{"floors": ["B2F", "B1F"], "floor_rotation": true, "healer_slots": [2, 3]}'
            path.write_text(old, encoding="utf-8")
            cfg = config_mod.load(path)
            self.assertEqual((cfg.profile, cfg.healer_slots), ("alabaster_b2f", [2, 3]))
            self.assertEqual((Path(d) / "config.json.bak").read_text(encoding="utf-8"), old)
            self.assertNotIn("floors", path.read_text(encoding="utf-8"))
            self.assertEqual(config_mod.load(path).profile, "alabaster_b2f")

    def test_profil_inconnu(self):
        self.assertTrue(Config(profile="lune").validate())


class TestLanguage(unittest.TestCase):
    def tearDown(self):
        i18n.set_lang("fr")

    def test_passer_en_anglais(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            win = MainWindow(Path(d), load_config=lambda: config_mod.load(path),
                             save_config=lambda c: config_mod.save(c, path),
                             manage_placement=False, tray=False)
            try:
                self.assertEqual(win.tabs.tabText(1), "Réglages")
                win.tabs.setCurrentIndex(1)
                lang = win.settings.rows["language"].widget
                lang.setCurrentIndex(lang.findData("en"))
                self.assertTrue(win.settings.save())
                self.assertEqual(win.tabs.tabText(1), "Settings")
                self.assertEqual(win.tabs.currentIndex(), 1)       # on reste sur l'onglet
                self.assertEqual(win.btn_start.text(), "Start")
                self.assertEqual(config_mod.load(path).language, "en")
            finally:
                win.timer.stop()
                logging.getLogger("bot").removeHandler(win.feed)
                win.deleteLater()


if __name__ == "__main__":
    unittest.main()


class TestThemes(unittest.TestCase):
    def tearDown(self):
        from app.gui import themes
        themes.set_theme("daphne")

    def test_chaque_theme_complet(self):
        from app.bot.config import THEMES
        from app.gui import themes
        self.assertEqual(tuple(themes.names()), THEMES)
        keys = set(themes.THEMES["daphne"])
        for name in themes.names():
            self.assertEqual(set(themes.THEMES[name]), keys, name)
            css = themes.stylesheet(name)
            self.assertNotIn("@", css.replace("@assets@", ""), name)    # aucune clé oubliée
            self.assertIn("check.png", css)

    def test_changer_de_theme(self):
        from app.gui import themes
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            win = MainWindow(Path(d), load_config=lambda: config_mod.load(path),
                             save_config=lambda c: config_mod.save(c, path),
                             manage_placement=False, tray=False)
            try:
                combo = win.settings.rows["theme"].widget
                combo.setCurrentIndex(combo.findData("graphite"))
                self.assertTrue(win.settings.save())
                self.assertEqual(themes.current(), "graphite")
                self.assertIn(themes.THEMES["graphite"]["bg"], APP.styleSheet())
                self.assertEqual(config_mod.load(path).theme, "graphite")
            finally:
                win.timer.stop()
                logging.getLogger("bot").removeHandler(win.feed)
                win.deleteLater()
                APP.setStyleSheet("")
