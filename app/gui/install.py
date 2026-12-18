"""Assistant d'installation (phase 6, docs/INTERFACE.md §15) : la logique,
sans Qt. L'onglet est dans install_tab.py.

1. Contrôles automatiques (`run_checks`) : fenêtre du jeu, format, mise à
   l'échelle, jeu visible, fenêtre du bot sur un autre écran, capture.
2. Reconnaissance guidée : `REQUIRED` / `OPTIONAL`, les écrans à voir passer
   pendant qu'on joue (le Watcher ne clique jamais).
3. Bilan (`summary`) et zip à envoyer (`make_bundle`).
"""
from __future__ import annotations

import json
import ctypes
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

# Écrans à voir pendant l'étape 2 : (clé de Screen, texte affiché fr, en).
REQUIRED = (
    ("selection_donjon", "Sélection du donjon", "Dungeon Select"),
    ("exploration", "Exploration", "Exploration"),
    ("grande_carte", "Grande carte", "Full map"),
    ("combat", "Combat", "Battle"),
    ("coffre_open", "Coffre : Open / Do nothing", "Chest: Open / Do nothing"),
    ("coffre_qui_ouvre", "Coffre : qui l'ouvre ?", "Chest: who opens it?"),
    ("recompense", "Récompense", "Reward"),
)
# Pas toujours provoquables sur demande : ils ne bloquent pas le bilan.
OPTIONAL = (
    ("desamorcage", "Mini-jeu de désamorçage", "Disarm mini-game"),
    ("cristal", "Cristal de téléportation", "Teleport crystal"),
    ("plus_de_coffre", "« No treasure chests »", "“No treasure chests”"),
    ("defaite", "Défaite", "Defeat"),
)

OK, WARN, ERROR, INFO = "ok", "warn", "error", "info"


@dataclass
class Check:
    key: str
    status: str            # ok, warn, error, info
    fr: str
    en: str
    action: str = ""       # « move » : bouton pour déplacer la fenêtre du bot

    def text(self, lang: str) -> str:
        return self.en if lang == "en" else self.fr


def _dpi_scale(hwnd: int) -> float:
    try:
        return ctypes.windll.user32.GetDpiForWindow(hwnd) / 96.0
    except (AttributeError, OSError):
        return 1.0


def _default_grab(title: str):
    from app.core.capture import GameCapture
    cap = GameCapture(title)
    try:
        for _ in range(50):
            frame = cap.grab()
            if frame is not None:
                return frame
            time.sleep(0.02)
        return None
    finally:
        cap.close()


def _default_classify(frame) -> str:
    from app.vision.screens import classify
    return str(classify(frame))


