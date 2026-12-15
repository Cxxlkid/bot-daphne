"""Enregistrement d'un mini-jeu de désamorçage et mesures après un clic.

Même format que tools/recorder.py (fichiers .npz rejouables avec
tools/simulate_disarm.py, retiré le 15/12 : historique git), plus un .json avec les événements du solveur.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

STRIP_ROWS = 8   # lignes conservées de la barre (le curseur est vertical)


class Recording:
    """Lectures de la jauge, horodatées (secondes depuis t0)."""

    def __init__(self, t0: float, bar_w: int):
        self.t0, self.bar_w = t0, bar_w
        self.t: list[float] = []
        self.cursor: list[float] = []
        self.zones: list[list[tuple[int, int]]] = []
        self.strips: list[np.ndarray] = []
        self.clicks: list[tuple[float, int, int]] = []   # (heure absolue, x, y)

    def add(self, t: float, reading, bar_img: np.ndarray) -> None:
        self.t.append(t - self.t0)
        self.cursor.append(np.nan if reading.cursor_x is None else reading.cursor_x)
        self.zones.append(reading.zones)
        self.strips.append(cv2.resize(bar_img, (bar_img.shape[1], STRIP_ROWS),
                                      interpolation=cv2.INTER_AREA))

    def save(self, base: Path, events: list, info: dict) -> None:
        base.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            f"{base}.npz",
            t=np.array(self.t), cursor=np.array(self.cursor),
            strips=np.array(self.strips, dtype=np.uint8) if self.strips else np.zeros((0,)),
            zones=np.array(json.dumps(self.zones)),
            clicks=np.array([(ct - self.t0, x, y) for ct, x, y in self.clicks], dtype=float),
        )
        info = dict(info, events=[{"kind": e.kind, "t": round(e.t - self.t0, 4), **e.data}
                                  for e in events])
        Path(f"{base}.json").write_text(json.dumps(info, indent=2, default=str),
                                        encoding="utf-8")


def capture_phase(rec: Recording, click_index: int = 0) -> float | None:
    """Retard (ms) de la capture vue juste avant le clic par rapport à la
    grille régulière des images du jeu (ajustée sur les 40 images d'avant)."""
    if len(rec.clicks) <= click_index:
        return None
    t = np.array(rec.t)
    i = int(np.searchsorted(t, rec.clicks[click_index][0] - rec.t0, side="right")) - 1
    seg = t[max(0, i - 40):i + 1]
    if len(seg) < 10:
        return None
    n = np.concatenate(([0], np.cumsum(np.maximum(1, np.round(np.diff(seg) / (1 / 60))))))
    slope, icpt = np.polyfit(n, seg, 1)
    resid = seg - (slope * n + icpt)
    return float((resid[-1] - resid.min()) * 1000)


def reaction_frames(rec: Recording, step: float, direction: int,
                    click_index: int = 0) -> int | None:
    """Nombre d'images encore à pleine vitesse après le clic (0, 1…)."""
    if len(rec.clicks) <= click_index:
        return None
    t = np.array(rec.t)
    c = np.array(rec.cursor)
    i = int(np.searchsorted(t, rec.clicks[click_index][0] - rec.t0, side="right"))
    if i <= 0:
        return None
    r = 0
    while i + r < len(c) and not np.isnan(c[i + r]) and not np.isnan(c[i + r - 1]) and \
            abs((c[i + r] - c[i + r - 1]) * direction - step) <= 1.6:
        r += 1
    return r
