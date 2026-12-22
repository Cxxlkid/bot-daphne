"""Derniers événements pour le tableau de bord.

Un `logging.Handler` branché sur le journal du bot garde seulement les lignes
qui comptent pour l'utilisateur (fins de tour, pauses, défaites,
résurrections, poison, problèmes), sans le détail des écrans et des clics.
Le bot écrit depuis son fil, l'interface lit depuis le sien : accès sous
verrou, chaque événement a un numéro pour ne lire que les nouveaux.
"""
from __future__ import annotations

import logging
import re
import threading
import time
from collections import deque
from dataclasses import dataclass

MAX_EVENTS = 300


@dataclass
class Event:
    seq: int
    t: float                # time.time()
    text: str
    kind: str               # info, ok, warn, error
    capture: str = ""       # nom d'une capture de logs/incidents/


# (motif, genre, réécriture) : la première règle qui correspond gagne ;
# une réécriture None garde la ligne telle quelle.
RULES: list[tuple[re.Pattern, str, str | None]] = [
    (re.compile(r"^=== Tour (\d+) terminé"), "ok", r"Tour \1 terminé"),
    (re.compile(r"^PAUSE : (.*?)(?: \(F\d+ pour reprendre\))?$"), "warn", r"Pause : \1"),
    (re.compile(r"^Reprise\.$"), "info", "Reprise"),
    (re.compile(r"^Reprise automatique"), "info", None),
    (re.compile(r"^Erreur réseau du jeu"), "warn", None),
    (re.compile(r"^ARRÊT : (.*)$"), "warn", r"Arrêt : \1"),
    (re.compile(r"^Arrêt à la fin du tour"), "info", None),
    (re.compile(r"^Erreur du programme : (.*)$"), "error", r"Erreur du programme : \1"),
    (re.compile(r"^Bot lancé"), "info", None),
    (re.compile(r"^Départ dans"), "info", None),
    (re.compile(r"^DÉFAITE"), "error", None),
    (re.compile(r"^Rise again"), "info", None),
    (re.compile(r"^\d+ flammes en recharge"), "warn", None),
    (re.compile(r"^attente \((.*?)\) : (.*)$"), "info", r"Attente (\1) : \2"),
    (re.compile(r"^Fin de l'attente"), "info", None),
    (re.compile(r"^Compagnon mort"), "warn", "Compagnon mort : résurrection"),
    (re.compile(r"^Résurrection : reussi"), "ok", "Résurrection réussie"),
    (re.compile(r"^Résurrection : (.*?) \("), "warn", r"Résurrection : \1"),
    (re.compile(r"^BÉNÉDICTION"), "warn", "Bénédiction du jour à choisir (Do nothing cliqué)"),
    (re.compile(r"^POISON"), "warn", None),
    (re.compile(r"^Poison soigné"), "ok", None),
    (re.compile(r"^Retour en exploration avant la fin du soin"), "warn", None),
    (re.compile(r"^Mini-jeu : (piege|curseur_fige|souris_bougee|delai|jauge_disparue)"),
     "warn", r"Mini-jeu : \1"),
    (re.compile(r"^Ouvreur \d+ refusé"), "warn", None),
    (re.compile(r"^Aucun ouvreur"), "warn", None),
    (re.compile(r"^Le jeu n'est plus au premier plan"), "warn", "Le jeu n'est plus au premier plan"),
    (re.compile(r"^Jeu de nouveau au premier plan"), "info", None),
    (re.compile(r"^Windows refuse de mettre le jeu devant"), "warn", None),
    (re.compile(r"^le jeu est en partie recouvert"), "warn", "Le jeu est en partie recouvert"),
]
CAPTURE = re.compile(r"^capture enregistrée : (\S+)")

# Noms internes des issues (mini-jeu, résurrection) → texte lisible.
OUTCOMES = {
    "piege": "piège déclenché", "curseur_fige": "curseur figé", "souris_bougee": "souris bougée",
    "delai": "délai dépassé", "jauge_disparue": "jauge disparue", "pv_trop_bas": "PV trop bas",
    "rate": "ratée", "ferme": "fenêtre fermée", "perso_mort": "perso principal mort",
    "observation": "observation",
}
_OUTCOME_WORD = re.compile(r"\b(" + "|".join(OUTCOMES) + r")\b")


def interpret(message: str) -> tuple[str, str] | None:
    """(texte, genre) à montrer pour une ligne du journal, ou None."""
    line = message.strip()
    for pattern, kind, rewrite in RULES:
        m = pattern.match(line)
        if m:
            text = m.expand(rewrite) if rewrite else line
            return _OUTCOME_WORD.sub(lambda w: OUTCOMES[w.group(1)], text), kind
    return None


class EventFeed(logging.Handler):
    def __init__(self, maxlen: int = MAX_EVENTS):
        super().__init__(level=logging.INFO)
        self._events: deque[Event] = deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._seq = 0

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 — un journal mal formé ne doit rien casser
            return
        cap = CAPTURE.match(message.strip())
        with self._lock:
            if cap:
                # La capture suit la pause qui l'a demandée : on l'y rattache.
                if self._events and not self._events[-1].capture:
                    self._events[-1].capture = cap.group(1)
                return
            found = interpret(message)
            if found is None:
                return
            self._seq += 1
            self._events.append(Event(self._seq, record.created, found[0], found[1]))

    def since(self, seq: int) -> list[Event]:
        """Événements de numéro > seq (une capture rattachée après coup n'est
        vue que si l'événement est relu : l'interface relit le dernier)."""
        with self._lock:
            return [Event(e.seq, e.t, e.text, e.kind, e.capture)
                    for e in self._events if e.seq > seq]

    def last(self) -> Event | None:
        with self._lock:
            e = self._events[-1] if self._events else None
            return Event(e.seq, e.t, e.text, e.kind, e.capture) if e else None

    def clear(self) -> None:
        with self._lock:
            self._events.clear()


def clock(t: float) -> str:
    return time.strftime("%H:%M:%S", time.localtime(t))
