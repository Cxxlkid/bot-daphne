"""Bandeaux « plus de coffre » et « route introuvable » sur un décor clair
(glace de B1F, pause du 29/12/2026) et pendant le fondu du message."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.layout import Box  # noqa: E402
from app.vision.templates import T, match, roi_at_ref  # noqa: E402

AREA = Box("center", -330, -60, 660, 170)
REFS = {"no_treasure": "17_message_no_treasure.webp",
        "route_not_found": "41_route_introuvable.webp"}


def screen(center: np.ndarray) -> np.ndarray:
    frame = np.zeros((1080, 1920, 3), np.uint8)
    l, t, r, b = AREA.to_px(1920, 1080)
    frame[t:b, l:r] = center
    return frame


class TestMessages(unittest.TestCase):
    def setUp(self):
        self.ice = cv2.imread(str(ROOT / "tests/data/decor_glace_b1f.png"))
        self.msg = {n: roi_at_ref(cv2.imread(str(ROOT / "docs/reference-screens" / f)), AREA)
                    for n, f in REFS.items()}

    def test_message_en_fondu_sur_la_glace(self):
        for name, msg in self.msg.items():
            for opacity in (0.5, 0.7, 1.0):
                mix = cv2.addWeighted(self.ice, 1 - opacity, msg, opacity, 0)
                score = match(screen(mix), T[name])[0]
                self.assertGreaterEqual(score, T[name].threshold, (name, opacity))

    def test_pas_de_message(self):
        for name in REFS:
            self.assertLess(match(screen(self.ice), T[name])[0], 0.3, name)

    def test_les_deux_messages_ne_se_confondent_pas(self):
        self.assertLess(match(screen(self.msg["no_treasure"]), T["route_not_found"])[0], 0.5)
        self.assertLess(match(screen(self.msg["route_not_found"]), T["no_treasure"])[0], 0.5)


if __name__ == "__main__":
    unittest.main()
