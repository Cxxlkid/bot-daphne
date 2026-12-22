"""Reconnaissance de l'écran courant du jeu.

`classify(frame)` renvoie l'écran reconnu et quelques détails utiles au bot
(Spd/Auto allumés en combat, position des icônes…). Les tests sont rangés par
priorité : un écran qui se superpose à un autre (menu du coffre sur
l'exploration, bandeau « No treasure » sur la carte) passe avant.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import cv2
import numpy as np

from app.core.layout import (BLESSING_MENU, CRYSTAL_MENU, STAIRS_B1F_AREA, DEFEAT_FLAMES, DISARM_BAR, MAP_AREA,
                              SPELL_TARGET_ICONS, Box)
from app.vision.disarm_gauge import read_gauge
from app.vision.inventory import PUT_REGION, ItemRow, read_rows
from app.vision.spells import find_spell
from app.vision.status import poisoned_slots, red_tint_gain, stoned_slots, stoned_targets
from app.vision.templates import T, find, match, roi_at_ref


class Screen(str, Enum):
    LOADING = "chargement"
    DUNGEON_SELECT = "selection_donjon"
    EXPLORATION = "exploration"
    NO_TREASURE = "plus_de_coffre"
    BATTLE = "combat"
    CHEST_PROMPT = "coffre_open"
    WHO_OPENS = "coffre_qui_ouvre"
    DISARM = "desamorcage"
    REWARD = "recompense"
    MAP = "grande_carte"
    DEFEAT = "defaite"
    REVIVE = "resurrection"
    CHAR_SHEET = "fiche_perso"
    SPELL_LIST = "liste_sorts"
    SPELL_TARGET = "sort_cible"
    CRYSTAL = "cristal"
    BLESSING = "benediction"
    INVENTORY = "inventaire"
    ITEM_LIST = "liste_objets"
    NETWORK_ERROR = "erreur_reseau"
    UNKNOWN = "inconnu"


# Zones colorées des boutons de combat (orange = activé).
SPD_BOX = Box("center", -295, 155, 40, 48)
AUTO_BOX = Box("center", 250, 155, 44, 48)


@dataclass
class ScreenState:
    screen: Screen
    scores: dict[str, float] = field(default_factory=dict)
    spd_on: bool | None = None
    auto_on: bool | None = None
    flames: int | None = None        # défaite : flammes allumées
    poisoned: tuple[int, ...] = ()   # exploration / fenêtre du sort : cases empoisonnées
    stoned: tuple[int, ...] = ()     # exploration / fenêtre du sort : cases pétrifiées
    route_error: bool = False        # exploration : « The route … cannot be found. »
    spell_box: Box | None = None     # liste des sorts : LATUMOFIS trouvé ici
    reinikus_box: Box | None = None  # liste des sorts : REINIKUS trouvé ici
    dungeon: str | None = None       # Dungeon Select : modèle du titre reconnu (dungeon_…)
    map_title: str | None = None     # grande carte : modèle du titre reconnu (map_…)
    map_targets: dict[str, Box] = field(default_factory=dict)   # carte : icônes trouvées
    button: Box | None = None        # cristal : « Return » ; Item List : « Put in Storage »
    items: tuple[ItemRow, ...] = ()  # Item List : lignes d'objets visibles

    def __str__(self) -> str:
        extra = ""
        if self.screen == Screen.BATTLE:
            extra = f" (Spd {'ON' if self.spd_on else 'off'}, Auto {'ON' if self.auto_on else 'off'})"
        elif self.screen == Screen.DEFEAT:
            extra = f" ({self.flames} flamme(s))"
        elif self.screen == Screen.SPELL_LIST:
            extra = (" (LATUMOFIS visible)" if self.spell_box else "") + \
                (" (REINIKUS visible)" if self.reinikus_box else "")
        elif self.screen == Screen.MAP:
            extra = f" ({self.map_title or 'étage ?'}"
            extra += (", " + ", ".join(sorted(self.map_targets)) if self.map_targets else "") + ")"
        elif self.screen == Screen.ITEM_LIST:
            free = [r for r in self.items if not r.equipped]
            extra = (f" ({len(free)} non équipé(s), {sum(r.selected for r in free)} sélectionné(s)"
                     f"{', Put in Storage' if self.button else ''})")
        elif self.screen == Screen.DUNGEON_SELECT and self.dungeon:
            extra = f" ({self.dungeon})"
        if self.poisoned:
            extra += f" (poison : {', '.join(map(str, self.poisoned))})"
        if self.stoned:
            extra += f" (pierre : {', '.join(map(str, self.stoned))})"
        if self.route_error:
            extra += " (route introuvable)"
        return f"{self.screen.value}{extra}"


def orange_ratio(frame: np.ndarray, box: Box) -> float:
    roi = roi_at_ref(frame, box)
    if not roi.size:
        return 0.0
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    # Luminosité > 110 : sur un écran rouge, « Auto » actif s'assombrit (essai du
    # 22/12 : 0,084 avec 150, pour un seuil de 0,08) et le bot l'éteignait en
    # recliquant. Avec 110 : 0,37 ; un bouton éteint reste à 0.
    m = (hsv[..., 0] >= 8) & (hsv[..., 0] <= 30) & (hsv[..., 1] > 120) & (hsv[..., 2] > 110)
    return float(m.mean())


FLAME_MIN_AREA = 400   # px (référence 1080p) ; une flamme allumée en fait ~1 500


def count_flames(frame: np.ndarray) -> int:
    """Flammes allumées (jaune-vert vif) au-dessus du menu de défaite.
    On compte des taches plutôt que 3 cases fixes : ça reste juste si le jeu
    centre autrement les flammes quand il en manque. Une flamme éteinte n'a
    pas encore été vue : tout ce qui n'est pas jaune-vert vif compte comme
    éteint (le bot préfère alors s'arrêter, voir machine._on_defeat)."""
    roi = roi_at_ref(frame, DEFEAT_FLAMES)
    if not roi.size:
        return 0
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 0] >= 25) & (hsv[..., 0] <= 50) & (hsv[..., 1] > 120)
         & (hsv[..., 2] > 150)).astype(np.uint8)
    m = cv2.dilate(m, np.ones((9, 9), np.uint8))       # flamme + boule = une seule tache
    n, _, stats, _ = cv2.connectedComponentsWithStats(m)
    return int(sum(1 for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= FLAME_MIN_AREA))


