"""Lecture de la jauge du mini-jeu de désamorçage.

Entrée : image BGR de la barre (layout.DISARM_BAR).
Sortie : jauge active ou non, zones orange (x début/fin), position du curseur blanc.
Toutes les positions sont en pixels de l'image de la barre.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class GaugeReading:
    active: bool
    zones: list[tuple[int, int]] = field(default_factory=list)
    cursor_x: float | None = None
    red_ratio: float = 0.0
    width: int = 0


def _runs(mask_1d: np.ndarray, min_len: int) -> list[tuple[int, int]]:
    """Segments consécutifs à True de longueur >= min_len : [(début, fin_incluse)]."""
    padded = np.concatenate(([0], mask_1d.astype(np.int8), [0]))
    d = np.diff(padded)
    starts = np.flatnonzero(d == 1)
    ends = np.flatnonzero(d == -1) - 1
    return [(int(s), int(e)) for s, e in zip(starts, ends) if e - s + 1 >= min_len]


# Perso principal presque mort : l'écran s'assombrit et rougit. Mesuré à 16 % de
# PV (captures 33 et 34) : un blanc de 234 tombe à (133, 131, 162) en BGR, donc
# sous les seuils du curseur (185) et des zones (200) : jauge invisible. On
# remonte alors la bande d'après son point le plus clair (≥ 201 sur 2 275 vraies
# bandes sans teinte : elles ne sont jamais retouchées).
TINT_BRIGHT = 200
TINT_DARK = 110              # plus sombre : pas de jauge à cet endroit
TINT_LOSS = np.array([.43, .44, .31])   # part perdue par canal (BGR) à cette teinte


def untint(bar_bgr: np.ndarray) -> np.ndarray:
    p = float(np.percentile(bar_bgr.max(axis=2), 99.5))
    if p >= TINT_BRIGHT or p < TINT_DARK:
        return bar_bgr
    t = min(1.4, (255 - p) / (255 * TINT_LOSS[2]))
    return np.clip(bar_bgr / (1 - t * TINT_LOSS), 0, 255).astype(np.uint8)


def read_gauge(bar_bgr: np.ndarray) -> GaugeReading:
    h, w = bar_bgr.shape[:2]
    if h == 0 or w == 0:
        return GaugeReading(False)
    bar_bgr = untint(bar_bgr)
    hsv = cv2.cvtColor(bar_bgr, cv2.COLOR_BGR2HSV)
    hue, sat, val = hsv[..., 0], hsv[..., 1], hsv[..., 2]

    # Fond de la jauge : sur un vrai écran rouge (22/12, 24 % de PV), ses parties
    # sombres tombent à 30–40 et la jauge était perdue en route (54 % de rouge au
    # lieu de 74 %). Seuil 25 au lieu de 40 : 6 bandes gagnées sur 3 682, aucune
    # perdue, aucune fausse jauge sur 1 076 captures.
    red = ((hue < 8) | (hue > 170)) & (sat > 120) & (val > 25)
    orange = (hue >= 10) & (hue <= 30) & (sat > 150) & (val > 200)
    # Curseur : 255 d'habitude, mais ≈ 222–227 quand le perso principal est bas
    # en PV (écran rouge et trouble, coffre du 13/12 18:28 « curseur figé »).
    # Seuil 185 : 744 images de plus lues sur 17 940, aucune position changée.
    white = (sat < 50) & (val > 185)

    red_ratio = float(red.mean())
    orange_cols = orange.sum(axis=0) > 0.4 * h
    # Coffres « durs » : zones très fines (4–10 px en 1080p, ~1 % de la barre).
    zones = _runs(orange_cols, min_len=max(2, int(w * 0.004)))

    white_cols = white.sum(axis=0)
    cursor_x = None
    if white_cols.max() > 0.45 * h:
        strong = np.flatnonzero(white_cols > 0.45 * h)
        # Le curseur est un trait fin : on garde le groupe le plus marqué.
        groups = _runs(np.isin(np.arange(w), strong), min_len=1)
        best = max(groups, key=lambda g: white_cols[g[0]:g[1] + 1].sum())
        if best[1] - best[0] + 1 <= max(4, int(w * 0.03)):
            xs = np.arange(best[0], best[1] + 1)
            wts = white_cols[best[0]:best[1] + 1].astype(float)
            cursor_x = float((xs * wts).sum() / wts.sum())

    # Jauge = barre rouge + zones orange. Un coffre facile (bon voleur) a des
    # zones très larges : il ne reste alors que ~20 % de rouge (capture du
    # 16/12, PC du frère). On compte donc rouge + zones. Une zone sous le
    # curseur s'illumine (jaune vif, plus orange) : pour savoir si la jauge
    # est là, on prend aussi ce jaune. Hors mini-jeu, les images avec un peu
    # d'orange ont 0 % de rouge, et les écrans tout rouges (mort d'un
    # compagnon) n'ont pas de zone.
    lit = (hue >= 10) & (hue <= 40) & (sat > 60) & (val > 200)
    zone_height = (orange | lit).sum(axis=0)
    zone_ratio = float((zone_height > 0.4 * h).mean())
    # Une vraie zone est pleine (~95 % de la hauteur). Les flammes du menu de
    # défaite, jaunes sur un écran devenu tout rouge, sont à la même place mais
    # font ~55 % : prises pour la jauge le 19/12 chez le frère (2 défaites, 7 h
    # de pause). Contrôle : 10 images perdues sur 8 977 de vraies jauges, isolées.
    solid_ratio = float((zone_height > 0.8 * h).mean())
    active = zone_ratio > 0.004 and solid_ratio > 0.004 and red_ratio > 0.10 and red_ratio + zone_ratio > 0.60
    return GaugeReading(active, zones, cursor_x, red_ratio, w)
