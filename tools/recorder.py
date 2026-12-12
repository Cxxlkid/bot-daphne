"""Enregistreur de session de jeu (collecte de données pour le développement).

Pendant que tu joues normalement, il enregistre :
  1. ÉCRANS : une image 1920×1080 (JPEG) à chaque changement d'écran stable,
     à chaque clic de souris (image juste avant le clic) et toutes les 20 s.
  2. MINI-JEU DE DÉSAMORÇAGE : dès que la jauge apparaît, il lit la jauge à
     pleine vitesse (position du curseur, zones orange, horodatage précis),
     et note tes clics. Un fichier .npz + un résumé .json par mini-jeu.
  3. ÉVÉNEMENTS : events.csv (clics, changements d'écran, mini-jeux).

Rien n'est envoyé nulle part : tout reste dans captures/sessions/<date>/.

Usage :
    .venv\\Scripts\\python tools\\recorder.py                # jusqu'à F10
    .venv\\Scripts\\python tools\\recorder.py --minutes 30
Arrêt : touche F10 (même en jeu), Ctrl+C, ou créer le fichier captures/STOP.
"""
from __future__ import annotations

import argparse
import csv
import ctypes
from ctypes import wintypes
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from app.core.capture import GameCapture  # noqa: E402
from app.core.layout import DISARM_BAR, DISARM_PANEL, REF_H, REF_W  # noqa: E402
from app.core.window import visible_fraction  # noqa: E402
from app.vision.disarm_gauge import read_gauge  # noqa: E402

user32 = ctypes.windll.user32
VK_LBUTTON, VK_F10 = 0x01, 0x79

SCREEN_PERIOD_S = 0.2        # échantillonnage des écrans
SCREEN_DIFF_SAVE = 7.0       # écart moyen (0-255) pour considérer un nouvel écran
SCREEN_DIFF_STABLE = 2.5     # écart max entre 2 échantillons pour dire « stable »
SCREEN_KEEPALIVE_S = 20.0
DISARM_END_GRACE_S = 0.6     # jauge absente depuis X s = mini-jeu terminé
DISARM_STRIP_ROWS = 8        # lignes conservées de la barre (le curseur est vertical)
DISARM_PANEL_EVERY_S = 0.25  # image complète du panneau pendant le mini-jeu


def key_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def cursor_pos() -> tuple[int, int]:
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def signature(frame: np.ndarray) -> np.ndarray:
    small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.int16)


