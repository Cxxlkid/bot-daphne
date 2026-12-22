"""Avis de mise à jour (GitHub)."""
import io
import json
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.gui import update_check as uc  # noqa: E402


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestVersions(unittest.TestCase):
    def test_comparaison(self):
        self.assertTrue(uc.is_newer("v1.4", "18/12/2026 v1.3"))
        self.assertTrue(uc.is_newer("v1.10", "v1.9"))
        self.assertFalse(uc.is_newer("v1.3", "18/12/2026 v1.3"))
        self.assertFalse(uc.is_newer("v1.2", "v1.3"))
        self.assertFalse(uc.is_newer("v1.4", "dev"))
        self.assertFalse(uc.is_newer("v1.4", "18/12/2026 abc1234"))   # version sans étiquette
        self.assertEqual(uc.current_tag("18/12/2026 v1.3"), "v1.3")

    def test_lecture_github(self):
        body = json.dumps({"tag_name": "v1.4",
                           "html_url": "https://github.com/Cxxlkid/bot-daphne/releases/tag/v1.4"})
        got = uc.fetch_latest(lambda req, timeout: FakeResp(body.encode()))
        page = "https://github.com/Cxxlkid/bot-daphne/releases/tag/v1.4"
        self.assertEqual(got, uc.Release("v1.4", page))          # pas de zip : la page seulement

    def test_zip_de_la_version(self):
        good = {"name": "BotDaphne.zip", "size": 76509654, "digest": "sha256:" + "a" * 64,
                "browser_download_url": uc.HOST + "v1.6/BotDaphne.zip"}

        def read(asset):
            body = json.dumps({"tag_name": "v1.6", "assets": [{"name": "autre.txt"}, asset]})
            return uc.fetch_latest(lambda r, timeout: FakeResp(body.encode()))
        self.assertEqual(read(good)[2:], (good["browser_download_url"], 76509654, "a" * 64))
        for bad in ({"digest": None}, {"digest": "md5:12"}, {"size": "x"}, {"name": "x.zip"},
                    {"browser_download_url": "https://ailleurs.example/BotDaphne.zip"}):
            self.assertEqual(read({**good, **bad}).url, "", bad)

    def test_hors_ligne_ou_reponse_bizarre(self):
        def offline(req, timeout):
            raise OSError("pas de réseau")
        self.assertIsNone(uc.fetch_latest(offline))
        self.assertIsNone(uc.fetch_latest(lambda r, timeout: FakeResp(b"<html>")))
        self.assertIsNone(uc.fetch_latest(lambda r, timeout: FakeResp(b'{"tag_name": "beta"}')))
        # Lien hors GitHub : on garde la page officielle.
        body = json.dumps({"tag_name": "v2.0", "html_url": "https://ailleurs.example/x"})
        self.assertEqual(uc.fetch_latest(lambda r, timeout: FakeResp(body.encode()))[1], uc.PAGE)

    def test_asynchrone(self):
        found = []
        t = uc.check_async("v1.3", lambda r: found.append(r.tag),
                           fetch=lambda: uc.Release("v1.4", uc.PAGE))
        t.join(2)
        self.assertEqual(found, ["v1.4"])
        found.clear()
        uc.check_async("v1.4", lambda r: found.append(r.tag),
                       fetch=lambda: uc.Release("v1.4", uc.PAGE)).join(2)
        self.assertEqual(found, [])
        self.assertIsNone(uc.check_async("dev", lambda *a: found.append(a)))


class TestBandeau(unittest.TestCase):
    def test_bandeau_dans_la_fenetre(self):
        from unittest import mock
        from PySide6.QtWidgets import QApplication
        from app.bot.config import Config
        from app.gui.main_window import MainWindow
        app = QApplication.instance() or QApplication([])  # noqa: F841
        with mock.patch.object(uc, "check_async") as check:
            w = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                           tray=False, flames_path=None, find_game=lambda title: None)
            check.assert_not_called()                       # pas l'exe : pas de vérification
            w2 = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                            tray=False, flames_path=None, find_game=lambda title: None,
                            check_updates=True)
            check.assert_called_once()
        for win in (w, w2):
            win.timer.stop()
            win.install.timer.stop()
            self.addCleanup(win.deleteLater)
        self.assertTrue(w.update_banner.isHidden())
        w._show_update(uc.Release("v9.0", uc.PAGE))
        self.assertTrue(w.update_banner.get.isHidden())     # pas de zip vérifiable
        self.assertFalse(w.update_banner.isHidden())
        self.assertIn("v9.0", w.update_banner.title.text())
        opened = []
        with mock.patch("app.gui.main_window.QDesktopServices.openUrl",
                        lambda url: opened.append(url.toString())):
            w.update_banner.page.click()
        self.assertEqual(opened, [uc.PAGE])

    def test_reglage_coupe_la_verification(self):
        from unittest import mock
        from PySide6.QtWidgets import QApplication
        from app.bot.config import Config
        from app.gui.main_window import MainWindow
        app = QApplication.instance() or QApplication([])  # noqa: F841
        with mock.patch.object(uc, "check_async") as check:
            w = MainWindow(load_config=lambda: Config(check_updates=False),
                           save_config=lambda c: None, manage_placement=False, tray=False,
                           flames_path=None, find_game=lambda title: None, check_updates=True)
            check.assert_not_called()
        w.timer.stop()
        w.install.timer.stop()
        self.addCleanup(w.deleteLater)


if __name__ == "__main__":
    unittest.main()
