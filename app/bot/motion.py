"""Détection d'immobilité du groupe en exploration.

La minimap est centrée sur le groupe : elle défile quand il avance et tourne
quand il pivote. On compare une petite version en niveaux de gris de la
minimap toutes les 0,25 s ; au-dessus du seuil, le groupe bouge.

Le seuil est provisoire : le mode observation affiche les écarts mesurés
(`last_diff`) pour le régler en jeu.
"""
from __future__ import annotations

import cv2
import numpy as np

from app.core.layout import MINIMAP
from app.vision.templates import roi_at_ref, to_gray

SAMPLE_S = 0.25
DEFAULT_THRESHOLD = 4.0     # écart moyen de gris (0–255) entre deux échantillons.
# Mesuré en jeu le 12/12 (332 mesures) : groupe immobile 0,0–0,4 ; en marche
# 10–93. Le seuil de 4 tombe au milieu de ce vide.


class MotionDetector:
    def __init__(self, threshold: float = DEFAULT_THRESHOLD):
        self.threshold = threshold
        self.prev: np.ndarray | None = None
        self.prev_t = 0.0
        self.last_motion = -1e9
        self.last_diff = 0.0
        self.max_diff_window = 0.0     # écart max depuis le dernier relevé (journal)

    def reset(self, now: float) -> None:
        """Changement d'écran : on oublie l'image précédente (ne pas comparer
        la minimap d'avant un combat à celle d'après). `last_motion` ne
        bouge pas : seul un vrai mouvement le met à jour."""
        self.prev = None

    def update(self, frame: np.ndarray, now: float) -> None:
        if self.prev is not None and now - self.prev_t < SAMPLE_S:
            return
        small = cv2.resize(to_gray(roi_at_ref(frame, MINIMAP)), (48, 48),
                           interpolation=cv2.INTER_AREA).astype(np.int16)
        if self.prev is not None:
            self.last_diff = float(np.abs(small - self.prev).mean())
            self.max_diff_window = max(self.max_diff_window, self.last_diff)
            if self.last_diff > self.threshold:
                self.last_motion = now
        self.prev, self.prev_t = small, now

    def idle_for(self, now: float) -> float:
        return now - self.last_motion

    def take_max_diff(self) -> float:
        v, self.max_diff_window = self.max_diff_window, 0.0
        return v
