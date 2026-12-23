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
# Les bulles forment UNE tache violette (219–300 px d'un seul tenant sur 8 vrais
# cas) ; un cadre bleu-violet ne laisse que des miettes éparpillées (Abenius,
# fortitude 42 à 49, 22/12 : 96–128 px au total mais 51 px au plus d'un tenant).
POISON_MIN_BLOB = 110


# Terreur (« Fear », 16/12) : fantôme au contour violet, comme les bulles du
# poison (75 px), mais avec un visage blanc au milieu : 11 px blancs dans le
# cadre du violet, contre 0 pour les bulles. La terreur passe seule : rien à faire.
TERROR_WHITE_PX = 5


# Écran rouge (perso principal presque mort) : les teintes glissent, un cadre
# bleu-violet ou la terreur passent pour du poison, et les vraies bulles
# disparaissent. On rétablit les couleurs d'après le blanc des textes de la
# barre des persos, seulement s'il a rougi (écart rouge - vert ≤ 2 d'habitude).
RED_TINT_MIN = 8


def red_tint_gain(frame: np.ndarray) -> tuple[np.ndarray, np.ndarray] | None:
    """(noir, gain) par canal BGR à appliquer si l'écran est teinté de rouge,
    sinon None. Le rouge s'ajoute aussi aux noirs (≈ +30 à 16 % de PV)."""
    rois = [roi_at_ref(frame, L.HUD_CARDS[s])[::2, ::2].reshape(-1, 3) for s in range(1, 7)]
    px = np.concatenate(rois).astype(float)
    if not len(px):
        return None
    low = px.min(axis=1)
    white = px[low >= np.percentile(low, 99)].mean(axis=0)
    if white[2] - white[1] < RED_TINT_MIN:
        return None
    dark = np.percentile(px, 2, axis=0)
    black = np.array([0, 0, max(0.0, dark[2] - dark[1])])
    return black, 225 / np.maximum(white - black, 60)


def _purple(roi: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    m = (hsv[..., 0] >= POISON_HUE_MIN) & (hsv[..., 0] <= 165) & (hsv[..., 1] > 50) & (hsv[..., 2] > 80)
    return hsv, m


def _icon(frame: np.ndarray, slot: int, boxes: dict | None, gain: tuple | None) -> np.ndarray:
    roi = roi_at_ref(frame, (boxes or L.STATUS_ICONS)[slot])
    if gain is None:
        return roi
    return np.clip((roi - gain[0]) * gain[1], 0, 255).astype(np.uint8)


def purple_px(frame: np.ndarray, slot: int, boxes: dict | None = None,
              gain: tuple | None = None) -> int:
    roi = _icon(frame, slot, boxes, gain)
    if not roi.size:
        return 0
    return int(_purple(roi)[1].sum())


def purple_blob_px(frame: np.ndarray, slot: int, boxes: dict | None = None,
                   gain: tuple | None = None) -> int:
    """Taille de la plus grande tache violette d'un seul tenant."""
    roi = _icon(frame, slot, boxes, gain)
    if not roi.size:
        return 0
    n, _, stats, _ = cv2.connectedComponentsWithStats(
        _purple(roi)[1].astype(np.uint8), connectivity=4)
    return int(stats[1:, cv2.CC_STAT_AREA].max()) if n > 1 else 0


def is_terror(frame: np.ndarray, slot: int, boxes: dict | None = None,
              gain: tuple | None = None) -> bool:
    """Le violet de cette case est-il le fantôme de la terreur (visage blanc) ?"""
    roi = _icon(frame, slot, boxes, gain)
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
    gain = red_tint_gain(frame) if boxes is None else None
    return [s for s in range(1, 7)
            if purple_px(frame, s, boxes, gain) >= POISON_MIN_PX
            and purple_blob_px(frame, s, boxes, gain) >= POISON_MIN_BLOB
            and not is_terror(frame, s, boxes, gain)]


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
