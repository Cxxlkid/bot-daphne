"""Petit message affiché 3 s dans le coin haut gauche du jeu (touche F10).

Pas une notification Windows : elle couvrirait le bas droit du jeu, où le bot
surveille « ⊗ » pendant une résurrection, et Windows les masque souvent en
jeu. Ce message ne prend jamais le focus, laisse passer les clics et est exclu
des captures d'écran (Windows 10 2004 et plus). Le coin haut gauche ne contient
de toute façon rien que le bot lise.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QLabel

SHOW_MS = 3000
MARGIN = 24                       # px depuis le coin du jeu
WDA_EXCLUDEFROMCAPTURE = 0x11
_HWND_TOPMOST = -1
_SWP_NOSIZE, _SWP_NOACTIVATE = 0x1, 0x10


class OnScreenMessage(QLabel):
    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setObjectName("onscreen")
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_text(self, text: str, left: int, top: int) -> bool:
        """Affiche `text` au coin (left, top) du jeu, en pixels de l'écran.
        Renvoie True si le message est bien exclu des captures."""
        self.setText(text)
        self.adjustSize()
        excluded = False
        if QGuiApplication.platformName() == "windows":
            user32 = ctypes.WinDLL("user32")
            hwnd = wintypes.HWND(int(self.winId()))
            excluded = bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))
            # Pixels réels : Qt compte en pixels logiques (échelle Windows).
            user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 \
                + [wintypes.UINT]
            place = (hwnd, wintypes.HWND(_HWND_TOPMOST), left + MARGIN, top + MARGIN, 0, 0,
                     _SWP_NOSIZE | _SWP_NOACTIVATE)
            user32.SetWindowPos(*place)
            self.show()
            user32.SetWindowPos(*place)
        else:
            self.show()
        self._timer.start(SHOW_MS)
        return excluded
