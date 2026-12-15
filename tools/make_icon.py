"""Écrit assets/BotDaphne.ico (icône de l'exe) à partir du dessin de la
fenêtre (app_icon_pixmap) : flamme ambre sur fond ardoise, thème daphne.
Appelé par tools/build_exe.py ; à la main :
    .venv\\Scripts\\python tools\\make_icon.py
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ICO = ROOT / "assets" / "BotDaphne.ico"
SIZES = (16, 24, 32, 48, 64, 128, 256)


def make_icon(path: Path = ICO) -> Path:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])  # noqa: F841 — QPixmap en a besoin
    from app.gui import themes
    from app.gui.main_window import app_icon_pixmap
    themes.set_theme("daphne")

    pngs = []
    for size in SIZES:
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        app_icon_pixmap(size).save(buf, "PNG")
        pngs.append(bytes(buf.data()))
    # Fichier .ico : en-tête, une entrée par taille, puis les images PNG.
    head = struct.pack("<HHH", 0, 1, len(SIZES))
    offset = 6 + 16 * len(SIZES)
    entries, data = b"", b""
    for size, png in zip(SIZES, pngs):
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset + len(data))
        data += png
    path.write_bytes(head + entries + data)
    return path


if __name__ == "__main__":
    print(make_icon())
