"""Lecture du cœur sur les écrans « Who will open it? » enregistrés
(valeurs relevées à la main dans tools/make_digit_templates.py)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.vision.hearts import read_hearts  # noqa: E402
from tools.make_digit_templates import HEART_TRUTH  # noqa: E402

# Image prise pendant l'animation d'ouverture de la fenêtre : lue de travers,
# c'est la stabilité sur 0,5 s (app/bot/openers.py) qui l'écarte.
ANIMATION = "00163_click.jpg"


@unittest.skipUnless((ROOT / next(iter(HEART_TRUTH))).exists(), "captures absentes")
class TestHearts(unittest.TestCase):
    def check(self, scale: float):
        errors = []
        for rel, truth in HEART_TRUTH.items():
            if rel.endswith(ANIMATION) or not (ROOT / rel).exists():
                continue                # captures/hearts_live perdues au ménage du 15/12
            frame = cv2.imread(str(ROOT / rel))
            if scale != 1:
                frame = cv2.resize(frame, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
            got = read_hearts(frame, truth.keys())
            for slot, value in truth.items():
                r = got[slot]
                if r.value != value or r.uncertain:
                    errors.append(f"{rel} carte {slot} : {r} au lieu de {value}")
        self.assertEqual(errors, [])

    def test_1080p(self):
        self.check(1.0)

    def test_1440p(self):
        self.check(4 / 3)

    def test_4k(self):
        self.check(2.0)

    def test_carte_sans_coeur(self):
        frame = cv2.imread(str(ROOT / "captures/sessions/20261212_171755/screens/00021_screen.jpg"))
        self.assertIsNone(read_hearts(frame, [2])[2].value)


if __name__ == "__main__":
    unittest.main()
