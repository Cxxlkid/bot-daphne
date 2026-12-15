"""Vérification de la reconnaissance (onglet « Vérification », G4) : même
boucle que tools/watch.py, dans un fil à part. Elle ne clique jamais et ne
touche pas au clavier.

À chaque changement d'écran, un événement (heure, écran, durée du
précédent). Un écran « inconnu » qui reste affiché au moins 1 s est
enregistré dans captures/watch/<date>/ (une image par apparition). Tous les
300 images, on vérifie que le jeu n'est pas recouvert.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from app.paths import DATA

UNKNOWN = "inconnu"
UNKNOWN_SAVE_AFTER_S = 1.0
COVER_CHECK_EVERY = 300
FRAME_PAUSE_S = 0.05


@dataclass
class WatchState:
    running: bool = False
    screen: str = ""              # écran reconnu en ce moment
    since: float = 0.0            # depuis quand (time.time)
    frames: int = 0
    size: tuple[int, int] = (0, 0)
    visible: float = 1.0          # part visible du jeu (1 = pas recouvert)
    saved: list[str] = field(default_factory=list)          # images enregistrées
    changes: list[tuple[float, str, float]] = field(default_factory=list)  # (heure, écran, durée du précédent)
    error: str = ""
    seen: dict = field(default_factory=dict)    # écran (sans détail) → nombre d'apparitions


def screen_key(label: str) -> str:
    """« combat (Spd ON, Auto ON) » → « combat »."""
    return label.split(" ", 1)[0]


def _default_capture(title: str):
    from app.core.capture import GameCapture
    return GameCapture(title)


def _default_classify(frame) -> str:
    from app.vision.screens import classify
    return str(classify(frame))


def _default_visible(cap) -> float:
    from app.core.window import visible_fraction
    return visible_fraction(cap.window)


def _default_save(path: Path, frame) -> None:
    import cv2
    cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])


class Watcher:
    def __init__(self, title: str, out_root: Path = DATA / "captures" / "watch",
                 capture: Callable = _default_capture, classify: Callable = _default_classify,
                 visible: Callable = _default_visible, save: Callable = _default_save,
                 clock: Callable[[], float] = time.time, pause_s: float = FRAME_PAUSE_S):
        self.title = title
        self.out_dir = out_root / time.strftime("%Y-%m-%d_%H%M%S")
        self.capture, self.classify, self.visible, self.save = capture, classify, visible, save
        self.clock = clock
        self.pause_s = pause_s
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._state = WatchState()
        self._changes: deque = deque(maxlen=200)
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        self._stop.clear()
        with self._lock:
            self._state = WatchState(running=True, since=self.clock())
        self.thread = threading.Thread(target=self._run, name="verification", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self._stop.set()

    def running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def state(self) -> WatchState:
        with self._lock:
            s = self._state
            return WatchState(s.running, s.screen, s.since, s.frames, s.size, s.visible,
                              list(s.saved), list(self._changes), s.error, dict(s.seen))

    def _set(self, **kw) -> None:
        with self._lock:
            for k, v in kw.items():
                setattr(self._state, k, v)

    def _run(self) -> None:
        cap = None
        try:
            cap = self.capture(self.title)
            self._set(size=tuple(cap.size))
            last, since, saved_this = None, self.clock(), False
            n = 0
            while not self._stop.is_set():
                frame = cap.grab()
                if frame is None:
                    time.sleep(0.01)
                    continue
                n += 1
                screen = self.classify(frame)
                now = self.clock()
                if screen != last:
                    with self._lock:
                        self._changes.appendleft((now, screen, now - since if last else 0.0))
                    last, since, saved_this = screen, now, False
                    with self._lock:
                        key = screen_key(screen)
                        self._state.seen[key] = self._state.seen.get(key, 0) + 1
                    self._set(screen=screen, since=now)
                elif screen == UNKNOWN and not saved_this and now - since >= UNKNOWN_SAVE_AFTER_S:
                    self.out_dir.mkdir(parents=True, exist_ok=True)
                    path = self.out_dir / f"{time.strftime('%H%M%S', time.localtime(since))}_inconnu.jpg"
                    self.save(path, frame)
                    saved_this = True
                    with self._lock:
                        self._state.saved.append(path.name)
                if n % COVER_CHECK_EVERY == 0:
                    self._set(visible=self.visible(cap))
                self._set(frames=n)
                time.sleep(self.pause_s)
        except Exception as e:  # noqa: BLE001 — affiché dans l'onglet (jeu fermé, réduit…)
            self._set(error=str(e))
        finally:
            if cap is not None:
                try:
                    cap.close()
                except Exception:  # noqa: BLE001
                    pass
            self._set(running=False)
