"""Solveur du mini-jeu de désamorçage.

Principe (cf. docs/CONCEPTION.md §5) :
- le curseur avance à vitesse constante, d'un pas fixe par image du jeu (60 i/s) ;
- après un clic, le curseur ne se fige pas net : le jeu réagit à l'image
  suivante OU une image plus tard (r = 0 ou 1, variable même pour le bot),
  puis le curseur FREINE sur une distance fixe pour sa vitesse (±1 px,
  mesurée le 12/12 en direct). C'est la position d'arrêt qui compte ;
- modèle « freinage » (défaut) : arrêt = vu + sens × (freinage + r × pas).
  On vise le MILIEU des deux arrêts possibles : quel que soit r, on tombe à
  ½ pas au plus du point visé ;
- modèle « k » (ancien, pour la simulation hors jeu) : arrêt = image n + k ;
- à chaque nouvelle image, on prédit le point d'arrêt ; si c'est le passage le
  plus proche du centre d'une zone ET que le pire cas reste dans la zone, on
  clique. Sinon on attend un passage plus favorable (le temps est illimité).

Le solveur ne fait aucune entrée lui-même : il reçoit les lectures de la jauge
(app.vision.disarm_gauge.read_gauge) avec leur horodatage et répond CLICK ou
None. Il est ainsi testable hors jeu sur les enregistrements.
Toutes les positions sont en pixels de l'image de la barre (largeur w).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

import numpy as np

FRAME_S = 1 / 60

# Bordure lumineuse comptée comme réussie au-delà du bord orange, en fraction
# de la largeur de barre (mesuré : ~7 px sur 763 px).
EDGE_TOLERANCE = 0.009

# Distance de freinage après le clic, pour chacune des 5 vitesses du jeu.
# (pas par image, freinage), en fraction de la largeur de barre (763 px en
# 1440p). Mesuré sur 28 clics (12/12) : ±1 px pour 13,5 / 17 / 22,5 px par
# image ; les deux vitesses lentes sont moins sûres (début du freinage
# difficile à distinguer de la vitesse normale).
BRAKE_TABLE = [
    (0.0111, 0.0747),   # 8,5 px/image  → ~57 px   (à confirmer)
    (0.0138, 0.0786),   # 10,5 px/image → ~60 px   (à confirmer)
    (0.0177, 0.1189),   # 13,5 px/image → 90,7 px
    (0.0222, 0.1166),   # 16,9 px/image → 89 px
    (0.0295, 0.1300),   # 22,5 px/image → 99,2 px
]
# Marge pour l'erreur sur le freinage lui-même (px de barre 763 → fraction).
BRAKE_ERROR = 0.0026    # ~2 px
# Jauge absente depuis X s = vraiment partie. Une seule image mal lue suffisait
# à abandonner : avec de grandes zones (coffre facile, PC du frère le 17/12),
# 117 mini-jeux sur 125 finissaient en « jauge disparue » au bout d'1 s.
GONE_CONFIRM_S = 0.5


def brake_distance(step_frac: float) -> float:
    """Freinage (fraction de barre) de la vitesse connue la plus proche."""
    return min(BRAKE_TABLE, key=lambda e: abs(e[0] - step_frac))[1]


class Phase(str, Enum):
    WAIT_ZONES = "attente_zones"     # animation d'apparition des zones
    TRACK = "suivi"                  # mesure du curseur, recherche du bon passage
    CLICKED = "clic_envoye"          # clic parti, on attend le gel du curseur
    FROZEN = "fige"                  # curseur figé : réussite ou échec ?
    DONE = "termine"


@dataclass
class Zone:
    a: float
    b: float

    @property
    def center(self) -> float:
        return (self.a + self.b) / 2

    @property
    def half(self) -> float:
        return (self.b - self.a + 1) / 2


@dataclass
class ClickPlan:
    """Décision de clic, avec ce qu'on attend (pour mesurer le délai après)."""
    t: float
    x_seen: float
    direction: int
    step: float
    predicted_x: float
    zone: Zone
    spread: float = 0.0     # ± incertitude sur l'arrêt (½ pas en modèle freinage)


