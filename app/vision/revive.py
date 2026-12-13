"""Mini-jeu de résurrection d'un compagnon : lecture de l'image.

Mesures du 13/12/2026 (docs/reference-screens/31–34, captures/revive_20261213) :
- gros plan : cercle orange fixe au centre (rayon ≈ 60 px en 2560×1440 pour
  un cœur de 60, ≈ 12 px pour un cœur de 32) et cercles bleus qui se
  resserrent vers lui (≈ 390 px → centre en ≈ 0,25 s, en boucle) ; avant le
  départ, les cercles s'éloignent au contraire du centre ;
- PV du perso principal bas : tout l'écran vire au rouge. Les couleurs ne
  marchent plus, mais le MOUVEMENT des cercles (différence entre deux images)
  se lit toujours : c'est lui qu'on suit.

Les rayons sont en pixels de RÉFÉRENCE (1080p) partout ici : le runner
convertit avec l'échelle de la fenêtre.
"""
from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from app.core.layout import REF_H, Box

# Centre des cercles (≈ 1288, 729 en 2560×1440 : cercle ajusté sur les anneaux
# bleus de l'essai réussi) et zone suivie autour.
RING_CENTER = Box("center", -4, -3, 20, 20)
RING_HALF = 300                  # demi-côté de la zone suivie (px de référence)
# Barre de PV du perso principal, en haut (x 1004–1555, y 72–76 en 2560×1440).
MC_HP_BAR = Box("top_center", -207, 53, 413, 5)

BIN = 3                          # largeur d'un anneau du profil radial (px de référence)


def _hsv(img: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return hsv[..., 0].astype(np.int16), hsv[..., 1].astype(np.int16), hsv[..., 2].astype(np.int16)


def radial(mask: np.ndarray, cx: float, cy: float, rmax: float, step: float) -> np.ndarray:
    """Part de chaque anneau (largeur `step` px) couverte par le masque."""
    ys, xs = np.nonzero(mask)
    n = int(rmax // step)
    r = np.hypot(xs - cx, ys - cy) / step
    hist = np.bincount(r.astype(int), minlength=n + 1)[:n]
    circ = 2 * np.pi * (np.arange(n) + 0.5) * step
    return hist / circ


def motion_ring(prev: np.ndarray, cur: np.ndarray, scale: float, thr: int = 12,
                min_frac: float = 1.5) -> tuple[float | None, float]:
    """Rayon (px de référence) de l'anneau qui a bougé entre deux images
    centrées sur le cercle orange. `scale` = hauteur de la fenêtre / 1080.
    Renvoie (rayon ou None, force du signal)."""
    g1 = cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY)
    g2 = cv2.cvtColor(cur, cv2.COLOR_BGR2GRAY)
    d = cv2.absdiff(g1, g2) > thr
    h, w = d.shape
    step = BIN * scale
    p = radial(d, w / 2, h / 2, min(w, h) / 2, step)
    p[:3] = 0                      # le tout centre bouge toujours un peu
    k = int(np.argmax(p))
    r = (k + 0.5) * BIN
    return (r, float(p[k])) if p[k] >= min_frac else (None, float(p[k]))


def orange_radius(img: np.ndarray, scale: float, rmax_ref: float = 90,
                  min_frac: float = 0.15) -> float | None:
    """Rayon (px de référence) du cercle orange au centre de l'image, ou None
    s'il n'est pas vu. Le disque est pâle et en partie caché (main du perso
    principal) : on prend le bord extérieur du PREMIER anneau orangé en
    partant du centre (la cape rouge, plus loin, ne compte pas). Mesure
    indicative : elle affine la visée, elle ne décide pas de tenter."""
    H, S, V = _hsv(img)
    m = (H <= 25) & (S > 60) & (V > 80)
    h, w = m.shape
    p = radial(m, w / 2, h / 2, min(rmax_ref * scale, min(w, h) / 2), BIN * scale)
    full = p >= min_frac
    if not full.any():
        return None
    k = int(np.argmax(full))
    while k + 1 < len(full) and full[k + 1]:
        k += 1
    if k + 1 >= len(full):
        return None                  # touche le bord : pas un petit cercle central
    return (k + 1) * BIN


def read_mc_hp(frame: np.ndarray) -> float | None:
    """Part de PV du perso principal (0–1) d'après la barre du haut (verte,
    rouge quand c'est bas ; partie vide grise). None si la barre est absente."""
    h, w = frame.shape[:2]
    l, t, r, b = MC_HP_BAR.to_px(w, h)
    roi = frame[t:b, l:r]
    if not roi.size:
        return None
    H, S, V = _hsv(roi)
    filled = ((S > 90) & (V > 110)).mean(axis=0) > 0.5
    xs = np.nonzero(filled)[0]
    # La partie pleine part du bord gauche, d'un seul tenant.
    if not len(xs) or xs[0] > 0.03 * len(filled) or filled[:xs[-1] + 1].mean() < 0.9:
        return None
    return float((xs[-1] + 1) / len(filled))


def ring_region(width: int, height: int) -> tuple[int, int, int, int]:
    """Zone carrée (px de la fenêtre) suivie autour du cercle orange."""
    cx, cy = RING_CENTER.center_px(width, height)
    half = int(round(RING_HALF * height / REF_H))
    return max(0, cx - half), max(0, cy - half), min(width, cx + half), min(height, cy + half)


@dataclass
class RingTrend:
    inward: int = 0      # suites de cercles vers le centre (mini-jeu en cours)
    outward: int = 0     # suites vers l'extérieur (attente du clic de départ)

    @property
    def kind(self) -> str | None:
        if self.inward >= 2 and self.inward > 2 * self.outward:
            return "in"
        if self.outward >= 2 and self.outward > 2 * self.inward:
            return "out"
        return None


def trend(samples: list[tuple[float, float]], min_dr: float = 6, max_dr: float = 140,
          min_steps: int = 3, min_span: float = 90) -> RingTrend:
    """Sens de déplacement des cercles d'après la suite (t, rayon) mesurée.
    On compte les SUITES d'au moins `min_steps` pas dans le même sens couvrant
    `min_span` px : un vrai cercle en fait une à chaque passage, le bruit de
    la vue large (caméra, ennemis) n'en fait pas. Un rayon répété (image
    figée) est ignoré ; un grand saut (nouveau cercle) coupe la suite."""
    tr = RingTrend()
    run_dir, run_steps, run_start, last = 0, 0, None, None

    def close() -> None:
        if run_steps >= min_steps and last is not None and run_start is not None \
                and abs(last - run_start) >= min_span:
            if run_dir < 0:
                tr.inward += 1
            else:
                tr.outward += 1

    for _, r in samples:
        if last is None:
            run_start, last = r, r
            continue
        dr = r - last
        if abs(dr) < min_dr:
            continue
        d = -1 if dr < 0 else 1
        if abs(dr) <= max_dr and d == run_dir:
            run_steps += 1
        else:
            close()
            run_dir, run_steps, run_start = (d, 1, last) if abs(dr) <= max_dr else (0, 0, r)
        last = r
    close()
    return tr
