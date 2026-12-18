"""BotRunner (boucle du bot, étape G1) : lancé sur une fausse capture, en
observation (aucun clic ni touche), commandé depuis un autre fil comme le
fera l'interface."""
from __future__ import annotations

import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.bot import runner as runner_mod  # noqa: E402
from app.bot.calibration import Calibration  # noqa: E402
from app.bot.config import Config  # noqa: E402
from app.bot.flames import Flames  # noqa: E402
from app.bot.revive_learn import ReviveLearner  # noqa: E402
from app.bot.runner import BotRunner  # noqa: E402

DUNGEON = cv2.resize(cv2.imread(str(ROOT / "docs/reference-screens/01_dungeon_select.webp")),
                     (2560, 1440))


class FakeCapture:
    """Toujours l'écran de sélection du donjon ; la fenêtre est factice."""

    def __init__(self, title: str):
        rect = SimpleNamespace(left=0, top=0, width=2560, height=1440)
        self.window = SimpleNamespace(hwnd=1, client=rect, monitor=rect)
        self.closed = False

    @property
    def size(self):
        return 2560, 1440

    def grab(self, region=None, new_frame_only=False):
        return DUNGEON.copy()

    def refresh_window(self):
        return self.window

    def close(self):
        self.closed = True


def wait_for(cond, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


class TestRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        patches = [mock.patch.object(runner_mod, "is_foreground", return_value=True),
                   mock.patch.object(runner_mod, "bring_to_front", return_value=True),
                   mock.patch.object(runner_mod, "visible_fraction", return_value=1.0)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, **kw) -> tuple[BotRunner, threading.Thread]:
        r = BotRunner(Config(), self.dir, observe=True, countdown=False, hotkeys=False,
                      capture_factory=FakeCapture,
                      calibration=Calibration(self.dir / "calibration.json"),
                      learner=ReviveLearner(self.dir / "revive.json"),
                      flames=Flames(self.dir / "flammes.json"), **kw)
        th = threading.Thread(target=r.run, daemon=True)
        th.start()
        self.addCleanup(lambda: (r.request_stop(), th.join(5)))
        return r, th

    def test_marche_pause_reprise_arret(self):
        r, th = self.start()
        self.assertTrue(wait_for(lambda: r.snapshot().state == "marche"))
        r.request_pause()
        self.assertTrue(wait_for(lambda: r.snapshot().state == "pause"))
        snap = r.snapshot()
        self.assertTrue(snap.manual)                     # pause demandée : pas de notification
        r.request_resume()
        self.assertTrue(wait_for(lambda: r.snapshot().state == "marche"))
        self.assertFalse(r.snapshot().manual)
        r.request_stop()
        th.join(5)
        self.assertFalse(th.is_alive())
        snap = r.snapshot()
        self.assertEqual(snap.state, "arret")
        self.assertTrue(snap.manual)
        self.assertEqual(snap.error, "")
        self.assertIn("RÉCAP DU BOT", r.recap_text)
        self.assertTrue((self.dir / "recap.txt").exists())

    def test_pause_du_bot_non_manuelle(self):
        r, th = self.start()
        self.assertTrue(wait_for(lambda: r.snapshot().state == "marche"))
        r.bot.pause("cœur des ouvreurs illisible", time.perf_counter())
        self.assertTrue(wait_for(lambda: r.snapshot().state == "pause"))
        snap = r.snapshot()
        self.assertFalse(snap.manual)                    # pause involontaire : notification
        self.assertIn("illisible", snap.reason)

    def test_statistiques_dans_l_instantane(self):
        r, th = self.start()
        self.assertTrue(wait_for(lambda: "runs" in r.snapshot().stats))
        snap = r.snapshot()
        snap.stats["runs"] = 99                          # copie : l'original ne bouge pas
        self.assertEqual(r.snapshot().stats["runs"], 0)

    def test_erreur_du_programme(self):
        def broken(title):
            raise RuntimeError("fenêtre du jeu introuvable")
        r = BotRunner(Config(), self.dir, observe=True, countdown=False, hotkeys=False,
                      capture_factory=broken, flames=Flames(self.dir / "flammes.json"))
        r.run()
        snap = r.snapshot()
        self.assertEqual(snap.state, "arret")
        self.assertIn("introuvable", snap.error)


if __name__ == "__main__":
    unittest.main()


class TestVeille(unittest.TestCase):
    def test_veille_empechee_puis_rendue(self):
        from unittest import mock
        from app.bot import runner as runner_mod
        calls = []
        fake = mock.MagicMock()
        fake.SetThreadExecutionState.side_effect = lambda f: calls.append(f) or 1
        with mock.patch("ctypes.windll") as windll:
            windll.kernel32 = fake
            self.assertTrue(runner_mod.keep_awake(True))
            self.assertTrue(runner_mod.keep_awake(False))
        self.assertEqual(calls, [0x80000003, 0x80000000])