DUNGEON_TITLES = ("dungeon_ghost", "dungeon_alabaster")
MAP_TITLES = ("map_zone3", "map_zone4", "map_alabaster_b1f", "map_alabaster_b2f")
MAP_ICONS = ("stairs_zone3", "stairs_b1f", "auto_move")
MAP_ICON_AREAS = {"stairs_b1f": STAIRS_B1F_AREA}     # par défaut : MAP_AREA


def _best(frame: np.ndarray, names: tuple[str, ...], sc: dict[str, float]) -> str | None:
    """Le modèle le mieux reconnu parmi `names` (au-dessus de son seuil), ou None."""
    best, best_score = None, 0.0
    for n in names:
        score = round(match(frame, T[n])[0], 3)
        sc[n] = score
        if score >= T[n].threshold and score > best_score:
            best, best_score = n, score
    return best


def classify(frame: np.ndarray) -> ScreenState:
    sc: dict[str, float] = {}

    def s(name: str) -> float:
        if name not in sc:
            sc[name] = round(match(frame, T[name])[0], 3)
        return sc[name]

    def ok(name: str) -> bool:
        return s(name) >= T[name].threshold

    small = cv2.resize(frame, (64, 36), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    sc["luminosite"] = round(float(gray.mean()), 1)
    if gray.mean() < 12 and gray.max() < 60:
        return ScreenState(Screen.LOADING, sc)

    # Par-dessus n'importe quel écran (l'exploration reste reconnaissable derrière).
    if ok("network_error") and ok("network_retry"):
        return ScreenState(Screen.NETWORK_ERROR, sc)

    h, w = frame.shape[:2]
    l, t, r, b = DISARM_BAR.to_px(w, h)
    g = read_gauge(frame[t:b, l:r])
    sc["jauge_rouge"] = round(g.red_ratio, 2)
    if g.active and not (ok("defeat_rise") and ok("defeat_accept")):
        return ScreenState(Screen.DISARM, sc)     # flammes ≠ jauge : le menu de défaite gagne

    if ok("revive_close"):
        return ScreenState(Screen.REVIVE, sc)
    if ok("defeat_rise") and ok("defeat_accept"):
        return ScreenState(Screen.DEFEAT, sc, flames=count_flames(frame))
    # Soin du poison : fenêtre du sort, puis fiche du perso (liste des sorts ou non).
    if ok("spell_cost") and ok("spell_close"):
        return ScreenState(Screen.SPELL_TARGET, sc,
                           poisoned=tuple(poisoned_slots(frame, SPELL_TARGET_ICONS)),
                           stoned=tuple(stoned_targets(frame)))
    if ok("item_list_title"):
        _, put = find(frame, "put_in_storage", PUT_REGION)
        return ScreenState(Screen.ITEM_LIST, sc, items=tuple(read_rows(frame)), button=put)
    if ok("sheet_skills"):
        if ok("inv_title"):
            return ScreenState(Screen.INVENTORY, sc)
        if ok("spell_list"):
            score, box = find_spell(frame)
            sc["latumofis"] = round(score, 3)
            score, rbox = find_spell(frame, "reinikus", level1_only=False)
            sc["reinikus"] = round(score, 3)
            return ScreenState(Screen.SPELL_LIST, sc, spell_box=box, reinikus_box=rbox)
        return ScreenState(Screen.CHAR_SHEET, sc)
    if ok("who_title") or ok("who_close") and s("who_title") > 0.5:
        return ScreenState(Screen.WHO_OPENS, sc)
    if ok("chest_open") and ok("chest_nothing"):
        return ScreenState(Screen.CHEST_PROMPT, sc)
    if ok("chest_nothing"):
        # « Do nothing » au même endroit que sous un coffre, sans « Open » : menu
        # du cristal de téléportation, si l'on y trouve « Return ».
        score, box = find(frame, "crystal_return", CRYSTAL_MENU)
        sc["crystal_return"] = round(score, 3)
        if box is not None:
            return ScreenState(Screen.CRYSTAL, sc, button=box)
        # Sans « Return » : choix de la bénédiction du jour (après le reset de
        # 16 h / 17 h, à chaque passage au cristal tant qu'on n'a pas choisi).
        # « Do nothing » est le bouton à cliquer.
        score, _ = find(frame, "blessing_of", BLESSING_MENU)
        sc["blessing_of"] = round(score, 3)
        if score >= T["blessing_of"].threshold:
            return ScreenState(Screen.BLESSING, sc, button=T["chest_nothing"].box)
    if ok("reward_text") or ok("reward_auto"):
        return ScreenState(Screen.REWARD, sc)
    # « Dungeon Select » sous le titre : le fond change d'un donjon à l'autre
    # (0,69 seulement sur la forêt du Ghost Castle), le titre du donjon suffit.
    dungeon = _best(frame, DUNGEON_TITLES, sc)
    if ok("dungeon_select") or dungeon:
        return ScreenState(Screen.DUNGEON_SELECT, sc, dungeon=dungeon)
    if ok("battle_spd") or ok("battle_auto"):
        return ScreenState(Screen.BATTLE, sc,
                           spd_on=orange_ratio(frame, SPD_BOX) > 0.08,
                           auto_on=orange_ratio(frame, AUTO_BOX) > 0.08)

    icons = sum(ok(n) for n in ("icon_auto_path", "icon_exit", "icon_check", "icon_chest"))
    sc["icones"] = icons
    if ok("no_treasure"):
        return ScreenState(Screen.NO_TREASURE, sc)
    if icons >= 3:
        # Teinte franche seulement : blanc assombri d'un quart à 24 % de PV (vraie
        # capture 52), contre 2 % au plus sur les écrans normaux un peu chauds.
        tint = red_tint_gain(frame)
        sc["ecran_rouge"] = float(tint is not None and tint[1][1] > 1.15)
        return ScreenState(Screen.EXPLORATION, sc, poisoned=tuple(poisoned_slots(frame)),
                           stoned=tuple(stoned_slots(frame)),
                           route_error=ok("route_not_found"))
    if ok("map_close") and ok("map_floors"):
        targets = {}
        for n in MAP_ICONS:
            score, box = find(frame, n, MAP_ICON_AREAS.get(n, MAP_AREA))
            sc[n] = round(score, 3)
            if box is not None:
                targets[n] = box
        return ScreenState(Screen.MAP, sc, map_title=_best(frame, MAP_TITLES, sc),
                           map_targets=targets)
    return ScreenState(Screen.UNKNOWN, sc)
