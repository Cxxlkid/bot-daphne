"""Localisation de la fenêtre du jeu (Windows uniquement).

Toutes les coordonnées sont en pixels physiques : le processus est rendu
« DPI aware » pour que l'échelle Windows (125 %, 150 %…) ne fausse rien.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

DEFAULT_TITLE = "WizardryVariantsDaphne"

_dpi_done = False


def set_dpi_awareness() -> None:
    """Rend le processus « per-monitor DPI aware » (à appeler au tout début)."""
    global _dpi_done
    if _dpi_done:
        return
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 = -4
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            _dpi_done = True
            return
    except AttributeError:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        user32.SetProcessDPIAware()
    _dpi_done = True


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
        ("szDevice", wintypes.WCHAR * 32),
    ]


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    width: int
    height: int

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height


@dataclass(frozen=True)
class GameWindow:
    hwnd: int
    client: Rect          # zone de jeu, coordonnées écran (bureau virtuel)
    monitor: Rect         # écran qui contient la fenêtre, coordonnées bureau virtuel
    monitor_handle: int
    monitor_device: str   # ex. \\.\DISPLAY1

    @property
    def client_on_monitor(self) -> tuple[int, int, int, int]:
        """Zone de jeu relative à son écran : (left, top, right, bottom)."""
        left = self.client.left - self.monitor.left
        top = self.client.top - self.monitor.top
        return (left, top, left + self.client.width, top + self.client.height)


def find_hwnd(title: str = DEFAULT_TITLE) -> int | None:
    """Cherche la fenêtre par titre exact, puis par titre partiel."""
    hwnd = user32.FindWindowW(None, title)
    if hwnd:
        return hwnd

    found: list[int] = []
    buf = ctypes.create_unicode_buffer(512)

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def _enum(h, _lparam):
        if user32.IsWindowVisible(h):
            user32.GetWindowTextW(h, buf, 512)
            if title.lower() in buf.value.lower():
                found.append(h)
                return False
        return True

    user32.EnumWindows(_enum, 0)
    return found[0] if found else None


def get_game_window(title: str = DEFAULT_TITLE) -> GameWindow | None:
    """Renvoie la géométrie de la fenêtre du jeu, ou None si absente / réduite."""
    set_dpi_awareness()
    hwnd = find_hwnd(title)
    if not hwnd or user32.IsIconic(hwnd):
        return None

    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    origin = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    client = Rect(origin.x, origin.y, rc.right - rc.left, rc.bottom - rc.top)
    if client.width <= 0 or client.height <= 0:
        return None

    MONITOR_DEFAULTTONEAREST = 2
    hmon = user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
    info = MONITORINFOEXW()
    info.cbSize = ctypes.sizeof(MONITORINFOEXW)
    user32.GetMonitorInfoW(hmon, ctypes.byref(info))
    m = info.rcMonitor
    monitor = Rect(m.left, m.top, m.right - m.left, m.bottom - m.top)
    return GameWindow(int(hwnd), client, monitor, int(hmon), info.szDevice)


def visible_fraction(win: GameWindow, grid: int = 5) -> float:
    """Part de la zone de jeu réellement visible (non recouverte par une autre
    fenêtre), estimée sur une grille de points. La capture d'écran voit ce qui
    est affiché : une fenêtre par-dessus le jeu apparaît dans les captures."""
    GA_ROOT = 2
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.GetAncestor.restype = wintypes.HWND
    hits = 0
    total = 0
    for i in range(grid):
        for j in range(grid):
            x = win.client.left + int((i + 0.5) * win.client.width / grid)
            y = win.client.top + int((j + 0.5) * win.client.height / grid)
            h = user32.WindowFromPoint(wintypes.POINT(x, y))
            root = user32.GetAncestor(h, GA_ROOT) if h else None
            total += 1
            if root and int(root) == win.hwnd:
                hits += 1
    return hits / total if total else 0.0


def is_foreground(hwnd: int) -> bool:
    return user32.GetForegroundWindow() == hwnd


def bring_to_front(hwnd: int) -> bool:
    """Met le jeu au premier plan ; True si c'est fait.

    Windows refuse SetForegroundWindow à un programme qui n'a pas reçu la
    dernière action de l'utilisateur (vu le 13/12 : refus au lancement depuis
    l'appli Claude). Deux contournements classiques, dans l'ordre :
    1. s'attacher un instant au fil de la fenêtre active ;
    2. un appui sur Alt (touche seule, sans effet dans le jeu), qui lève le verrou.
    """
    SW_RESTORE = 9
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    if is_foreground(hwnd):
        return True
    for use_alt in (False, True):
        if use_alt:
            VK_MENU, KEYUP = 0x12, 0x0002
            user32.keybd_event(VK_MENU, 0, 0, 0)
            user32.keybd_event(VK_MENU, 0, KEYUP, 0)
        fg = user32.GetForegroundWindow()
        fg_thread = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        me = kernel32.GetCurrentThreadId()
        attached = bool(fg_thread and fg_thread != me
                        and user32.AttachThreadInput(me, fg_thread, True))
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(me, fg_thread, False)
        if is_foreground(hwnd):
            return True
    return False
