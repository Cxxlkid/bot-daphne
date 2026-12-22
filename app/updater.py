"""Mise à jour en un clic : téléchargement, vérification, remplacement.

Un programme Windows ne peut pas remplacer ses propres fichiers pendant qu'il
tourne. Le déroulement (dossier de travail : maj/, à côté de BotDaphne.exe) :

1. Le bot télécharge le zip de la version publiée sur GitHub (maj/BotDaphne.zip),
   vérifie sa taille et son empreinte SHA-256 (donnée par GitHub), et le
   décompresse dans maj/nouveau/.
2. Il lance le nouvel exe avec « --installer <dossier> » et se ferme, une fois
   sûr que celui-ci tourne (antivirus, fichier abîmé : le bot reste ouvert).
3. Celui-ci attend la fermeture, copie les nouveaux fichiers à côté des anciens,
   puis échange les noms (instantané ; les anciens vont dans maj/ancien/).
4. Il lance le bot mis à jour. S'il ne démarre pas, ou si une étape échoue,
   les anciens fichiers sont remis en place et l'ancien bot est relancé.
5. Le bot relancé supprime maj/.

Seuls les fichiers du programme (PROGRAM) sont touchés : réglages, flammes,
apprentissages, logs/ et captures/ ne bougent pas. Journal : logs/maj.txt.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

NAME = "BotDaphne"
EXE = f"{NAME}.exe"
PROGRAM = ("_internal", EXE, "LISEZ-MOI.txt")
WORK = "maj"
READY = "installeur"           # maj/installeur : écrit par l'installeur dès son lancement
STARTED = "demarre"            # maj/demarre : écrit par le bot relancé, une fois sa fenêtre ouverte
INSTALL_ARG, DONE_ARG, FAILED_ARG = "--installer", "--maj-ok", "--maj-echec"
HOST = "https://github.com/Cxxlkid/bot-daphne/releases/download/"
CHUNK = 1 << 18
MAX_SIZE = 400_000_000
NEED_FACTOR = 8                # place libre exigée : zip + décompressé + copie (76 Mo → ~480 Mo)
CLOSE_WAIT_S = 60.0            # fermeture de l'ancien bot
START_WAIT_S = 90.0            # démarrage du nouveau (antivirus, disque lent)
RETRY_S = 20.0                 # fichier encore tenu par l'antivirus : on insiste


class UpdateError(Exception):
    """Code court (voir les textes `update_err_*`)."""


class Cancelled(Exception):
    pass


# ------------------------------------------------------------- 1. téléchargement
def download(url: str, size: int, sha256: str, dest: Path,
             progress: Callable[[int, int], None] = lambda done, total: None,
             cancelled: Callable[[], bool] = lambda: False,
             opener: Callable = urllib.request.urlopen) -> None:
    if not url.startswith(HOST) or not sha256 or not 0 < size <= MAX_SIZE:
        raise UpdateError("source")
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(dest.parent).free < size * NEED_FACTOR:
            raise UpdateError("place")
    except OSError as e:
        raise UpdateError("ecriture") from e
    digest, done = hashlib.sha256(), 0
    try:
        req = urllib.request.Request(url, headers={"User-Agent": NAME})
        with opener(req, timeout=20) as r, open(dest, "wb") as f:
            while chunk := r.read(CHUNK):
                if cancelled():
                    raise Cancelled
                done += len(chunk)
                if done > size:
                    break
                f.write(chunk)
                digest.update(chunk)
                progress(done, size)
    except OSError as e:                  # réseau, délai (URLError en est une)
        raise UpdateError("reseau") from e
    except Exception as e:                # coupure en cours de route (http.client)
        if isinstance(e, Cancelled):
            raise
        raise UpdateError("reseau") from e
    if done != size or digest.hexdigest() != sha256.lower():
        dest.unlink(missing_ok=True)
        raise UpdateError("verification")


def unpack(archive: Path, dest: Path) -> Path:
    """Décompresse dans `dest` ; renvoie le dossier du nouveau programme."""
    shutil.rmtree(dest, ignore_errors=True)
    try:
        with zipfile.ZipFile(archive) as z:
            root = dest.resolve()
            for name in z.namelist():     # aucun chemin ne doit sortir du dossier
                if not (root / name).resolve().is_relative_to(root):
                    raise UpdateError("verification")
            z.extractall(dest)
    except (zipfile.BadZipFile, EOFError) as e:
        raise UpdateError("verification") from e
    except OSError as e:
        raise UpdateError("ecriture") from e
    new = dest / NAME
    if not (new / EXE).is_file() or not (new / "_internal").is_dir():
        raise UpdateError("verification")
    return new


def prepare(url: str, size: int, sha256: str, target: Path, **kw) -> Path:
    """Étape 1 complète ; en cas d'échec, maj/ est supprimé."""
    work = target / WORK
    shutil.rmtree(work, ignore_errors=True)
    try:
        download(url, size, sha256, work / f"{NAME}.zip", **kw)
        new = unpack(work / f"{NAME}.zip", work / "nouveau")
        (work / f"{NAME}.zip").unlink(missing_ok=True)
        return new
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise


# ------------------------------------------------------------- 2. lancement
def spawn(exe: Path, *args: str) -> subprocess.Popen:
    """Lance un exe PyInstaller depuis un autre, sans qu'il hérite de ses
    réglages internes ni de son dossier de DLL."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI_", "_MEIPASS"))}
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if os.name == "nt":
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    return subprocess.Popen([str(exe), *args], cwd=exe.parent, env=env, close_fds=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)


def launch_installer(new: Path, target: Path, launch: Callable = spawn,
                     wait_s: float = START_WAIT_S) -> None:
    """Lance l'installeur et attend qu'il soit en marche ; UpdateError sinon."""
    marker = target / WORK / READY
    marker.unlink(missing_ok=True)
    try:
        proc = launch(new / EXE, INSTALL_ARG, str(target), str(os.getpid()))
    except OSError as e:
        raise UpdateError("lancement") from e
    if not _started(proc, marker, wait_s):
        _kill(proc)
        raise UpdateError("lancement")


# ------------------------------------------------------------- 3 et 4. remplacement
def wait_exit(pid: int, timeout_s: float = CLOSE_WAIT_S) -> bool:
    """True si le programme `pid` est fermé."""
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = k.OpenProcess(0x00100000, False, pid)        # SYNCHRONIZE
    if not handle:
        return True
    try:
        return k.WaitForSingleObject(handle, int(timeout_s * 1000)) == 0
    finally:
        k.CloseHandle(handle)


def _rename(src: Path, dst: Path) -> None:
    end = time.monotonic() + RETRY_S
    while True:
        try:
            os.replace(src, dst)
            return
        except OSError:
            if time.monotonic() > end:
                raise
            time.sleep(0.3)


class Swap:
    """Échange des fichiers du programme, avec retour arrière."""

    def __init__(self, new: Path, target: Path):
        self.new, self.target = new, target
        self.old = target / WORK / "ancien"
        self.staged = target / WORK / "pret"
        self.rejected = target / WORK / "rejete"
        self.names = [n for n in PROGRAM if (new / n).exists()]
        self.moved: list[str] = []         # anciens rangés dans maj/ancien
        self.placed: list[str] = []        # nouveaux mis en place

    def copy(self) -> None:
        """Partie longue, sans risque : l'ancien programme n'est pas touché."""
        for d in (self.old, self.staged, self.rejected):
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir(parents=True)
        for n in self.names:
            src = self.new / n
            if src.is_dir():
                shutil.copytree(src, self.staged / n)
            else:
                shutil.copy2(src, self.staged / n)

    def apply(self) -> None:
        for n in self.names:
            if (self.target / n).exists():
                _rename(self.target / n, self.old / n)
                self.moved.append(n)
            _rename(self.staged / n, self.target / n)
            self.placed.append(n)

    def rollback(self) -> None:
        for n in reversed(self.names):
            if n in self.placed:
                _rename(self.target / n, self.rejected / n)
            if n in self.moved:
                _rename(self.old / n, self.target / n)
        self.placed.clear()
        self.moved.clear()


def _log(target: Path, text: str) -> None:
    try:
        (target / "logs").mkdir(exist_ok=True)
        with open(target / "logs" / "maj.txt", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%d/%m/%Y %H:%M:%S')}  {text}\n")
    except OSError:
        pass


def _kill(proc) -> None:
    """Ferme un programme que la mise à jour a lancé elle-même."""
    if proc.poll() is None:
        proc.kill()
        proc.wait(10)


def _started(proc, marker: Path, timeout_s: float) -> bool:
    end = time.monotonic() + timeout_s
    while time.monotonic() < end:
        if marker.exists():
            return True
        if proc.poll() is not None:       # fermé avant d'avoir ouvert sa fenêtre
            return marker.exists()
        time.sleep(0.2)
    return False


def install(new: Path, target: Path, pid: int, launch: Callable = spawn,
            start_wait_s: float = START_WAIT_S) -> bool:
    """Exécuté par le nouvel exe, depuis maj/nouveau/. True si tout a marché."""
    if new.resolve() != (target / WORK / "nouveau" / NAME).resolve() \
            or not (target / EXE).is_file():
        return False                      # pas lancé par le bot : ne toucher à rien
    (target / WORK / READY).write_text("ok", encoding="utf-8")
    _log(target, "mise à jour : attente de la fermeture du bot")
    if not wait_exit(pid):
        _log(target, "abandon : l'ancien bot ne s'est pas fermé (rien n'a été changé)")
        return False
    marker = target / WORK / STARTED
    marker.unlink(missing_ok=True)
    swap = Swap(new, target)
    try:
        swap.copy()
        swap.apply()
        proc = launch(target / EXE, DONE_ARG)
        if not _started(proc, marker, start_wait_s):
            _kill(proc)
            raise UpdateError("le nouveau programme n'a pas démarré")
        _log(target, "mise à jour réussie")
        return True
    except Exception as e:  # noqa: BLE001 — quoi qu'il arrive, remettre l'ancien
        _log(target, f"échec : {e!r}, retour à l'ancienne version")
    try:
        swap.rollback()
        _log(target, "ancienne version remise en place")
    except OSError as e:
        _log(target, f"retour arrière incomplet : {e!r} (anciens fichiers dans maj\\ancien)")
        return False
    launch(target / EXE, FAILED_ARG)
    return False


# ------------------------------------------------------------- 5. après le redémarrage
def after_restart(target: Path, wait_s: float = START_WAIT_S + 30) -> threading.Thread | None:
    """Au démarrage du bot, fenêtre ouverte : prévenir l'installeur que tout va
    bien, puis supprimer maj/ dès qu'il s'est fermé."""
    work = target / WORK
    if not work.is_dir():
        return None
    # Retour arrière incomplet : maj/ancien contient le seul exemplaire du programme.
    if any(not (target / n).exists() for n in PROGRAM[:2]):
        return None
    try:
        (work / STARTED).write_text("ok", encoding="utf-8")
    except OSError:
        return None

    def clean():
        end = time.monotonic() + wait_s
        while work.exists() and time.monotonic() < end:
            time.sleep(1.0)
            # L'exe de l'installeur est verrouillé tant qu'il tourne : on le
            # supprime en premier, pour ne rien enlever sous ses pieds.
            try:
                (work / "nouveau" / NAME / EXE).unlink(missing_ok=True)
            except OSError:
                continue
            shutil.rmtree(work, ignore_errors=True)
    t = threading.Thread(target=clean, name="maj-menage", daemon=True)
    t.start()
    return t
