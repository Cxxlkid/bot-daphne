"""Assistant d'installation (phase 6) : contrôles, reconnaissance guidée,
bilan et zip d'envoi."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.bot.config import Config  # noqa: E402
from app.gui import install as inst  # noqa: E402
from app.gui.install_tab import InstallTab  # noqa: E402
from app.gui.main_window import MainWindow  # noqa: E402
from app.gui.watcher import UNKNOWN, Watcher  # noqa: E402
from test_g4 import FakeCapture  # noqa: E402

app = QApplication.instance() or QApplication([])


def wait_until(cond, timeout=3.0):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.01)
    return False


def game(w=1920, h=1080, left=0):
    return SimpleNamespace(hwnd=1, client=SimpleNamespace(left=left, top=0, width=w, height=h,
                                                          right=left + w, bottom=h))


SCREENS = [(0, 0, 1920, 1040), (1920, 0, 3840, 1040)]


def checks(g=None, gui=(1920, 0, 2800, 700), screens=SCREENS, visible=1.0, frame="img",
           missing=False):
    return inst.run_checks(
        "jeu", gui, find_game=lambda t: None if missing else (g or game()),
        monitors=lambda: screens, visible=lambda g: visible,
        dpi=lambda h: 1.25, grab=lambda t: frame, classify=lambda f: "exploration")


def by_key(cs):
    return {c.key: c for c in cs}


class TestControles(unittest.TestCase):
    def test_tout_va_bien(self):
        cs = by_key(checks())
        self.assertEqual(cs["ratio"].status, inst.OK)
        self.assertIn("1920×1080", cs["ratio"].fr)
        self.assertEqual(cs["dpi"].status, inst.INFO)
        self.assertIn("125", cs["dpi"].fr)
        self.assertEqual(cs["visible"].status, inst.OK)
        self.assertEqual(cs["placement"].status, inst.OK)
        self.assertEqual(cs["capture"].status, inst.OK)
        self.assertIn("exploration", cs["capture"].fr)
        self.assertNotIn("size", cs)

    def test_jeu_absent(self):
        cs = checks(missing=True)
        self.assertEqual([(c.key, c.status) for c in cs], [("game", inst.ERROR)])

    def test_pas_16_9_et_petit(self):
        cs = by_key(checks(g=game(1280, 1024)))
        self.assertEqual(cs["ratio"].status, inst.WARN)
        cs = by_key(checks(g=game(1024, 576)))
        self.assertEqual(cs["size"].status, inst.WARN)

    def test_recouvert(self):
        self.assertEqual(by_key(checks(visible=0.4))["visible"].status, inst.ERROR)

    def test_fenetre_du_bot_sur_le_jeu(self):
        c = by_key(checks(gui=(100, 100, 900, 800)))["placement"]
        self.assertEqual((c.status, c.action), (inst.WARN, "move"))
        # Un seul écran (PC portable du frère) : fonctionnement normal, pas un ⚠.
        c = by_key(checks(gui=(100, 100, 900, 800), screens=SCREENS[:1]))["placement"]
        self.assertEqual((c.status, c.action), (inst.OK, "alone"))
        self.assertIn("Un seul écran", c.fr)

    def test_capture_ratee(self):
        self.assertEqual(by_key(checks(frame=None))["capture"].status, inst.ERROR)

        def boom(t):
            raise RuntimeError("dxcam")
        cs = inst.run_checks("jeu", None, find_game=lambda t: game(), monitors=lambda: SCREENS,
                             visible=lambda g: 1.0,
                             dpi=lambda h: 1.0, grab=boom, classify=str)
        self.assertIn("dxcam", by_key(cs)["capture"].fr)
        self.assertNotIn("placement", by_key(cs))


ALL = {k: 1 for k, *_ in inst.REQUIRED}


class TestBilan(unittest.TestCase):
    def test_pret(self):
        s = inst.summary(checks(), ALL, 0)
        self.assertTrue(s.ready)
        self.assertEqual(s.lines[0][0], inst.OK)

    def test_etape_1_pas_faite(self):
        self.assertFalse(inst.summary(None, ALL, 0).ready)

    def test_ecran_jamais_vu_et_inconnus(self):
        seen = dict(ALL)
        del seen["combat"]
        s = inst.summary(checks(), seen, 2)
        self.assertFalse(s.ready)
        text = " ".join(fr for _, fr, _ in s.lines)
        self.assertIn("Combat", text)
        self.assertIn("2 écran(s) non reconnu(s)", text)

    def test_un_seul_ecran_pret(self):
        s = inst.summary(checks(gui=(100, 100, 900, 800), screens=SCREENS[:1]), ALL, 0)
        self.assertTrue(s.ready)
        self.assertEqual([st for st, *_ in s.lines], [inst.OK])

    def test_avertissement_ne_bloque_pas(self):
        s = inst.summary(checks(gui=(100, 100, 900, 800)), ALL, 1)
        self.assertTrue(s.ready)
        self.assertEqual([st for st, *_ in s.lines].count(inst.WARN), 2)

    def test_erreur_bloque(self):
        self.assertFalse(inst.summary(checks(visible=0.2), ALL, 0).ready)


class TestEnvoi(unittest.TestCase):
    def test_zip(self):
        with tempfile.TemporaryDirectory() as d:
            data, dest, watch = Path(d) / "data", Path(d) / "bureau", Path(d) / "watch"
            (data / "logs" / "incidents").mkdir(parents=True)
            watch.mkdir()
            (data / "config.json").write_text("{}", encoding="utf-8")
            (data / "flammes.json").write_text("{}", encoding="utf-8")
            for i in range(inst.MAX_LOGS + 2):
                p = data / "logs" / f"bot_2026121{i}_000000.log"
                p.write_text("x", encoding="utf-8")
                os.utime(p, (time.time() - 100 + i, time.time() - 100 + i))
            (data / "logs" / "recap.txt").write_text("r", encoding="utf-8")
            (data / "logs" / "erreur_20261215_1.txt").write_text("e", encoding="utf-8")
            (data / "logs" / "incidents" / "a.jpg").write_bytes(b"j")
            (watch / "120000_inconnu.jpg").write_bytes(b"j")
            path = inst.make_bundle(data, dest, "bilan", watch)
            self.assertEqual(path.parent, dest)
            names = set(zipfile.ZipFile(path).namelist())
        self.assertIn("bilan_installation.txt", names)
        self.assertIn("config.json", names)
        self.assertNotIn("flammes.json", names)
        self.assertIn("logs/recap.txt", names)
        self.assertIn("logs/erreur_20261215_1.txt", names)
        self.assertIn("logs/incidents/a.jpg", names)
        self.assertIn("inconnus/120000_inconnu.jpg", names)
        logs = sorted(n for n in names if n.startswith("logs/bot_"))
        self.assertEqual(len(logs), inst.MAX_LOGS)          # les plus récents seulement
        self.assertNotIn("logs/bot_20261210_000000.log", logs)

    def test_zip_incidents_et_mini_jeux(self):
        with tempfile.TemporaryDirectory() as d:
            data, dest = Path(d) / "data", Path(d) / "bureau"
            inc, dis = data / "logs" / "incidents", data / "logs" / "disarm"
            inc.mkdir(parents=True)
            dis.mkdir()
            t = time.time() - 1000
            (inc / "0_compagnon_reste_mort.jpg").write_bytes(b"j")
            os.utime(inc / "0_compagnon_reste_mort.jpg", (t, t))
            for i in range(80):                         # une nuit de « cœur douteux »
                p = inc / f"{i + 1:03d}_coeur_douteux.jpg"
                p.write_bytes(b"j")
                os.utime(p, (t + i + 1, t + i + 1))
            for i, outcome in enumerate(["jauge_disparue"] + ["reussi"] * 20):
                base = dis / f"{i:03d}_disarm"
                Path(f"{base}.json").write_text(json.dumps({"outcome": outcome}), encoding="utf-8")
                Path(f"{base}.npz").write_bytes(b"n")
                for suffix in (".json", ".npz"):
                    os.utime(f"{base}{suffix}", (t + i, t + i))
            rv = data / "logs" / "revive" / "20261217_224914"
            rv.mkdir(parents=True)
            (rv / "000.050.jpg").write_bytes(b"j")
            names = set(zipfile.ZipFile(inst.make_bundle(data, dest, "bilan")).namelist())
        self.assertIn("logs/incidents/0_compagnon_reste_mort.jpg", names)
        self.assertEqual(sum("coeur_douteux" in n for n in names), inst.MAX_DOUBT)
        self.assertIn("logs/disarm/000_disarm.npz", names)            # le raté
        self.assertIn("logs/disarm/020_disarm.npz", names)            # les plus récents
        self.assertNotIn("logs/disarm/010_disarm.npz", names)
        self.assertEqual(sum(n.endswith(".json") and "disarm" in n for n in names), 21)
        self.assertIn("logs/revive/20261217_224914/000.050.jpg", names)

    def test_rapport(self):
        text = inst.report_text(checks(), ALL, 0)
        self.assertIn("Prêt", text)
        self.assertIn("combat : 1", text)


class TestOnglet(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.busy = [False]
        self.opened = []

    def watcher(self, frames):
        cap = FakeCapture(frames)
        t = [1000.0]

        def clock():
            t[0] += 0.5
            return t[0]
        return Watcher("jeu", out_root=Path(self.tmp.name) / "watch",
                       capture=lambda title: cap, classify=lambda f: f,
                       visible=lambda c: 1.0, save=lambda p, f: None, clock=clock, pause_s=0)

    def tab(self, frames, alone=False):
        self.calls = []

        def hide():
            self.calls.append("réduite")
            return alone

        tab = InstallTab(lambda: "jeu", lambda: self.busy[0],
                         gui_rect=lambda: (1, 2, 3, 4),
                         hide_for_capture=hide, show_again=lambda: self.calls.append("revenue"),
                         make_watcher=lambda title: self.watcher(frames),
                         checks=lambda title, rect: (self.calls.append(("contrôle", rect)),
                                                     checks())[1],
                         data=Path(self.tmp.name), dest=lambda: Path(self.tmp.name) / "bureau",
                         open_path=self.opened.append)
        self.addCleanup(tab.deleteLater)
        tab.timer.stop()
        return tab

    def test_parcours_complet(self):
        keys = [k for k, *_ in inst.REQUIRED]
        tab = self.tab(["exploration", UNKNOWN, UNKNOWN, UNKNOWN] + keys + ["exploration"] * 500)
        tab.do_checks()
        self.assertEqual(tab.summary_box.count() > 0, True)
        tab.toggle_watch()
        # Tout l'obligatoire vu : l'étape s'arrête seule.
        self.assertTrue(wait_until(lambda: (tab.poll(), not tab.watching())[1]))
        tab.poll()
        self.assertTrue(all(tab.seen.get(k) for k in keys))
        self.assertEqual(tab.unknown_saved, 1)              # l'écran inconnu resté 1,5 s
        self.assertTrue(inst.summary(tab.checks, tab.seen, tab.unknown_saved).ready)
        tab.make_bundle()
        self.assertTrue(tab.bundle.exists())
        self.assertEqual(self.opened, [tab.bundle.parent])

    def test_un_seul_ecran(self):
        # Contrôle : fenêtre réduite, contrôle un instant après (avec sa place
        # d'avant), puis elle revient. Étape 2 : réduite, revient à la fin.
        keys = [k for k, *_ in inst.REQUIRED]
        tab = self.tab(keys + ["exploration"] * 500, alone=True)
        tab.do_checks()
        self.assertEqual(self.calls, ["réduite"])
        self.assertTrue(tab.checking)
        tab.do_checks()                                     # double clic : ignoré
        self.assertTrue(wait_until(lambda: not tab.checking))
        self.assertEqual(self.calls, ["réduite", ("contrôle", (1, 2, 3, 4)), "revenue"])
        self.calls.clear()
        tab.toggle_watch()
        self.assertEqual(self.calls, ["réduite"])
        self.assertTrue(wait_until(lambda: (tab.poll(), not tab.watching())[1]))
        tab.poll()
        self.assertEqual(self.calls, ["réduite", "revenue"])

    def test_deux_ecrans_rien_ne_bouge(self):
        tab = self.tab(["exploration"] * 3)
        tab.do_checks()
        self.assertEqual(self.calls, ["réduite", ("contrôle", (1, 2, 3, 4))])   # rien à rappeler
        self.assertFalse(tab.checking)

    def test_bot_en_marche(self):
        tab = self.tab(["exploration"] * 10)
        self.busy[0] = True
        tab.poll()
        self.assertFalse(tab.btn_watch.isEnabled())
        self.assertFalse(tab.btn_checks.isEnabled())
        tab.toggle_watch()
        tab.do_checks()
        self.assertIsNone(tab.watcher)
        self.assertIsNone(tab.checks)


class TestFenetre(unittest.TestCase):
    def window(self, **kw):
        w = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                       tray=False, flames_path=None, find_game=lambda title: None, **kw)
        w.timer.stop()
        w.install.timer.stop()
        self.addCleanup(w.deleteLater)
        return w

    def test_premier_lancement_ouvre_l_installation(self):
        w = self.window(first_run=True)
        self.assertIs(w.tabs.currentWidget(), w.install)
        w = self.window()
        self.assertIsNot(w.tabs.currentWidget(), w.install)

    def test_message_un_seul_ecran_une_fois(self):
        with tempfile.TemporaryDirectory() as d:
            w = self.window(prefs_path=Path(d) / "interface.json")
            shown, never = [], [False]

            def show(title, text, box):
                shown.append(text)
                return never[0]
            w._show_notice = show
            w._single_screen_notice()
            w._single_screen_notice()                       # pas coché : encore affiché
            self.assertEqual(len(shown), 2)
            self.assertIn("barre des tâches", shown[0])
            never[0] = True                                 # « Ne plus afficher »
            w._single_screen_notice()
            w._single_screen_notice()
            self.assertEqual(len(shown), 3)
            self.assertTrue(w._prefs()["single_screen_notice_off"])

    def test_demarrer_le_bot_arrete_l_etape_2(self):
        w = self.window()
        cap = FakeCapture(["exploration"] * 100000)
        w.install.make_watcher = lambda title: Watcher(
            "jeu", out_root=Path(tempfile.gettempdir()), capture=lambda t: cap,
            classify=lambda f: f, visible=lambda c: 1.0, save=lambda p, f: None, pause_s=0)
        w.install.toggle_watch()
        self.assertTrue(w.install.watching())
        with mock.patch("app.gui.main_window.QMessageBox.warning"):
            w.start()                                        # jeu absent, mais étape 2 arrêtée
        self.assertFalse(w.install.watching())


if __name__ == "__main__":
    unittest.main()
