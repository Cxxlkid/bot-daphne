"""Analyse des mini-jeux enregistrés par tools/recorder.py.

Pour chaque mini-jeu : vitesse du curseur, largeur des zones, et pour chaque
clic sur Disarm : position au moment du clic, position où le curseur s'est
figé (= position retenue par le jeu), délai équivalent, réussite ou échec.

Usage :
    .venv\\Scripts\\python tools\\analyze_disarm.py captures\\sessions\\<date>
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass


def merge_zones(zones: list[list[int]], gap: int) -> list[tuple[int, int]]:
    """Fusionne les morceaux d'une même zone coupée par le curseur blanc."""
    out: list[list[int]] = []
    for a, b in sorted(zones):
        if out and a - out[-1][1] <= gap:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def stable_zones(all_zones: list, bar_w: int) -> list[tuple[int, int]]:
    """Zones « définitives » : on prend la 2e moitié du mini-jeu (après
    l'animation d'apparition) et, pour chaque zone, l'étendue la plus courante."""
    gap = max(3, int(bar_w * 0.02))
    half = all_zones[len(all_zones) // 2:] or all_zones
    merged = [merge_zones(z, gap) for z in half if z]
    if not merged:
        return []
    counts: dict[int, int] = {}
    for m in merged:
        counts[len(m)] = counts.get(len(m), 0) + 1
    n = max(counts, key=counts.get)
    sel = np.array([m for m in merged if len(m) == n], dtype=float)
    med = np.median(sel, axis=0)
    return [(int(a), int(b)) for a, b in med]


def analyze(npz_path: Path, disarm_btn: tuple[int, int, int, int]) -> dict:
    d = np.load(npz_path)
    t = d["t"]
    c = d["cursor"]
    zones = json.loads(str(d["zones"]))
    clicks = d["clicks"] if d["clicks"].size else np.zeros((0, 3))
    bar_w = int(d["strips"].shape[2]) if d["strips"].ndim == 4 else 763

    ok = ~np.isnan(c)
    tt, cc = t[ok], c[ok]
    # points de changement (première apparition de chaque nouvelle position)
    chg = np.concatenate(([0], np.flatnonzero(np.abs(np.diff(cc)) > 0.5) + 1))
    tp, xp = tt[chg], cc[chg]
    v = np.diff(xp) / np.maximum(np.diff(tp), 1e-6)
    good = (np.abs(v) > 50) & (np.abs(v) < 5000)
    speed = float(np.median(np.abs(v[good]))) if good.any() else float("nan")
    step = float(np.median(np.abs(np.diff(xp))[good])) if good.any() else float("nan")

    zs = stable_zones(zones, bar_w)
    res = {
        "file": npz_path.name,
        "duration_s": round(float(t[-1]), 2) if len(t) else 0,
        "bar_w": bar_w,
        "speed_px_s": round(speed),
        "speed_bar_s": round(speed / bar_w, 2),
        "step_px_per_frame": round(step, 1),
        "zones": zs,
        "zone_w_px": [b - a + 1 for a, b in zs],
        "zone_w_pct": [round(100 * (b - a + 1) / bar_w, 1) for a, b in zs],
        "clicks": [],
    }
    l, tp_, r, b = disarm_btn
    for tc, x, y in clicks:
        on_btn = l <= x <= r and tp_ <= y <= b
        entry = {"t": round(float(tc), 3), "x": int(x), "y": int(y), "disarm": bool(on_btn)}
        if on_btn and len(tt):
            i = min(np.searchsorted(tt, tc), len(tt) - 1)
            xc = float(cc[i])
            stop = None
            for j in range(i, len(tt)):
                if tt[j] + 0.25 > tt[-1]:
                    break
                w = (tt >= tt[j]) & (tt <= tt[j] + 0.25)
                if np.ptp(cc[w]) < 1:
                    stop = (float(tt[j] - tc), float(cc[j]))
                    break
            entry["x_at_click"] = round(xc)
            if stop:
                xs = stop[1]
                # zones au moment du gel
                k = min(np.searchsorted(t, tc + stop[0]), len(zones) - 1)
                zk = merge_zones(zones[k], max(3, int(bar_w * 0.02))) or zs
                inside = any(a - 3 <= xs <= bb + 3 for a, bb in zk)
                entry.update({
                    "x_frozen": round(xs),
                    "freeze_after_ms": round(stop[0] * 1000),
                    "latency_equiv_ms": round(abs(xs - xc) / speed * 1000) if speed else None,
                    "zones_at_freeze": zk,
                    "success": inside,
                })
            else:
                entry["x_frozen"] = None
        res["clicks"].append(entry)
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    args = ap.parse_args()
    s = Path(args.session)
    meta = json.loads((s / "session.json").read_text(encoding="utf-8"))
    W, H = meta["client_size"]
    k = H / 1080
    # bouton Disarm ≈ (960, 672) en 1080p, rayon ~70 px
    cx, cy = W / 2, 672 * k
    btn = (int(cx - 90 * k), int(cy - 90 * k), int(cx + 90 * k), int(cy + 90 * k))
    results = []
    for f in sorted((s / "disarm").glob("disarm_*.npz")):
        r = analyze(f, btn)
        results.append(r)
        print(f"{r['file']}: {r['duration_s']}s  vitesse {r['speed_bar_s']} barre/s "
              f"({r['step_px_per_frame']} px/image)  zones {r['zone_w_pct']} % de la barre")
        for cl in r["clicks"]:
            if not cl["disarm"]:
                continue
            if cl.get("x_frozen") is None:
                print(f"    clic t={cl['t']}: pas de gel détecté")
                continue
            print(f"    clic t={cl['t']}: curseur {cl['x_at_click']} -> figé {cl['x_frozen']} "
                  f"(délai équiv. {cl['latency_equiv_ms']} ms) zones {cl['zones_at_freeze']} "
                  f"=> {'RÉUSSI' if cl['success'] else 'RATÉ'}")
    (s / "disarm_analysis.json").write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
