"""Machine à états du bot (docs/CONCEPTION.md §4).

`Bot.step()` reçoit l'écran reconnu et l'immobilité du groupe, et décide de
l'action. Les entrées (clics, touches), le mini-jeu et les captures
d'incident passent par des fonctions fournies de l'extérieur. Ce module ne
touche donc ni à Windows ni au jeu, et se teste avec des écrans simulés
(tests/test_machine.py).
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Callable, Protocol

from app.bot.config import Config
from app.bot.flames import Flames
from app.bot.openers import Openers
from app.bot.profiles import CHEST, DUNGEON_NAMES, EXIT, LOCATE, PROFILES, STAIRS, Route
from app.bot.stats import Stats
from app.core import layout as L
from app.core.layout import Box
from app.vision.screens import Screen, ScreenState

log = logging.getLogger("bot")

DEBOUNCE_S = 0.3             # un écran doit être stable ce temps avant d'agir
MESSAGE_DEBOUNCE_S = 0.1     # bandeau « plus de coffre » / « route introuvable » : ne reste
                             # qu'une seconde, deux images de suite suffisent
RETRY_S = 2.0                # délai minimal entre deux clics identiques
# Erreur réseau du jeu : attente avant chaque clic « Retry » (~6 min en tout),
# puis pause. Compteur remis à zéro après NETWORK_OK_S sans erreur.
NETWORK_DELAYS_S = (2, 5, 10, 20, 30, 60, 60, 60, 60, 60)
NETWORK_OK_S = 60.0
RED_CAPTURE_S = 600.0        # écran teinté de rouge : une capture toutes les 10 min au plus
# Option « reprise automatique » : le bot relit l'écran après une pause qu'il a
# décidée seul. Jamais pour une pause voulue (F8, souris), une défaite (la
# flamme en réserve est le choix de l'utilisateur) ou un compagnon mort.
AUTO_RESUME_S = 300.0
AUTO_RESUME_STABLE_S = 2.0
AUTO_RESUME_MAX = 3          # par tour, sinon le bot tournerait en rond
REVIVE_MAX_PASSES = 4        # résurrection : passages sur la même interface avant la pause
NO_AUTO_RESUME = ("touche pause", "souris bougée", "défaite", "compagnon")
MAX_SAME_CLICKS = 3          # clics sans effet sur un même écran avant la pause
FLOOR_RETRY_S = 15.0         # sélection d'étage : nouvel essai si rien ne se passe
BUTTON_OFF_CONFIRM_S = 0.6  # Spd / Auto : éteint vu en continu au moins X s avant de cliquer.
                             # Le bouton allumé est animé : sur le PC du frère (17/12) il
                             # passait parfois pour éteint, le bot l'éteignait en recliquant.
BATTLE_BUTTON_RETRY_S = 2.0  # Spd / Auto : vérifier avant de recliquer. Pas de limite de
                             # clics : en embuscade, le jeu ignore Auto tant que l'ennemi agit
                             # (vu le 13/12) ; le garde-fou est la durée max du combat.
NEW_BATTLE_GAP_S = 10.0      # combat revu après ce délai = nouveau combat
ROUTE_RETRY_S = 1.5          # « route introuvable » : nouvel essai après…
ROUTE_MAX_ERRORS = 3         # … et arrêt au 3e message (2 nouveaux essais)
FAR_CHEST_CLICKS = 2         # étage aux coffres lointains : clics sans bouger = fini
MAX_NAV_CLICKS = 5           # clics coffre / sortie sans mouvement avant la pause
DETOUR_MAX = 3               # coffre sans effet : petits détours vers la sortie avant la pause
DETOUR_WALK_S = 3.0          # durée d'un détour, puis on reclique l'icône coffre
NAV_PROOF_CLICKS = 3         # à partir de ce clic coffre sans effet, garder une image…
NAV_PROOF_S = 0.7            # … prise ce temps après le clic, quand un message s'affiche
NAV_PROOF_EVERY_S = 600.0
MOVING_MAX_S = 45.0          # « en mouvement » plus longtemps sans clic du bot : la minimap
                             # change sans que le groupe bouge (PC du frère, 16/12 : écart ~20
                             # pendant 5 min, groupe à l'arrêt, pause « bloqué »). On relance.
MOVING_MAX_RELAUNCH = 3      # relances de ce genre au plus par écran
MOVING_IDLE_S = 1.0          # immobile depuis moins que ça = le groupe bouge
MAX_LOADING_S = 45.0
MAX_REWARD_S = 30.0
MAX_UNKNOWN_S = 15.0
MAX_UNKNOWN_AFTER_BATTLE_S = 60.0   # animation de mort (défaite) avant le menu Rise again
DEFEAT_SAME_S = 30.0         # menu de défaite revu dans ce délai = même défaite (pas une 2e flamme)
DEFEAT_SAME_FLAMES_S = 600.0 # idem avec le même nombre de flammes allumées (après une pause, par ex.)
OPENER_REFUSED_S = 3.0       # « Who will open it? » encore là X s après le clic : ouvreur refusé
DOUBT_EST_TOL = 5            # cœur douteux mais à ±X de l'estimation : pas d'alerte
DOUBT_S = 0.5                # chiffre douteux pendant X s d'affilée : capture
HEART_READ_TIMEOUT_S = 5.0   # cœurs illisibles plus longtemps : pause
WAIT_LOG_S = 60.0            # attente (fortitude, flammes) : un point dans le journal par minute
MAX_HEART_DROP = 15          # baisse plus forte entre deux coffres = lecture invraisemblable (un piège coûte 6–7)

# Poison (voir CONCEPTION « Poison »).
CURE_CHECK_S = 2.5           # après le clic sur un perso : l'icône met un instant à partir
CURE_MAX_TRIES = 2           # clics sur un même perso avant la pause (MP du healer ?)
CURE_MAX_S = 150.0           # soin complet (fiche → sort → cible → retour) au-delà : pause
POISON, STONE = "poison", "pétrification"
SPELLS = {POISON: "LATUMOFIS", STONE: "REINIKUS"}
CURE_CLEAR_S = 1.0           # personne d'atteint dans la fenêtre du sort sans avoir soigné : à confirmer
FALSE_POISON_S = 600.0       # fausse alerte (fenêtre du sort) : case ignorée pendant ce temps
CURE_MAX_ROUNDS = 2          # soins faits mais toujours empoisonné en exploration : pause
# Liste des sorts : elle s'ouvre en BAS, et LATUMOFIS est tout en haut chez
# kawarimono (test du 13/12 : 20 crans n'ont remonté que ~5 lignes). On
# remonte donc d'abord, 2 crans à la fois, puis on redescend.
SPELL_NO_TARGET_S = 2.0      # LATUMOFIS cliqué, pas de fenêtre de cible après… : on reclique
SPELL_MAX_CLICKS = 2         # …puis healer suivant (sort grisé : plus assez de MP)
SCROLL_EVERY_S = 0.6         # un coup de molette toutes les… (le temps de voir)
SCROLL_NOTCHES = 2           # crans par coup
SCROLL_UP_STEPS = 40         # coups vers le haut (80 crans) avant de redescendre
SCROLL_TOTAL_STEPS = 80      # coups au total avant d'abandonner (pause)
ESC_EVERY_S = 1.5

# Vidage des inventaires (Ghost Castle, INTERFACE §13).
CLEAN_MAX_S = 300.0          # vidage complet au-delà : pause
ROW_CLICK_S = 0.8            # entre deux clics sur des objets (le temps de voir l'orange)
TAB_SETTLE_S = 1.5           # après un clic sur l'onglet d'un perso, la liste change
PUT_CHECK_S = 4.0            # « Put in Storage » sans effet au-delà : stockage plein ?
MAX_ROW_CLICKS = 3           # clics sur un même objet sans qu'il passe en orange
CLEAN_UNKNOWN_S = 8.0        # écran inconnu pendant le vidage (stockage plein ?) : arrêt
MAX_MAP_CLICKS = 3           # grande carte : clics escalier / Auto-Move sans effet avant la pause
MAP_DRAGS_DOWN = 2           # escalier pas visible : glisser vers le bas de la carte, puis…
MAP_DRAGS_UP = 4             # … vers le haut (repasse le point de départ), puis pause
MAP_DRAG_S = 1.5             # entre deux glissements (le temps de voir la carte)
STALL_S = 300.0              # ni action ni changement d'écran depuis… : pause (blocage imprévu)


class Actuator(Protocol):
    def click(self, name: str, box: Box) -> None: ...
    def key(self, name: str) -> None: ...
    def scroll(self, name: str, box: Box, notches: int) -> None: ...
    def drag(self, name: str, start: Box, end: Box) -> None: ...


class _Watched:
    """Actionneur qui note l'heure de chaque action (garde-fou anti-blocage)."""

    def __init__(self, act: Actuator, on_action: Callable[[], None]):
        self._act, self._on_action = act, on_action

    def click(self, name: str, box: Box) -> None:
        self._on_action()
        self._act.click(name, box)

    def key(self, name: str) -> None:
        self._on_action()
        self._act.key(name)

    def scroll(self, name: str, box: Box, notches: int) -> None:
        self._on_action()
        self._act.scroll(name, box, notches)

    def drag(self, name: str, start: Box, end: Box) -> None:
        self._on_action()
        self._act.drag(name, start, end)


