"""Fabrique les modèles de chiffres du cœur (assets/templates/digits/N.png).

Source : les écrans « Who will open it? » enregistrés, dont les valeurs ont
été relevées à la main (HEART_TRUTH). Pour chaque chiffre, on moyenne toutes
ses occurrences. Ajouter des écrans ici (avec le chiffre 2 dès qu'on en a un)
puis relancer :
    .venv\\Scripts\\python tools\\make_digit_templates.py
"""
from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.vision.hearts import (DIGIT_DIR, cell_has_ink, cell_patch, number_crop,  # noqa: E402
                               yellowness)

S1 = "captures/sessions/20261212_165054/screens/"
S2 = "captures/sessions/20261212_171755/screens/"
LIVE = "captures/hearts_live/"   # captures 1440p du bot en jeu (supprimées par erreur le 15/12)

# Cœurs relevés à la main, cartes 1, 3, 4, 5, 6 (la carte 2 n'affiche pas de cœur).
_A = {1: 100, 3: 100, 4: 90, 5: 90, 6: 100}
_B = {1: 100, 3: 100, 4: 90, 5: 83, 6: 100}
_C = {1: 100, 3: 100, 4: 90, 5: 80, 6: 100}
_D = {1: 100, 3: 100, 4: 90, 5: 80, 6: 99}
HEART_TRUTH: dict[str, dict[int, int]] = {
    S1 + "00025_screen.jpg": _A, S1 + "00026_click.jpg": _A,
    S1 + "00035_click.jpg": _A, S1 + "00041_click.jpg": _A,
    S1 + "00113_click.jpg": _B, S1 + "00226_click.jpg": _B,
    S2 + "00021_screen.jpg": _C, S2 + "00022_click.jpg": _C, S2 + "00034_click.jpg": _C,
    S2 + "00052_click.jpg": _C, S2 + "00058_click.jpg": _C,
    S2 + "00071_screen.jpg": _D, S2 + "00072_click.jpg": _D, S2 + "00096_click.jpg": _D,
    S2 + "00108_click.jpg": {**_D, 5: 74},
    S2 + "00128_click.jpg": {**_D, 5: 75}, S2 + "00163_click.jpg": {**_D, 5: 75},
    S2 + "00203_click.jpg": {**_C, 5: 69}, S2 + "00219_click.jpg": {**_C, 5: 69},
    S2 + "00231_click.jpg": {**_C, 5: 69},
    S2 + "00241_click.jpg": {**_D, 5: 70}, S2 + "00267_screen.jpg": {**_D, 5: 70},
    S2 + "00268_click.jpg": {**_D, 5: 70}, S2 + "00284_click.jpg": {**_D, 5: 70},
    # 12/12, 1er tour avec lecture du cœur : le 9 de « 90 » était lu « 2 ».
    LIVE + "20261212_215837_coeur_douteux.jpg": _A,
    LIVE + "20261212_215906_coeur_douteux.jpg": _A,
    LIVE + "20261212_220202_coeur_douteux.jpg": _A,
    LIVE + "20261212_220238_coeur_douteux.jpg": _A,
    LIVE + "20261212_220318_coeur_douteux.jpg": _A,
    # 14/12, Ghost Castle : le « 1 » des unités lu « 3 » (81 → 83), le « 2 » lu « 7 ».
    LIVE + "20261214_174012_coeur_douteux.jpg": {1: 100, 3: 100, 4: 70, 5: 89, 6: 81},
    LIVE + "20261214_174051_coeur_douteux.jpg": {1: 100, 3: 100, 4: 70, 5: 89, 6: 81},
    LIVE + "20261214_174105_coeur_douteux.jpg": {1: 100, 3: 100, 4: 70, 5: 89, 6: 81},
    LIVE + "20261214_174228_coeur_douteux.jpg": {1: 100, 3: 100, 4: 70, 5: 89, 6: 81},
    LIVE + "20261214_174244_coeur_douteux.jpg": {1: 100, 3: 100, 4: 70, 5: 89, 6: 81},
    LIVE + "20261214_174303_coeur_douteux.jpg": {1: 100, 3: 100, 4: 71, 5: 89, 6: 81},
    LIVE + "20261214_174500_coeur_douteux.jpg": {1: 100, 3: 100, 4: 71, 5: 90, 6: 81},
    LIVE + "20261214_174516_coeur_douteux.jpg": {1: 100, 3: 100, 4: 71, 5: 90, 6: 81},
    LIVE + "20261214_174533_coeur_douteux.jpg": {1: 100, 3: 100, 4: 71, 5: 90, 6: 81},
    LIVE + "20261214_174637_coeur_douteux.jpg": {1: 100, 3: 100, 4: 71, 5: 90, 6: 82},
    LIVE + "20261214_174719_coeur_douteux.jpg": {1: 100, 3: 100, 4: 71, 5: 90, 6: 82},
}


def main() -> None:
    samples: dict[str, list[np.ndarray]] = defaultdict(list)
    bad = 0
    for rel, truth in HEART_TRUTH.items():
        if not (ROOT / rel).exists():          # hearts_live perdues au ménage du 15/12
            continue
        frame = cv2.imread(str(ROOT / rel))
        if frame is None:
            print(f"absent : {rel}")
            continue
        for slot, value in truth.items():
            y = yellowness(number_crop(frame, slot))
            text = str(value)
            n_ink = sum(cell_has_ink(y, c) for c in range(3))
            if n_ink != len(text):
                bad += 1
                print(f"cases : {rel} carte {slot} : {n_ink} cases pleines pour « {text} »")
                continue
            for cell, ch in enumerate(reversed(text)):
                # Le 1 des unités/dizaines n'est pas placé comme celui de « 100 ».
                key = "1u" if ch == "1" and cell < 2 else ch
                samples[key].append(cell_patch(y, cell).astype(np.float32))
    DIGIT_DIR.mkdir(parents=True, exist_ok=True)
    for ch in [*"0123456789", "1u"]:
        if not samples[ch]:
            print(f"chiffre {ch} : aucun exemple")
            continue
        mean = np.mean(samples[ch], axis=0)
        cv2.imwrite(str(DIGIT_DIR / f"{ch}.png"), np.clip(mean, 0, 255).astype(np.uint8))
        print(f"chiffre {ch} : {len(samples[ch])} exemples")
    print(f"découpes ratées : {bad}")


if __name__ == "__main__":
    main()
