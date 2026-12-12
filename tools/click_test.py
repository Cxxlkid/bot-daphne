"""Premier essai des entrées souris en jeu, pas à pas.

Modes :
    survol  : place la souris sur chacune des 4 icônes sous la minimap,
              2 s chacune, SANS CLIQUER. Sert à vérifier les coordonnées.
    coffre  : un seul clic sur l'icône coffre (déplacement auto vers le
              coffre le plus proche). Refuse si l'écran n'est pas l'exploration.

Usage :
    .venv\\Scripts\\python tools\\click_test.py survol
    .venv\\Scripts\\python tools\\click_test.py coffre

Ne touche pas la souris pendant l'essai.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from app.core.capture import GameCapture  # noqa: E402
from app.core.input import Mouse, cursor_pos  # noqa: E402
from app.core.layout import Box  # noqa: E402
from app.core.window import bring_to_front, is_foreground  # noqa: E402
from app.vision.screens import classify  # noqa: E402
from app.vision.templates import T, match  # noqa: E402

ICONS = [
    ("icon_auto_path", "haut-gauche (retour / recentrer)"),
    ("icon_exit", "haut-droite (SORTIE)"),
    ("icon_check", "bas-gauche (aller au marqueur)"),
    ("icon_chest", "bas-droite (COFFRE)"),
]


def icon_center(frame, name: str) -> tuple[float, tuple[int, int]]:
    """Score du modèle et centre de l'icône trouvée, en pixels de la zone de jeu."""
    tpl = T[name]
    score, (dx, dy) = match(frame, tpl)
    b = tpl.box
    h, w = frame.shape[:2]
    return score, Box(b.anchor, b.x + dx, b.y + dy, b.w, b.h).center_px(w, h)


def grab(cap: GameCapture):
    for _ in range(50):
        f = cap.grab()
        if f is not None:
            return f
        time.sleep(0.02)
    raise RuntimeError("Impossible de capturer le jeu.")


def countdown(n: int = 3) -> None:
    for i in range(n, 0, -1):
        print(f"  départ dans {i}… (lâche la souris)")
        time.sleep(1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["survol", "coffre"])
    args = ap.parse_args()

    cap = GameCapture()
    win = cap.window
    mouse = Mouse(win)
    w, h = cap.size
    print(f"Jeu : zone {w}×{h} à ({win.client.left}, {win.client.top}) sur l'écran.")

    if not is_foreground(win.hwnd):
        bring_to_front(win.hwnd)
        time.sleep(0.5)
        if not is_foreground(win.hwnd):
            print("!! Le jeu n'est pas au premier plan : clique une fois dans le jeu puis relance.")
            return

    frame = grab(cap)
    screen = str(classify(frame))
    print(f"Écran reconnu : {screen}")
    if screen != "exploration":
        print("!! Il faut être en exploration (icônes sous la minimap visibles). Rien n'est fait.")
        return

    if args.mode == "survol":
        countdown()
        for name, label in ICONS:
            score, (x, y) = icon_center(frame, name)
            mouse.move(x, y)
            sx, sy = cursor_pos()
            print(f"  {label:34s} score {score:.2f}  zone ({x}, {y})  écran ({sx}, {sy})")
            time.sleep(2)
        print("Fini, aucun clic. La souris était-elle bien au centre de chaque icône ?")
        return

    # mode coffre : un seul clic
    score, (x, y) = icon_center(frame, "icon_chest")
    print(f"Icône coffre : score {score:.2f}, centre ({x}, {y})")
    if score < T["icon_chest"].threshold:
        print("!! Icône coffre pas trouvée avec assez de certitude. Rien n'est fait.")
        return
    countdown()
    mouse.click(x, y)
    print("Clic envoyé. Observation pendant 5 s :")
    t0, last = time.time(), screen
    while time.time() - t0 < 5:
        st = str(classify(grab(cap)))
        if st != last:
            print(f"  +{time.time() - t0:4.1f} s  {st}")
            last = st
        time.sleep(0.05)
    print("Fini. Le groupe s'est-il mis en marche vers un coffre ?")


if __name__ == "__main__":
    main()
