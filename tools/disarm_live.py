"""Mesure en jeu du délai de clic du solveur (k, en images du jeu).

Déroulé :
  1. Tu ouvres toi-même un coffre AU SOL jusqu'au mini-jeu (qui ouvre…).
  2. Le script reconnaît la jauge, place la souris sur « Disarm » et fait
     tourner le solveur (modèle freinage : réaction 0 ou 1 image puis
     freinage fixe selon la vitesse ; --ancien pour le modèle « k »).
  3. Garde-fou : il ne clique que si les deux arrêts possibles tombent dans
     la zone + la bordure. Sans passage sûr en 12 s, il laisse la main :
     fais le coffre toi-même ou annule avec ×.
  4. Un seul clic, jamais de 2e essai. On compare l'arrêt réel à l'arrêt
     visé, et on note la réaction (0/1 image) et le retard de la capture.
  5. Tout est enregistré dans captures/disarm_live/ (même format que
     l'enregistreur : rejouable avec tools/simulate_disarm.py).

Si tu bouges la souris avant le clic, le script abandonne sans cliquer.
Le script ne clique JAMAIS sur « × ».

Usage :
    .venv\\Scripts\\python tools\\disarm_live.py            (Ctrl+C pour arrêter)
    .venv\\Scripts\\python tools\\disarm_live.py --k 4
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

from app.bot.disarm_record import Recording, capture_phase, reaction_frames  # noqa: E402
from app.bot.disarm_solver import DisarmSolver, Phase, brake_distance  # noqa: E402
from app.core.capture import GameCapture  # noqa: E402
from app.core.input import Mouse  # noqa: E402
from app.core.layout import DISARM_BAR, DISARM_BUTTON  # noqa: E402
from app.core.window import bring_to_front, is_foreground  # noqa: E402
from app.vision.disarm_gauge import read_gauge  # noqa: E402

WAIT_AFTER_CLICK_S = 6.0  # temps max d'observation après le clic
NO_PASS_TIMEOUT_S = 12.0  # sans passage sûr au bout de ce temps : on laisse la main
OUT_ROOT = ROOT / "captures" / "disarm_live"


def is_easy(solver: DisarmSolver) -> tuple[bool, str]:
    """Garde-fou : les deux arrêts possibles (réaction 0 ou 1 image) tombent-ils
    dans la zone + la bordure tolérée ?"""
    p = solver._plan
    assert p is not None
    window = p.zone.half + solver.tol
    off = abs(p.predicted_x - p.zone.center)
    worst = off + p.spread
    detail = (f"pas {p.step:.1f} px/image, zone {p.zone.b - p.zone.a + 1:.0f} px, "
              f"visée à {off:.1f} px du centre, arrêts possibles ±{p.spread:.1f} px, "
              f"pire cas {worst:.1f} px pour une fenêtre de {window:.1f} px")
    return worst <= window, detail


def report(events: list, outcome: str) -> str:
    """Affiche les nouveaux événements du solveur ; renvoie l'issue à jour."""
    for e in events:
        if e.kind == "latency":
            print(f"  curseur figé en x={e.data['frozen_x']:.1f} → délai mesuré "
                  f"{e.data['frames']:.2f} images (k utilisé {e.data['k_used']})")
        elif e.kind == "fail":
            outcome = "raté"
            print("  !! le curseur repart : clic RATÉ. Annule avec × (ne pas retenter).")
        elif e.kind in ("success", "gone"):
            outcome = "réussi" if e.kind == "success" else "jauge disparue"
            print(f"  jauge disparue : {outcome}.")
    return outcome


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=float, default=3, help="délai supposé, en images, décimales permises (défaut 3)")
    ap.add_argument("--ancien", action="store_true",
                    help="ancien modèle (k images fixe, --k) au lieu de la table de glissade")
    args = ap.parse_args()

    cap = GameCapture()
    win = cap.window
    mouse = Mouse(win)
    W, H = cap.size
    bar = DISARM_BAR.to_px(W, H)
    bx, by = DISARM_BUTTON.center_px(W, H)
    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    print(f"Jeu : zone {W}×{H}. Bouton Disarm visé en ({bx}, {by}). " + (f"k fixe = {args.k}." if args.ancien else "modèle freinage + réaction 0/1 image."))
    print("Ouvre un coffre AU SOL jusqu'au mini-jeu. J'attends la jauge… (Ctrl+C pour arrêter)")

    # ---------------------------------------------------------- attente jauge
    try:
        while True:
            img = cap.grab(region=bar, new_frame_only=True)
            if img is not None and read_gauge(img).active:
                break
            time.sleep(0.01)
    except KeyboardInterrupt:
        print("Arrêté avant le mini-jeu.")
        cap.close()
        return

    t0 = time.perf_counter()
    print("Jauge détectée.")
    if not is_foreground(win.hwnd):
        bring_to_front(win.hwnd)
        time.sleep(0.2)
    if not is_foreground(win.hwnd):
        print("!! Le jeu n'est pas au premier plan : aucun clic. Annule avec × et relance.")
        cap.close()
        return

    # Image de contrôle : où la souris va viser.
    full = cap.grab()
    if full is not None:
        shot = full.copy()
        cv2.drawMarker(shot, (bx, by), (0, 0, 255), cv2.MARKER_CROSS, 40, 3)
        OUT_ROOT.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(OUT_ROOT / f"{stamp}_visee.jpg"), shot, [cv2.IMWRITE_JPEG_QUALITY, 85])

    mouse.move(bx, by)
    time.sleep(0.05)

    solver: DisarmSolver | None = None
    rec: Recording | None = None
    clicked_at: float | None = None
    last_reading = None
    last_feed = 0.0
    outcome = "aucun clic"
    try:
        while True:
            img = cap.grab(region=bar, new_frame_only=True)
            now = time.perf_counter()
            if img is None:
                if clicked_at is not None and now - clicked_at > WAIT_AFTER_CLICK_S:
                    break
                # Écran inchangé (curseur figé) : le solveur a quand même besoin
                # du temps qui passe pour constater le gel.
                if solver is not None and last_reading is not None and now - last_feed > 0.01:
                    n_events = len(solver.events)
                    solver.update(now, last_reading.active, last_reading.zones,
                                  last_reading.cursor_x)
                    last_feed = now
                    outcome = report(solver.events[n_events:], outcome)
                    if outcome in ("raté", "réussi", "jauge disparue"):
                        break
                continue
            reading = read_gauge(img)
            if solver is None:
                solver = DisarmSolver(img.shape[1], latency_frames=args.k,
                                      model="k" if args.ancien else "freinage")
                rec = Recording(t0, img.shape[1])
            assert rec is not None
            rec.add(now, reading, img)
            n_events = len(solver.events)
            action = solver.update(now, reading.active, reading.zones, reading.cursor_x)

            if clicked_at is None and solver.phase != Phase.DONE and \
                    now - t0 > NO_PASS_TIMEOUT_S:
                outcome = "pas de passage sûr"
                print(f"Aucun passage sûr en {NO_PASS_TIMEOUT_S:.0f} s : pas de clic. "
                      "Fais-le toi-même ou annule avec ×.")
                break

            if action == "CLICK":
                ok, detail = is_easy(solver)
                if not ok:
                    outcome = "coffre trop dur, pas de clic"
                    print(f"Coffre trop dur pour la mesure ({detail}).")
                    print(">> Aucun clic. Annule avec × (coffre au sol uniquement).")
                    break
                if mouse.user_moved():
                    outcome = "souris bougée, pas de clic"
                    print("!! La souris a bougé : abandon sans clic. Annule avec ×.")
                    break
                mouse.click_now()
                clicked_at = now
                rec.clicks.append((now, bx, by))
                print(f"CLIC à +{now - t0:.2f} s ({detail}).")

            last_reading, last_feed = reading, now
            outcome = report(solver.events[n_events:], outcome)
            if outcome in ("raté", "réussi", "jauge disparue"):
                break
            if clicked_at is not None and now - clicked_at > WAIT_AFTER_CLICK_S:
                break
            if solver.phase == Phase.DONE and clicked_at is None:
                outcome = "jauge disparue sans clic du bot"
                print("Jauge disparue sans clic du bot (coffre fait ou annulé à la main).")
                break
        # Attendre la fin de CE mini-jeu, pour qu'une relance ne reprenne pas
        # le même coffre (cas « trop dur » en attente du × par exemple).
        gone_since = None
        deadline = time.perf_counter() + 300
        while time.perf_counter() < deadline:
            img = cap.grab(region=bar, new_frame_only=True)
            if img is None:
                time.sleep(0.01)
                continue
            if read_gauge(img).active:
                gone_since = None
            elif gone_since is None:
                gone_since = time.perf_counter()
            elif time.perf_counter() - gone_since > 1.0:
                break
    except KeyboardInterrupt:
        print("Arrêté.")
    finally:
        cap.close()

    if rec is not None and solver is not None:
        lat = [e.data for e in solver.events if e.kind == "latency"]
        p = solver._plan
        slide = r = phase = None
        if p is not None and lat:
            slide = (lat[0]["frozen_x"] - p.x_seen) * p.direction
            r = reaction_frames(rec, p.step, p.direction)
            phase = capture_phase(rec)
            brake = slide - (r or 0) * p.step
            print(f"Arrêt : visé {p.predicted_x:.1f}, réel {lat[0]['frozen_x']:.1f} "
                  f"(écart {lat[0]['error_px']:+.1f} px), zone {p.zone.a:.0f}–{p.zone.b:.0f}. "
                  f"Réaction +{r} image(s), freinage {brake:.1f} px "
                  f"(table {brake_distance(p.step / solver.w) * solver.w:.1f} px), pas {p.step:.1f}."
                  + (f" Retard de capture {phase:.1f} ms." if phase is not None else ""))
        info = {"k_used": args.k, "modele": "k fixe" if args.ancien else "table", "slide_px": slide, "reaction_frames": r, "capture_phase_ms": phase, "outcome": outcome, "frames": len(rec.t),
                "fps": len(rec.t) / rec.t[-1] if len(rec.t) > 1 and rec.t[-1] > 0 else 0,
                "latency": lat, "disarm_button": [bx, by], "game_size": [W, H]}
        base = OUT_ROOT / f"{stamp}_disarm"
        rec.save(base, solver.events, info)
        print(f"Résultat : {outcome}. Captures : {info['fps']:.0f} i/s. Enregistré : {base.name}.npz/.json")


if __name__ == "__main__":
    main()