@dataclass
class SolverEvent:
    kind: str            # "click", "frozen", "fail", "success", "latency"
    t: float
    data: dict = field(default_factory=dict)


def merge_runs(zones: list[tuple[int, int]], gap: float) -> list[Zone]:
    out: list[list[float]] = []
    for a, b in sorted(zones):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [Zone(a, b) for a, b in out]


class ZoneTracker:
    """Zones « vraies » de la jauge.

    Deux pièges mesurés sur les enregistrements :
    - au début, les zones grandissent (animation d'apparition) ;
    - quand le curseur blanc passe sur une zone, elle s'illumine et n'est plus
      vue comme orange (elle disparaît ou se coupe en morceaux).
    On n'accepte donc une mesure que si le curseur est loin de toutes les
    zones, et on ne déclare les zones stables qu'après 0,3 s sans changement.
    """

    def __init__(self, bar_width: int, stable_s: float = 0.3):
        self.w = bar_width
        self.gap = max(3.0, 0.02 * bar_width)
        self.far = max(12.0, 0.025 * bar_width)
        self.stable_s = stable_s
        self.zones: list[Zone] = []        # dernière mesure acceptée
        self.since = 0.0
        self.stable: list[Zone] = []       # zones validées

    def feed(self, t: float, raw: list[tuple[int, int]], cursor_x: float | None) -> list[Zone]:
        if cursor_x is None:
            return self.stable
        zs = merge_runs(raw, self.gap)
        # Référence pour « le curseur est-il près d'une zone ? » : les zones déjà
        # connues, sinon une zone cachée sous le curseur passerait inaperçue.
        ref = self.stable or self.zones or zs
        if not zs or any(z.a - self.far <= cursor_x <= z.b + self.far for z in ref + zs):
            return self.stable
        same = len(zs) == len(self.zones) and all(
            abs(z.a - o.a) <= 1.5 and abs(z.b - o.b) <= 1.5 for z, o in zip(zs, self.zones))
        if not same:
            self.zones, self.since = zs, t
        elif t - self.since >= self.stable_s:
            self.stable = zs
        return self.stable

    def reset(self) -> None:
        self.zones, self.stable, self.since = [], [], 0.0


