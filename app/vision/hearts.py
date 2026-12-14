"""Lecture du cœur (fortitude) des persos sur l'écran « Who will open it? ».

Le nombre est écrit en jaune en haut à droite de chaque carte (« 100 », « 74 »).
Méthode :
1. découper la zone du nombre (layout.HEART_NUMBERS), ramenée à l'échelle 1080p ;
2. garder ce qui est jaune : (R + G) / 2 − B. Le cœur blanc et le fond brun
   disparaissent ;
3. le nombre est aligné à droite, en chiffres de largeur fixe : on regarde
   3 cases fixes (unités, dizaines, centaines) ;
4. reconnaître le chiffre de chaque case par comparaison avec des modèles
   (assets/templates/digits/0.png … 9.png, faits par tools/make_digit_templates.py).

Un chiffre qui ressemble mal à tous les modèles (le « 2 », qui n'a pas encore
de modèle, ou une image un peu différente) garde le modèle le plus proche ; la
lecture est marquée `uncertain` pour qu'on enregistre l'image et enrichisse
les modèles (tools/make_digit_templates.py).
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from app.core import layout as L

DIGIT_DIR = Path(__file__).resolve().parents[2] / "assets" / "templates" / "digits"

# Le nombre est aligné à droite, chiffres de largeur fixe (~10 px en 1080p).
# Cases dans la zone découpée (54×21 px de référence), de droite à gauche :
# unités, dizaines, centaines (toujours « 1 » ou vide).
CELL_W, CELL_H = 10, 15
CELL_X = (40, 30, 20)        # bord gauche nominal des cases unités, dizaines, centaines
CELL_Y = 3                   # bord haut nominal des chiffres
SLIDE_X, SLIDE_Y = 2, 1      # recherche autour de la position nominale
MIN_SCORE = 0.72             # en dessous : chiffre douteux, écran enregistré (la carte
                             # sélectionnée, plus claire, descend à 0,75 ; l'animation est écartée par la stabilité)
INK_MIN = 10.0               # jaune moyen d'une case (au-dessus du fond) pour qu'elle contienne un chiffre


@dataclass(frozen=True)
class HeartReading:
    value: int | None        # None : pas de nombre lisible
    uncertain: bool = False  # un chiffre a été deviné (modèle manquant ou score faible)
    score: float = 0.0       # plus mauvais score de chiffre


def yellowness(bgr: np.ndarray) -> np.ndarray:
    c = bgr.astype(np.int16)
    return np.clip((c[..., 2] + c[..., 1]) // 2 - c[..., 0], 0, 255).astype(np.uint8)


def number_crop(frame: np.ndarray, slot: int) -> np.ndarray:
    """Zone du nombre de la carte `slot`, ramenée à l'échelle 1080p (BGR)."""
    h, w = frame.shape[:2]
    box = L.HEART_NUMBERS[slot]
    l, t, r, b = box.to_px(w, h)
    crop = frame[t:b, l:r]
    size = (int(round(box.w)), int(round(box.h)))
    if crop.shape[1] != size[0] or crop.shape[0] != size[1]:
        crop = cv2.resize(crop, size, interpolation=cv2.INTER_AREA)
    return crop


def background(y: np.ndarray) -> float:
    """Niveau de jaune du fond de la carte (médiane de la zone)."""
    return float(np.percentile(y, 30))


def cell_patch(y: np.ndarray, cell: int, dx: int = 0, dy: int = 0) -> np.ndarray:
    x0, y0 = CELL_X[cell] + dx, CELL_Y + dy
    return y[max(0, y0):y0 + CELL_H, max(0, x0):x0 + CELL_W]


def cell_has_ink(y: np.ndarray, cell: int) -> bool:
    return float(cell_patch(y, cell).mean()) - background(y) >= INK_MIN


@lru_cache(maxsize=1)
def load_digits() -> dict[str, np.ndarray]:
    """Modèles par nom : « 0 » … « 9 », plus des variantes dont le nom
    commence par le chiffre (« 1u » : le 1 des unités et dizaines, placé
    autrement que le 1 de « 100 », 14/12 : 81 était lu 83)."""
    out = {}
    for p in sorted(DIGIT_DIR.glob("*.png")):
        if p.stem[:1].isdigit():
            out[p.stem] = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
    return out


def _ncc(a: np.ndarray, b: np.ndarray) -> float:
    a = a.astype(np.float32).ravel()
    b = b.astype(np.float32).ravel()
    a -= a.mean()
    b -= b.mean()
    n = float(np.linalg.norm(a) * np.linalg.norm(b))
    return float(a @ b) / n if n > 0 else 0.0


def _best(y: np.ndarray, cell: int, templates: dict[str, np.ndarray]) -> tuple[str, float]:
    best, best_s = "?", -1.0
    for dy in range(-SLIDE_Y, SLIDE_Y + 1):
        for dx in range(-SLIDE_X, SLIDE_X + 1):
            p = cell_patch(y, cell, dx, dy)
            if p.shape != (CELL_H, CELL_W):
                continue
            for d, t in templates.items():
                sc = _ncc(p, t)
                if sc > best_s:
                    best, best_s = d, sc
    return best, best_s


def read_number(crop: np.ndarray, templates: dict[str, np.ndarray] | None = None) -> HeartReading:
    templates = load_digits() if templates is None else templates
    if not templates:
        return HeartReading(None)
    y = yellowness(crop)
    if not cell_has_ink(y, 0):
        return HeartReading(None)
    text, worst, uncertain = "", 1.0, False
    for cell in range(3):
        if cell > 0 and not cell_has_ink(y, cell):
            break
        d, sc = _best(y, cell, templates if cell < 2 else {k: v for k, v in templates.items() if k == "1"} or templates)
        d = d[:1]                    # variante « 1u » → « 1 »
        if sc < MIN_SCORE:
            # Douteux : on garde le chiffre le plus ressemblant (remplacer par
            # le chiffre sans modèle a transformé un 9 en 2 le 12/12), et
            # l'écran est enregistré pour enrichir les modèles.
            uncertain = True
        worst = min(worst, sc)
        text = d + text
    if "?" in text:
        return HeartReading(None, True, worst)
    value = int(text)
    if value > 100 or (len(text) > 1 and text[0] == "0"):
        return HeartReading(None, True, worst)
    return HeartReading(value, uncertain, worst)


def read_hearts(frame: np.ndarray, slots) -> dict[int, HeartReading]:
    return {s: read_number(number_crop(frame, s)) for s in slots}
