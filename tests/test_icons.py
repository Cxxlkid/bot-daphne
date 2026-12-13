"""Icônes dessinées en code (V1) : chacune se dessine dans chaque thème, chaque
événement et chaque section a la sienne, et la fenêtre les affiche."""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.bot.config import Config  # noqa: E402
from app.gui import icons, themes  # noqa: E402
from app.gui.main_window import STAT_ICONS, TAB_ICONS, MainWindow  # noqa: E402
from app.gui.settings_tab import SECTION_ICONS  # noqa: E402

APP = QApplication.instance() or QApplication([])


def ink(pm) -> int:
    """Nombre de pixels non transparents."""
    img = pm.toImage()
    return sum(1 for y in range(img.height()) for x in range(img.width())
               if img.pixelColor(x, y).alpha() > 40)


class TestIcons(unittest.TestCase):
    def tearDown(self):
        themes.set_theme(themes.DEFAULT)

    def test_chaque_icone_se_dessine_dans_chaque_theme(self):
        for theme in themes.names():
            themes.set_theme(theme)
            for name in icons.ICONS:
                pm = icons.pixmap(name, "title", 18)
                n = ink(pm)
                total = pm.toImage().width() * pm.toImage().height()
                self.assertGreater(n, 15, f"{name} ({theme}) vide")
                self.assertLess(n, total * 0.8, f"{name} ({theme}) tout plein")

    def test_couleur_du_theme(self):
        themes.set_theme("abysse")
        self.assertEqual(icons.color_of("title"), themes.palette()["title"])
        self.assertEqual(icons.color_of("#123456"), "#123456")

    def test_toutes_les_icones_citees_existent(self):
        cited = (set(STAT_ICONS.values()) | set(TAB_ICONS) | set(SECTION_ICONS.values())
                 | {n for _, n in icons.EVENT_ICONS})
        self.assertFalse(cited - set(icons.ICONS))

    def test_icone_des_evenements(self):
        cases = {
            "Tour 12 terminé": "runs", "Pause : cœur des ouvreurs illisible": "pause",
            "Reprise": "play", "Arrêt : demandé (F9)": "stop",
            "Erreur du programme : boum": "warning", "DÉFAITE (Rise again)": "defeats",
            "2 flammes en recharge : fin du tour puis attente": "flame",
            "Résurrection réussie": "revives", "Compagnon mort : résurrection": "revives",
            "Attente (flammes) : reprise vers 20:15": "hourglass",
            "POISON : case 6": "poison", "Poison soigné (case 6)": "poison",
            "Mini-jeu : curseur figé": "disarm", "Aucun ouvreur disponible": "key",
            "Le jeu n'est plus au premier plan": "window", "Bot lancé": "play",
        }
        for text, name in cases.items():
            self.assertEqual(icons.event_icon(text), name, text)
        self.assertEqual(icons.event_icon("autre chose"), "dashboard")

    def test_la_fenetre_affiche_les_icones(self):
        w = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                       tray=False)
        try:
            for i in range(w.tabs.count()):
                self.assertFalse(w.tabs.tabIcon(i).isNull())
            for card in w.cards.values():
                self.assertIsNotNone(card.icon.pixmap())
            for b in (w.btn_start, w.btn_pause, w.btn_stop):
                self.assertFalse(b.icon().isNull())
            from app.gui.events import Event
            w._add_event(Event(1, 0, "Poison soigné (case 6)", "ok"))
            self.assertFalse(w.events.item(0).icon().isNull())
        finally:
            w.timer.stop()
            w.close()
            w.deleteLater()


if __name__ == "__main__":
    unittest.main()
