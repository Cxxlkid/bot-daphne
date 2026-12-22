"""Mise à jour en un clic : téléchargement, vérification, échange, retour arrière."""
import hashlib
import io
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import updater as up  # noqa: E402

URL = up.HOST + "v9.0/BotDaphne.zip"


def fake_zip(version="neuf", extra=None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("BotDaphne/BotDaphne.exe", version)
        z.writestr("BotDaphne/_internal/lib.dll", version)
        z.writestr("BotDaphne/LISEZ-MOI.txt", version)
        for name, text in (extra or {}).items():
            z.writestr(name, text)
    return buf.getvalue()


def serve(body: bytes):
    return lambda req, timeout: io.BytesIO(body)


class FakeProc:
    def __init__(self, code=None):
        self.code, self.killed = code, False

    def poll(self):
        return self.code

    def kill(self):
        self.killed, self.code = True, 1

    def wait(self, timeout=None):
        return self.code


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "BotDaphne"
        (self.dir / "_internal").mkdir(parents=True)
        (self.dir / "logs").mkdir()
        for n in ("BotDaphne.exe", "_internal/lib.dll", "_internal/vieux.dll", "LISEZ-MOI.txt"):
            (self.dir / n).write_text("vieux")
        for n in ("config.json", "flammes.json", "calibration.json", "logs/recap.txt"):
            (self.dir / n).write_text("à moi", encoding="utf-8")

    def prepare(self, body=None, **kw):
        body = body or fake_zip()
        sha = kw.pop("sha", hashlib.sha256(body).hexdigest())
        return up.prepare(kw.pop("url", URL), kw.pop("size", len(body)), sha, self.dir,
                          opener=serve(body), **kw)

    def check(self, version):
        self.assertEqual((self.dir / "BotDaphne.exe").read_text(), version)
        self.assertEqual((self.dir / "_internal/lib.dll").read_text(), version)
        self.assertEqual((self.dir / "_internal/vieux.dll").exists(), version == "vieux")
        for n in ("config.json", "flammes.json", "calibration.json", "logs/recap.txt"):
            self.assertEqual((self.dir / n).read_text(encoding="utf-8"), "à moi", n)


class TestTelechargement(Base):
    def test_ok(self):
        seen = []
        new = self.prepare(progress=lambda d, t: seen.append((d, t)))
        self.assertEqual((new / "BotDaphne.exe").read_text(), "neuf")
        self.assertEqual(seen[-1][0], seen[-1][1])
        self.check("vieux")                       # rien n'est encore remplacé

    def test_refus(self):
        body = fake_zip()

        def broken(req, timeout):
            raise OSError("coupé")
        for code, kw in (("verification", {"sha": "0" * 64}),
                         ("verification", {"size": len(body) + 1}),
                         ("verification", {"size": len(body) - 1}),
                         ("source", {"sha": ""}),
                         ("source", {"url": "https://ailleurs.example/BotDaphne.zip"})):
            with self.assertRaises(up.UpdateError) as e:
                self.prepare(body, **kw)
            self.assertEqual(str(e.exception), code, kw)
        with self.assertRaises(up.UpdateError) as e:
            up.prepare(URL, 10, "a" * 64, self.dir, opener=broken)
        self.assertEqual(str(e.exception), "reseau")
        with mock.patch("app.updater.shutil.disk_usage", return_value=mock.Mock(free=10)), \
                self.assertRaises(up.UpdateError) as e:
            self.prepare(body)
        self.assertEqual(str(e.exception), "place")
        self.assertFalse((self.dir / "maj").exists())
        self.check("vieux")

    def test_zip_piege_ou_incomplet(self):
        for body in (fake_zip(extra={"../../dehors.txt": "x"}), b"pas un zip" * 10):
            with self.assertRaises(up.UpdateError) as e:
                self.prepare(body)
            self.assertEqual(str(e.exception), "verification")
        self.assertFalse((self.dir.parent / "dehors.txt").exists())

    def test_annulation(self):
        with self.assertRaises(up.Cancelled):
            self.prepare(cancelled=lambda: True)
        self.assertFalse((self.dir / "maj").exists())


class TestRemplacement(Base):
    def setUp(self):
        super().setUp()
        self.new = self.prepare()
        self.calls = []
        gone = subprocess.Popen([sys.executable, "-c", ""])   # un pid déjà fermé
        gone.wait()
        self.pid = gone.pid

    def launch(self, ok=True, code=None):
        def go(exe, *args):
            self.calls.append((exe.read_text(), args))
            if ok and args == (up.DONE_ARG,):
                (self.dir / "maj" / up.STARTED).write_text("ok")
            self.proc = FakeProc(code)
            return self.proc
        return go

    def test_reussi_puis_menage(self):
        self.assertTrue(up.install(self.new, self.dir, self.pid, self.launch()))
        self.assertEqual(self.calls, [("neuf", (up.DONE_ARG,))])
        self.check("neuf")
        up.after_restart(self.dir, 5).join(6)
        self.assertFalse((self.dir / "maj").exists())
        self.check("neuf")

    def test_le_nouveau_plante_ou_se_bloque(self):
        for code in (1, None):
            with self.subTest(code=code):
                self.calls.clear()
                self.assertFalse(up.install(self.new, self.dir, self.pid,
                                            self.launch(ok=False, code=code), start_wait_s=0.5))
                self.assertEqual(self.calls, [("neuf", (up.DONE_ARG,)), ("vieux", (up.FAILED_ARG,))])
                self.check("vieux")
                self.assertIn("remise en place", (self.dir / "logs/maj.txt").read_text("utf-8"))

    def test_fichier_verrouille_en_plein_echange(self):
        real = os.replace

        def replace(src, dst):
            if Path(src).name == "BotDaphne.exe" and Path(dst).parent.name == "ancien":
                raise PermissionError("antivirus")
            return real(src, dst)
        with mock.patch("app.updater.RETRY_S", 0.2), mock.patch("app.updater.os.replace", replace):
            self.assertFalse(up.install(self.new, self.dir, self.pid, self.launch()))
        self.assertEqual(self.calls, [("vieux", (up.FAILED_ARG,))])
        self.check("vieux")

    def test_ancien_bot_encore_ouvert(self):
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(proc.wait)
        self.addCleanup(proc.kill)
        with mock.patch.object(up.wait_exit, "__defaults__", (0.3,)):
            self.assertFalse(up.install(self.new, self.dir, proc.pid, self.launch()))
        self.assertEqual(self.calls, [])
        self.check("vieux")

    def test_lancement_de_l_installeur(self):
        def go(exe, *args):
            self.assertEqual(args, (up.INSTALL_ARG, str(self.dir), str(os.getpid())))
            (self.dir / "maj" / up.READY).write_text("ok")
            return FakeProc()
        up.launch_installer(self.new, self.dir, go, 1)
        for code in (1, None):                    # refusé par l'antivirus, ou bloqué
            with self.assertRaises(up.UpdateError):
                up.launch_installer(self.new, self.dir, lambda *a: FakeProc(code), 0.3)

    def test_dossier_inattendu(self):
        self.assertFalse(up.install(self.dir, self.dir, self.pid, self.launch()))
        self.assertEqual(self.calls, [])

    def test_menage_garde_le_seul_exemplaire(self):
        (self.dir / "BotDaphne.exe").unlink()
        self.assertIsNone(up.after_restart(self.dir))
        self.assertTrue((self.dir / "maj").exists())


class TestBouton(Base):
    def setUp(self):
        super().setUp()
        from PySide6.QtWidgets import QApplication
        from app.bot.config import Config
        from app.gui import update_check as uc
        from app.gui.main_window import MainWindow
        self.app = QApplication.instance() or QApplication([])
        for p in (mock.patch("app.gui.main_window.DATA", self.dir),):
            p.start()
            self.addCleanup(p.stop)
        self.w = MainWindow(load_config=Config, save_config=lambda c: None, manage_placement=False,
                            tray=False, flames_path=None, find_game=lambda title: None)
        self.w.timer.stop()
        self.w.install.timer.stop()
        self.addCleanup(self.w.deleteLater)
        self.body = fake_zip()
        self.rel = uc.Release("v9.0", uc.PAGE, URL, len(self.body),
                              hashlib.sha256(self.body).hexdigest())

    def pump(self, until):
        end = time.monotonic() + 5
        while not until() and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    def click(self, opener):
        self.w._show_update(self.rel)
        with mock.patch.object(up.download, "__defaults__",
                               (*up.download.__defaults__[:2], opener)):
            self.w.update_banner.get.click()
            self.assertTrue(self.w.updating())
            self.w.update_thread.join(5)

    def test_clic_installe_et_ferme(self):
        closed = []
        self.w.closeEvent = lambda e: closed.append(1)
        with mock.patch("app.gui.main_window.updater.launch_installer") as launch:
            self.w.show()
            self.click(serve(self.body))
            self.pump(lambda: closed)
        launch.assert_called_once_with(self.dir / "maj/nouveau/BotDaphne", self.dir)
        self.w.start()                            # plus de démarrage du bot
        self.assertIsNone(self.w.runner)

    def test_installeur_bloque_le_bot_reste_ouvert(self):
        with mock.patch("app.gui.main_window.updater.launch_installer",
                        side_effect=up.UpdateError("lancement")):
            self.click(serve(self.body))
            self.pump(lambda: not self.w.updating())
        self.assertIn("antivirus", self.w.update_banner.text.text())

    def test_echec_affiche_et_reessayable(self):
        self.click(serve(self.body[:-5]))
        self.pump(lambda: not self.w.updating())
        self.assertIn("abîmé", self.w.update_banner.text.text())
        self.assertFalse(self.w.update_banner.get.isHidden())
        self.assertFalse((self.dir / "maj").exists())

    def test_bloque_pendant_que_le_bot_tourne(self):
        self.w._show_update(self.rel)
        with mock.patch.object(self.w, "running", lambda: True):
            self.w._show_state(None, True)
            self.assertFalse(self.w.update_banner.get.isEnabled())
            self.w.start_update()
        self.assertFalse(self.w.updating())


if __name__ == "__main__":
    unittest.main()
