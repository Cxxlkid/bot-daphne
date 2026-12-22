"""Avis de mise à jour : au démarrage (exe seulement), demander à GitHub la
dernière version publiée et, si elle est plus récente, l'annoncer sur le
tableau de bord. Rien n'est téléchargé tout seul : le bouton « Mettre à jour »
s'en charge (app/updater.py), et la page de la version reste accessible.

Aucune donnée n'est envoyée (simple lecture de l'API publique, nom de
programme « BotDaphne »). Pas d'Internet, GitHub muet, réponse bizarre :
rien n'est affiché.
"""
from __future__ import annotations

import json
import re
import threading
import urllib.request
from typing import Callable, NamedTuple

from app.updater import HOST

REPO = "Cxxlkid/bot-daphne"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"
TIMEOUT_S = 6.0
ASSET = "BotDaphne.zip"


class Release(NamedTuple):
    """Version publiée. Sans zip vérifiable (url vide), pas de mise à jour en
    un clic : seulement la page."""
    tag: str
    page: str
    url: str = ""
    size: int = 0
    sha256: str = ""

_TAG = re.compile(r"\bv(\d+(?:\.\d+)*)\b")


def parse(text: str) -> tuple[int, ...] | None:
    """« v1.3 », « 18/12/2026 v1.3 » → (1, 3) ; « dev », commit seul → None."""
    m = _TAG.search(text or "")
    return tuple(int(p) for p in m.group(1).split(".")) if m else None


def is_newer(latest: str, current: str) -> bool:
    a, b = parse(latest), parse(current)
    return a is not None and b is not None and a > b


def _asset(data: dict) -> tuple[str, int, str]:
    """(adresse, taille, SHA-256) du zip de la version, ou ("", 0, "")."""
    assets = data.get("assets")
    for a in assets if isinstance(assets, list) else ():
        if not isinstance(a, dict) or a.get("name") != ASSET:
            continue
        url, size, digest = a.get("browser_download_url"), a.get("size"), a.get("digest")
        if isinstance(url, str) and url.startswith(HOST) and isinstance(size, int) \
                and isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            return url, size, digest.removeprefix("sha256:")
    return "", 0, ""


def fetch_latest(opener: Callable = urllib.request.urlopen) -> Release | None:
    """Dernière version publiée, ou None."""
    req = urllib.request.Request(API, headers={"User-Agent": "BotDaphne",
                                               "Accept": "application/vnd.github+json"})
    try:
        with opener(req, timeout=TIMEOUT_S) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 — hors ligne, délai, JSON… : on se tait
        return None
    tag = data.get("tag_name") if isinstance(data, dict) else None
    if not isinstance(tag, str) or parse(tag) is None:
        return None
    url = data.get("html_url")
    page = url if isinstance(url, str) and url.startswith("https://github.com/") else PAGE
    return Release(tag, page, *_asset(data))


def check_async(current: str, found: Callable[[Release], None],
                fetch: Callable[[], Release | None] = fetch_latest) -> threading.Thread | None:
    """Vérifie en arrière-plan ; appelle found(version) si plus récente.
    Version « dev » (pas d'étiquette) : rien."""
    if parse(current) is None:
        return None

    def run():
        res = fetch()
        if res is not None and is_newer(res[0], current):
            found(res)
    t = threading.Thread(target=run, name="maj", daemon=True)
    t.start()
    return t


def current_tag(version: str) -> str:
    """« 18/12/2026 v1.3 » → « v1.3 » (le texte tel quel sinon)."""
    m = _TAG.search(version or "")
    return m.group(0) if m else version