@dataclass
class Cure:
    """Soin en cours : poison (LATUMOFIS) ou pétrification (REINIKUS)."""
    started: float
    seen: tuple[int, ...]                 # cases atteintes vues en exploration
    kind: str = POISON                    # POISON ou STONE
    clear_since: float | None = None      # personne d'atteint depuis (avant tout soin)
    done: bool = False                    # plus personne d'empoisonné dans la fenêtre du sort
    cured: set[int] = field(default_factory=set)
    target_clicks: dict[int, int] = field(default_factory=dict)
    scrolls: int = 0
    healer_pos: int = 0                   # rang dans cfg.healer_slots
    spell_clicks: int = 0                 # clics sur LATUMOFIS sans fenêtre de cible
    leaving: bool = False                 # on ferme la fiche pour changer de healer
    tried: list[str] = field(default_factory=list)   # healers abandonnés (et pourquoi)


@dataclass
class Clean:
    """Vidage des inventaires en cours (objets non équipés → Storage)."""
    started: float
    slot: int = 1                         # perso dont l'Item List est affichée
    stored_here: bool = False             # on a rangé quelque chose chez ce perso
    empty_streak: int = 0                 # persos d'affilée sans rien à ranger
    finished: bool = False                # plus rien à ranger : on referme
    tab_at: float = -1e9                  # dernier clic sur l'onglet d'un perso
    put_at: float | None = None           # clic sur « Put in Storage » en attente d'effet
    put_count: int = 0
    stored: int = 0
    row_clicks: dict[int, int] = field(default_factory=dict)


@dataclass
class Memory:
    objective: str = CHEST
    screen: Screen | None = None          # écran stable courant
    screen_since: float = 0.0
    raw_key: str | None = None            # dernier écran vu (avec Spd/Auto), pour l'anti-rebond
    raw_since: float = 0.0
    last_click: dict[str, float] = field(default_factory=dict)
    clicks_on_screen: dict[str, int] = field(default_factory=dict)
    nav_clicks: int = 0                   # clics coffre/sortie sans mouvement
    route_msg: bool = False               # message « route introuvable » affiché
    route_errors: int = 0                 # messages « route introuvable » d'affilée
    detour_at: float | None = None        # détour vers la sortie en cours depuis
    floor_clicks: int = 0
    battle_start: float = 0.0
    last_battle_seen: float = -1e9
    battle_clicks: dict[str, int] = field(default_factory=dict)   # Spd / Auto, par combat
    button_off_since: dict[str, float] = field(default_factory=dict)  # Spd / Auto vus éteints depuis
    moving_forced: int = 0                # relances « minimap qui bouge sans arrêt » (écran)
    opener_clicked: int | None = None     # ouvreur cliqué sur l'écran « Who will open it? » en cours
    doubt_saved: bool = False             # capture d'un cœur douteux déjà faite pour ce coffre
    doubt_since: float | None = None      # chiffre douteux vu sans interruption depuis
    defeat_new: bool | None = None        # menu de défaite en cours : nouvelle défaite ? (None = pas décidé)
    defeat_wait_since: float | None = None  # sans flamme (« ne jamais s'arrêter ») : attente sur le menu


