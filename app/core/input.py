"""Entrées souris / clavier via SendInput (Windows).

- Les clics passent comme une vraie souris : Unity les reçoit normalement.
- Les touches utilisent les codes de scan matériels : indépendants de la
  disposition du clavier (AZERTY / QWERTY).
- Coordonnées en pixels de la zone de jeu (client), converties en coordonnées
  absolues du bureau virtuel (multi-écrans).
"""
from __future__ import annotations

import ctypes
import time
from ctypes import wintypes

from .window import GameWindow

user32 = ctypes.windll.user32

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_WHEEL = 0x0800
WHEEL_DELTA = 120
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_VIRTUALDESK = 0x4000
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_SCANCODE = 0x0008
KEYEVENTF_EXTENDEDKEY = 0x0001

SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77
SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 78, 79

ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT

# Codes de scan (jeu de codes 1), position physique des touches.
SCANCODES = {
    "esc": 0x01, "enter": 0x1C, "space": 0x39, "tab": 0x0F, "shift": 0x2A,
    "f1": 0x3B, "f2": 0x3C, "f3": 0x3D, "f4": 0x3E, "f5": 0x3F, "f6": 0x40,
    "f7": 0x41, "f8": 0x42, "f9": 0x43, "f10": 0x44, "f11": 0x57, "f12": 0x58,
    # lettres par position QWERTY physique (ex. "q" = touche A en AZERTY)
    "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14, "y": 0x15, "u": 0x16,
    "i": 0x17, "o": 0x18, "p": 0x19, "a": 0x1E, "s": 0x1F, "d": 0x20, "f": 0x21,
    "g": 0x22, "h": 0x23, "j": 0x24, "k": 0x25, "l": 0x26, "z": 0x2C, "x": 0x2D,
    "c": 0x2E, "v": 0x2F, "b": 0x30, "n": 0x31, "m": 0x32,
}


def _send(*inputs: INPUT) -> None:
    arr = (INPUT * len(inputs))(*inputs)
    sent = user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))
    if sent != len(inputs):
        raise OSError(f"SendInput a échoué ({sent}/{len(inputs)}) : "
                      "fenêtre protégée ou bureau verrouillé ?")


def _mouse(flags: int, x: int = 0, y: int = 0) -> INPUT:
    return INPUT(INPUT_MOUSE, _U(mi=MOUSEINPUT(x, y, 0, flags, 0, 0)))


def _to_absolute(sx: int, sy: int) -> tuple[int, int]:
    """Coordonnées écran (bureau virtuel) -> 0..65535 pour MOUSEEVENTF_ABSOLUTE."""
    vx = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    vy = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    vh = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    ax = round((sx - vx) * 65535 / max(1, vw - 1))
    ay = round((sy - vy) * 65535 / max(1, vh - 1))
    return ax, ay


def cursor_pos() -> tuple[int, int]:
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


class Mouse:
    """Souris pilotée en coordonnées de la zone de jeu."""

    def __init__(self, window: GameWindow):
        self.window = window
        self.last_set: tuple[int, int] | None = None   # pour détecter l'utilisateur

    def to_screen(self, x: float, y: float) -> tuple[int, int]:
        return self.window.client.left + int(round(x)), self.window.client.top + int(round(y))

    def move(self, x: float, y: float) -> None:
        sx, sy = self.to_screen(x, y)
        ax, ay = _to_absolute(sx, sy)
        _send(_mouse(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, ax, ay))
        self.last_set = (sx, sy)

    def down(self) -> None:
        _send(_mouse(MOUSEEVENTF_LEFTDOWN))

    def up(self) -> None:
        _send(_mouse(MOUSEEVENTF_LEFTUP))

    def click(self, x: float, y: float, hold_s: float = 0.03, settle_s: float = 0.02) -> None:
        """Déplace puis clique. Le temps d'appui est court et fixe."""
        self.move(x, y)
        time.sleep(settle_s)
        self.down()
        time.sleep(hold_s)
        self.up()

    def click_now(self) -> None:
        """Clic immédiat à la position actuelle (appui + relâchement dans le même
        appel SendInput) : délai le plus court et le plus régulier possible,
        pour le mini-jeu. La souris doit déjà être sur le bouton."""
        _send(_mouse(MOUSEEVENTF_LEFTDOWN), _mouse(MOUSEEVENTF_LEFTUP))

    def drag(self, x1: float, y1: float, x2: float, y2: float,
             steps: int = 15, duration_s: float = 0.4) -> None:
        """Appui en (x1, y1), glissement régulier, relâchement en (x2, y2)
        (faire défiler la grande carte)."""
        self.move(x1, y1)
        time.sleep(0.05)
        self.down()
        time.sleep(0.08)
        for i in range(1, steps + 1):
            self.move(x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps)
            time.sleep(duration_s / steps)
        time.sleep(0.08)
        self.up()

    def wheel(self, x: float, y: float, notches: int) -> None:
        """Molette au point (x, y) : notches > 0 vers le haut, < 0 vers le bas."""
        self.move(x, y)
        time.sleep(0.02)
        data = (notches * WHEEL_DELTA) & 0xFFFFFFFF
        _send(INPUT(INPUT_MOUSE, _U(mi=MOUSEINPUT(0, 0, data, MOUSEEVENTF_WHEEL, 0, 0))))

    def user_moved(self, tolerance: int = 8) -> bool:
        """True si la souris a été déplacée par quelqu'un d'autre que le bot."""
        if self.last_set is None:
            return False
        x, y = cursor_pos()
        return abs(x - self.last_set[0]) > tolerance or abs(y - self.last_set[1]) > tolerance


def key_press(name: str, hold_s: float = 0.04) -> None:
    sc = SCANCODES[name.lower()]
    down = INPUT(INPUT_KEYBOARD, _U(ki=KEYBDINPUT(0, sc, KEYEVENTF_SCANCODE, 0, 0)))
    up = INPUT(INPUT_KEYBOARD, _U(ki=KEYBDINPUT(0, sc, KEYEVENTF_SCANCODE | KEYEVENTF_KEYUP, 0, 0)))
    _send(down)
    time.sleep(hold_s)
    _send(up)