class DisarmSolver:
    def __init__(self, bar_width: int, latency_frames: float = 3,
                 safety: float = 0.6, edge_tolerance: float = EDGE_TOLERANCE,
                 model: str = "freinage"):
        self.w = bar_width
        self.k = latency_frames           # modèle « k » uniquement
        self.model = model
        # Pari (coffres durs) : si on suppose une réaction connue (0 ou 1
        # image), on vise cet arrêt-là, avec la seule erreur de freinage.
        # None = viser le milieu des deux arrêts possibles (sûr).
        self.bet_reaction: int | None = None
        self.safety = safety              # part de la tolérance qu'on s'autorise
        self.tol = edge_tolerance * bar_width
        self.gap = max(3.0, 0.02 * bar_width)   # fusion des morceaux de zone
        self.phase = Phase.WAIT_ZONES
        self.events: list[SolverEvent] = []
        self.attempts = 0
        self._reset_tracking()
        self.tracker = ZoneTracker(bar_width)
        self._plan: ClickPlan | None = None
        self._frozen_x: float | None = None
        self._frozen_since = 0.0
        self._track_start = 0.0
        self._fit_x = 0.0
        self._inactive_since: float | None = None
        # Décalage appris sur CE coffre (px, dans le sens du mouvement) : un essai
        # raté avec un écart énorme se répète à l'identique (+93 à +105 px quatre
        # fois de suite chez le frère, 17/12 → piège) ; l'essai suivant en tient compte.
        self.correction = 0.0

    # ----------------------------------------------------------------- état
    def _reset_tracking(self) -> None:
        self.pts: list[tuple[float, float]] = []   # (t, x) des nouvelles images
        self._last_x: float | None = None
        self._last_change_t = 0.0

    # --------------------------------------------------------------- entrée
    def update(self, t: float, active: bool, zones: list[tuple[int, int]],
               cursor_x: float | None) -> str | None:
        """À appeler à chaque capture de la jauge. Renvoie "CLICK" quand il
        faut cliquer sur Disarm immédiatement, sinon None."""
        if self.phase == Phase.DONE:
            return None
        if not active:
            if self._inactive_since is None:
                self._inactive_since = t
            if t - self._inactive_since < GONE_CONFIRM_S:
                return None
            if self.phase in (Phase.FROZEN, Phase.CLICKED):
                self._event("success" if self.phase == Phase.FROZEN else "gone", t)
            self.phase = Phase.DONE
            return None

        self._inactive_since = None
        new_frame = cursor_x is not None and (
            self._last_x is None or abs(cursor_x - self._last_x) > 0.5)
        if new_frame:
            self._last_x = cursor_x
            self._last_change_t = t

        if self.phase in (Phase.WAIT_ZONES, Phase.TRACK):
            self.tracker.feed(t, zones, cursor_x)

        if self.phase == Phase.WAIT_ZONES:
            if self.tracker.stable:
                self.phase = Phase.TRACK
                self._track_start = t
            if new_frame:
                self.pts.append((t, cursor_x))
            return None

        if self.phase == Phase.TRACK:
            if not new_frame:
                return None
            self.pts.append((t, cursor_x))
            self.pts = self.pts[-12:]
            plan = self._decide(t, cursor_x)
            if plan is not None:
                self._plan = plan
                self.phase = Phase.CLICKED
                self.attempts += 1
                self._event("click", t, {
                    "x_seen": round(plan.x_seen, 1), "predicted": round(plan.predicted_x, 1),
                    "zone": (plan.zone.a, plan.zone.b), "step": round(plan.step, 1),
                    "dir": plan.direction, "k": self.k})
                return "CLICK"
            return None

        if self.phase == Phase.CLICKED:
            # Le curseur se fige quand il ne bouge plus pendant 4 images.
            if t - self._last_change_t >= 4 * FRAME_S and self._last_x is not None:
                self._frozen_x = self._last_x
                self._frozen_since = self._last_change_t
                self.phase = Phase.FROZEN
                self._measure_latency(t)
            return None

        if self.phase == Phase.FROZEN:
            if new_frame and self._frozen_x is not None and abs(cursor_x - self._frozen_x) > 2:
                # Le curseur repart : essai raté.
                self._event("fail", t, {"frozen_x": self._frozen_x})
                self.phase = Phase.WAIT_ZONES
                self.tracker.reset()   # les zones s'élargissent au 2e essai
                self._reset_tracking()
                self.pts.append((t, cursor_x))
                self._last_x = cursor_x
                self._last_change_t = t
            return None
        return None

    # ------------------------------------------------------------ décision
    def motion(self) -> tuple[int, float] | None:
        """(direction, pas par image) si le mouvement est régulier, sinon None."""
        if len(self.pts) < 4:
            return None
        ts = np.array([p[0] for p in self.pts[-8:]])
        xs = np.array([p[1] for p in self.pts[-8:]])
        frames = np.round(np.diff(ts) / FRAME_S)
        if (frames < 1).any():
            return None
        steps = np.diff(xs) / frames
        signs = np.sign(steps)
        if signs[-1] == 0:
            return None
        # On ne garde que les images depuis le dernier rebond (même sens), en
        # tolérant quelques images manquées (curseur invisible près des bords).
        keep = 1
        while keep < len(steps) and signs[-1 - keep] == signs[-1] and frames[-1 - keep] <= 4:
            keep += 1
        if frames[-1] > 4 or keep < 3:
            return None
        ts, xs, frames = ts[-keep - 1:], xs[-keep - 1:], frames[-keep:]
        # Droite ajustée (position en fonction du numéro d'image) : la mesure
        # du curseur bouge de ±1 px d'une image à l'autre, la droite lisse ça.
        n = np.concatenate(([0.0], np.cumsum(frames)))
        slope, icpt = np.polyfit(n, xs, 1)
        resid = np.abs(xs - (slope * n + icpt))
        if resid.max() > max(2.0, 0.1 * abs(slope)):
            return None
        self._fit_x = float(slope * n[-1] + icpt)   # position lissée de la dernière image
        return int(np.sign(slope)), float(abs(slope))

    def _decide(self, t: float, x: float) -> ClickPlan | None:
        m = self.motion()
        if m is None or not self.tracker.stable:
            return None
        d, step = m
        x = self._fit_x
        offset, spread = self.landing(step)
        offset += self.correction
        target = x + d * offset
        # ne jamais viser au-delà d'un rebond (arrêt le plus lointain compris)
        if not (step <= target - spread and target + spread <= self.w - step):
            return None
        for z in self.tracker.stable:
            dist = target - z.center
            # Grande zone (coffre facile) : arrêt prévu largement dedans, même
            # avec une image d'erreur en plus → on clique sans attendre le
            # passage au centre (jusqu'à 80 s d'attente sur le PC du frère).
            if abs(dist) + spread + step <= z.half:
                return ClickPlan(t, x, d, step, target, z, spread)
            # Ce passage est-il le plus proche du centre ?
            if abs(dist) > step / 2 + 0.01:
                continue
            if abs(dist) + spread <= self.allowed(z, t):
                return ClickPlan(t, x, d, step, target, z, spread)
        return None

    def landing(self, step: float) -> tuple[float, float]:
        """(distance visée depuis la dernière image vue, ± incertitude)."""
        if self.model == "k":
            return step * self.k, 0.0
        brake = brake_distance(step / self.w) * self.w
        if self.bet_reaction is not None:
            return brake + self.bet_reaction * step, BRAKE_ERROR * self.w
        return brake + step / 2, step / 2 + BRAKE_ERROR * self.w

    def allowed(self, z: Zone, t: float) -> float:
        """Écart maximal au centre accepté pour cliquer.

        Au début on est exigeant (cœur de la zone). Avec une vitesse constante,
        le curseur peut repasser indéfiniment aux mêmes positions (mesuré sur
        un coffre rapide : toujours 7 à 9 px du centre d'une zone de 10 px).
        L'exigence se relâche donc en 2,5 s jusqu'au bord de la zone + une
        partie de la tolérance mesurée, jamais au-delà."""
        ramp = min(1.0, max(0.0, (t - self._track_start) / 2.5))
        if self.model == "freinage":
            # L'incertitude (réaction 0/1 image, erreur de freinage) est déjà
            # comptée dans le pire cas : on compare à la vraie fenêtre
            # (zone + bordure), avec la moitié de la bordure au début puis
            # toute la bordure après 2,5 s.
            return z.half + (0.5 + 0.5 * ramp) * self.tol
        strict = 0.7 * z.half + 0.3 * self.tol
        relaxed = max(strict, 0.85 * z.half + self.safety * self.tol)
        return strict + (relaxed - strict) * ramp

    def _measure_latency(self, t: float) -> None:
        p = self._plan
        if p is None or self._frozen_x is None:
            return
        frames = (self._frozen_x - p.x_seen) * p.direction / p.step
        self._event("latency", t, {"frozen_x": self._frozen_x, "frames": round(frames, 2),
                                   "k_used": self.k, "model": self.model,
                                   "error_px": round((self._frozen_x - p.predicted_x) * p.direction, 1)})

    def _event(self, kind: str, t: float, data: dict | None = None) -> None:
        self.events.append(SolverEvent(kind, t, data or {}))
