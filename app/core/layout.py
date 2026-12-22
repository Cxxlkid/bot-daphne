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
# des séances du 12/12 (tools/check_layout.py, retiré le 15/12 : historique git).

# Exploration : icônes sous la minimap (mêmes zones que les modèles).
ICON_CHEST = Box("top_right", -61, 225, 36, 36)
ICON_EXIT = Box("top_right", -61, 177, 36, 36)

# Sélection du donjon : boutons d'étage, du haut vers le bas (B1F, B2F…).
FLOOR_BUTTONS = [
    Box("center", 39, -24, 200, 40),    # 1er bouton (B1F)
    Box("center", 39, 36, 200, 40),     # 2e bouton (B2F)
]

# Profils de farm (14/12, Ghost Castle of the Northcleft) : bouton « Zone 3
# -Keep 2F- » du Dungeon Select (4e des 6 boutons, mesuré sur l'enregistrement).
GHOST_ZONE3 = Box("center", -5, -82, 280, 38)

# Vidage des inventaires (enregistrement du 14/12, 20261214_165440) :
# fiche d'un perso → onglet Inventory → bouton « Item List » → onglets des
# persos en bas de la fenêtre (cachés tant qu'un objet est sélectionné) → Close.
INVENTORY_TAB = Box("center", 190, 455, 76, 40)
ITEM_LIST_BUTTON = Box("center", -50, 358, 100, 30)
ITEM_LIST_CLOSE = Box("center", -50, 434, 80, 26)
SHEET_CLOSE = Box("center", -282, 445, 44, 50)
ITEM_TABS = {
    1 + col + 3 * row: Box("center", -130 + 140 * col, 317 + 45 * row, 120, 30)
    for row in range(2) for col in range(3)
}

# Grande carte : zone où l'on cherche les icônes (escalier) et « Auto-Move ».
MAP_AREA = Box("center", -500, -420, 1000, 760)
# Alabaster B1F : deux escaliers identiques sur la carte, tous deux vers B2F.
# Le profil B1F → B2F prend celui de GAUCHE (zone close de B2F, décision du
# 15/12) : on ne cherche que dans la moitié gauche (la carte ne bouge qu'à peine
# en largeur, ±22 px ; gauche vers x = -344, droite vers x = +378).
STAIRS_B1F_AREA = Box("center", -500, -420, 400, 760)
# Faire glisser la grande carte (B1F plus haute que l'écran) : on appuie ici…
MAP_DRAG_LOW = Box("center", -40, 230, 20, 20)
MAP_DRAG_HIGH = Box("center", -40, -230, 20, 20)   # … et on relâche là (ou l'inverse)
# Menu du cristal de téléportation : colonne où l'on cherche « Return ».
CRYSTAL_MENU = Box("center", -110, -260, 220, 620)
# Choix de la bénédiction du jour : « Blessing of … » centré, plus large que « Return ».
BLESSING_MENU = Box("center", -220, -260, 440, 620)

# Défaite : bouton « Rise again » (mesuré sur docs/reference-screens/23).
# « Accept death » (juste en dessous) n'a volontairement AUCUNE position ici :
# le bot ne doit jamais le cliquer. La flamme verte « + » en bas à droite non plus.
NETWORK_RETRY = Box("center", -45, 48, 90, 36)     # « Retry », erreur réseau du jeu
DEFEAT_RISE = Box("center", -120, -46, 240, 34)
# Bande des flammes au-dessus du menu (3 flammes jaune-vert quand tout est rechargé).
DEFEAT_FLAMES = Box("top_center", -200, 15, 400, 90)

# Barre des persos en bas de l'écran (exploration et combat, même place) :
# cartes 3×2 numérotées comme « Who will open it? » (1 2 3 / 4 5 6).
# Mesuré le 13/12 sur une capture de combat 2560×1440 (kawarimono empoisonné).
_HUD_X = (-200, -6, 188)     # centre horizontal de chaque colonne (pas de 194 px)
_HUD_Y = (-195, -74)         # centre vertical de chaque rangée (pas de 121 px)
HUD_CARDS = {
    1 + col + 3 * row: Box("bottom_center", _HUD_X[col] - 85, _HUD_Y[row] - 50, 170, 100)
    for row in range(2) for col in range(3)
}
# Icône d'altération (poison : bulles violettes), en haut à droite de la carte :
# à la place du cœur (NoalshaDesu, 12/12 : icône + « 83 ») ou du nombre
# (kawarimono, 13/12 : icône seule). La zone couvre donc cœur + nombre. Elle
# s'arrête 16 px avant l'icône de classe de la carte voisine (violette chez Kyara-Meru).
STATUS_ICONS = {
    1 + col + 3 * row: Box("bottom_center", 30 + 194 * (col - 1), -242 + 121 * row, 60, 30)
    for row in range(2) for col in range(3)
}

# Fiche d'un perso (clic sur sa carte en bas) : onglet « Spells », et zone où
# chercher un sort (liste + Favoris). Mesuré sur la séance du 12/12 (n° 97/99).
SHEET_SPELLS_TAB = Box("center", -10, 462, 76, 30)
SPELL_SEARCH = Box("center", -300, -395, 600, 790)
SPELL_SCROLL_AT = Box("center", -20, -150, 40, 40)   # souris posée ici pour la molette
# Fenêtre de cible du sort : cartes des 6 persos (même grille 1 2 3 / 4 5 6)
# et icône d'altération de chacune (mesuré sur docs/reference-screens/25).
_POP_X = (-180, 2, 187)
_POP_Y = (260, 390)
SPELL_TARGETS = {
    1 + col + 3 * row: Box("center", _POP_X[col] - 50, _POP_Y[row] - 20, 100, 40)
    for row in range(2) for col in range(3)
}
# Pétrification : zone élargie autour du cœur où apparaît l'icône de pierre
# (à gauche du cœur, un peu plus haut que la zone du poison).
STONE_ZONES = {
    1 + col + 3 * row: Box("bottom_center", 18 + 194 * (col - 1), -250 + 121 * row, 72, 40)
    for row in range(2) for col in range(3)
}
SPELL_TARGET_ICONS = {
    1 + col + 3 * row: Box("center", _POP_X[col] + 35, _POP_Y[row] - 44, 60, 30)
    for row in range(2) for col in range(3)
}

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