def run_checks(title: str, gui_rect: tuple[int, int, int, int] | None, *,
               find_game: Callable | None = None, monitors: Callable | None = None,
               visible: Callable | None = None,
               dpi: Callable[[int], float] = _dpi_scale, grab: Callable = _default_grab,
               classify: Callable = _default_classify) -> list[Check]:
    """Étape 1. Ne clique pas, ne touche pas au clavier. `gui_rect` : la
    fenêtre du bot telle qu'elle était avant d'être réduite pour le contrôle
    (un seul écran), None pour ne pas contrôler sa place."""
    from app.core import window as win_mod
    from app.gui import placement
    find_game = find_game or win_mod.get_game_window
    monitors = monitors or placement.monitors
    visible = visible or win_mod.visible_fraction

    out: list[Check] = []
    game = find_game(title)
    if game is None:
        out.append(Check("game", ERROR,
                         f"Jeu introuvable (fenêtre « {title} ») : lance le jeu, sans le réduire.",
                         f"Game not found (window “{title}”): start the game, not minimized."))
        return out
    w, h = game.client.width, game.client.height
    out.append(Check("game", OK, "Jeu trouvé.", "Game found."))

    if abs(w / h - 16 / 9) < 0.01:
        out.append(Check("ratio", OK, f"Image du jeu : {w}×{h} (16:9).",
                         f"Game picture: {w}×{h} (16:9)."))
    else:
        out.append(Check("ratio", WARN,
                         f"Image du jeu : {w}×{h}, pas en 16:9. Le bot est réglé pour le 16:9 "
                         "(1920×1080, 2560×1440…) : régler le jeu en plein écran 16:9.",
                         f"Game picture: {w}×{h}, not 16:9. The bot expects 16:9 "
                         "(1920×1080, 2560×1440…): set the game to 16:9 full screen."))
    if h < 720:
        out.append(Check("size", WARN, "Image du jeu petite (moins de 720 pixels de haut) : "
                         "la reconnaissance sera moins sûre.",
                         "Small game picture (under 720 pixels high): recognition is less reliable."))

    scale = dpi(game.hwnd)
    out.append(Check("dpi", INFO, f"Mise à l'échelle Windows : {scale * 100:.0f} % (gérée par le bot).",
                     f"Windows scaling: {scale:.0%} (handled by the bot)."))

    frac = visible(game)
    if frac >= 0.9:
        out.append(Check("visible", OK, "Jeu entièrement visible.", "Game fully visible."))
    else:
        out.append(Check("visible", ERROR,
                         f"Le jeu n'est visible qu'à {frac * 100:.0f} % : une fenêtre le recouvre. "
                         "Rien ne doit être posé sur le jeu.",
                         f"Only {frac:.0%} of the game is visible: a window covers it. "
                         "Nothing may sit on top of the game."))

    if gui_rect is not None:
        c = game.client
        p = placement.plan(gui_rect, (c.left, c.top, c.right, c.bottom), monitors())
        if p.action == "ok":
            out.append(Check("placement", OK, "Fenêtre du bot à côté du jeu, sans le recouvrir.",
                             "Bot window beside the game, not covering it."))
        elif p.action == "move":
            out.append(Check("placement", WARN, "La fenêtre du bot recouvre le jeu : "
                             "la mettre sur l'autre écran.",
                             "The bot window covers the game: put it on the other screen.",
                             action="move"))
        else:
            # Un seul écran (PC portable) : fonctionnement normal, pas un souci.
            out.append(Check("placement", OK, "Un seul écran : la fenêtre du bot se réduit "
                             "pendant que le bot tourne et revient à chaque pause ou arrêt.",
                             "Single screen: the bot window minimizes while the bot runs "
                             "and comes back at each pause or stop.", action="alone"))

    try:
        frame = grab(title)
    except Exception as e:  # noqa: BLE001 — montré à l'utilisateur
        frame, err = None, str(e)
    else:
        err = "aucune image" if frame is None else ""
    if frame is None:
        out.append(Check("capture", ERROR, f"Capture de l'écran impossible ({err}).",
                         f"Screen capture failed ({err})."))
    else:
        seen = classify(frame)
        out.append(Check("capture", OK, f"Capture de l'écran : OK (écran vu : {seen}).",
                         f"Screen capture: OK (screen seen: {seen})."))
    return out


@dataclass
class Summary:
    ready: bool
    lines: list[tuple[str, str, str]]     # (statut, fr, en)


def summary(checks: list[Check] | None, seen: dict[str, int], unknown_saved: int) -> Summary:
    """Étape 3 : prêt, ou la liste de ce qui coince."""
    lines: list[tuple[str, str, str]] = []
    ready = True
    if checks is None:
        ready = False
        lines.append((ERROR, "Étape 1 pas encore faite (« Contrôler »).",
                      "Step 1 not done yet (“Check”)."))
    else:
        for c in checks:
            if c.status in (ERROR, WARN):
                lines.append((c.status, c.fr, c.en))
            if c.status == ERROR:
                ready = False
    missing = [(fr, en) for key, fr, en in REQUIRED if not seen.get(key)]
    if missing:
        ready = False
        lines.append((ERROR, "Jamais reconnus : " + ", ".join(m[0] for m in missing) + ".",
                      "Never recognized: " + ", ".join(m[1] for m in missing) + "."))
    if unknown_saved:
        lines.append((WARN, f"{unknown_saved} écran(s) non reconnu(s), en capture : "
                      "les envoyer avec « Créer un rapport de dépannage ».",
                      f"{unknown_saved} unrecognized screen(s), captured: "
                      "send them with “Create a troubleshooting report”."))
    if ready:
        lines.insert(0, (OK, "Prêt : le bot reconnaît ce jeu.", "Ready: the bot recognizes this game."))
    return Summary(ready, lines)


