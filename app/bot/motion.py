"""Détection d'immobilité du groupe en exploration.

La minimap est orientée nord en haut : quand le groupe avance, la carte
défile ou la flèche se déplace ; quand il pivote, seule la flèche tourne.

La minimap est semi-transparente : le décor passe à travers les zones non
explorées (torche animée, textures qui changent en pivotant). Comparer toute
la minimap faisait croire que le groupe bougeait encore devant une torche
(G6 du 15/12 : 27 min de blocage, écart 7–17 groupe immobile). On ne compare
donc que le tracé de la carte : les cases explorées, d'un noir opaque, que
le décor ne traverse pas. Un pixel compte s'il est « sol » sur l'une ou
l'autre image : un sol qui apparaît ou disparaît (défilement), ou la flèche
qui se déplace sur le sol, donnent un grand écart ; le décor, jamais.
"""
from __future__ import annotations

import cv2
import numpy as np

from app.core.layout import MINIMAP
from app.vision.templates import roi_at_ref, to_gray

SAMPLE_S = 0.25
DEFAULT_THRESHOLD = 3.0     # écart moyen de gris (0–255) sur le sol, entre deux échantillons.
FLOOR_MAX_V = 40            # case explorée : noir opaque (V 15–25 ; décor vu à travers ≥ 54)
# Mesuré sur les enregistrements du 12 et du 14/12 : immobile 0–1 (jusqu'à 3,9
# en JPEG, les captures du bot ne sont pas compressées) ; en marche ≥ 9 ;
# torche et décor derrière la carte : 0 (ils ne touchent pas le sol).


Sample = tuple[np.ndarray, np.ndarray]      # (gris int16, masque du sol)


def map_sample(frame: np.ndarray) -> Sample:
    roi = roi_at_ref(frame, MINIMAP)
    gray = to_gray(roi).astype(np.int16)
    floor = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)[..., 2] < FLOOR_MAX_V
    return gray, floor


def map_diff(a: Sample, b: Sample) -> float:
    """Écart moyen de gris sur les pixels « sol » de l'une ou l'autre image.
    Aucun sol visible (carte en fondu) : 0, rien ne prouve un mouvement."""
    (ga, fa), (gb, fb) = a, b
    floor = fa | fb
    if not floor.any():
        return 0.0
    return float(np.abs(ga - gb)[floor].mean())


class MotionDetector:
    def __init__(self, threshold: float = DEFAULT_THRESHOLD):
        self.threshold = threshold
        self.prev: Sample | None = None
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
        small = map_sample(frame)
        if self.prev is not None:
            self.last_diff = map_diff(self.prev, small)
            self.max_diff_window = max(self.max_diff_window, self.last_diff)
            if self.last_diff > self.threshold:
                self.last_motion = now
        self.prev, self.prev_t = small, now

    def idle_for(self, now: float) -> float:
        return now - self.last_motion

    def take_max_diff(self) -> float:
        v, self.max_diff_window = self.max_diff_window, 0.0
        return v