class DisarmSession:
    def __init__(self, index: int, t0: float, bar_w: int):
        self.index = index
        self.t0 = t0
        self.bar_w = bar_w
        self.t: list[float] = []
        self.cursor: list[float] = []
        self.zones: list[list[tuple[int, int]]] = []
        self.strips: list[np.ndarray] = []
        self.clicks: list[tuple[float, int, int]] = []
        self.last_active = t0
        self.last_panel_save = 0.0
        self.panel_count = 0

    def add(self, t: float, reading, bar_img: np.ndarray) -> None:
        self.t.append(t - self.t0)
        self.cursor.append(np.nan if reading.cursor_x is None else reading.cursor_x)
        self.zones.append(reading.zones)
        self.strips.append(cv2.resize(bar_img, (bar_img.shape[1], DISARM_STRIP_ROWS),
                                      interpolation=cv2.INTER_AREA))

    def summary(self) -> dict:
        t = np.array(self.t)
        c = np.array(self.cursor)
        ok = ~np.isnan(c)
        info: dict = {
            "index": self.index,
            "frames": len(t),
            "duration_s": float(t[-1]) if len(t) else 0.0,
            "fps": float(len(t) / t[-1]) if len(t) > 1 and t[-1] > 0 else 0.0,
            "bar_width_px": self.bar_w,
            "cursor_detected_ratio": float(ok.mean()) if len(c) else 0.0,
            "clicks": [{"t": round(ct - self.t0, 4), "x": x, "y": y} for ct, x, y in self.clicks],
        }
        if ok.sum() > 3:
            tc, cc = t[ok], c[ok]
            dt = np.diff(tc)
            v = np.diff(cc) / np.where(dt > 0, dt, np.nan)
            info["cursor_min_x"] = float(cc.min())
            info["cursor_max_x"] = float(cc.max())
            info["speed_px_s_median"] = float(np.nanmedian(np.abs(v)))
            info["speed_bar_per_s"] = float(np.nanmedian(np.abs(v)) / self.bar_w)
        if self.zones:
            info["zones_first"] = self.zones[0]
            info["zones_last"] = self.zones[-1]
        return info

    def save(self, folder: Path) -> dict:
        folder.mkdir(parents=True, exist_ok=True)
        base = folder / f"disarm_{self.index:03d}"
        zones_json = json.dumps(self.zones)
        np.savez_compressed(
            f"{base}.npz",
            t=np.array(self.t), cursor=np.array(self.cursor),
            strips=np.array(self.strips, dtype=np.uint8) if self.strips else np.zeros((0,)),
            zones=np.array(zones_json),
            clicks=np.array([(ct - self.t0, x, y) for ct, x, y in self.clicks], dtype=float),
        )
        info = self.summary()
        Path(f"{base}.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
        return info


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=0.0, help="0 = jusqu'à F10")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = Path(args.out) if args.out else ROOT / "captures" / "sessions" / stamp
    screens_dir, disarm_dir = out / "screens", out / "disarm"
    screens_dir.mkdir(parents=True, exist_ok=True)
    stop_file = ROOT / "captures" / "STOP"
    stop_file.unlink(missing_ok=True)

    cap = GameCapture()
    win = cap.window
    W, H = cap.size
    panel = DISARM_PANEL.to_px(W, H)
    bar = DISARM_BAR.to_px(W, H)
    bar_in_panel = (bar[0] - panel[0], bar[1] - panel[1], bar[2] - panel[0], bar[3] - panel[1])
    meta = {
        "started": stamp, "client_size": [W, H], "monitor": win.monitor_device,
        "disarm_panel_px": panel, "disarm_bar_px": bar,
    }
    (out / "session.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    ev_file = open(out / "events.csv", "w", newline="", encoding="utf-8")
    ev = csv.writer(ev_file)
    ev.writerow(["t", "type", "detail"])
    t_start = time.perf_counter()

    def log(kind: str, detail: str = "") -> None:
        ev.writerow([f"{time.perf_counter() - t_start:.3f}", kind, detail])
        ev_file.flush()
        print(f"[{time.perf_counter() - t_start:7.1f}s] {kind} {detail}")

    print(f"Enregistrement dans {out}")
    print(f"Jeu {W}x{H} sur {win.monitor_device}. Arrêt : F10.")
    vis = visible_fraction(win)
    if vis < 0.95:
        print(f"ATTENTION : seulement {vis:.0%} du jeu est visible. Mets le jeu au premier plan.")

    screen_count = 0
    last_sig: np.ndarray | None = None
    saved_sig: np.ndarray | None = None
    last_screen_t = 0.0
    last_save_t = 0.0
    last_full: np.ndarray | None = None
    mouse_was_down = False
    disarm: DisarmSession | None = None
    disarm_count = 0
    last_vis_check = 0.0

    def save_screen(frame: np.ndarray, reason: str) -> str:
        nonlocal screen_count
        screen_count += 1
        name = f"{screen_count:05d}_{reason}.jpg"
        img = cv2.resize(frame, (REF_W, REF_H), interpolation=cv2.INTER_AREA) \
            if (frame.shape[1], frame.shape[0]) != (REF_W, REF_H) else frame
        cv2.imwrite(str(screens_dir / name), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        return name

    try:
        while True:
            now = time.perf_counter()
            if key_down(VK_F10) or stop_file.exists():
                log("stop", "F10/STOP")
                break
            if args.minutes and now - t_start > args.minutes * 60:
                log("stop", "durée atteinte")
                break

            # --- visibilité du jeu (toutes les 5 s)
            if now - last_vis_check > 5:
                last_vis_check = now
                v = visible_fraction(win)
                if v < 0.95:
                    log("warning", f"jeu visible a {v:.0%}")

            # --- clics souris (bord montant)
            down = key_down(VK_LBUTTON)
            if down and not mouse_was_down:
                mx, my = cursor_pos()
                cx, cy = mx - win.client.left, my - win.client.top
                if not (0 <= cx < W and 0 <= cy < H):
                    pass  # clic hors du jeu (autre écran) : ignoré
                elif disarm is not None:
                    disarm.clicks.append((now, cx, cy))
                    log("click_disarm", f"{cx},{cy}")
                else:
                    name = save_screen(last_full, "click") if last_full is not None else ""
                    rx, ry = round(cx * REF_W / W), round(cy * REF_H / H)
                    log("click", f"{cx},{cy} ref1080={rx},{ry} {name}")
            mouse_was_down = down

            # --- jauge du mini-jeu
            pimg = cap.grab(region=panel, new_frame_only=True)
            if pimg is not None:
                bl, bt, br, bb = bar_in_panel
                bimg = pimg[bt:bb, bl:br]
                reading = read_gauge(bimg)
                if reading.active:
                    if disarm is None:
                        disarm_count += 1
                        disarm = DisarmSession(disarm_count, now, bimg.shape[1])
                        log("disarm_start", f"#{disarm_count} zones={reading.zones}")
                    disarm.add(now, reading, bimg)
                    disarm.last_active = now
                    if now - disarm.last_panel_save > DISARM_PANEL_EVERY_S:
                        disarm.last_panel_save = now
                        disarm.panel_count += 1
                        d = disarm_dir / f"disarm_{disarm.index:03d}_panels"
                        d.mkdir(parents=True, exist_ok=True)
                        cv2.imwrite(str(d / f"{now - disarm.t0:08.3f}.png"), pimg)
            if disarm is not None and now - disarm.last_active > DISARM_END_GRACE_S:
                info = disarm.save(disarm_dir)
                log("disarm_end", json.dumps({k: info.get(k) for k in
                    ("frames", "fps", "duration_s", "speed_bar_per_s", "clicks")}))
                disarm = None

            # --- écrans (hors mini-jeu, à basse fréquence)
            if disarm is None and now - last_screen_t >= SCREEN_PERIOD_S:
                last_screen_t = now
                full = cap.grab()
                if full is not None:
                    last_full = full
                    sig = signature(full)
                    stable = last_sig is not None and np.abs(sig - last_sig).mean() < SCREEN_DIFF_STABLE
                    changed = saved_sig is None or np.abs(sig - saved_sig).mean() > SCREEN_DIFF_SAVE
                    if stable and changed:
                        name = save_screen(full, "screen")
                        saved_sig, last_save_t = sig, now
                        log("screen", name)
                    elif now - last_save_t > SCREEN_KEEPALIVE_S:
                        name = save_screen(full, "periodic")
                        saved_sig, last_save_t = sig, now
                    last_sig = sig

            if disarm is None:
                time.sleep(0.01)
            else:
                time.sleep(0.0005)
    except KeyboardInterrupt:
        log("stop", "Ctrl+C")
    finally:
        if disarm is not None:
            disarm.save(disarm_dir)
        ev_file.close()
        cap.close()
        print(f"Terminé : {screen_count} écrans, {disarm_count} mini-jeux -> {out}")


if __name__ == "__main__":
    main()
