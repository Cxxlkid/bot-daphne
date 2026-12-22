"""Fabrique le programme livrable (phase 6) : dist/BotDaphne/ et un zip.

Usage :
    .venv\\Scripts\\python tools\\build_exe.py

    … build_exe.py --version v1.4.9      (essai : numéro imposé, sans étiquette git)

Contenu du dossier livré :
    BotDaphne.exe        le programme (fenêtre du bot, sans console)
    _internal/           Python, Qt, OpenCV, images de reconnaissance, thème, polices
    LISEZ-MOI.txt        notice pour le premier lancement
    _internal/depart/    ce que le bot a appris (mini-jeu, résurrection) : copié à
                         côté de l'exe au 1er lancement s'il n'y a rien (une mise à
                         jour n'écrase donc pas les apprentissages du PC)

Pas livrés : config.json (réglages de ce PC : cases, healers, profil) et
flammes.json (état du compte). Ils se créent sur le PC de destination.
PyInstaller doit être installé dans le venv (pip install pyinstaller).
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "BotDaphne"
DIST = ROOT / "dist"
BUILD = ROOT / "build"
OUT = DIST / NAME
LEARNED = ("calibration.json", "revive.json")    # point de départ : _internal/depart/
# Gros fichiers jamais utilisés : vidéo d'OpenCV (40 Mo), OpenGL logiciel de Qt
# (20 Mo, secours sans carte graphique ; la fenêtre n'utilise pas OpenGL).
TRIM = ("cv2/opencv_videoio_ffmpeg510_64.dll", "PySide6/opengl32sw.dll")

# Modules lourds tirés par les dépendances et inutiles au bot.
EXCLUDES = ("tkinter", "matplotlib", "scipy", "pandas", "IPython", "PIL.ImageQt",
            "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick",
            "PySide6.QtPdf", "PySide6.QtMultimedia", "PySide6.Qt3DCore")


def version() -> str:
    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    commit = git("describe", "--tags", "--always")     # « v1.0 » sur une étiquette
    dirty = "+" if git("status", "--porcelain", "--untracked-files=no", "--", "app", "assets") else ""
    return f"{time.strftime('%d/%m/%Y')} {commit}{dirty}"


def main() -> int:
    ver = version()
    if len(sys.argv) == 3 and sys.argv[1] == "--version":
        ver = f"{time.strftime('%d/%m/%Y')} {sys.argv[2]}"
    from make_icon import make_icon
    icon = make_icon()
    (ROOT / "app" / "_version.py").write_text(
        f'"""Écrit par tools/build_exe.py."""\nVERSION = "{ver}"\n', encoding="utf-8")
    sep = ";"
    args = [
        sys.executable, "-m", "PyInstaller", str(ROOT / "run_gui.py"),
        "--name", NAME, "--windowed", "--noconfirm", "--clean", "--icon", str(icon),
        "--distpath", str(DIST), "--workpath", str(BUILD), "--specpath", str(BUILD),
        "--add-data", f"{ROOT / 'assets' / 'templates'}{sep}assets/templates",
        "--add-data", f"{ROOT / 'app' / 'gui' / 'theme.qss'}{sep}app/gui",
        "--add-data", f"{ROOT / 'app' / 'gui' / 'fonts'}{sep}app/gui/fonts",
        "--hidden-import", "app._version",
    ]
    for mod in EXCLUDES:
        args += ["--exclude-module", mod]
    print("Version :", ver)
    subprocess.run(args, cwd=ROOT, check=True)

    for rel in TRIM:
        (OUT / "_internal" / rel).unlink(missing_ok=True)
    seed = OUT / "_internal" / "depart"
    seed.mkdir(parents=True, exist_ok=True)
    for name in LEARNED:
        if (ROOT / name).exists():
            shutil.copy2(ROOT / name, seed / name)
    shutil.copy2(ROOT / "tools" / "LISEZ-MOI.txt", OUT / "LISEZ-MOI.txt")

    stamp = time.strftime("%Y%m%d")
    archive = shutil.make_archive(str(DIST / f"{NAME}_{stamp}"), "zip", DIST, NAME)
    size = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file()) / 1e6
    print(f"\nPrêt : {OUT} ({size:.0f} Mo)\nZip  : {archive} "
          f"({Path(archive).stat().st_size / 1e6:.0f} Mo)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
