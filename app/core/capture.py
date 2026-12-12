"""Capture de la zone de jeu.

- dxcam (DXGI Desktop Duplication) : rapide, sert pour le mini-jeu (100+ i/s).
- mss : secours, plus lent mais toujours disponible.

Les images renvoyées sont des tableaux NumPy BGR (convention OpenCV),
en coordonnées de la zone de jeu (0,0 = coin haut-gauche de la fenêtre client).
"""
from __future__ import annotations

import numpy as np

from .window import GameWindow, get_game_window, DEFAULT_TITLE


class GameCapture:
    def __init__(self, title: str = DEFAULT_TITLE, backend: str = "auto"):
        self.title = title
        self.backend = backend
        self.window: GameWindow | None = None
        self._cam = None
        self._cam_monitor: int | None = None
        self._mss = None
        self.refresh_window()

    # ------------------------------------------------------------------ setup
    def refresh_window(self) -> GameWindow:
        win = get_game_window(self.title)
        if win is None:
            raise RuntimeError(
                f"Fenêtre du jeu introuvable ou réduite (titre « {self.title} »)."
            )
        self.window = win
        if self.backend in ("auto", "dxcam") and self._cam_monitor != win.monitor_handle:
            self._open_dxcam(win)
        return win

    def _open_dxcam(self, win: GameWindow) -> None:
        try:
            import dxcam
        except ImportError:
            if self.backend == "dxcam":
                raise
            self._cam = None
            return
        factory = vars(dxcam)["__factory"]
        for dev_idx, outputs in enumerate(factory.outputs):
            for out_idx, out in enumerate(outputs):
                if int(out.hmonitor or 0) == win.monitor_handle or out.devicename == win.monitor_device:
                    if self._cam is not None:
                        self._cam.release()
                    self._cam = dxcam.create(
                        device_idx=dev_idx, output_idx=out_idx, output_color="BGR"
                    )
                    self._cam_monitor = win.monitor_handle
                    return
        if self.backend == "dxcam":
            raise RuntimeError("Aucune sortie dxcam ne correspond à l'écran du jeu.")
        self._cam = None

    @property
    def size(self) -> tuple[int, int]:
        assert self.window is not None
        return self.window.client.width, self.window.client.height

    # ------------------------------------------------------------------ grab
    def grab(self, region: tuple[int, int, int, int] | None = None,
             new_frame_only: bool = False) -> np.ndarray | None:
        """Capture la zone de jeu, ou une sous-région (left, top, right, bottom)
        exprimée en pixels de la zone de jeu. Avec new_frame_only=True, renvoie
        None si l'écran n'a pas changé depuis la dernière capture (dxcam)."""
        assert self.window is not None
        cl, ct, cr, cb = self.window.client_on_monitor
        if region is None:
            region = (0, 0, cr - cl, cb - ct)
        l, t, r, b = region
        mon_region = (cl + l, ct + t, cl + r, ct + b)

        if self._cam is not None:
            # Toujours demander une image NEUVE à dxcam : sinon, quand une autre
            # région vient de consommer la dernière image du bureau, dxcam
            # renvoie une ancienne image mise en cache (image périmée).
            frame = self._cam.grab(region=mon_region, new_frame_only=True)
            if frame is not None or new_frame_only:
                return frame
        return self._grab_mss(mon_region)

    def _grab_mss(self, mon_region: tuple[int, int, int, int]) -> np.ndarray:
        import mss
        if self._mss is None:
            self._mss = mss.mss()
        assert self.window is not None
        ml, mt = self.window.monitor.left, self.window.monitor.top
        l, t, r, b = mon_region
        shot = self._mss.grab({"left": ml + l, "top": mt + t, "width": r - l, "height": b - t})
        return np.asarray(shot)[:, :, :3].copy()

    def close(self) -> None:
        if self._cam is not None:
            self._cam.release()
            self._cam = None
        if self._mss is not None:
            self._mss.close()
            self._mss = None
