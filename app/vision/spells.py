"""Recherche d'un sort (LATUMOFIS) dans la fiche d'un perso, onglet Spells.

Le sort n'a pas de place fixe : on cherche le mot dans toute la zone
« Spell List » + « Favorites ». Si on ne le trouve pas, la machine à états
fait défiler la liste à la molette et recommence (machine._on_spell_list).
"""
from __future__ import annotations

import cv2
import numpy as np

from app.core.layout import SPELL_SEARCH, Box
from app.vision.templates import T, load_image, roi_at_ref, to_gray

FOUND_SCORE = 0.8
# Niveau 1 seulement (demande du 13/12) : « LATUMOFIS Lv3 » est écarté. On
# regarde juste à droite du mot : du texte clair = « LvN ». Mesures : 0 pixel
# clair pour LATUMOFIS seul (Kevinius-San), 62 à 69 pour « LATUMOFIS Lv3 ».
SUFFIX_GAP, SUFFIX_W = 2, 50
SUFFIX_BRIGHT, SUFFIX_MAX_PX = 150, 20


def has_level_suffix(frame: np.ndarray, word: Box) -> bool:
    zone = Box(word.anchor, word.x + word.w + SUFFIX_GAP, word.y - 2, SUFFIX_W, word.h + 4)
    return int((to_gray(roi_at_ref(frame, zone)) > SUFFIX_BRIGHT).sum()) > SUFFIX_MAX_PX


def find_spell(frame: np.ndarray, name: str = "latumofis",
               level1_only: bool = True) -> tuple[float, Box | None]:
    """(score, zone du mot à cliquer en coordonnées 1080p ancrées au centre).

    Plusieurs entrées peuvent correspondre (LATUMOFIS et LATUMOFIS Lv3) : on
    les passe toutes, de la meilleure à la moins bonne, et on garde la
    première sans « LvN » derrière."""
    roi = to_gray(roi_at_ref(frame, SPELL_SEARCH))
    img = load_image(T[name].name)
    if roi.shape[0] < img.shape[0] or roi.shape[1] < img.shape[1]:
        return 0.0, None
    res = cv2.matchTemplate(roi, img, cv2.TM_CCOEFF_NORMED)
    res = np.nan_to_num(res, nan=0.0, posinf=0.0, neginf=0.0)
    h, w = img.shape
    best = float(res.max())
    for _ in range(4):
        _, score, _, (x, y) = cv2.minMaxLoc(res)
        if score < FOUND_SCORE:
            break
        box = Box("center", SPELL_SEARCH.x + x, SPELL_SEARCH.y + y, w, h)
        if not (level1_only and has_level_suffix(frame, box)):
            return float(score), box
        # Celle-ci a un « LvN » : on l'efface et on cherche la suivante.
        res[max(0, y - h):y + h, max(0, x - w):x + w] = 0.0
    return best if best < FOUND_SCORE else 0.0, None
