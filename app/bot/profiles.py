"""Profils de farm (G5, décisions du 14/12, docs/INTERFACE.md §13).

Un profil décrit uniquement le PARCOURS d'un tour : sur quel écran « Dungeon
Select » on démarre, quel bouton on clique, et les étages traversés. Tous les
autres réglages (ouvreurs, healers, flammes…) restent communs, dans
config.json. Les profils sont écrits ici par le développeur ; dans la fenêtre,
on ne fait que choisir.

Déroulé d'un tour (voir `Route`) :
  - aller : sur chaque étage, on vide les coffres s'il y en a à farmer, puis on
    prend l'escalier (par la grande carte) vers l'étage suivant ;
  - retour : une fois tous les étages à coffres vidés, on clique « Sortie »
    jusqu'à revenir au Dungeon Select (directement, ou par le cristal de
    téléportation et son bouton Return).
"""
from __future__ import annotations

from dataclasses import dataclass

from app.core import layout as L
from app.core.layout import Box


@dataclass(frozen=True)
class Floor:
    key: str                     # nom court, pour le journal : "B1F", "Zone 3"…
    map_title: str | None        # modèle du titre de la grande carte (map_…)
    chests: bool                 # on y vide les coffres
    stairs: str | None = None    # modèle de l'icône d'escalier vers l'étage suivant
    # Coffres restants trop loin (Zone 4, 14/12) : « route introuvable » ou
    # 2 clics sur l'icône coffre sans bouger = coffres de l'étage finis.
    far_chests: bool = False
    # Grande carte plus haute que l'écran (Alabaster B1F) : si l'escalier n'est
    # pas visible, on la fait glisser pour le chercher.
    map_drag: bool = False


@dataclass(frozen=True)
class Profile:
    id: str
    name: str                    # affiché dans la fenêtre
    dungeon: str                 # modèle du titre du Dungeon Select (dungeon_…)
    start_button: Box            # bouton à cliquer sur le Dungeon Select
    floors: tuple[Floor, ...]    # dans l'ordre de l'aller
    # Vider les inventaires (objets non équipés → Storage) tous les N tours ;
    # 0 = jamais. Voir INTERFACE §13 « vider les inventaires » (à venir).
    clear_inventory_every: int = 0

    @property
    def multi_floor(self) -> bool:
        return len(self.floors) > 1


PROFILES: dict[str, Profile] = {p.id: p for p in (
    Profile("alabaster_b1f", "Alabaster Wolf Den — B1F", "dungeon_alabaster",
            L.FLOOR_BUTTONS[0],
            (Floor("B1F", "map_alabaster_b1f", chests=True),)),
    Profile("alabaster_b2f", "Alabaster Wolf Den — B2F", "dungeon_alabaster",
            L.FLOOR_BUTTONS[1],
            (Floor("B2F", "map_alabaster_b2f", chests=True),)),
    Profile("alabaster_b1f_b2f", "Alabaster Wolf Den — B1F → B2F", "dungeon_alabaster",
            L.FLOOR_BUTTONS[0],
            (Floor("B1F", "map_alabaster_b1f", chests=True, stairs="stairs_b1f", map_drag=True),
             # Zone close de B2F (escalier de gauche) : « route introuvable »
             # = coffres restants dans l'autre partie, donc finis. Puis Sortie,
             # qui ramène seule en B1F puis au Dungeon Select (pas de cristal).
             Floor("B2F", "map_alabaster_b2f", chests=True, far_chests=True))),
    Profile("ghost_castle", "Ghost Castle of the Northcleft — Zone 3 → 4", "dungeon_ghost",
            L.GHOST_ZONE3,
            (Floor("Zone 3", "map_zone3", chests=False, stairs="stairs_zone3"),
             Floor("Zone 4", "map_zone4", chests=True, far_chests=True)),
            clear_inventory_every=5),
)}
DEFAULT_PROFILE = "alabaster_b1f"


DUNGEON_NAMES = {"dungeon_ghost": "Ghost Castle of the Northcleft",
                 "dungeon_alabaster": "Alabaster Wolf Den"}

CHEST, STAIRS, EXIT, LOCATE = "COFFRE", "ESCALIER", "SORTIE", "ÉTAGE ?"


class Route:
    """Où en est le tour : étage courant, étages vidés, aller ou retour.

    Gardé par le bot en dehors de sa mémoire d'écran : une pause, une défaite
    (Rise again ramène au même étage) ou un combat ne le remettent pas à zéro.
    """

    def __init__(self, profile: Profile):
        self.profile = profile
        self.done: set[str] = set()
        self.returning = False
        # Au lancement, on ne sait pas où est le groupe s'il y a plusieurs
        # étages : la grande carte le dira.
        self.floor: str | None = None if profile.multi_floor else profile.floors[0].key

    def new_run(self) -> None:
        """Clic sur le bouton de départ : on arrive sur le 1er étage."""
        self.done = set()
        self.returning = False
        self.floor = self.profile.floors[0].key

    def current(self) -> Floor | None:
        return next((f for f in self.profile.floors if f.key == self.floor), None)

    def objective(self) -> str:
        """Ce qu'il faut faire sur l'étage courant."""
        if self.returning:
            return EXIT
        f = self.current()
        if f is None:
            return LOCATE
        if f.chests and f.key not in self.done:
            return CHEST
        pending = [g for g in self.profile.floors if g.chests and g.key not in self.done]
        if not pending:
            self.returning = True
            return EXIT
        return STAIRS if f.stairs else EXIT

    def chests_done(self) -> None:
        if self.floor is not None:
            self.done.add(self.floor)

    def floor_unknown(self) -> None:
        """Changement d'étage possible (chargement en route vers l'escalier,
        reprise après une pause) : on relira la carte."""
        if self.profile.multi_floor and not self.returning:
            self.floor = None

    def locate(self, map_title: str | None) -> bool:
        """Étage lu sur la grande carte. Un titre inconnu désigne l'étage du
        profil qui n'a pas de modèle de titre, s'il n'y en a qu'un (Zone 4 du
        Ghost Castle, pas encore capturée). False si l'étage reste inconnu."""
        for f in self.profile.floors:
            if map_title is not None and f.map_title == map_title:
                self.floor = f.key
                return True
        unknown = [f for f in self.profile.floors if f.map_title is None]
        if (map_title is None or map_title not in {f.map_title for f in self.profile.floors}) \
                and len(unknown) == 1:
            self.floor = unknown[0].key
            return True
        return False

    def stairs_icon(self) -> str | None:
        f = self.current()
        return f.stairs if f else None
