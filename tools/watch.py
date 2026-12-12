"""Observe le jeu en direct et affiche l'écran reconnu à chaque changement.
Ne clique jamais : sert à vérifier la reconnaissance sur un autre PC.

Usage :
    .venv\\Scripts\\python tools\\watch.py            (Ctrl+C pour arrêter)
"""
from __future__ import annotations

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
from app.core.window import visible_fraction  # noqa: E402
from app.vision.screens import classify  # noqa: E402


def main() -> None:
    cap = GameCapture()
    w, h = cap.size()
    print(f"Jeu trouvé : zone de jeu {w}×{h}. Ctrl+C pour arrêter.")
    last, since, n, t0 = None, time.time(), 0, time.time()
    try:
        while True:
            frame = cap.grab()
            if frame is None:
                time.sleep(0.01)
                continue
            n += 1
            st = str(classify(frame))
            if st != last:
                now = time.time()
                print(f"{time.strftime('%H:%M:%S')}  {st:38s} (précédent pendant {now - since:.1f} s)")
                last, since = st, now
            if n % 300 == 0:
                vis = visible_fraction(cap.window)
                if vis < 0.9:
                    print(f"  !! le jeu n'est visible qu'à {vis:.0%} : une fenêtre le recouvre")
            time.sleep(0.05)
    except KeyboardInterrupt:
        print(f"\n{n} images analysées en {time.time() - t0:.0f} s.")
    finally:
        cap.close()


if __name__ == "__main__":
    main()
