"""Altérations des persos (poison) lues sur la barre des persos en bas de
l'écran (exploration ou combat).

Un perso empoisonné montre des bulles violettes à la place de son cœur, en
haut à droite de sa carte (captures du 13/12). On compte les pixels
violets dans cette petite zone (layout.STATUS_ICONS).
"""
from __future__ import annotations

import cv2
import numpy as np

from app.core import layout as L
from app.vision.templates import find, roi_at_ref

POISON_MIN_PX = 60           # pixels violets (échelle 1080p) : icône ~130–270, carte normale < 25
# Teinte des bulles du poison : 129–136 (violet rosé). Une carte au cadre
# bleu-violet (fortitude basse, Joan le 15/12 ; B2F le 14/12) est à 121–125 et
# couvre toute la zone : on la comptait comme du poison (917 px). À partir de
# 128, elle tombe à moins de 10 px et les vraies bulles restent entières.
POISON_HUE_MIN = 128


# Terreur (« Fear », 16/12) : fantôme au contour violet, comme les bulles du
# poison (75 px), mais avec un visage blanc au milieu : 11 px blancs dans le
# cadre du violet, contre 0 pour les bulles. La terreur passe seule : rien à faire.
TERROR_WHITE_PX = 5


def _purple(roi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    m = (hsv[..., 0] >= POISON_HUE_MIN) & (hsv[..., 0] <= 165) & (hsv[..., 1] > 50) & (hsv[..., 2] > 80)
    return hsv, m


def purple_px(frame: np.ndarray, slot: int, boxes: dict | None = None) -> int:
    roi = roi_at_ref(frame, (boxes or L.STATUS_ICONS)[slot])
    if not roi.size:
        return 0
    return int(_purple(roi)[1].sum())


def is_terror(frame: np.ndarray, slot: int, boxes: dict | None = None) -> bool:
    """Le violet de cette case est-il le fantôme de la terreur (visage blanc) ?"""
    roi = roi_at_ref(frame, (boxes or L.STATUS_ICONS)[slot])
    if not roi.size:
        return False
    hsv, m = _purple(roi)
    ys, xs = np.nonzero(m)
    if not len(xs):
        return False
    sub = hsv[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return int(((sub[..., 1] < 70) & (sub[..., 2] > 170)).sum()) >= TERROR_WHITE_PX


def poisoned_slots(frame: np.ndarray, boxes: dict | None = None) -> list[int]:
    """Cases (1 à 6) des persos empoisonnés. `boxes` : zones des icônes
    (par défaut la barre du bas ; L.SPELL_TARGET_ICONS pour la fenêtre d'un sort)."""
    return [s for s in range(1, 7)
            if purple_px(frame, s, boxes) >= POISON_MIN_PX and not is_terror(frame, s, boxes)]


# Pétrification (« Full-Stone », 14/12) : icône de pierre grise à côté du cœur
# sur la barre du bas ; dans la fenêtre d'un sort, la carte du perso pétrifié
# devient gris clair (médiane ~50 contre ~10 pour une carte normale).
STONE_TARGET_MEDIAN = 30


def stoned_slots(frame: np.ndarray) -> list[int]:
    return [s for s in range(1, 7) if find(frame, "stone_icon", L.STONE_ZONES[s])[1] is not None]


def stoned_targets(frame: np.ndarray) -> list[int]:
    out = []
    for s in range(1, 7):
        roi = roi_at_ref(frame, L.SPELL_TARGETS[s])
        if roi.size and np.median(cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)) >= STONE_TARGET_MEDIAN:
            out.append(s)
    return out
