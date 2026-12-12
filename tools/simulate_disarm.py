"""Rejoue les mini-jeux enregistrés dans le solveur, hors jeu.

Pour chaque enregistrement, on donne au solveur les lectures de la jauge image
par image, jusqu'au premier clic humain. Quand le solveur décide de cliquer,
on regarde dans l'enregistrement où se trouvait réellement le curseur k images
plus tard (k = délai réel supposé), et si cette position était dans une zone.

On teste plusieurs délais réels, avec un solveur bien calibré (k identique)
puis mal calibré (k ± 1), pour mesurer la marge d'erreur.

Usage :
    .venv\\Scripts\\python tools\\simulate_disarm.py captures\\sessions\\*
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from app.bot.disarm_solver import FRAME_S, DisarmSolver, ZoneTracker  # noqa: E402

EVAL_TOL = 0.004   # tolérance d'évaluation (stricte) : 3 px sur 763


def load(npz: Path):
    d = np.load(npz)
    t, c = d["t"], d["cursor"]
    zones = json.loads(str(d["zones"]))
    clicks = d["clicks"] if d["clicks"].size else np.zeros((0, 3))
    w = int(d["strips"].shape[2])
    return t, c, zones, clicks, w


def first_human_click(clicks: np.ndarray) -> float:
    return float(clicks[0][0]) if len(clicks) else float("inf")


def truth_zones(t, c, zones, w, t_end):
    """Zones de référence : suivies sur tout le segment avant le clic humain,
    en ignorant les images où le curseur est sur une zone."""
    tr = ZoneTracker(w)
    for i in range(len(t)):
        if t[i] > t_end:
            break
        tr.feed(float(t[i]), [tuple(z) for z in zones[i]], None if np.isnan(c[i]) else float(c[i]))
    return tr.stable


def run_one(npz: Path, k_true: int, k_solver: int):
    t, c, zones, clicks, w = load(npz)
    t_end = first_human_click(clicks) - 0.02
    gt = truth_zones(t, c, zones, w, t_end)
    solver = DisarmSolver(w, latency_frames=k_solver, model="k")
    ok = ~np.isnan(c)
    tt, cc = t[ok], c[ok]
    chg = np.concatenate(([0], np.flatnonzero(np.abs(np.diff(cc)) > 0.5) + 1))
    tp, xp = tt[chg], cc[chg]

    for i in range(len(t)):
        if t[i] > t_end:
            break
        cx = None if np.isnan(c[i]) else float(c[i])
        if solver.update(float(t[i]), True, [tuple(z) for z in zones[i]], cx) == "CLICK":
            # position réelle k_true images après l'image vue
            target_t = t[i] + k_true * FRAME_S
            j = int(np.argmin(np.abs(tp - target_t)))
            if abs(tp[j] - target_t) > FRAME_S * 0.6 or tp[j] > t_end:
                return {"result": "hors_donnees", "t": float(t[i])}
            x_real = float(xp[j])
            zs = gt
            tol = EVAL_TOL * w
            hit = any(z.a - tol <= x_real <= z.b + tol for z in zs)
            dist = min(abs(x_real - z.center) for z in zs) if zs else None
            return {"result": "reussi" if hit else "rate", "t": float(t[i]),
                    "x_real": round(x_real), "dist_centre": round(dist, 1) if dist is not None else None,
                    "zones": [(z.a, z.b) for z in zs]}
    return {"result": "pas_de_clic", "t": float(min(t_end, t[-1]))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("sessions", nargs="+")
    args = ap.parse_args()
    files: list[Path] = []
    for s in args.sessions:
        for p in glob.glob(s):
            files += sorted(Path(p, "disarm").glob("disarm_*.npz"))

    summary: dict[str, dict[str, int]] = {}
    for k_true in (2, 3, 4, 5):
        for k_solver, label in ((k_true, "calibré"), (k_true - 1, "k-1"), (k_true + 1, "k+1")):
            key = f"délai réel {k_true} img, solveur {label}"
            counts = {"reussi": 0, "rate": 0, "pas_de_clic": 0, "hors_donnees": 0}
            for f in files:
                r = run_one(f, k_true, k_solver)
                counts[r["result"]] += 1
            summary[key] = counts
            print(f"{key:38s} {counts}")

    print("\nDétail (délai réel 3 images, solveur calibré) :")
    for f in files:
        _, _, _, clicks, w = load(f)
        r = run_one(f, 3, 3)
        print(f"  {f.parent.parent.name[-6:]}/{f.stem}: {r['result']:12s} à t={r['t']:.2f}s "
              f"(1er clic humain {first_human_click(clicks):.2f}s) "
              + (f"position {r.get('x_real')} écart centre {r.get('dist_centre')} zones {r.get('zones')}"
                 if r['result'] in ('reussi', 'rate') else ""))


if __name__ == "__main__":
    main()
