"""Raccourcis globaux (F8 marche/pause, F9 arrêt, F10 arrêt à la fin du tour), lus même quand le jeu a
le focus. Simple lecture de l'état des touches à chaque tour de boucle."""
from __future__ import annotations

import ctypes

user32 = ctypes.windll.user32
VK = {f"F{i}": 0x6F + i for i in range(1, 13)}


class Hotkeys:
    def __init__(self, mapping: dict[str, str]):
        self.vk = {action: VK[key.upper()] for action, key in mapping.items()}
        self.down = {action: True for action in self.vk}   # ignore une touche déjà enfoncée

    def poll(self) -> list[str]:
        """Actions dont la touche vient d'être enfoncée."""
        pressed = []
        for action, vk in self.vk.items():
            is_down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
            if is_down and not self.down[action]:
                pressed.append(action)
            self.down[action] = is_down
        return pressed
