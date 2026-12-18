"""Récap de session pour l'utilisateur (logs/recap.txt).

Texte en français clair, pensé pour quelqu'un qui revient devant le PC :
l'essentiel en haut (état, flammes utilisées), puis les chiffres, puis la
liste des problèmes. Réécrit chaque minute pendant que le bot tourne (il
reste à jour même si le bot plante) et une dernière fois à l'arrêt, avec
une copie datée. L'interface (phase 5) affichera le même texte.
"""
from __future__ import annotations

import time
from pathlib import Path

from app.bot.flames import Flames
from app.bot.stats import Stats

SEP = "-" * 60


def _hm(t: float) -> str:
    return time.strftime("%H:%M", time.localtime(t))


def _duration(seconds: float) -> str:
    m = int(seconds // 60)
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def _pct(n: int, total: int) -> str:
    return f"{100 * n / total:.0f} %" if total else "—"


def build(stats: Stats, flames: Flames | None, now: float | None = None,
          finished: bool = False) -> str:
    now = time.time() if now is None else now
    elapsed = now - stats.started
    hours = max(elapsed / 3600, 1e-6)
    day = time.strftime("%d/%m/%Y", time.localtime(stats.started))
    L: list[str] = []
    L.append(f"RÉCAP DU BOT — session du {day}, {_hm(stats.started)} → {_hm(now)} "
             f"({_duration(elapsed)})")
    if finished:
        L.append(f"État : arrêté ({stats.stop_reason or 'raison inconnue'})")
    else:
        L.append(f"État : en cours (récap mis à jour à {_hm(now)})")
    L.append(SEP)
    if stats.blessing_prompts:
        L.append(f"!!! CHOISIR UNE BÉNÉDICTION !!! Le jeu en propose une au cristal "
                 f"(reset de 16 h / 17 h) ; le bot a cliqué « Do nothing » "
                 f"{stats.blessing_prompts} fois.")
        L.append(SEP)

    # --- Flammes : en haut, c'est ce qu'on doit voir en premier.
    if stats.flames_used:
        L.append(f"!! FLAMMES UTILISÉES (Rise again) : {len(stats.flames_used)} pendant cette "
                 f"session, à {', '.join(stats.flames_used)}")
    else:
        L.append("Flammes : aucune utilisée pendant cette session.")
    if flames is not None:
        back = flames.recharge_times(now)
        if back:
            L.append(f"   En recharge : {len(back)} flamme(s), retour vers "
                     + ", ".join(_hm(b) for b in back))
    if stats.defeats:
        L.append(f"   Défaites : {stats.defeats}")
    L.append(SEP)

    # --- Chiffres.
    disarms = stats.disarm_ok_first + stats.disarm_ok_second + stats.disarm_traps
    ok = stats.disarm_ok_first + stats.disarm_ok_second
    L.append(f"Tours : {stats.runs} ({stats.runs / hours:.1f} par heure)".replace(".", ","))
    L.append(f"Combats : {stats.battles}"
             + (f", dont {stats.defeats} perdu(s) puis refait(s)" if stats.defeats else ""))
    L.append(f"Coffres ouverts : {stats.chests}")
    L.append(f"   réussis du 1er coup  : {stats.disarm_ok_first}")
    L.append(f"   réussis après raté   : {stats.disarm_ok_second}")
    L.append(f"   ratés (piège)        : {stats.disarm_traps}")
    L.append(f"   taux de réussite     : {_pct(ok, disarms)}")
    if stats.chests > disarms:
        L.append(f"   sans mini-jeu (pas de piège, ouverts seuls) : {stats.chests - disarms}")
    if stats.chests_skipped or stats.runs_without_opener:
        L.append(f"Coffres laissés fermés (pas d'ouvreur assez en forme) : {stats.chests_skipped}"
                 f", tours finis sans ouvrir : {stats.runs_without_opener}")
    if stats.revives or stats.revives_missed or stats.revive_fails:
        L.append(f"Compagnons ressuscités : {stats.revives}"
                 + (f", restés morts : {stats.revives_missed}" if stats.revives_missed else "")
                 + (f" ({stats.revive_fails} clic(s) raté(s), ≈ 180 PV chacun)"
                    if stats.revive_fails else ""))
    if stats.poison_cures:
        L.append(f"Poison soigné : {stats.poison_cures} fois (LATUMOFIS)")
    if stats.hearts:
        L.append("Cœur des ouvreurs (dernière lecture) : "
                 + ", ".join(f"case {k} = {v}" for k, v in sorted(stats.hearts.items())))
    waits = []
    if stats.heart_wait_min >= 1:
        waits.append(f"fortitude {_duration(stats.heart_wait_min * 60)}")
    if stats.flame_wait_min >= 1:
        waits.append(f"flammes {_duration(stats.flame_wait_min * 60)}")
    if waits:
        L.append("Temps passé à attendre : " + ", ".join(waits))
    L.append(SEP)

    # --- Problèmes.
    if stats.problems:
        L.append(f"Problèmes rencontrés ({len(stats.problems)}) — les captures sont dans "
                 f"logs/incidents/ (même heure) :")
        L.extend(f"   {p}" for p in stats.problems)
    else:
        L.append("Problèmes rencontrés : aucun.")
    return "\n".join(L) + "\n"


def write(path: Path, stats: Stats, flames: Flames | None, finished: bool = False) -> str:
    text = build(stats, flames, finished=finished)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(text, encoding="utf-8-sig")     # -sig : le Bloc-notes affiche bien les accents
    tmp.replace(path)
    if finished:
        stamp = time.strftime("%Y%m%d_%H%M", time.localtime(stats.started))
        (path.parent / f"recap_{stamp}.txt").write_text(text, encoding="utf-8-sig")
    return text
