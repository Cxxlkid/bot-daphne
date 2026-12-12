"""Passe la reconnaissance d'écrans sur des captures et fait une planche par
écran reconnu, pour vérifier à l'œil (et un CSV avec les scores).

Usage :
    .venv\\Scripts\\python tools\\test_screens.py "captures/sessions/*/screens" --out captures/test_screens
    .venv\\Scripts\\python tools\\test_screens.py docs/reference-screens --scale 0.75
"""
from __future__ import annotations

import argparse
import csv
import glob
import sys
import time
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from app.vision.screens import classify  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--out", default="captures/test_screens")
    ap.add_argument("--scale", type=float, default=1.0,
                    help="redimensionne les images avant le test (ex. 1.333 pour simuler 1440p)")
    args = ap.parse_args()

    files: list[str] = []
    for d in args.dirs:
        for p in glob.glob(d):
            files += sorted(str(f) for f in Path(p).iterdir()
                            if f.suffix.lower() in (".jpg", ".png", ".webp"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    groups: dict[str, list[tuple[str, np.ndarray]]] = defaultdict(list)
    times = []
    with open(out / "resultats.csv", "w", newline="", encoding="utf-8") as fh:
        wr = csv.writer(fh)
        wr.writerow(["fichier", "ecran", "detail", "scores"])
        for f in files:
            img = cv2.imread(f)
            if img is None:
                continue
            if img.shape[1] * 9 != img.shape[0] * 16:   # captures recadrées : ignorées
                continue
            if args.scale != 1.0:
                img = cv2.resize(img, None, fx=args.scale, fy=args.scale, interpolation=cv2.INTER_LINEAR)
            t0 = time.perf_counter()
            st = classify(img)
            times.append(time.perf_counter() - t0)
            wr.writerow([f, st.screen.value, str(st), st.scores])
            th = cv2.resize(img, (320, 180), interpolation=cv2.INTER_AREA)
            label = Path(f).parent.parent.name[-6:] + "/" + Path(f).stem[:5]
            cv2.putText(th, label, (3, 14), 0, 0.45, (0, 0, 0), 3)
            cv2.putText(th, label, (3, 14), 0, 0.45, (0, 255, 255), 1)
            cv2.putText(th, str(st)[:40], (3, 172), 0, 0.42, (0, 0, 0), 3)
            cv2.putText(th, str(st)[:40], (3, 172), 0, 0.42, (255, 255, 255), 1)
            groups[st.screen.value].append((f, th))

    print(f"{len(times)} images, {1000 * np.mean(times):.1f} ms par image en moyenne")
    for name, items in sorted(groups.items(), key=lambda kv: -len(kv[1])):
        print(f"  {name:18s} {len(items)}")
        C = 6
        for s in range(0, len(items), 48):
            chunk = [th for _, th in items[s:s + 48]]
            while len(chunk) % C:
                chunk.append(np.zeros_like(chunk[0]))
            rows = [np.hstack(chunk[i:i + C]) for i in range(0, len(chunk), C)]
            cv2.imwrite(str(out / f"{name}_{s // 48:02d}.jpg"), np.vstack(rows),
                        [cv2.IMWRITE_JPEG_QUALITY, 80])


if __name__ == "__main__":
    main()
