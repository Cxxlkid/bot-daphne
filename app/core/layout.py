"""Coordonnées indépendantes de la résolution.

Chaque élément d'interface est décrit dans une résolution de référence
1920×1080, par rapport à une ANCRE (coin ou centre de l'écran), comme le fait
l'interface Unity du jeu. Pour une fenêtre de taille réelle W×H :
    échelle = H / 1080
    point réel = ancre(W, H) + décalage_référence × échelle
Ça tient en 16:9 (1080p, 1440p, 4K…) et reste correct en 16:10 ou 21:9 pour
les éléments ancrés aux bords.
"""
from __future__ import annotations

from dataclasses import dataclass

REF_W, REF_H = 1920, 1080

_ANCHORS = {
    "top_left": (0.0, 0.0),
    "top_center": (0.5, 0.0),
    "top_right": (1.0, 0.0),
    "center_left": (0.0, 0.5),
    "center": (0.5, 0.5),
    "center_right": (1.0, 0.5),
    "bottom_left": (0.0, 1.0),
    "bottom_center": (0.5, 1.0),
    "bottom_right": (1.0, 1.0),
}


@dataclass(frozen=True)
class Box:
    """Zone décrite en pixels 1920×1080, relative à l'ancre.
    x, y = coin haut-gauche de la zone par rapport au point d'ancrage."""
    anchor: str
    x: float
    y: float
    w: float
    h: float

    def to_px(self, width: int, height: int) -> tuple[int, int, int, int]:
        """Renvoie (left, top, right, bottom) en pixels de la zone de jeu."""
        ax, ay = _ANCHORS[self.anchor]
        s = height / REF_H
        left = ax * width + self.x * s
        top = ay * height + self.y * s
        l, t = int(round(left)), int(round(top))
        r, b = int(round(left + self.w * s)), int(round(top + self.h * s))
        return max(0, l), max(0, t), min(width, r), min(height, b)

    def center_px(self, width: int, height: int) -> tuple[int, int]:
        l, t, r, b = self.to_px(width, height)
        return (l + r) // 2, (t + b) // 2


def scale(height: int) -> float:
    return height / REF_H


# --------------------------------------------------------------------------
# Éléments mesurés (référence 1920×1080).
# Mesures faites sur docs/reference-screens/09 (2000×1125, facteur 0.96).

# Jauge du mini-jeu de désamorçage : barre rouge seule (zones + curseur).
DISARM_BAR = Box("top_center", -286, 36, 572, 50)
# Bande plus large : barre + mèche + compteur d'essais (pour les enregistrements).
DISARM_PANEL = Box("top_center", -310, 20, 620, 150)
# Bouton rond « Disarm » (main), centre ~132 px sous le centre de l'écran,
# rayon ~90 px. On ne vise que le cœur du bouton.
DISARM_BUTTON = Box("center", -45, 87, 90, 90)
# Bouton « × » (annuler). Le bot ne l'utilise JAMAIS en production : sur un
# coffre lâché par un ennemi, il ferait disparaître le coffre.
DISARM_CANCEL = Box("center", -248, 193, 60, 60)

# --------------------------------------------------------------------------
# Boutons cliqués par la machine à états (référence 1080p, centre de l'écran).
# Mesurés sur les captures de référence et vérifiés avec les clics enregistrés
# des séances du 12/12 (tools/check_layout.py dessine tout sur des captures).

# Exploration : icônes sous la minimap (mêmes zones que les modèles).
ICON_CHEST = Box("top_right", -61, 225, 36, 36)
ICON_EXIT = Box("top_right", -61, 177, 36, 36)

# Sélection du donjon : boutons d'étage, du haut vers le bas (B1F, B2F…).
FLOOR_BUTTONS = [
    Box("center", 39, -24, 200, 40),    # 1er bouton (B1F)
    Box("center", 39, 36, 200, 40),     # 2e bouton (B2F)
]

# Défaite : bouton « Rise again » (mesuré sur docs/reference-screens/23).
# « Accept death » (juste en dessous) n'a volontairement AUCUNE position ici :
# le bot ne doit jamais le cliquer. La flamme verte « + » en bas à droite non plus.
DEFEAT_RISE = Box("center", -120, -46, 240, 34)
# Bande des flammes au-dessus du menu (3 flammes jaune-vert quand tout est rechargé).
DEFEAT_FLAMES = Box("top_center", -200, 15, 400, 90)

# Combat : boutons Spd et Auto (mêmes zones que la lecture de leur couleur).
BATTLE_SPD = Box("center", -295, 155, 40, 48)
BATTLE_AUTO = Box("center", 250, 155, 44, 48)

# Coffre : boutons « Open » et « Do nothing ». « Do nothing » ne sert que
# pour finir un tour sans ouvreur disponible (cœur trop bas).
CHEST_OPEN = Box("center", -60, 297, 120, 30)
CHEST_NOTHING = Box("center", -65, 368, 130, 30)

# « Who will open it? » : cartes des persos, grille 3×2 numérotée
#  1 | 2 | 3
#  4 | 5 | 6
_SLOT_X = (-173, 2, 177)
_SLOT_Y = (246, 369)
OPENER_SLOTS = {
    1 + col + 3 * row: Box("center", _SLOT_X[col] - 40, _SLOT_Y[row] - 25, 80, 50)
    for row in range(2) for col in range(3)
}

# Cœur (fortitude) : nombre jaune en haut à droite de chaque carte, aligné à
# droite (« 100 », « 99 »…). La zone exclut le cœur blanc et le losange orange.
HEART_NUMBERS = {
    1 + col + 3 * row: Box("center", _SLOT_X[col] + 28, _SLOT_Y[row] - 55, 54, 21)
    for row in range(2) for col in range(3)
}

# « Who will open it? » : bouton « × Close » sous les cartes. Sert uniquement
# quand aucun ouvreur n'a assez de cœur (un coffre au sol reste sur la carte).
WHO_CLOSE = Box("center", -40, 456, 90, 32)

# Récompense : n'importe où dans le panneau fait avancer ; on vise le bas du
# panneau, loin de l'image de l'objet.
REWARD_PANEL = Box("center", -40, 100, 80, 40)

# Minimap (au-dessus des 4 icônes), centrée sur le groupe : elle défile quand
# on avance et tourne quand on pivote. Sert à détecter l'immobilité.
MINIMAP = Box("top_right", -168, 18, 146, 148)
