"""Thèmes de la fenêtre (directions artistiques au choix, réglage « theme »).

Chaque thème est une palette de couleurs et deux polices. La feuille de
style `theme.qss` est un modèle : chaque `@clé@` y est remplacé par la
valeur du thème. Les composants dessinés en code (grille des cases,
séparateurs, losanges) lisent la même palette via `palette()`. Les petites
icônes (flèches des champs, coche) sont dessinées à la volée dans la
couleur du thème.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

TEMPLATE = Path(__file__).with_name("theme.qss")

# Clés communes : fonds (bg, pane, panel, card, card_hi, list_bg, input_bg),
# filets (line, line_hi, input_border), textes (text, muted, help, title,
# value), accent (accent, on_accent, slider_from), états (ok, warn, error,
# info, poison), boutons (btn_*, primary_*), bandeau (banner_*), sélection (sel),
# polices (title_font, body_font).
THEMES: dict[str, dict[str, str]] = {
    # Brun-noir chaud, parchemin et or : guide de la communauté + cadres du jeu.
    "daphne": {
        "bg": "#15130f", "pane": "#1a1813", "panel": "#1d1a15", "card": "#221e18",
        "card_hi": "#2b261e", "list_bg": "#13110d", "input_bg": "#15130f",
        "line": "#3d362b", "line_hi": "#8c7651", "input_border": "#4a4235",
        "text": "#e6dfcf", "muted": "#9c9383", "help": "#857d6f", "title": "#d4ad7a",
        "value": "#e9c891", "accent": "#e3952b", "on_accent": "#1a120a", "slider_from": "#8a5a1c",
        "poison": "#a97bd8", "ok": "#7cc25c", "warn": "#e3a33d", "error": "#d0573f", "info": "#6f9be0",
        "btn_top": "#2d281f", "btn_bot": "#1d1a15", "btn_border": "#5a4f3d", "btn_hover": "#b89a6a",
        "primary_top": "#4a3518", "primary_bot": "#2a1e10", "primary_text": "#f0d39b",
        "primary_border": "#d4ad7a", "banner_bg": "#3a2a14", "banner_border": "#6b4b1f",
        "alert_bg": "#341612", "alert_border": "#7a2e22",
        "series1": "#d07f16", "series2": "#5b8fd8",
        "sel": "#3a2c17", "title_font": "Cinzel", "body_font": "Segoe UI",
    },
    # Glace et nuit : les bleus et argents de l'Alabaster Wolf Den.
    "abysse": {
        "bg": "#0d1117", "pane": "#111821", "panel": "#141b24", "card": "#18212c",
        "card_hi": "#1f2a37", "list_bg": "#0b0f14", "input_bg": "#0d1117",
        "line": "#2a3644", "line_hi": "#5d7a96", "input_border": "#33414f",
        "text": "#d9e2ea", "muted": "#8a9aab", "help": "#6f7f90", "title": "#b9d3ea",
        "value": "#eef5fb", "accent": "#7fb6e6", "on_accent": "#0b1520", "slider_from": "#2f5d85",
        "poison": "#b48ce8", "ok": "#6cc49a", "warn": "#e0b05a", "error": "#d46a6a", "info": "#7fb6e6",
        "btn_top": "#1d2631", "btn_bot": "#141b24", "btn_border": "#3b4a5b", "btn_hover": "#8fb0cc",
        "primary_top": "#23415c", "primary_bot": "#162a3d", "primary_text": "#dcefff",
        "primary_border": "#7fb6e6", "banner_bg": "#1c2a38", "banner_border": "#3d5a75",
        "alert_bg": "#2a1419", "alert_border": "#6e2c38",
        "series1": "#4f9be0", "series2": "#c58a26",
        "sel": "#22384d", "title_font": "Cinzel", "body_font": "Segoe UI",
    },
    # Moderne et neutre : graphite, un seul accent ambre, sans empattements.
    "graphite": {
        "bg": "#16181c", "pane": "#1b1e23", "panel": "#1c1f24", "card": "#22262c",
        "card_hi": "#2a2f36", "list_bg": "#141619", "input_bg": "#16181c",
        "line": "#30353d", "line_hi": "#59616d", "input_border": "#3a4049",
        "text": "#d8dbe0", "muted": "#8b919a", "help": "#747a83", "title": "#eceef1",
        "value": "#ffffff", "accent": "#f0a030", "on_accent": "#1b1d21", "slider_from": "#b06d10",
        "poison": "#b383e6", "ok": "#5fd08a", "warn": "#f2b350", "error": "#e06c6c", "info": "#6fb3f2",
        "btn_top": "#2a2f36", "btn_bot": "#23272d", "btn_border": "#3a4049", "btn_hover": "#7b8490",
        "primary_top": "#f2a93c", "primary_bot": "#e0901f", "primary_text": "#1b1d21",
        "primary_border": "#f2a93c", "banner_bg": "#3a2f1a", "banner_border": "#6b5323",
        "alert_bg": "#331a1a", "alert_border": "#7a3434",
        "series1": "#dc8414", "series2": "#4d96e2",
        "sel": "#2f3742", "title_font": "Segoe UI Semibold", "body_font": "Segoe UI",
    },
}
DEFAULT = "daphne"
_current = DEFAULT

# Polices embarquées (licence libre OFL, voir app/gui/fonts/). Si l'une ne se
# charge pas, les thèmes reprennent la police de secours, présente sous Windows.
FONTS_DIR = Path(__file__).with_name("fonts")
EMBEDDED = {"Cinzel": ("Cinzel.ttf", "Palatino Linotype")}
_fonts_loaded = False


def load_fonts() -> None:
    """Charge les polices embarquées (une fois, une application Qt doit exister)."""
    global _fonts_loaded
    if _fonts_loaded:
        return
    from PySide6.QtGui import QFontDatabase, QGuiApplication
    if QGuiApplication.instance() is None:
        return
    _fonts_loaded = True
    for family, (file, fallback) in EMBEDDED.items():
        fid = QFontDatabase.addApplicationFont(str(FONTS_DIR / file))
        if fid < 0 or family not in QFontDatabase.applicationFontFamilies(fid):
            for pal in THEMES.values():
                for key in ("title_font", "body_font"):
                    if pal[key] == family:
                        pal[key] = fallback


def names() -> list[str]:
    return list(THEMES)


def current() -> str:
    return _current


def palette() -> dict[str, str]:
    load_fonts()
    return THEMES[_current]


def set_theme(name: str) -> None:
    global _current
    _current = name if name in THEMES else DEFAULT


def _icons(name: str) -> Path:
    """Flèches et coche dans les couleurs du thème (dessinées une fois)."""
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF

    pal = THEMES[name]
    out = Path(tempfile.gettempdir()) / "farmeur_wizardry_theme" / name
    out.mkdir(parents=True, exist_ok=True)

    def draw(file: str, w: int, h: int, paint) -> None:
        img = QImage(w, h, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        paint(p)
        p.end()
        img.save(str(out / file))

    def triangle(color: str, up: bool):
        def paint(p):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color))
            pts = ([QPointF(1, 8), QPointF(13, 8), QPointF(7, 1)] if up
                   else [QPointF(1, 2), QPointF(13, 2), QPointF(7, 9)])
            p.drawPolygon(QPolygonF(pts))
        return paint

    def check(p):
        p.setPen(QPen(QColor(pal["on_accent"]), 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline(QPolygonF([QPointF(4, 11), QPointF(8.5, 15), QPointF(16, 5)]))

    for suffix, color in (("", pal["title"]), ("_off", pal["line_hi"])):
        draw(f"arrow_up{suffix}.png", 14, 10, triangle(color, True))
        draw(f"arrow_down{suffix}.png", 14, 10, triangle(color, False))
    draw("check.png", 20, 20, check)
    return out


def stylesheet(name: str | None = None) -> str:
    """Feuille de style du thème (une application Qt doit déjà exister)."""
    name = name if name in THEMES else _current
    load_fonts()
    text = TEMPLATE.read_text(encoding="utf-8")
    values = dict(THEMES[name], assets=_icons(name).as_posix())
    for key, value in values.items():
        text = text.replace(f"@{key}@", value)
    return text
