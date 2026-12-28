"""Modèles d'éléments d'interface (images découpées en 1920×1080) et recherche.

Chaque modèle est une petite image en niveaux de gris, prise à un endroit
connu de l'écran de référence. On la cherche dans une fenêtre un peu plus
large autour de cet endroit (marge `slack`), après avoir ramené la zone
capturée à l'échelle de référence : ça marche donc à toute résolution 16:9.

Le score est la corrélation normalisée (TM_CCOEFF_NORMED) : 1 = identique,
~0 = rien à voir. Insensible aux variations de luminosité globales.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np

from app.core.layout import REF_H, Box
from app.paths import TEMPLATES

TEMPLATE_DIR = TEMPLATES


@dataclass(frozen=True)
class Template:
    name: str
    box: Box               # position du modèle dans l'écran de référence
    threshold: float = 0.7
    slack: int = 12        # marge de recherche autour (px de référence)
    # « tophat » : ne garder que les traits clairs plus fins que 9 px (texte,
    # contour), pour un bouton semi-transparent dont le fond change.
    prep: str = ""

    def search_box(self) -> Box:
        b = self.box
        return Box(b.anchor, b.x - self.slack, b.y - self.slack,
                   b.w + 2 * self.slack, b.h + 2 * self.slack)


@lru_cache(maxsize=None)
def load_image(name: str) -> np.ndarray:
    path = TEMPLATE_DIR / f"{name}.png"
    img = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise FileNotFoundError(f"Modèle manquant : {path} (lancer tools/make_templates.py)")
    return img


def to_gray(bgr: np.ndarray) -> np.ndarray:
    return bgr if bgr.ndim == 2 else cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)


def roi_at_ref(frame: np.ndarray, box: Box) -> np.ndarray:
    """Découpe `box` dans l'image et la ramène à l'échelle 1080p."""
    h, w = frame.shape[:2]
    l, t, r, b = box.to_px(w, h)
    roi = frame[t:b, l:r]
    if h != REF_H and roi.size:
        f = REF_H / h
        roi = cv2.resize(roi, (max(1, round((r - l) * f)), max(1, round((b - t) * f))),
                         interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR)
    return roi


def match(frame: np.ndarray, tpl: Template) -> tuple[float, tuple[int, int]]:
    """(score, décalage dx, dy en px de référence par rapport à la position prévue)."""
    roi = _prep(to_gray(roi_at_ref(frame, tpl.search_box())), tpl.prep)
    img = _prep(load_image(tpl.name), tpl.prep)
    if roi.shape[0] < img.shape[0] or roi.shape[1] < img.shape[1]:
        return 0.0, (0, 0)
    res = cv2.matchTemplate(roi, img, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    if not np.isfinite(score):
        score = 0.0
    return float(score), (loc[0] - tpl.slack, loc[1] - tpl.slack)


def present(frame: np.ndarray, tpl: Template) -> bool:
    return match(frame, tpl)[0] >= tpl.threshold


_TOPHAT = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))


def _prep(img: np.ndarray, how: str) -> np.ndarray:
    if how == "tophat":
        return cv2.morphologyEx(img, cv2.MORPH_TOPHAT, _TOPHAT)
    return img


def find(frame: np.ndarray, name: str, region: Box) -> tuple[float, Box | None]:
    """Cherche le modèle `name` n'importe où dans `region` (élément à position
    variable). Renvoie (score, zone trouvée en coordonnées de référence, dans
    l'ancre de `region`), la zone valant None sous le seuil du modèle."""
    how = T[name].prep
    roi = _prep(to_gray(roi_at_ref(frame, region)), how)
    img = _prep(load_image(name), how)
    if roi.shape[0] < img.shape[0] or roi.shape[1] < img.shape[1]:
        return 0.0, None
    res = cv2.matchTemplate(roi, img, cv2.TM_CCOEFF_NORMED)
    res = np.nan_to_num(res, nan=0.0, posinf=0.0, neginf=0.0)
    _, score, _, (x, y) = cv2.minMaxLoc(res)
    if score < T[name].threshold:
        return float(score), None
    h, w = img.shape
    return float(score), Box(region.anchor, region.x + x, region.y + y, w, h)


# --------------------------------------------------------------------------
# Catalogue. Positions mesurées sur les enregistrements 1080p (voir
# tools/make_templates.py pour l'écran source de chaque modèle).

T = {
    # Panneau des 4 icônes sous la minicarte (exploration).
    "icon_auto_path": Template("icon_auto_path", Box("top_right", -112, 177, 36, 36)),
    "icon_exit":      Template("icon_exit",      Box("top_right", -61, 177, 36, 36)),
    "icon_check":     Template("icon_check",     Box("top_right", -112, 225, 36, 36)),
    "icon_chest":     Template("icon_chest",     Box("top_right", -61, 225, 36, 36)),
    # Combat : icône Spd (même forme allumée ou éteinte, seule la couleur change).
    "battle_spd":     Template("battle_spd",     Box("center", -295, 155, 40, 48), 0.6),
    "battle_auto":    Template("battle_auto",    Box("center", 250, 155, 44, 48), 0.6),
    # Coffre : menu Open / Do nothing.
    "chest_open":     Template("chest_open",     Box("center", -40, 297, 80, 30)),
    "chest_nothing":  Template("chest_nothing",  Box("center", -65, 367, 130, 30)),
    # Coffre : « Who will open it? » + bouton Close.
    "who_title":      Template("who_title",      Box("center", -110, 93, 220, 34)),
    "who_close":      Template("who_close",      Box("center", -40, 456, 90, 32)),
    # Récompense : « You received » + petit bouton AUTO.
    "reward_text":    Template("reward_text",    Box("center", -232, 326, 140, 28), 0.65),
    "reward_auto":    Template("reward_auto",    Box("center", -272, 451, 80, 32), 0.65),
    # Bandeau « No treasure chests can be found. » : à moitié transparent, il
    # apparaît en fondu. En gris, un décor clair (glace de B1F) fait baisser le
    # score ; en « tophat » il reste haut (sans message : 0,44 au plus).
    "no_treasure":    Template("no_treasure",    Box("center", -175, 8, 350, 32), 0.6, prep="tophat"),
    # Sélection du donjon : sous-titre « Dungeon Select ».
    "dungeon_select": Template("dungeon_select", Box("top_center", -78, 100, 156, 26)),
    # Grande carte (ouverte par un clic sur la minimap) : « × Close » et
    # « ▲ Floors ▼ » en bas. Le bot ne l'utilise pas : il la ferme.
    "map_close":      Template("map_close",      Box("center", -60, 482, 90, 26)),
    "map_floors":     Template("map_floors",     Box("center", -186, 352, 128, 30)),
    # Erreur réseau du jeu : message et bouton « Retry » (les deux à la fois).
    "network_error":  Template("network_error",  Box("center", -225, -66, 450, 28)),
    "network_retry":  Template("network_retry",  Box("center", -35, 50, 70, 32)),
    # Défaite : menu « Rise again » / « Accept death » (les deux à la fois).
    "defeat_rise":    Template("defeat_rise",    Box("center", -80, -44, 160, 30)),
    "defeat_accept":  Template("defeat_accept",  Box("center", -85, 32, 170, 30)),
    # Fenêtre de cible d'un sort (Latumofis…) : « (MP Cost » et « × Close ».
    "spell_cost":     Template("spell_cost",     Box("center", -58, 166, 88, 24)),
    "spell_close":    Template("spell_close",    Box("center", -52, 474, 100, 32)),
    # Fiche d'un perso (clic sur sa carte) : onglet « Skills » de la barre du bas
    # (même aspect quel que soit l'onglet ouvert) et titre « Spell List ».
    "sheet_skills":   Template("sheet_skills",   Box("center", -98, 463, 52, 26)),
    "spell_list":     Template("spell_list",     Box("center", -52, -423, 104, 26)),
    # Mot « LATUMOFIS » d'un bouton de sort : cherché dans toute la liste
    # (position variable), voir vision/spells.py.
    "latumofis":      Template("latumofis",      Box("center", -240, -158, 112, 22)),
    # Résurrection d'un compagnon (vue large et gros plan) : bouton rond « ⊗ »
    # en bas à droite. Le bot ne le clique JAMAIS (le perso resterait mort).
    "revive_close":   Template("revive_close",   Box("bottom_right", -85, -97, 44, 44)),
    # --- Profils de farm (G5, enregistrements du 14/12) ---
    # Titre du donjon sur l'écran « Dungeon Select » (pour vérifier qu'on est
    # bien sur le donjon du profil choisi).
    "dungeon_ghost":     Template("dungeon_ghost",     Box("top_center", -160, 58, 320, 32)),
    "dungeon_alabaster": Template("dungeon_alabaster", Box("top_center", -160, 50, 320, 38)),
    # Titre de la grande carte : l'étage où l'on est. Pour Alabaster, seule la
    # fin du titre (« Den B1F » / « Den B2F ») distingue les deux étages.
    "map_zone3":         Template("map_zone3",         Box("top_center", -130, 45, 260, 32)),
    "map_zone4":         Template("map_zone4",         Box("top_center", -190, 45, 380, 32)),
    "map_alabaster_b1f": Template("map_alabaster_b1f", Box("top_center", 40, 45, 140, 32)),
    "map_alabaster_b2f": Template("map_alabaster_b2f", Box("top_center", 40, 45, 140, 32)),
    # Grande carte : icône d'escalier (position variable, cherchée dans toute la
    # carte) et bouton « Auto-Move » qui apparaît sous la case cliquée.
    "stairs_zone3":      Template("stairs_zone3",      Box("center", -16, -398, 33, 33)),
    # Alabaster B1F : icône d'escalier (carré blanc à marche noire). La carte en
    # a deux identiques, toutes deux vers B2F ; le profil B1F → B2F prend celle
    # de gauche, vers une zone close de B2F (voir STAIRS_B1F_AREA).
    # Modèle pris sur celle de gauche, non sélectionnée (la sélection ajoute un cadre).
    "stairs_b1f":        Template("stairs_b1f",        Box("center", -344, -117, 38, 38), 0.8),
    # « Auto-Move » est semi-transparent : en gris brut il tombait à 0,42–0,62
    # sur la roche de B1F (essai du 15/12). Comparé en « tophat » (texte et
    # contour seuls) : bouton 0,65–0,98, cartes sans le bouton ≤ 0,39.
    "auto_move":         Template("auto_move",         Box("center", -62, -318, 126, 26), 0.55, prep="tophat"),
    # Menu du cristal de téléportation : mot « Return » (sa hauteur dépend du
    # nombre de zones), cherché dans la colonne du menu.
    "crystal_return":    Template("crystal_return",    Box("center", -34, 151, 66, 22)),
    # Bénédiction du jour (après le reset de 16 h / 17 h, au cristal) : début
    # « Blessing of » d'un bouton (le nom change chaque jour), cherché dans le menu.
    "blessing_of":       Template("blessing_of",       Box("center", -104, 117, 112, 24)),
    # Vidage des inventaires (Ghost Castle) : fiche d'un perso onglet
    # Inventory (titre « Inventory »), fenêtre « Item List », icône « (i) » au
    # bout de chaque ligne d'objet, bouton « Put in Storage ».
    # Pétrification (Alabaster B2F, 14/12) : sort REINIKUS dans la liste des
    # sorts, et icône de pierre grise à côté du cœur d'un perso pétrifié.
    "reinikus":          Template("reinikus",          Box("center", 48, -8, 88, 22)),
    "stone_icon":        Template("stone_icon",        Box("center", -155, 415, 23, 22), 0.9),
    # Message « The route to the destination cannot be found. » (capture du 14/12,
    # Zone 4 : coffres restants inaccessibles), au centre de l'exploration.
    "route_not_found":   Template("route_not_found",   Box("center", -230, 16, 460, 32), 0.6, prep="tophat"),
    "inv_title":         Template("inv_title",         Box("top_center", -52, 124, 104, 28)),
    "item_list_title":   Template("item_list_title",   Box("top_center", -50, 72, 100, 28)),
    "item_info":         Template("item_info",         Box("center", 231, -95, 24, 24), 0.75),
    "put_in_storage":    Template("put_in_storage",    Box("center", -62, 368, 124, 28)),
}