class Bot:
    def __init__(self, cfg: Config, act: Actuator, stats: Stats,
                 disarm: Callable[[], object], incident: Callable[[str], None],
                 motion_reset: Callable[[float], None], start: float,
                 read_hearts: Callable[[list[int]], dict] | None = None,
                 flames: Flames | None = None, clock: Callable[[], float] = time.time,
                 revive: Callable[[], object] | None = None):
        self.cfg = cfg
        # Garde-fou : la dernière action ou le dernier changement d'écran. Le
        # mouvement du groupe ne compte pas (c'est lui qui a trompé le bot le 15/12).
        self._now = start
        self._last_progress: float | None = None
        self.act = _Watched(act, self._progress)
        self.stats = stats
        self.disarm = disarm
        self.revive_passes = 0           # passages sur l'interface de résurrection ouverte
        self.revive_counted = False      # ce compagnon est déjà compté « resté mort »
        self.revive = revive              # mini-jeu de résurrection (None : pause à l'écran)
        self.dead_companion: str | None = None   # compagnon resté mort : pause après le combat
        self.incident = incident
        self.motion_reset = motion_reset
        self.read_hearts = read_hearts
        self.openers = Openers(cfg, stats)
        # Flammes : heure réelle (time.time), pas perf_counter, car l'historique
        # est gardé d'une session à l'autre.
        self.flames = flames if flames is not None else Flames(
            None, cfg.flame_recharge_h, cfg.flames_before_wait)
        self.clock = clock
        self.flame_override = False       # F8 pendant l'attente des flammes : on repart quand même
        self._last_flame_t = -1e18
        self._last_defeat_flames: int | None = None
        self._defeat_ack = False          # F8 après une pause « défaite » : Rise again quand même
        self.wait_kinds: list[str] = []   # attente en cours : "fortitude", "flammes"
        self.cure: Cure | None = None     # soin du poison en cours
        self.nav_proof = -1e9                 # dernière image « clic coffre sans effet »
        self.detours = 0                      # détours faits depuis le dernier coffre
        self.false_poison: dict[int, float] = {}   # case → fin de l'oubli après une fausse alerte
        self.cure_rounds = 0              # soins terminés sans que le poison parte
        self.seen_poisoned: tuple[int, ...] = ()   # dernières cases empoisonnées vues (interface)
        self.stone_exit = False           # pétrification sans soin possible : on sort puis arrêt
        self.cure_only = False            # test : soigner puis s'arrêter, sans bouger
        self.no_opener = False            # plus d'ouvreur : finir le tour sans ouvrir
        self.resume_at: float | None = None   # attente de fortitude : reprise automatique
        self._wait_start: float | None = None
        self._last_wait_log = 0.0
        self.profile = PROFILES[cfg.profile]
        self.route = Route(self.profile)
        self.m = Memory(objective=self.route.objective())
        self.clean: Clean | None = None   # vidage des inventaires en cours
        self.cleaned_run: int | None = None   # tour (stats.runs) du dernier vidage
        self.start = start
        self.paused: str | None = None    # raison de la pause, None = en marche
        self.stopped: str | None = None   # raison de l'arrêt
        self.auto_resume_at: float | None = None   # pause : heure du nouvel essai (option)
        self.red_seen = -1e9              # dernière capture d'un écran teinté de rouge
        self.auto_resumes = 0             # nouveaux essais depuis le dernier tour fini
        self.network_clicks = 0           # « Retry » d'affilée
        self.network_seen = -1e9          # dernière erreur réseau vue
        self.last_run = False             # F10 : arrêt à la prochaine sélection du niveau

    # ------------------------------------------------------------- contrôle
    def pause(self, reason: str, now: float, capture: bool = True) -> None:
        if self.paused:
            return
        self.paused = reason
        self.stats.pauses += 1
        self.stats.error(f"pause : {reason}")
        log.warning("PAUSE : %s (F8 pour reprendre)", reason)
        if capture:
            self.incident(reason)
        if self.cfg.auto_resume and self.resume_at is None \
                and not reason.startswith(NO_AUTO_RESUME):
            if self.auto_resumes < AUTO_RESUME_MAX:
                self.auto_resume_at = now + AUTO_RESUME_S
                log.info("  nouvel essai dans %.0f min si l'écran est reconnu.", AUTO_RESUME_S / 60)
            else:
                log.warning("  déjà %d reprises automatiques pendant ce tour : le bot attend F8.",
                            self.auto_resumes)

    def _auto_resume_ready(self, now: float, st: ScreenState) -> bool:
        """Pause : est-ce le moment de réessayer ? (délai passé, écran reconnu
        et stable)"""
        if self.auto_resume_at is None or now < self.auto_resume_at:
            return False
        key = st.screen.value
        if key != self.m.raw_key:
            self.m.raw_key, self.m.raw_since = key, now
        return (st.screen not in (Screen.UNKNOWN, Screen.LOADING)
                and now - self.m.raw_since >= AUTO_RESUME_STABLE_S)

    def resume(self, now: float) -> None:
        log.info("Reprise.")
        self.auto_resume_at = None
        if self.resume_at is not None:
            waited = max(0.0, now - (self._wait_start or now)) / 60
            if "fortitude" in self.wait_kinds:
                self.stats.heart_wait_min += waited
                self.no_opener = False    # on retente : les cœurs seront relus au prochain coffre
            if "flammes" in self.wait_kinds:
                self.stats.flame_wait_min += waited
                if now < self.resume_at:  # F8 avant la fin de l'attente : choix de l'utilisateur
                    self.flame_override = True
                    log.info("Attente des flammes écourtée à la main (F8).")
            self.resume_at = None
            self.wait_kinds = []
        elif self.paused and self.paused.startswith("défaite"):
            self._defeat_ack = True
        elif self.paused and "cœur" in self.paused:
            self.openers.hearts.clear()   # l'utilisateur a vérifié : on repart des cœurs affichés
        self.paused = None
        objective = self.m.objective
        if objective in (STAIRS, LOCATE):
            # L'utilisateur a pu bouger pendant la pause : on relira la carte.
            self.route.floor_unknown()
            objective = self.route.objective()
        self.m = Memory(objective=objective)   # repart de zéro, sauf l'objectif
        self._last_progress = now
        self.motion_reset(now)

    def refresh(self, now: float) -> None:
        """Repartir d'un écran frais (le jeu revient au premier plan) sans
        toucher à la pause ni aux attentes."""
        self.m = Memory(objective=self.m.objective, detour_at=self.m.detour_at)
        self._last_progress = now
        self.motion_reset(now)

    def _progress(self) -> None:
        self._last_progress = self._now

    def stop(self, reason: str) -> None:
        self.stopped = reason
        self.stats.stop_reason = reason
        log.info("ARRÊT : %s", reason)

    def toggle_last_run(self) -> None:
        """F10 : finir le tour, puis s'arrêter à la sélection du niveau. Un
        2e appui annule. L'arrêt lui-même se décide dans `step`."""
        self.last_run = not self.last_run
        log.info("Arrêt à la fin du tour %s.", "demandé" if self.last_run else "annulé")

    def _stop_last_run(self) -> None:
        self.stop("fin du tour, comme demandé")

    # ---------------------------------------------------------------- outils
    def _click(self, name: str, box: Box, now: float) -> None:
        self.act.click(name, box)
        self.m.last_click[name] = now
        self.m.clicks_on_screen[name] = self.m.clicks_on_screen.get(name, 0) + 1

    def _since_click(self, name: str, now: float) -> float:
        return now - self.m.last_click.get(name, -1e9)

    def _try_click(self, name: str, box: Box, now: float, every: float = RETRY_S,
                   counter: dict[str, int] | None = None) -> None:
        """Clic répété toutes les `every` s tant que l'écran ne change pas ;
        pause après MAX_SAME_CLICKS clics sans effet. `counter` : compteur à
        utiliser (par défaut, celui de l'écran courant)."""
        if self._since_click(name, now) < every:
            return
        counts = self.m.clicks_on_screen if counter is None else counter
        if counts.get(name, 0) >= MAX_SAME_CLICKS:
            self.pause(f"« {name} » cliqué {MAX_SAME_CLICKS} fois sans effet", now)
            return
        self._click(name, box, now)
        if counter is not None:
            counter[name] = counter.get(name, 0) + 1

    # ------------------------------------------------------------ boucle
    def step(self, now: float, st: ScreenState, idle_for: float) -> None:
        if self.stopped:
            return
        if self.paused:
            if self.resume_at is None:
                if not self._auto_resume_ready(now, st):
                    return
                self.auto_resumes += 1
                log.info("Reprise automatique (%d/%d) après : %s.", self.auto_resumes,
                         AUTO_RESUME_MAX, self.paused)
                self.resume(now)
                return
            if self.last_run:             # ces attentes se font à la sélection du niveau
                self._stop_last_run()
                return
            if now < self.resume_at:
                if now - self._last_wait_log >= WAIT_LOG_S:
                    self._last_wait_log = now
                    log.info("  attente (%s) : %s, reprise dans ~%.0f min",
                             " + ".join(self.wait_kinds), self._wait_details(now),
                             (self.resume_at - now) / 60)
                return
            log.info("Fin de l'attente (%s).", self._wait_details(now))
            self.resume(now)
        self._now = now
        if self._last_progress is None or self.m.defeat_wait_since is not None:
            self._last_progress = now         # attente voulue d'une flamme : pas « bloqué »
        if now - self._last_progress > STALL_S:
            self.pause(f"bloqué : ni clic ni changement d'écran depuis {STALL_S / 60:.0f} min "
                       f"(écran : {self.m.screen.value if self.m.screen else '?'})", now)
            return
        if self.cfg.stop_after_minutes and now - self.start > self.cfg.stop_after_minutes * 60:
            self.stop(f"durée atteinte ({self.cfg.stop_after_minutes:g} min)")
            return

        # Anti-rebond : on n'agit que sur un écran stable depuis DEBOUNCE_S.
        key = str(st)
        if key != self.m.raw_key:
            self.m.raw_key, self.m.raw_since = key, now
        message = st.screen == Screen.NO_TREASURE or st.route_error
        if now - self.m.raw_since < (MESSAGE_DEBOUNCE_S if message else DEBOUNCE_S) - 1e-6:
            return

        if self.cure and now - self.cure.started > CURE_MAX_S:
            if self.cure.kind == STONE:
                self._stone_exit("soin pas terminé à temps", now)
            else:
                self.pause(f"soin du poison pas terminé en {CURE_MAX_S:.0f} s", now)
                self.cure = None
            return
        if st.screen != self.m.screen:
            self._enter(st.screen, now)
            if self.stopped:          # arrêt décidé en entrant (N tours faits)
                return
        handler = getattr(self, f"_on_{st.screen.name.lower()}")
        handler(now, st, idle_for)

    def _enter(self, screen: Screen, now: float) -> None:
        prev = self.m.screen
        self._last_progress = now
        log.info("écran : %s", screen.value)
        self.m.screen = screen
        self.m.screen_since = now
        self.m.moving_forced = 0
        self.m.clicks_on_screen = {}
        if screen not in (Screen.BATTLE, Screen.UNKNOWN, Screen.REVIVE):
            # Le combat est fini (exploration, coffre…) : le prochain sera un
            # nouveau combat, même s'il arrive quelques secondes après.
            self.m.last_battle_seen = -1e9
        if screen not in (Screen.UNKNOWN, Screen.REVIVE):
            self.revive_passes, self.revive_counted = 0, False
        if screen == Screen.EXPLORATION and self.cure is not None:
            self._end_cure()
        if screen == Screen.EXPLORATION:
            self.m.floor_clicks = 0
            self.motion_reset(now)
            if prev not in (Screen.EXPLORATION, Screen.NO_TREASURE, Screen.MAP, None):
                self.m.nav_clicks = 0      # on revient d'un combat / coffre : progrès
        if screen == Screen.LOADING and self.m.objective == STAIRS:
            # Chargement en route vers l'escalier : changement d'étage ou
            # combat. La grande carte dira où l'on est.
            self.route.floor_unknown()
            self.m.objective = self.route.objective()
        arrived = self.m.objective == EXIT or self.detours > 0   # un détour a pu finir à la sortie
        if screen in (Screen.CHEST_PROMPT, Screen.NO_TREASURE, Screen.DUNGEON_SELECT):
            self.detours, self.m.detour_at = 0, None
        if screen == Screen.DUNGEON_SELECT and arrived:
            self.stats.runs += 1
            self.auto_resumes = 0
            self.m.objective = CHEST
            log.info("=== Tour %d terminé. %s", self.stats.runs, self.stats.summary())
            if self.cfg.stop_after_runs and self.stats.runs >= self.cfg.stop_after_runs:
                self.stop(f"{self.stats.runs} tours faits")
        if screen == Screen.DEFEAT:
            self.m.defeat_new = None
            self.m.defeat_wait_since = None
            self.dead_companion = None    # Rise again refait le combat : le compagnon revient
        if self.dead_companion and screen not in (Screen.BATTLE, Screen.UNKNOWN, Screen.REVIVE,
                                                  Screen.LOADING, Screen.DEFEAT,
                                                  Screen.NETWORK_ERROR):
            reason, self.dead_companion = self.dead_companion, None
            self.pause(reason, now)
        if screen == Screen.BLESSING:
            self.stats.blessing_prompts += 1
            log.warning("BÉNÉDICTION du jour à choisir (proposée %d fois) : « Do nothing ».",
                        self.stats.blessing_prompts)
        if screen == Screen.WHO_OPENS:
            self.m.opener_clicked = None
            self.m.doubt_saved = False
            self.m.doubt_since = None
            self.openers.reset_reading()

    # ------------------------------------------------------------- écrans
    def _on_loading(self, now: float, st: ScreenState, idle: float) -> None:
        if now - self.m.screen_since > MAX_LOADING_S:
            self.pause(f"chargement de plus de {MAX_LOADING_S:.0f} s", now)

    def _on_dungeon_select(self, now: float, st: ScreenState, idle: float) -> None:
        if st.dungeon != self.profile.dungeon:
            want = DUNGEON_NAMES.get(self.profile.dungeon, self.profile.dungeon)
            seen = DUNGEON_NAMES.get(st.dungeon or "", "un donjon non reconnu")
            self.stop(f"mauvais écran de départ : le profil « {self.profile.name} » se lance "
                      f"depuis le Dungeon Select de {want} (écran affiché : {seen})")
            return
        if self.stone_exit:
            self.stop("pétrification : personne n'a pu soigner, groupe sorti du donjon")
            return
        # Étage tout juste cliqué : le tour est déjà lancé, on s'arrêtera au suivant.
        if self.last_run and self._since_click("étage", now) >= FLOOR_RETRY_S:
            self._stop_last_run()
            return
        if self.clean is not None and self.clean.finished:
            self._end_clean(now)
        if self._clean_due():
            if self.clean is None:
                self.clean = Clean(started=now)
                log.info("Vidage des inventaires (objets non équipés → Storage).")
            self._try_click("perso 1", L.HUD_CARDS[1], now)
            return
        if self._wait_before_run(now):
            return
        if self._since_click("étage", now) < FLOOR_RETRY_S:
            return
        if self.m.floor_clicks >= MAX_SAME_CLICKS:
            self.pause("la sélection d'étage ne mène pas à l'exploration", now)
            return
        self.m.floor_clicks += 1
        self.route.new_run()
        self.m.objective = self.route.objective()
        self._click("étage", self.profile.start_button, now)

    def _on_exploration(self, now: float, st: ScreenState, idle: float) -> None:
        poisoned = tuple(s for s in st.poisoned if now >= self.false_poison.get(s, 0.0))
        self.seen_poisoned = poisoned             # seulement pour l'interface
        if st.scores.get("ecran_rouge") and now - self.red_seen > RED_CAPTURE_S:
            self.red_seen = now               # peu d'exemples réels : garder l'image
            log.info("  écran teinté de rouge (perso principal bas en PV).")
            self.incident("ecran rouge")
        if not poisoned and not st.stoned:
            self.cure_rounds = 0                  # poison et pierre partis
        if st.route_error and not self.m.route_msg:   # le message vient d'apparaître
            self.m.route_msg = True
            if self._route_error(now):
                return
        self.m.route_msg = st.route_error
        # `idle` = temps depuis le dernier VRAI mouvement vu sur la minimap.
        if idle < MOVING_IDLE_S:
            self.m.nav_clicks = 0                 # le groupe bouge
            self.m.route_errors = 0
        if self.m.detour_at is not None:
            # Fin du détour, même après un combat : sinon le groupe irait à la sortie.
            if now - max(self.m.detour_at, self.m.screen_since) >= DETOUR_WALK_S:
                self.m.detour_at = None
                self.m.nav_clicks = 1
                self.act.click("icône coffre", L.ICON_CHEST)
                self.m.last_click["déplacement"] = now
            return
        # On compte l'immobilité depuis l'arrivée sur l'écran et depuis notre
        # dernier clic au plus tôt (le groupe met un instant à démarrer).
        since_click = min(now - self.m.screen_since, self._since_click("déplacement", now))
        waited = min(idle, since_click)
        if (self.m.objective == CHEST and self.m.nav_clicks >= NAV_PROOF_CLICKS
                and NAV_PROOF_S <= since_click < self.cfg.idle_detect_s
                and now - self.nav_proof > NAV_PROOF_EVERY_S):
            # Le message du jeu a disparu quand la pause arrive (29/12) : image prise ici.
            self.nav_proof = now
            self.incident("clic coffre sans effet")
        if waited < self.cfg.idle_detect_s:
            if since_click < MOVING_MAX_S or self.m.moving_forced >= MOVING_MAX_RELAUNCH:
                return                            # au-delà : le garde-fou « bloqué » (5 min) décide
            self.m.moving_forced += 1
            if self.m.moving_forced == 1:
                log.warning("  la minimap bouge sans arrêt depuis %.0f s sans clic du bot : "
                            "le groupe est sans doute à l'arrêt, je relance (capture enregistrée)",
                            since_click)
                self.incident("minimap bouge sans arret")
        if st.stoned and not self.stone_exit:
            self._start_cure(now, st.stoned, STONE)      # la pierre d'abord : elle tue
            return
        if poisoned and self.cfg.cure_poison and not self.stone_exit:
            self._start_cure(now, poisoned, POISON)
            return
        if self.cure_only:
            self.stop("soin seul : plus de poison" if self.stats.poison_cures
                      else "soin seul : aucun poison vu")
            return
        floor = self.route.current()
        if (self.m.objective == CHEST and floor is not None and floor.far_chests
                and self.m.nav_clicks >= FAR_CHEST_CLICKS):
            self._chests_finished(f"{FAR_CHEST_CLICKS} clics sans bouger, coffres restants trop loin", now)
            return
        if self.m.nav_clicks >= MAX_NAV_CLICKS:
            if self._detour(f"{MAX_NAV_CLICKS} clics sans mouvement", now):
                return
            self.pause(f"{MAX_NAV_CLICKS} clics {self.m.objective.lower()} sans mouvement", now)
            return
        self.m.nav_clicks += 1
        if self.m.objective in (STAIRS, LOCATE):
            # Escalier, ou étage à vérifier : par la grande carte.
            self.act.click("minimap", L.MINIMAP)
        else:
            box = L.ICON_CHEST if self.m.objective == CHEST else L.ICON_EXIT
            self.act.click(f"icône {self.m.objective.lower()}", box)
        self.m.last_click["déplacement"] = now

    def _detour(self, why: str, now: float) -> bool:
        """Coffre sans effet : marcher un peu vers la sortie, puis réessayer
        d'ailleurs. Faux s'il ne cherche pas un coffre ou après DETOUR_MAX."""
        if self.m.objective != CHEST or self.detours >= DETOUR_MAX:
            return False
        self.detours += 1
        log.warning("Coffre : %s. Petit détour vers la sortie (%d/%d), puis nouvel essai.",
                    why, self.detours, DETOUR_MAX)
        self.m.detour_at = now
        self.m.nav_clicks = 0
        self.m.route_errors = 0
        self.act.click("icône sortie", L.ICON_EXIT)
        self.m.last_click["déplacement"] = now
        return True

    def _on_no_treasure(self, now: float, st: ScreenState, idle: float) -> None:
        if self.m.objective == CHEST:
            self._chests_finished("plus de coffre", now)

    def _chests_finished(self, why: str, now: float) -> None:
        self.route.chests_done()
        self.m.objective = self.route.objective()
        log.info("Coffres finis (%s, %s) : %s.", self.route.floor or "étage ?", why,
                 "direction la sortie" if self.m.objective == EXIT else "direction l'escalier")
        self.m.nav_clicks = 0
        self.m.route_errors = 0
        self.m.last_click.pop("déplacement", None)

    def _route_error(self, now: float) -> bool:
        """Message « The route to the destination cannot be found. » après un
        clic de déplacement. Sur un étage aux coffres lointains, en cherchant
        un coffre : les coffres sont finis. Sinon : 2 nouveaux essais espacés
        de 1,5 s, puis un détour si l'on cherche un coffre, sinon arrêt avec erreur. Vrai si l'on a agi."""
        floor = self.route.current()
        if self.m.objective == CHEST and floor is not None and floor.far_chests:
            self._chests_finished("route introuvable vers les coffres restants", now)
            return True
        self.m.route_errors += 1
        if self.m.route_errors >= ROUTE_MAX_ERRORS:
            if self._detour("route introuvable", now):
                return True
            self.stop(f"route introuvable ({self.m.objective.lower()}) après "
                      f"{ROUTE_MAX_ERRORS - 1} nouveaux essais")
            return True
        log.warning("Route introuvable (%s) : nouvel essai dans %.1f s.",
                    self.m.objective.lower(), ROUTE_RETRY_S)
        # Le prochain clic part ROUTE_RETRY_S après ce message.
        self.m.last_click["déplacement"] = now + ROUTE_RETRY_S - self.cfg.idle_detect_s
        self.m.nav_clicks = max(0, self.m.nav_clicks - 1)
        return True

    def _on_battle(self, now: float, st: ScreenState, idle: float) -> None:
        if now - self.m.last_battle_seen > NEW_BATTLE_GAP_S:
            self.stats.battles += 1
            self.m.battle_start = now
            self.m.last_click.pop("Spd", None)
            self.m.last_click.pop("Auto", None)
            self.m.battle_clicks = {}     # un combat clignote parfois en « inconnu » : compteur par combat
            self.m.button_off_since = {}
        self.m.last_battle_seen = now
        if now - self.m.battle_start > self.cfg.max_battle_duration_s:
            self.pause(f"combat de plus de {self.cfg.max_battle_duration_s:.0f} s", now)
            return
        for name, on in (("Spd", st.spd_on), ("Auto", st.auto_on)):
            if on is False:
                self.m.button_off_since.setdefault(name, now)
            else:
                self.m.button_off_since.pop(name, None)
        if self._button_off("Spd", now):
            self._battle_click("Spd", L.BATTLE_SPD, now)
        elif self._button_off("Auto", now):
            self._battle_click("Auto", L.BATTLE_AUTO, now)

    def _button_off(self, name: str, now: float) -> bool:
        since = self.m.button_off_since.get(name)
        return since is not None and now - since >= BUTTON_OFF_CONFIRM_S

    def _battle_click(self, name: str, box: Box, now: float) -> None:
        if self._since_click(name, now) < BATTLE_BUTTON_RETRY_S:
            return
        n = self.m.battle_clicks.get(name, 0) + 1
        self.m.battle_clicks[name] = n
        if n == 2 and name == "Auto" and self.m.battle_clicks.get("auto_saved") is None:
            # Auto re-cliqué dans le même combat : capture pour comprendre (1 par combat).
            self.m.battle_clicks["auto_saved"] = 1
            self.incident("auto recliquee")
        if n == 4:
            log.info("  « %s » sans effet pour l'instant (embuscade ?) : nouvel essai toutes "
                     "les %.0f s jusqu'à la fin du combat", name, BATTLE_BUTTON_RETRY_S)
        self._click(name, box, now)

    def _on_chest_prompt(self, now: float, st: ScreenState, idle: float) -> None:
        if self.no_opener:
            if not self.m.clicks_on_screen.get("Do nothing"):
                self.stats.chests_skipped += 1
            self._try_click("Do nothing", L.CHEST_NOTHING, now)
        else:
            self._try_click("Open", L.CHEST_OPEN, now)

    def _on_who_opens(self, now: float, st: ScreenState, idle: float) -> None:
        if self.no_opener:
            self._try_click("Close", L.WHO_CLOSE, now)
            return
        slot = self.m.opener_clicked
        if slot is not None:
            if self._since_click("ouvreur", now) < OPENER_REFUSED_S:
                return
            # Toujours là : le jeu refuse cet ouvreur (Trapophobia ?).
            log.warning("Ouvreur %d refusé par le jeu : mis de côté %.0f min.",
                        slot, self.cfg.opener_refused_cooldown_min)
            self.stats.error(f"ouvreur {slot} refusé")
            self.incident(f"ouvreur {slot} refusé")
            self.openers.refuse(slot, now)
            self.m.opener_clicked = None
            self.openers.reset_reading()
            if sum(1 for s in self.cfg.chest_opener_slots
                   if not self.openers.available(s, now)) > MAX_SAME_CLICKS:
                self.pause("trop d'ouvreurs refusés", now)
            return
        values = self._stable_hearts(now)
        if values is None:
            return
        # Sans lecteur de cœur (ou cœurs illisibles et contrôle désactivé),
        # on prend le premier ouvreur disponible.
        slot = self.openers.choose(now, values, check_hearts=self.read_hearts is not None)
        txt = ", ".join(f"{s} = {'?' if v is None else v}" for s, v in sorted(values.items()))
        if slot is None:
            log.warning("Aucun ouvreur avec un cœur ≥ %d (%s) : fin du tour sans ouvrir.",
                        self.cfg.opener_min_heart, txt or "—")
            self.no_opener = True
            self.stats.runs_without_opener += 1
            self.route.returning = True       # on rentre sans farmer les étages restants
            self.m.objective = EXIT
            self.m.nav_clicks = 0
            self.m.last_click.pop("déplacement", None)
            self._try_click("Close", L.WHO_CLOSE, now)
            return
        log.info("  cœurs : %s → ouvreur %d", txt or "non lus", slot)
        self.stats.chests += 1
        self.openers.chose(slot, values)
        self.m.opener_clicked = slot
        self._click(f"ouvreur {slot}", L.OPENER_SLOTS[slot], now)
        self.m.last_click["ouvreur"] = now

    def _stable_hearts(self, now: float) -> dict[int, int | None] | None:
        """Cœurs des ouvreurs, une fois stables ; {} si on ne sait pas les lire."""
        slots = list(self.cfg.chest_opener_slots)
        if self.read_hearts is None:
            return {}
        readings = self.read_hearts(slots)
        values = {s: readings[s].value for s in slots}
        implausible = self._implausible(now, values)
        if implausible:
            values = {s: (None if s in implausible else v) for s, v in values.items()}
        before = {sl: self.openers.estimate(sl, now) for sl in slots}   # avant ce coffre
        stable = self.openers.observe(now, values)
        # Doute jugé sur la lecture stable seulement : les premières images
        # (fenêtre en train de s'ouvrir) sont souvent mal lues (vu le 13/12).
        # Le doute doit DURER (DOUBT_S) : une image isolée sous le seuil (bordure
        # clignotante de la carte choisie) n'est pas un doute. Séance du 13/12 :
        # 88 alertes sur 87 coffres, toutes sur des lectures justes et sûres.
        # Lecture douteuse mais conforme à l'estimation (coffre précédent ± récupération) :
        # pas un doute. PC du frère, 17/12 : 604 alertes en une nuit, toutes justes
        # (100, puis 95 → 96 au coffre suivant…).
        def expected(slot: int) -> bool:
            est = before.get(slot)
            v = values.get(slot)
            return est is not None and v is not None and abs(v - est) <= DOUBT_EST_TOL
        if any(readings[s].uncertain and not expected(s) for s in slots):
            if self.m.doubt_since is None:
                self.m.doubt_since = now
        else:
            self.m.doubt_since = None
        if stable is not None and self.m.doubt_since is not None \
                and now - self.m.doubt_since >= DOUBT_S and not self.m.doubt_saved:
            self.m.doubt_saved = True
            log.info("  cœur lu avec un chiffre douteux : %s (capture enregistrée)", values)
            self.incident("coeur douteux")
        if stable is not None and all(v is not None for v in stable.values()):
            return stable                          # illisible n'est pas « trop bas » : on attend
        # Un ouvreur lisible et assez en forme suffit : un autre peut être
        # illisible sans gêner (icône de poison à la place du cœur, vu le 13/12
        # sur Kyara-Meru alors que NoalshaDesu, 1er ouvreur, avait 90).
        # Pas si une lecture est invraisemblable : là, on préfère que tu vérifies.
        if stable is not None and not implausible and self.openers.choose(now, stable) is not None:
            return stable
        if now - self.m.screen_since > HEART_READ_TIMEOUT_S:
            if self.cfg.opener_min_heart <= 0:
                return {s: None for s in slots}     # contrôle désactivé : on ouvre quand même
            self.pause("cœur des ouvreurs illisible", now)
        return None

    def _implausible(self, now: float, values: dict[int, int | None]) -> list[int]:
        """Ouvreurs dont le cœur lu a chuté de façon impossible depuis la
        lecture précédente (ex. 90 lu « 20 ») : ignorés, avec une capture."""
        bad = []
        for s, v in values.items():
            est = self.openers.estimate(s, now)
            if v is not None and est is not None and v < est - MAX_HEART_DROP:
                bad.append(s)
        if bad and not self.m.doubt_saved:
            self.m.doubt_saved = True
            log.warning("  cœur invraisemblable : %s lu, attendu ≈ %s (capture enregistrée)",
                        {s: values[s] for s in bad},
                        {s: round(self.openers.estimate(s, now)) for s in bad})
            self.incident("coeur invraisemblable")
        return bad

    def _wait_before_run(self, now: float) -> bool:
        """Sélection d'étage : faut-il attendre avant de relancer un tour ?
        (plus d'ouvreur → fortitude ; trop de flammes en recharge → flammes).
        Si oui, met le bot en attente (reprise automatique) et renvoie True."""
        waits: dict[str, float] = {}
        if self.no_opener:
            if self.cfg.when_no_opener == "stop":
                self.stop(f"plus d'ouvreur disponible ({self.openers.describe(now)})")
                return True
            waits["fortitude"] = self.openers.resume_eta(now)
        if not self.flame_override:
            fl = self.flames.wait_s(self.clock())
            if fl > 0:
                waits["flammes"] = fl
        if not waits:
            return False
        eta = max(waits.values())
        self.wait_kinds = list(waits)
        self.resume_at = now + eta
        self._wait_start = now
        self._last_wait_log = now
        self.pause(f"attente ({' + '.join(waits)} : {self._wait_details(now)}), "
                   f"reprise auto dans ~{eta / 60:.0f} min ou F8", now, capture=False)
        return True

    def _wait_details(self, now: float) -> str:
        parts = []
        if "fortitude" in self.wait_kinds:
            parts.append(self.openers.describe(now))
        if "flammes" in self.wait_kinds:
            t = self.clock()
            back = ", ".join(time.strftime("%H:%M", time.localtime(b))
                             for b in self.flames.recharge_times(t))
            parts.append(f"{len(self.flames.recharging(t))} flamme(s) en recharge, retour vers {back}")
        return " ; ".join(parts)

    def _on_defeat(self, now: float, st: ScreenState, idle: float) -> None:
        """Défaite : « Rise again » refait le combat perdu, contre une flamme.
        Le bot ne clique JAMAIS « Accept death »."""
        t = self.clock()
        if self.m.defeat_new is None:            # 1re décision sur ce menu
            ack, self._defeat_ack = self._defeat_ack, False
            # Menu revu après notre clic (transition, clic pas pris, pause
            # puis F8) : même défaite. Une vraie nouvelle défaite montre une
            # flamme de moins ; si on ne sait pas compter, on se fie au délai.
            since = t - self._last_flame_t
            if st.flames is not None and self._last_defeat_flames is not None:
                same = since < DEFEAT_SAME_FLAMES_S and st.flames >= self._last_defeat_flames
            else:
                same = since < DEFEAT_SAME_S
            self.m.defeat_new = not same
            if ack:
                self.m.defeat_new = True
                log.info("Rise again autorisé à la main (F8).")
            elif same:
                log.info("Menu de défaite revu juste après Rise again : nouveau clic (même défaite).")
            else:
                self.stats.defeats += 1
                n = len(self.flames.recharging(t))
                log.warning("DÉFAITE : menu Rise again (%s flamme(s) allumée(s), %d en recharge "
                            "d'après l'historique).", st.flames, n)
                self.incident("defaite")
                if self.cfg.defeat_never_stop:
                    pass                          # option : toutes les flammes, voir plus bas
                elif self.flames.limit_reached(t):
                    self.pause(f"défaite alors que {n} flamme(s) sont déjà en recharge : dernière "
                               f"flamme gardée (F8 = Rise again quand même)", now, capture=False)
                    return
                if st.flames is not None and st.flames <= 1 and not self.cfg.defeat_never_stop:
                    self.pause(f"défaite avec {st.flames} flamme allumée : le bot ne l'utilise pas "
                               f"(F8 = Rise again quand même)", now, capture=False)
                    return
        if self.cfg.defeat_never_stop and st.flames == 0:
            # Option « ne jamais s'arrêter » : aucune flamme allumée, on attend sur
            # le menu qu'une revienne (jamais « Accept death »). Garde-fou : pause
            # si rien ne revient dans le délai de recharge (+ 15 min).
            if self.m.defeat_wait_since is None:
                self.m.defeat_wait_since = t
                log.warning("Défaite sans flamme allumée : le bot attend sur le menu qu'une "
                            "flamme revienne (option « ne jamais s'arrêter »).")
            elif t - self.m.defeat_wait_since > self.cfg.flame_recharge_h * 3600 + 900:
                self.pause("défaite : aucune flamme revenue après la recharge prévue "
                           "(F8 = réessayer)", now)
                self.m.defeat_wait_since = None
            return
        before = self.m.clicks_on_screen.get("Rise again", 0)
        self._try_click("Rise again", L.DEFEAT_RISE, now)
        if self.m.defeat_new and before == 0 and self.m.clicks_on_screen.get("Rise again", 0) == 1:
            self._note_flame(t, st.flames)

    def _note_flame(self, t: float, shown: int | None) -> None:
        self._last_flame_t = t
        self._last_defeat_flames = shown
        self.flames.use(t)
        self.flame_override = False
        self.stats.flames_used.append(time.strftime("%H:%M", time.localtime(t)))
        n = len(self.flames.recharging(t))
        self.stats.error(f"défaite : flamme utilisée (Rise again), {n} en recharge")
        if self.flames.limit_reached(t):
            log.warning("%d flammes en recharge : le bot finit ce tour puis attend "
                        "à la sélection d'étage (%s).", n, self._flame_back(t))

    def _on_disarm(self, now: float, st: ScreenState, idle: float) -> None:
        res = self.disarm()
        outcome = getattr(res, "outcome", "?")
        clicks = getattr(res, "clicks", [])
        log.info("Mini-jeu : %s (%d clic(s))", outcome, len(clicks))
        self.openers.note_outcome({"reussi": "réussi" if len(clicks) < 2 else f"{len(clicks) - 1} raté(s) puis réussi",
                                   "piege": "piège"}.get(outcome, outcome))
        self.stats.disarm_bets += sum(1 for c in clicks if c.get("bet") is not None)
        if outcome == "reussi":
            if len(clicks) >= 2:
                self.stats.disarm_ok_second += 1
            else:
                self.stats.disarm_ok_first += 1
        elif outcome == "piege":
            self.stats.disarm_traps += 1
            self.stats.error(f"piège déclenché ({max(len(clicks), 2)} ratés)")
        if getattr(res, "needs_pause", False):
            self.pause(f"mini-jeu : {outcome}", now)
        # Le mini-jeu a pris la main un moment : on repart d'un écran frais.
        self.m.raw_key = None
        self.m.screen = None

    def _on_revive(self, now: float, st: ScreenState, idle: float) -> None:
        """Un compagnon est mort en combat : mini-jeu de résurrection. Le bot
        n'appuie JAMAIS sur Échap ni sur « ⊗ » ici (le perso resterait mort
        jusqu'au retour en ville)."""
        if self.revive is None or self.cfg.revive == "off":
            self.pause("compagnon mort : résurrection désactivée, à toi de jouer", now)
            return
        log.warning("Compagnon mort : mini-jeu de résurrection.")
        res = self.revive()
        outcome = getattr(res, "outcome", "?")
        attempts = getattr(res, "attempts", [])
        clicks = sum(1 for a in attempts if a.get("result") in ("ok", "ko", "ko?"))
        log.info("Résurrection : %s (%d clic(s) chronométré(s))", outcome, clicks)
        self.stats.revive_fails += sum(1 for a in attempts if a.get("result") == "ko")
        failed = any(a.get("result") == "ko" for a in attempts)
        if outcome == "reussi":
            self.stats.revives += 1
            self.dead_companion = None
        elif outcome == "ferme" and not failed:
            # Interface fermée par le jeu sans raté vu (PV intacts) : 18/12, chez le
            # frère, elle s'est fermée 2 s après le clic de départ et personne
            # n'était mort. Le bot ne met plus en pause pour ça. Mais ce n'est pas
            # une réussite sûre (19/12 : fermée puis défaite 30 s plus tard) : pas
            # comptée comme ressuscité.
            log.warning("  résurrection : interface fermée sans clic du bot, résultat "
                        "inconnu : le bot continue.")
        elif outcome == "perso_mort":
            self.stats.error("résurrection ratée : perso principal mort")
        elif outcome != "observation":
            still_open = getattr(res, "still_open", False)
            self.revive_passes += 1
            if still_open and self.revive_passes < REVIVE_MAX_PASSES and (
                    outcome == "delai" or (outcome == "rate" and self.cfg.revive_even_if_mc_dies)):
                log.info("  interface de résurrection toujours ouverte : nouvel essai.")
                self.m.raw_key = None
                self.m.screen = None
                return
            if not self.revive_counted:
                self.stats.revives_missed += 1
                self.revive_counted = True
            why = {"pv_trop_bas": "PV du perso principal trop bas pour tenter",
                   "rate": "essais ratés", "ferme": "interface fermée avant la fin",
                   "delai": "mini-jeu pas lancé"}.get(outcome, outcome)
            if still_open:
                # Elle ne se ferme pas seule (26/12 : 3 h 40 à attendre) : à l'utilisateur.
                self.pause(f"compagnon mort, écran de résurrection toujours ouvert ({why}) : "
                           "à toi de jouer", now)
                self.revive_passes = 0
                self.m.raw_key = None
                self.m.screen = None
                return
            self.stats.error(f"compagnon resté mort ({why})")
            if self.cfg.revive_pause_if_dead:
                self.dead_companion = f"compagnon resté mort ({why}) : à toi de voir (retour en ville)"
        # Le mini-jeu a pris la main un moment : on repart d'un écran frais.
        self.m.raw_key = None
        self.m.screen = None

    def _on_reward(self, now: float, st: ScreenState, idle: float) -> None:
        if now - self.m.screen_since > MAX_REWARD_S:
            self.pause(f"récompenses affichées depuis plus de {MAX_REWARD_S:.0f} s", now)
            return
        if self._since_click("récompense", now) >= self.cfg.reward_click_interval_s:
            self.act.click("récompense", L.REWARD_PANEL)
            self.m.last_click["récompense"] = now
            self.stats.rewards_clicks += 1

    def _on_map(self, now: float, st: ScreenState, idle: float) -> None:
        if self.m.objective == LOCATE:
            if not self.route.locate(st.map_title):
                self.pause("étage illisible sur la grande carte", now)
                return
            self.m.objective = self.route.objective()
            self.m.nav_clicks = 0             # nouvel étage : le clic minimap ne compte pas
            self.m.route_errors = 0
            log.info("Étage : %s → %s.", self.route.floor, self.m.objective.lower())
        if self.m.objective == STAIRS:
            self._map_stairs(now, st)
            return
        if self._since_click("Échap", now) < RETRY_S:
            return
        if self.m.clicks_on_screen.get("Échap", 0) >= MAX_SAME_CLICKS:
            self.pause("la grande carte ne se ferme pas", now)
            return
        log.info("Grande carte ouverte : fermeture (Échap).")
        self.act.key("esc")
        self.m.last_click["Échap"] = now
        self.m.clicks_on_screen["Échap"] = self.m.clicks_on_screen.get("Échap", 0) + 1

    def _map_stairs(self, now: float, st: ScreenState) -> None:
        """Grande carte, direction l'escalier : clic sur sa case, puis sur
        « Auto-Move » qui apparaît juste en dessous (la carte se ferme et le
        groupe y va tout seul)."""
        icon = self.route.stairs_icon()
        clicked = self.m.clicks_on_screen.get("escalier", 0) > 0
        if clicked and "auto_move" in st.map_targets:
            if self._since_click("Auto-Move", now) >= RETRY_S:
                if self.m.clicks_on_screen.get("Auto-Move", 0) >= MAX_MAP_CLICKS:
                    self.pause("« Auto-Move » ne lance pas le déplacement", now)
                    return
                self._click("Auto-Move", st.map_targets["auto_move"], now)
            return
        if icon is None or icon not in st.map_targets:
            floor = self.route.current()
            drags = self.m.clicks_on_screen.get("glisser", 0)
            if (icon is not None and floor is not None and floor.map_drag and not clicked
                    and drags < MAP_DRAGS_DOWN + MAP_DRAGS_UP):
                if self._since_click("glisser", now) >= MAP_DRAG_S:
                    if drags < MAP_DRAGS_DOWN:     # voir le bas : la carte monte
                        self.act.drag("carte vers le bas", L.MAP_DRAG_LOW, L.MAP_DRAG_HIGH)
                    else:                          # voir le haut : la carte descend
                        self.act.drag("carte vers le haut", L.MAP_DRAG_HIGH, L.MAP_DRAG_LOW)
                    self.m.last_click["glisser"] = now
                    self.m.clicks_on_screen["glisser"] = drags + 1
                return
            self.pause(f"escalier introuvable sur la grande carte ({self.route.floor})", now)
            return
        if self._since_click("escalier", now) >= RETRY_S:
            if self.m.clicks_on_screen.get("escalier", 0) >= MAX_MAP_CLICKS:
                self.pause("« Auto-Move » n'apparaît pas près de l'escalier", now)
                return
            self._click("escalier", st.map_targets[icon], now)

    def _on_crystal(self, now: float, st: ScreenState, idle: float) -> None:
        """Menu du cristal de téléportation (il s'ouvre tout seul en arrivant
        dessus) : au retour, « Return » ramène au Dungeon Select."""
        if self.m.objective != EXIT:
            self.pause("menu du cristal ouvert alors que le tour n'est pas fini", now)
            return
        if st.button is None:
            return
        self._try_click("Return", st.button, now)

    def _on_blessing(self, now: float, st: ScreenState, idle: float) -> None:
        """Choix de la bénédiction du jour (après le reset de 16 h / 17 h, à
        chaque passage au cristal tant que l'utilisateur n'a pas choisi) :
        « Do nothing » ramène au menu du cristal. Le choix reste à l'utilisateur."""
        if self.m.objective != EXIT:
            self.pause("choix de bénédiction alors que le tour n'est pas fini", now)
            return
        self._try_click("Do nothing", st.button, now)

    def _flame_back(self, t: float) -> str:
        w = self.flames.wait_s(t)
        return "reprise vers " + time.strftime("%H:%M", time.localtime(t + w)) if w else "pas d'attente"

    # ------------------------------------------------------------- poison
    def _start_cure(self, now: float, slots: tuple[int, ...], kind: str = POISON) -> None:
        """Exploration, groupe arrêté, quelqu'un d'empoisonné ou pétrifié : on
        ouvre la fiche du healer (clic sur sa carte en bas)."""
        if self.cure_rounds >= CURE_MAX_ROUNDS:
            msg = (f"{kind} toujours là après {CURE_MAX_ROUNDS} soins "
                   f"(case(s) {', '.join(map(str, slots))})")
            if kind == STONE:
                self._stone_exit(msg, now)
            else:
                self.pause(msg, now)
            return
        if self.cure is None:
            self.cure = Cure(started=now, seen=slots, kind=kind)
            log.warning("%s : case(s) %s → soin par la case %d (%s).", kind.upper(),
                        ", ".join(map(str, slots)), self._healer(), SPELLS[kind])
            self.incident(kind)
        h = self._healer()
        self._try_click(f"carte healer {h}", L.HUD_CARDS[h], now)

    def _healer(self) -> int:
        return self.cfg.healer_slots[self.cure.healer_pos if self.cure else 0]

    def _next_healer(self, why: str, now: float) -> None:
        """Ce healer ne peut pas soigner (MP, sort absent) : on ferme sa fiche
        et on recommence avec le suivant de la liste ; pause s'il n'y en a plus."""
        c = self.cure
        c.tried.append(f"case {self._healer()} : {why}")
        self.stats.error(f"{c.kind} : healer case {self._healer()} : {why}")
        if c.healer_pos + 1 >= len(self.cfg.healer_slots):
            msg = f"{c.kind} pas soigné, plus de healer possible (" + " ; ".join(c.tried) + ")"
            if c.kind == STONE:
                self._stone_exit(msg, now)
            else:
                self.pause(msg, now)
                self.cure = None
            return
        c.healer_pos += 1
        log.warning("  case %d : %s → healer suivant, case %d.",
                    self.cfg.healer_slots[c.healer_pos - 1], why, self._healer())
        c.leaving = True
        c.started = now
        c.target_clicks.clear()
        c.scrolls = c.spell_clicks = 0
        self._esc(now)

    def _end_cure(self) -> None:
        """Retour en exploration après la fiche du healer."""
        c, self.cure = self.cure, None
        if c is None:
            return
        if c.leaving and not c.done:
            c.leaving = False             # fiche fermée : on reprend avec le healer suivant
            self.cure = c
            return
        if c.done and c.kind == POISON and not c.cured:
            self.cure_rounds = 0          # fausse alerte : rien n'a été soigné
            return
        if c.done:
            if c.kind == STONE:
                self.stats.stone_cures += len(c.cured)
            else:
                self.stats.poison_cures += len(c.cured)
            self.cure_rounds += 1
            log.info("%s soigné(e) (case(s) %s).", c.kind.capitalize(),
                     ", ".join(map(str, sorted(c.cured))) or "—")
        else:
            self.cure_rounds += 1
            log.warning("Retour en exploration avant la fin du soin (%s).", c.kind)
            self.stats.error(f"soin ({c.kind}) interrompu")

    def _stone_exit(self, why: str, now: float) -> None:
        """Pétrification que personne ne soigne : elle tue. On abandonne le
        tour, on sort par la Sortie (→ cristal → Return), puis arrêt du bot."""
        log.error("PÉTRIFICATION non soignée (%s) : sortie immédiate puis arrêt.", why)
        self.stats.error(f"pétrification : {why}")
        self.cure = None
        self.stone_exit = True
        self.route.returning = True
        self.m.objective = EXIT
        self.m.nav_clicks = 0

    def _esc(self, now: float) -> None:
        """Échap (fermer une fenêtre), avec garde-fou."""
        if self._since_click("Échap", now) < ESC_EVERY_S:
            return
        if self.m.clicks_on_screen.get("Échap", 0) >= MAX_SAME_CLICKS:
            self.pause(f"l'écran « {self.m.screen.value if self.m.screen else '?'} » "
                       f"ne se ferme pas avec Échap", now)
            return
        self.act.key("esc")
        self.m.last_click["Échap"] = now
        self.m.clicks_on_screen["Échap"] = self.m.clicks_on_screen.get("Échap", 0) + 1

    def _curing(self) -> bool:
        return self.cure is not None and not self.cure.done and not self.cure.leaving

    def _on_char_sheet(self, now: float, st: ScreenState, idle: float) -> None:
        if self._curing():
            self._try_click("onglet Spells", L.SHEET_SPELLS_TAB, now)
        elif self._cleaning():
            self._try_click("onglet Inventory", L.INVENTORY_TAB, now)
        elif self.clean is not None:          # vidage fini : on referme la fiche
            self._try_click("fermer la fiche", L.SHEET_CLOSE, now)
        else:
            self._esc(now)            # fiche ouverte sans raison (ou soin fini) : on la ferme

    def _on_spell_list(self, now: float, st: ScreenState, idle: float) -> None:
        if not self._curing():
            self._esc(now)
            return
        c = self.cure
        spell = SPELLS[c.kind]
        box = st.reinikus_box if c.kind == STONE else st.spell_box
        if box is not None:
            # Cliqué mais pas de fenêtre de cible : sort grisé, MP insuffisants.
            if c.spell_clicks >= SPELL_MAX_CLICKS:
                if self._since_click(spell, now) >= SPELL_NO_TARGET_S:
                    self._next_healer(f"{spell} ne s'ouvre pas (MP ?)", now)
                return
            if self._since_click(spell, now) < SPELL_NO_TARGET_S:
                return
            c.spell_clicks += 1
            self.act.click(spell, box)
            self.m.last_click[spell] = now
            return
        # Pas visible : on fait défiler la liste (haut, puis bas).
        if self._since_click("molette", now) < SCROLL_EVERY_S:
            return
        if c.scrolls >= SCROLL_TOTAL_STEPS:
            self._next_healer("LATUMOFIS niveau 1 introuvable" if c.kind == POISON
                              else "REINIKUS introuvable", now)
            return
        c.scrolls += 1
        notches = SCROLL_NOTCHES if c.scrolls <= SCROLL_UP_STEPS else -SCROLL_NOTCHES
        self.act.scroll("liste des sorts", L.SPELL_SCROLL_AT, notches)
        self.m.last_click["molette"] = now

    def _on_spell_target(self, now: float, st: ScreenState, idle: float) -> None:
        if not self._curing():
            self._esc(now)
            return
        c = self.cure
        if self._since_click("cible", now) < CURE_CHECK_S:
            return
        hit = st.stoned if c.kind == STONE else st.poisoned
        if hit:
            c.clear_since = None
        else:
            if c.kind == POISON and not c.target_clicks:
                # Personne à soigner : fausse alerte ? (laisser la fenêtre finir de s'afficher)
                if c.clear_since is None:
                    c.clear_since = now
                if now - c.clear_since < CURE_CLEAR_S:
                    return
            c.done = True
            c.cured |= set(c.target_clicks)
            if c.kind == POISON:
                # La fenêtre du sort fait foi : ces cases ne sont pas empoisonnées.
                for s in set(c.seen) - c.cured:
                    self.false_poison[s] = now + FALSE_POISON_S
                    log.info("  case %d : fausse alerte, pas de poison ; ignorée %.0f min.",
                             s, FALSE_POISON_S / 60)
            log.info("  plus personne d'atteint (%s) : fermeture (Échap ×2).", c.kind)
            self._esc(now)
            return
        slot = hit[0]
        n = c.target_clicks.get(slot, 0)
        if n >= CURE_MAX_TRIES:
            self._next_healer(f"case {slot} toujours atteinte après {n} sorts (MP ?)", now)
            return
        c.target_clicks[slot] = n + 1
        self.act.click(f"soigner case {slot}", L.SPELL_TARGETS[slot])
        self.m.last_click["cible"] = now

    # ------------------------------------------------- vidage des inventaires
    def _clean_due(self) -> bool:
        every = self.profile.clear_inventory_every
        if not every:
            return False
        if self.clean is not None:
            return not self.clean.finished
        if self.cleaned_run is None:          # au lancement, avant le 1er tour
            return True
        return self.stats.runs % every == 0 and self.stats.runs != self.cleaned_run

    def _cleaning(self) -> bool:
        return self.clean is not None and not self.clean.finished

    def _end_clean(self, now: float) -> None:
        c = self.clean
        self.clean = None
        self.cleaned_run = self.stats.runs
        self.stats.inventory_cleanups += 1
        self.stats.items_stored += c.stored
        log.info("Vidage terminé : %d objet(s) rangé(s) en %.0f s.", c.stored, now - c.started)

    def _on_inventory(self, now: float, st: ScreenState, idle: float) -> None:
        if self._cleaning():
            self._try_click("Item List", L.ITEM_LIST_BUTTON, now)
        else:
            self._try_click("fermer la fiche", L.SHEET_CLOSE, now)

    def _on_item_list(self, now: float, st: ScreenState, idle: float) -> None:
        """Fenêtre Item List : on sélectionne chaque objet SANS « E » jaune
        (non équipé), puis « Put in Storage » ; puis l'onglet du perso
        suivant. Deux persos d'affilée sans rien à ranger : les suivants sont
        vides aussi, on referme. On ne touche jamais aux lignes équipées, ni à
        « Discard »."""
        c = self.clean
        if c is None or c.finished:
            self._try_click("Close", L.ITEM_LIST_CLOSE, now)
            return
        if now - c.started > CLEAN_MAX_S:
            self.pause(f"vidage des inventaires pas terminé en {CLEAN_MAX_S:.0f} s", now)
            return
        if now - c.tab_at < TAB_SETTLE_S:
            return
        free = [r for r in st.items if not r.equipped]
        if c.put_at is not None:
            if st.button is None and not any(r.selected for r in free):
                c.stored += c.put_count
                c.stored_here = True
                c.put_at = None
                log.info("  perso %d : %d objet(s) rangé(s).", c.slot, c.put_count)
            elif now - c.put_at > PUT_CHECK_S:
                self.stop("vidage des inventaires : « Put in Storage » sans effet "
                          "(stockage plein ?)")
                return
            else:
                return
        unselected = [r for r in free if not r.selected]
        if unselected:
            if self._since_click("objet", now) < ROW_CLICK_S:
                return
            row = unselected[0]
            n = c.row_clicks.get(round(row.cy), 0)
            if n >= MAX_ROW_CLICKS:
                self.pause("vidage : un objet ne se sélectionne pas", now)
                return
            c.row_clicks[round(row.cy)] = n + 1
            self._click("objet", row.click_box, now)
            return
        if free:                               # tout est sélectionné
            if st.button is None or self._since_click("Put in Storage", now) < RETRY_S:
                return
            c.put_at, c.put_count = now, len(free)
            c.row_clicks = {}
            self._click("Put in Storage", st.button, now)
            return
        # Plus rien à ranger chez ce perso.
        c.empty_streak = 0 if c.stored_here else c.empty_streak + 1
        if c.empty_streak >= 2 or c.slot >= 6:
            c.finished = True
            self._try_click("Close", L.ITEM_LIST_CLOSE, now)
            return
        c.slot += 1
        c.stored_here = False
        c.row_clicks = {}
        c.tab_at = now
        self._click(f"onglet perso {c.slot}", L.ITEM_TABS[c.slot], now)

    def _on_network_error(self, now: float, st: ScreenState, idle: float) -> None:
        """« An error has occurred. Please check your network connection… » :
        clic « Retry », de plus en plus espacé, puis pause."""
        if self.network_clicks and now - self.network_seen > NETWORK_OK_S:
            self.network_clicks = 0
        self.network_seen = now
        last = max(self.m.screen_since, self.m.last_click.get("Retry", -1e9))
        if self.network_clicks >= len(NETWORK_DELAYS_S):
            if now - last > NETWORK_DELAYS_S[-1]:
                n, self.network_clicks = self.network_clicks, 0
                self.pause(f"erreur réseau du jeu : « Retry » cliqué {n} fois sans effet", now)
            return
        if now - last < NETWORK_DELAYS_S[self.network_clicks]:
            return
        self.network_clicks += 1
        self._last_progress = now
        log.warning("Erreur réseau du jeu : clic « Retry » (%d/%d).", self.network_clicks,
                    len(NETWORK_DELAYS_S))
        if self.network_clicks == 1:
            self.stats.error("erreur réseau du jeu (« Retry »)")
        self._click("Retry", L.NETWORK_RETRY, now)

    def _on_unknown(self, now: float, st: ScreenState, idle: float) -> None:
        if self._cleaning() and now - self.m.screen_since > CLEAN_UNKNOWN_S:
            self.stop("vidage des inventaires : écran inattendu (stockage plein ?)")
            return
        # Juste après un combat, l'écran peut rester « inconnu » longtemps :
        # animation de mort avant le menu Rise again.
        after_battle = self.m.screen_since - self.m.last_battle_seen < 2.0
        limit = MAX_UNKNOWN_AFTER_BATTLE_S if after_battle else MAX_UNKNOWN_S
        if now - self.m.screen_since > limit:
            self.pause(f"écran inconnu depuis plus de {limit:.0f} s", now)
