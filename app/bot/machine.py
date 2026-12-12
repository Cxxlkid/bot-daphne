"""Machine à états du bot (docs/CONCEPTION.md §4).

`Bot.step()` reçoit l'écran reconnu et l'immobilité du groupe, et décide de
l'action. Les entrées (clics, touches), le mini-jeu et les captures
d'incident passent par des fonctions fournies de l'extérieur. Ce module ne
touche donc ni à Windows ni au jeu, et se teste avec des écrans simulés
(tests/test_machine.py).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Protocol

from app.bot.config import Config
from app.bot.openers import Openers
from app.bot.stats import Stats
from app.core import layout as L
from app.core.layout import Box
from app.vision.screens import Screen, ScreenState

log = logging.getLogger("bot")

DEBOUNCE_S = 0.3             # un écran doit être stable ce temps avant d'agir
RETRY_S = 2.0                # délai minimal entre deux clics identiques
MAX_SAME_CLICKS = 3          # clics sans effet sur un même écran avant la pause
FLOOR_RETRY_S = 15.0         # sélection d'étage : nouvel essai si rien ne se passe
BATTLE_BUTTON_RETRY_S = 1.5  # Spd / Auto : vérifier avant de recliquer
NEW_BATTLE_GAP_S = 10.0      # combat revu après ce délai = nouveau combat
MAX_NAV_CLICKS = 5           # clics coffre / sortie sans mouvement avant la pause
MOVING_IDLE_S = 1.0          # immobile depuis moins que ça = le groupe bouge
MAX_LOADING_S = 45.0
MAX_REWARD_S = 30.0
MAX_UNKNOWN_S = 15.0
OPENER_REFUSED_S = 3.0       # « Who will open it? » encore là X s après le clic : ouvreur refusé
HEART_READ_TIMEOUT_S = 5.0   # cœurs illisibles plus longtemps : pause
WAIT_LOG_S = 60.0
MAX_HEART_DROP = 15          # baisse plus forte entre deux coffres = lecture invraisemblable (un piège coûte 6–7)            # attente de fortitude : un point dans le journal par minute

CHEST, EXIT = "COFFRE", "SORTIE"


class Actuator(Protocol):
    def click(self, name: str, box: Box) -> None: ...
    def key(self, name: str) -> None: ...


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
    floor_clicks: int = 0
    battle_start: float = 0.0
    last_battle_seen: float = -1e9
    battle_clicks: dict[str, int] = field(default_factory=dict)   # Spd / Auto, par combat
    opener_clicked: int | None = None     # ouvreur cliqué sur l'écran « Who will open it? » en cours
    doubt_saved: bool = False             # capture d'un cœur douteux déjà faite pour ce coffre


class Bot:
    def __init__(self, cfg: Config, act: Actuator, stats: Stats,
                 disarm: Callable[[], object], incident: Callable[[str], None],
                 motion_reset: Callable[[float], None], start: float,
                 read_hearts: Callable[[list[int]], dict] | None = None):
        self.cfg = cfg
        self.act = act
        self.stats = stats
        self.disarm = disarm
        self.incident = incident
        self.motion_reset = motion_reset
        self.read_hearts = read_hearts
        self.openers = Openers(cfg, stats)
        self.no_opener = False            # plus d'ouvreur : finir le tour sans ouvrir
        self.resume_at: float | None = None   # attente de fortitude : reprise automatique
        self._wait_start: float | None = None
        self._last_wait_log = 0.0
        self.m = Memory()
        self.start = start
        self.paused: str | None = None    # raison de la pause, None = en marche
        self.stopped: str | None = None   # raison de l'arrêt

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

    def resume(self, now: float) -> None:
        log.info("Reprise.")
        if self.resume_at is not None:
            waited = max(0.0, now - (self._wait_start or now))
            self.stats.heart_wait_min += waited / 60
            self.resume_at = None
            self.no_opener = False        # on retente : les cœurs seront relus au prochain coffre
        elif self.paused and "cœur" in self.paused:
            self.openers.hearts.clear()   # l'utilisateur a vérifié : on repart des cœurs affichés
        self.paused = None
        objective = self.m.objective
        self.m = Memory(objective=objective)   # repart de zéro, sauf l'objectif
        self.motion_reset(now)

    def stop(self, reason: str) -> None:
        self.stopped = reason
        log.info("ARRÊT : %s", reason)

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
                return
            if now < self.resume_at:
                if now - self._last_wait_log >= WAIT_LOG_S:
                    self._last_wait_log = now
                    log.info("  attente de fortitude : %s, reprise dans ~%.0f min",
                             self.openers.describe(now), (self.resume_at - now) / 60)
                return
            log.info("Fortitude remontée (%s).", self.openers.describe(now))
            self.resume(now)
        if self.cfg.stop_after_minutes and now - self.start > self.cfg.stop_after_minutes * 60:
            self.stop(f"durée atteinte ({self.cfg.stop_after_minutes:g} min)")
            return

        # Anti-rebond : on n'agit que sur un écran stable depuis DEBOUNCE_S.
        key = str(st)
        if key != self.m.raw_key:
            self.m.raw_key, self.m.raw_since = key, now
        if now - self.m.raw_since < DEBOUNCE_S:
            return

        if st.screen != self.m.screen:
            self._enter(st.screen, now)
            if self.stopped:          # arrêt décidé en entrant (N tours faits)
                return
        handler = getattr(self, f"_on_{st.screen.name.lower()}")
        handler(now, st, idle_for)

    def _enter(self, screen: Screen, now: float) -> None:
        prev = self.m.screen
        log.info("écran : %s", screen.value)
        self.m.screen = screen
        self.m.screen_since = now
        self.m.clicks_on_screen = {}
        if screen not in (Screen.BATTLE, Screen.UNKNOWN):
            # Le combat est fini (exploration, coffre…) : le prochain sera un
            # nouveau combat, même s'il arrive quelques secondes après.
            self.m.last_battle_seen = -1e9
        if screen == Screen.EXPLORATION:
            self.m.floor_clicks = 0
            self.motion_reset(now)
            if prev not in (Screen.EXPLORATION, Screen.NO_TREASURE, Screen.MAP, None):
                self.m.nav_clicks = 0      # on revient d'un combat / coffre : progrès
        if screen == Screen.DUNGEON_SELECT and self.m.objective == EXIT:
            self.stats.runs += 1
            self.m.objective = CHEST
            log.info("=== Tour %d terminé. %s", self.stats.runs, self.stats.summary())
            if self.cfg.stop_after_runs and self.stats.runs >= self.cfg.stop_after_runs:
                self.stop(f"{self.stats.runs} tours faits")
        if screen == Screen.WHO_OPENS:
            self.m.opener_clicked = None
            self.m.doubt_saved = False
            self.openers.reset_reading()

    # ------------------------------------------------------------- écrans
    def _on_loading(self, now: float, st: ScreenState, idle: float) -> None:
        if now - self.m.screen_since > MAX_LOADING_S:
            self.pause(f"chargement de plus de {MAX_LOADING_S:.0f} s", now)

    def _on_dungeon_select(self, now: float, st: ScreenState, idle: float) -> None:
        if self.no_opener:
            self._wait_for_hearts(now)
            return
        if self._since_click("étage", now) < FLOOR_RETRY_S:
            return
        if self.m.floor_clicks >= MAX_SAME_CLICKS:
            self.pause("la sélection d'étage ne mène pas à l'exploration", now)
            return
        idx = self.cfg.floor_index(self.stats.runs)
        if idx >= len(L.FLOOR_BUTTONS):
            self.stop(f"étage n° {idx + 1} : position du bouton inconnue")
            return
        self.m.floor_clicks += 1
        self._click("étage", L.FLOOR_BUTTONS[idx], now)

    def _on_exploration(self, now: float, st: ScreenState, idle: float) -> None:
        # `idle` = temps depuis le dernier VRAI mouvement vu sur la minimap.
        if idle < MOVING_IDLE_S:
            self.m.nav_clicks = 0                 # le groupe bouge
        # On compte l'immobilité depuis l'arrivée sur l'écran et depuis notre
        # dernier clic au plus tôt (le groupe met un instant à démarrer).
        waited = min(idle, now - self.m.screen_since, self._since_click("déplacement", now))
        if waited < self.cfg.idle_detect_s:
            return
        if self.m.nav_clicks >= MAX_NAV_CLICKS:
            self.pause(f"{MAX_NAV_CLICKS} clics {self.m.objective.lower()} sans mouvement", now)
            return
        self.m.nav_clicks += 1
        box = L.ICON_CHEST if self.m.objective == CHEST else L.ICON_EXIT
        self.act.click(f"icône {self.m.objective.lower()}", box)
        self.m.last_click["déplacement"] = now

    def _on_no_treasure(self, now: float, st: ScreenState, idle: float) -> None:
        if self.m.objective != EXIT:
            log.info("Plus de coffre : direction la sortie.")
            self.m.objective = EXIT
            self.m.nav_clicks = 0
            self.m.last_click.pop("déplacement", None)

    def _on_battle(self, now: float, st: ScreenState, idle: float) -> None:
        if now - self.m.last_battle_seen > NEW_BATTLE_GAP_S:
            self.stats.battles += 1
            self.m.battle_start = now
            self.m.last_click.pop("Spd", None)
            self.m.last_click.pop("Auto", None)
            self.m.battle_clicks = {}     # un combat clignote parfois en « inconnu » : compteur par combat
        self.m.last_battle_seen = now
        if now - self.m.battle_start > self.cfg.max_battle_duration_s:
            self.pause(f"combat de plus de {self.cfg.max_battle_duration_s:.0f} s", now)
            return
        if st.spd_on is False:
            self._try_click("Spd", L.BATTLE_SPD, now, BATTLE_BUTTON_RETRY_S, self.m.battle_clicks)
        elif st.auto_on is False:
            self._try_click("Auto", L.BATTLE_AUTO, now, BATTLE_BUTTON_RETRY_S, self.m.battle_clicks)

    def _on_chest_prompt(self, now: float, st: ScreenState, idle: float) -> None:
        if self.no_opener:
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
        if any(readings[s].uncertain for s in slots) and not self.m.doubt_saved:
            self.m.doubt_saved = True
            log.info("  cœur lu avec un chiffre douteux : %s (capture enregistrée)", values)
            self.incident("coeur douteux")
        implausible = self._implausible(now, values)
        if implausible:
            values = {s: (None if s in implausible else v) for s, v in values.items()}
        stable = self.openers.observe(now, values)
        if stable is not None and all(v is not None for v in stable.values()):
            return stable                          # illisible n'est pas « trop bas » : on attend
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

    def _wait_for_hearts(self, now: float) -> None:
        """Sélection d'étage après un tour sans ouvreur."""
        if self.cfg.when_no_opener == "stop":
            self.stop(f"plus d'ouvreur disponible ({self.openers.describe(now)})")
            return
        eta = self.openers.resume_eta(now)
        self.resume_at = now + eta
        self._wait_start = now
        self._last_wait_log = now
        self.pause(f"attente de fortitude ({self.openers.describe(now)}), "
                   f"reprise auto dans ~{eta / 60:.0f} min ou F8", now, capture=False)

    def _on_disarm(self, now: float, st: ScreenState, idle: float) -> None:
        res = self.disarm()
        outcome = getattr(res, "outcome", "?")
        clicks = getattr(res, "clicks", [])
        log.info("Mini-jeu : %s (%d clic(s))", outcome, len(clicks))
        self.openers.note_outcome({"reussi": "réussi" if len(clicks) < 2 else "1 raté puis réussi",
                                   "piege": "piège"}.get(outcome, outcome))
        self.stats.disarm_bets += sum(1 for c in clicks if c.get("bet") is not None)
        if outcome == "reussi":
            if len(clicks) >= 2:
                self.stats.disarm_ok_second += 1
            else:
                self.stats.disarm_ok_first += 1
        elif outcome == "piege":
            self.stats.disarm_traps += 1
            self.stats.error("piège déclenché (2 ratés)")
        if getattr(res, "needs_pause", False):
            self.pause(f"mini-jeu : {outcome}", now)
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
        if self._since_click("Échap", now) < RETRY_S:
            return
        if self.m.clicks_on_screen.get("Échap", 0) >= MAX_SAME_CLICKS:
            self.pause("la grande carte ne se ferme pas", now)
            return
        log.info("Grande carte ouverte : fermeture (Échap).")
        self.act.key("esc")
        self.m.last_click["Échap"] = now
        self.m.clicks_on_screen["Échap"] = self.m.clicks_on_screen.get("Échap", 0) + 1

    def _on_unknown(self, now: float, st: ScreenState, idle: float) -> None:
        if now - self.m.screen_since > MAX_UNKNOWN_S:
            self.pause(f"écran inconnu depuis plus de {MAX_UNKNOWN_S:.0f} s", now)
