"""Lecture de la fenêtre « Item List » (vidage des inventaires, Ghost Castle).

Chaque ligne d'objet se termine par une icône « (i) » : on repère les lignes
par cette icône (leur nombre et leur hauteur changent d'un perso à l'autre).
Pour chaque ligne :
  - équipée : un « E » jaune tout à gauche. Le bot ne touche JAMAIS à ces lignes ;
  - sélectionnée : fond orange après un clic.
Mesures sur l'enregistrement du 14/12 (captures/sessions/20261214_165440),
positions en référence 1080p, ancre au centre de l'écran.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from app.core.layout import Box
from app.vision.templates import T, load_image, roi_at_ref, to_gray

# Colonne des icônes « (i) » (x ≈ 1191–1215, lignes entre y ≈ 120 et 790).
INFO_COLUMN = Box("center", 215, -425, 60, 675)
ROW_MIN_GAP = 35          # deux lignes sont espacées de ~58 px
E_X, E_W = -268, 22       # « E » jaune : x ≈ 692–714
NAME_X, NAME_W = -150, 120   # zone cliquée : début du nom de l'objet
# Zone où l'on cherche le bouton « Put in Storage » (il n'existe que si un
# objet est sélectionné ; Discard est à sa gauche, on ne clique que lui).
PUT_REGION = Box("center", -110, 340, 220, 80)
# Bande de fond sous le texte (x ≈ 800–1100) : grise, ou orange si sélectionnée.
BG_X, BG_W = -160, 300


@dataclass(frozen=True)
class ItemRow:
    cy: float             # centre vertical de la ligne (référence, ancre centre)
    equipped: bool
    selected: bool

    @property
    def click_box(self) -> Box:
        return Box("center", NAME_X, self.cy - 10, NAME_W, 20)


def _ratio(frame: np.ndarray, box: Box, lo_h: int, hi_h: int, min_s: int, min_v: int) -> float:
    roi = roi_at_ref(frame, box)
    if not roi.size:
        return 0.0
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= lo_h) & (hsv[..., 0] <= hi_h) & (hsv[..., 1] >= min_s)
         & (hsv[..., 2] >= min_v))
    return float(m.mean())


def read_rows(frame: np.ndarray) -> list[ItemRow]:
    roi = to_gray(roi_at_ref(frame, INFO_COLUMN))
    img = load_image("item_info")
    if roi.shape[0] < img.shape[0] or roi.shape[1] < img.shape[1]:
        return []
    res = cv2.matchTemplate(roi, img, cv2.TM_CCOEFF_NORMED)
    res = np.nan_to_num(res, nan=0.0, posinf=0.0, neginf=0.0)
    best_per_y = res.max(axis=1)
    h = img.shape[0]
    rows: list[ItemRow] = []
    ys: list[int] = []
    for y in np.argsort(-best_per_y):
        if best_per_y[y] < T["item_info"].threshold:
            break
        if any(abs(int(y) - o) < ROW_MIN_GAP for o in ys):
            continue
        ys.append(int(y))
    for y in sorted(ys):
        cy = INFO_COLUMN.y + y + h / 2
        equipped = _ratio(frame, Box("center", E_X, cy - 12, E_W, 24), 18, 35, 100, 150) > 0.06
        selected = _ratio(frame, Box("center", BG_X, cy + 14, BG_W, 7), 5, 25, 80, 50) > 0.5
        rows.append(ItemRow(round(cy, 1), equipped, selected))
    return rows
