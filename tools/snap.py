"""Capture de la fenêtre du jeu en PNG.

Usage :
    .venv\\Scripts\\python tools\\snap.py                 # une capture
    .venv\\Scripts\\python tools\\snap.py --delay 3       # attend 3 s
    .venv\\Scripts\\python tools\\snap.py --name combat   # nom du fichier
Les fichiers vont dans captures/snaps/.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402

from app.core.capture import GameCapture  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--delay", type=float, default=0.0)
    ap.add_argument("--name", default="")
    ap.add_argument("--out", default=str(ROOT / "captures" / "snaps"))
    ap.add_argument("--backend", default="auto", choices=["auto", "dxcam", "mss"])
    args = ap.parse_args()

    if args.delay:
        time.sleep(args.delay)
    cap = GameCapture(backend=args.backend)
    try:
        frame = cap.grab()
    finally:
        cap.close()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    name = f"{stamp}_{args.name}.png" if args.name else f"{stamp}.png"
    path = out / name
    cv2.imwrite(str(path), frame)
    w = cap.window
    print(f"{path}  {frame.shape[1]}x{frame.shape[0]}  écran={w.monitor_device}")


if __name__ == "__main__":
    main()