def report_text(checks: list[Check] | None, seen: dict[str, int], unknown_saved: int) -> str:
    s = summary(checks, seen, unknown_saved)
    out = [f"Installation — {time.strftime('%d/%m/%Y %H:%M')}",
           "Prêt" if s.ready else "PAS PRÊT", ""]
    out += ["Contrôles :"] + [f"  [{c.status}] {c.fr}" for c in (checks or [])]
    out += ["", "Écrans vus :"] + [f"  {k} : {n}" for k, n in sorted(seen.items())]
    out += ["", "Bilan :"] + [f"  [{st}] {fr}" for st, fr, _ in s.lines]
    return "\n".join(out) + "\n"


def desktop() -> Path:
    """Bureau de l'utilisateur (même déplacé dans OneDrive)."""
    buf = ctypes.create_unicode_buffer(260)
    try:
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, buf) == 0 and buf.value:
            return Path(buf.value)
    except (AttributeError, OSError):
        pass
    return Path.home() / "Desktop"


MAX_LOGS = 5
MAX_INCIDENTS = 60
MAX_DOUBT = 10              # captures « cœur douteux » gardées (le reste : vrais incidents)
MAX_DISARM_JSON = 150       # mini-jeux : résumés (petits)
MAX_DISARM_NPZ = 10         # mini-jeux : enregistrements complets (~1 Mo), ratés d'abord


def make_bundle(data: Path, dest_dir: Path, report: str, watch_dir: Path | None = None) -> Path:
    """Zip à envoyer : bilan, réglages, journaux récents, récap, erreurs,
    captures d'incidents récentes et écrans non reconnus de l'étape 2."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = dest_dir / f"BotDaphne_depannage_{time.strftime('%Y%m%d_%H%M')}.zip"
    logs = data / "logs"

    def newest(folder: Path, pattern: str, n: int) -> list[Path]:
        if not folder.exists():
            return []
        files = [p for p in folder.glob(pattern) if p.is_file()]
        return sorted(files, key=lambda p: p.stat().st_mtime)[-n:]

    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("bilan_installation.txt", report)
        for name in ("config.json",):
            if (data / name).exists():
                z.write(data / name, name)
        for p in (newest(logs, "bot_*.log", MAX_LOGS) + newest(logs, "erreur_*.txt", 10)
                  + newest(logs, "recap.txt", 1) + newest(logs, "console.txt", 1)):
            z.write(p, f"logs/{p.name}")
        # Incidents : les vrais d'abord ; les « cœur douteux » (des dizaines par
        # nuit) ont caché la capture du faux mort du 17/12.
        shots = newest(logs / "incidents", "*.jpg", 10_000)
        doubt = [p for p in shots if "coeur_douteux" in p.name]
        real = [p for p in shots if "coeur_douteux" not in p.name]
        for p in real[-(MAX_INCIDENTS - MAX_DOUBT):] + doubt[-MAX_DOUBT:]:
            z.write(p, f"logs/incidents/{p.name}")
        # Mini-jeux : résumés récents + enregistrements complets des ratés.
        summaries = newest(logs / "disarm", "*.json", MAX_DISARM_JSON)
        for p in summaries:
            z.write(p, f"logs/disarm/{p.name}")

        def failed(p: Path) -> bool:
            try:
                return json.loads(p.read_text(encoding="utf-8")).get("outcome") != "reussi"
            except (OSError, ValueError):
                return False
        picked = [p for p in summaries if failed(p)][-MAX_DISARM_NPZ:]
        picked += [p for p in summaries[-3:] if p not in picked]
        for p in picked:
            npz = p.with_suffix(".npz")
            if npz.exists():
                z.write(npz, f"logs/disarm/{npz.name}")
        # Résurrection : la dernière passée (images du gros plan).
        revive = logs / "revive"
        if revive.exists():
            runs = sorted((d for d in revive.iterdir() if d.is_dir()), key=lambda d: d.name)
            for d in runs[-1:]:
                for p in d.iterdir():
                    if p.is_file():
                        z.write(p, f"logs/revive/{d.name}/{p.name}")
        if watch_dir is not None:
            for p in newest(watch_dir, "*.jpg", MAX_INCIDENTS):
                z.write(p, f"inconnus/{p.name}")
    return path
