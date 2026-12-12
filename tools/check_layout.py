"""Dessine les zones cliquées par le bot sur des captures réelles, pour
vérifier les positions à l'œil (une planche par type d'écran).

Usage :
    .venv\\Scripts\\python tools\\check_layout.py [dossier de sortie]
Les captures viennent des séances enregistrées (captures/sessions/*/screens).
"""
from __future__ import annotations

import glob
import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from app.core import layout as L  # noqa: E402
from app.vision.screens import Screen, classify  # noqa: E402

TARGETS = {
    Screen.EXPLORATION: {"coffre": L.ICON_CHEST, "sortie": L.ICON_EXIT},
    Screen.NO_TREASURE: {"sortie": L.ICON_EXIT},
    Screen.DUNGEON_SELECT: {f"etage {i + 1}": b for i, b in enumerate(L.FLOOR_BUTTONS)},
    Screen.BATTLE: {"Spd": L.BATTLE_SPD, "Auto": L.BATTLE_AUTO},
    Screen.CHEST_PROMPT: {"Open": L.CHEST_OPEN},
    Screen.WHO_OPENS: {str(k): b for k, b in L.OPENER_SLOTS.items()},
    Screen.DISARM: {"Disarm": L.DISARM_BUTTON},
    Screen.REWARD: {"clic": L.REWARD_PANEL},
}


def draw(img, boxes: dict) -> None:
    h, w = img.shape[:2]
    for name, box in boxes.items():
        l, t, r, b = box.to_px(w, h)
        cv2.rectangle(img, (l, t), (r, b), (0, 0, 255), 2)
        cx, cy = box.center_px(w, h)
        cv2.drawMarker(img, (cx, cy), (0, 255, 255), cv2.MARKER_CROSS, 20, 2)
        cv2.putText(img, name, (l, t - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "captures" / "check_layout"
    out.mkdir(parents=True, exist_ok=True)
    found: dict[Screen, Path] = {}
    for p in sorted(glob.glob(str(ROOT / "captures/sessions/*/screens/*.jpg"))):
        if len(found) == len(TARGETS):
            break
        img = cv2.imread(p)
        if img is None:
            continue
        st = classify(img).screen
        if st in TARGETS and st not in found:
            found[st] = Path(p)
            draw(img, TARGETS[st])
            cv2.imwrite(str(out / f"{st.value}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
            print(f"{st.value:18s} <- {Path(p).parent.parent.name}/{Path(p).name}")
    for st in TARGETS:
        if st not in found:
            print(f"!! aucune capture pour {st.value}")
    print(f"Planches dans {out}")


if __name__ == "__main__":
    main()
