"""Où mettre la fenêtre de l'interface pour qu'elle ne recouvre pas le jeu.

La capture lit l'écran : une fenêtre posée sur le jeu fausse la
reconnaissance. Toi et ton frère avez deux écrans : la fenêtre reste visible
sur celui qui n'a pas le jeu. Sur un PC à un seul écran, elle se réduit
pendant que le bot tourne.

Les rectangles sont en pixels physiques (left, top, right, bottom), comme
ceux de app/core/window.py.
"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from dataclasses import dataclass

R = tuple[int, int, int, int]


def overlap(a: R, b: R) -> int:
    """Surface commune de deux rectangles."""
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    return max(0, w) * max(0, h)


@dataclass
class Plan:
    action: str              # "ok" (rien à faire), "move" (vers un autre écran), "minimize"
    screen: int | None = None    # indice de l'écran cible pour "move"


def plan(gui: R, game: R, screens: list[R], min_overlap: float = 0.0) -> Plan:
    """Que faire de la fenêtre `gui` pour libérer le jeu ?

    `screens` : rectangles des écrans. La fenêtre va sur l'écran qui touche le
    moins le jeu (le plus grand en cas d'égalité) ; s'il n'y en a pas d'autre
    que celui du jeu, on la réduit.
    """
    area = max(1, (gui[2] - gui[0]) * (gui[3] - gui[1]))
    if overlap(gui, game) <= min_overlap * area:
        return Plan("ok")
    # BOTDAPHNE_UN_ECRAN=1 : faire comme s'il n'y avait qu'un écran (essai du
    # cas « PC portable » sur un PC à deux écrans).
    alone = os.environ.get("BOTDAPHNE_UN_ECRAN") == "1"
    free = [(overlap(s, game), -(s[2] - s[0]) * (s[3] - s[1]), i)
            for i, s in enumerate(screens) if overlap(s, game) == 0 and not alone]
    if not free:
        return Plan("minimize")
    return Plan("move", min(free)[2])


user32 = ctypes.windll.user32


def window_rect(hwnd: int) -> R:
    """Rectangle d'une fenêtre (pixels physiques)."""
    rc = wintypes.RECT()
    user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rc))
    return rc.left, rc.top, rc.right, rc.bottom


def monitors() -> list[R]:
    """Rectangles des écrans (zone de travail, pixels physiques)."""
    out: list[R] = []

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
                        ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    def _enum(hmon, _hdc, _rc, _lp):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        user32.GetMonitorInfoW(hmon, ctypes.byref(info))
        w = info.rcWork
        out.append((w.left, w.top, w.right, w.bottom))
        return True

    user32.EnumDisplayMonitors(None, None, _enum, 0)
    return out


def move_window(hwnd: int, target: R, size: tuple[int, int]) -> None:
    """Centre la fenêtre sur l'écran `target` (pixels physiques)."""
    w = min(size[0], target[2] - target[0])
    h = min(size[1], target[3] - target[1])
    x = target[0] + (target[2] - target[0] - w) // 2
    y = target[1] + (target[3] - target[1] - h) // 2
    SWP_NOZORDER, SWP_NOACTIVATE = 0x0004, 0x0010
    user32.SetWindowPos(wintypes.HWND(hwnd), None, x, y, w, h, SWP_NOZORDER | SWP_NOACTIVATE)
