"""Réglages du bot (config.json à la racine du projet).

Tout réglage absent du fichier prend sa valeur par défaut ci-dessous ; un
réglage inconnu ou mal typé est signalé au lancement au lieu d'être ignoré
en silence. Voir docs/CONCEPTION.md §6.
"""
from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from app.bot.profiles import DEFAULT_PROFILE, PROFILES
from app.core.window import DEFAULT_TITLE
from app.paths import DATA

CONFIG_PATH = DATA / "config.json"
THEMES = ("daphne", "abysse", "graphite")   # voir app/gui/themes.py


@dataclass
class Config:
    game_window_title: str = DEFAULT_TITLE
    # Profil de farm = le parcours d'un tour (app/bot/profiles.py). Remplace
    # les anciens réglages « floors » / « floor_rotation » (migrés au chargement).
    profile: str = DEFAULT_PROFILE
    # Ouvreurs, par ordre de préférence (cases 1 à 6, voir §6.2).
    chest_opener_slots: list[int] = field(default_factory=lambda: [5, 6])
    # Cœur (fortitude) des ouvreurs, voir CONCEPTION « Ouvreur de secours ».
    opener_min_heart: int = 30              # pas d'ouverture sous ce cœur ; 0 = désactivé
    opener_resume_heart: int = 50           # après une attente, reprise quand un ouvreur l'atteint
    # Plus d'ouvreur : le bot finit le tour sans ouvrir, puis à la sélection
    # d'étage : "wait" = attend que le cœur remonte, "stop" = s'arrête.
    when_no_opener: str = "wait"
    opener_refused_cooldown_min: float = 60.0  # ouvreur refusé par le jeu : mis de côté X min
    # Défaite (Rise again, voir CONCEPTION « Défaite ») : une flamme revient
    # X h après son utilisation ; quand N flammes sont en recharge, le bot finit
    # le tour puis attend à la sélection d'étage qu'une flamme revienne.
    flame_recharge_h: float = 3.0
    flames_before_wait: int = 2
    flames_max: int = 3                     # flammes du compte (3, ou 4 chez le frère)
    defeat_never_stop: bool = False         # défaite : toutes les flammes, sans flamme on attend
    # Poison (voir CONCEPTION « Poison ») : soigner avec LATUMOFIS niveau 1,
    # hors combat. Healers dans l'ordre (2 = perso principal, en haut au
    # milieu) : si l'un n'a plus de MP (ou pas le sort), on passe au suivant.
    cure_poison: bool = True
    healer_slots: list[int] = field(default_factory=lambda: [2])
    reward_click_interval_s: float = 0.5
    idle_detect_s: float = 3.0              # immobile depuis X s = relancer le déplacement
    max_battle_duration_s: float = 300.0
    stop_after_runs: int = 0                # 0 = jamais
    stop_after_minutes: float = 0.0         # 0 = jamais
    # Pause si la souris bouge : désactivé (13/12, un chat ou un petit geste
    # arrêtait le bot). Seules F8 / F9 mettent en pause ou arrêtent.
    pause_on_mouse_move: bool = False
    hotkeys: dict[str, str] = field(default_factory=lambda: {
        "start_pause": "F8", "stop": "F9", "stop_after_run": "F10"})
    debug_save_screens: bool = True
    # Mini-jeu de désamorçage.
    disarm_training: bool = True            # varier le moment du clic pour apprendre (§5.3 quater)
    disarm_bet_after_s: float = 4.0         # coffre dur : parier sur la réaction la plus fréquente après X s
    disarm_retry_bet_after_s: float = 5.0   # 2e essai : idem (attendre plus ne sert à rien : vitesse et zone fixes)
    # Résurrection d'un compagnon mort en combat (voir CONCEPTION « Résurrection ») :
    # "auto" = le bot joue le mini-jeu, "observe" = il note ce qu'il ferait sans
    # cliquer, "off" = pause dès l'écran. Jamais Échap ni « ⊗ ».
    revive: str = "auto"
    revive_min_hp: float = 0.5              # PV du perso principal (part de la barre) pour tenter
    revive_max_attempts: int = 2            # ratés au plus (≈ 180 PV chacun)
    revive_pause_if_dead: bool = True       # compagnon resté mort : pause à la fin du combat
    revive_even_if_mc_dies: bool = False    # tenter même sous le minimum de PV (défaite possible)
    # Interface (phase 5) : langue des textes de la fenêtre, notification
    # Windows quand le bot se met en pause tout seul.
    language: str = "fr"
    theme: str = "daphne"                   # daphne (défaut), abysse, graphite
    notify_involuntary_pause: bool = True
    auto_resume: bool = False               # pause décidée par le bot : il réessaie après 5 min
    check_updates: bool = True              # au démarrage : nouvelle version sur GitHub ?

    def validate(self) -> list[str]:
        errors = []
        if self.profile not in PROFILES:
            errors.append(f"profile : « {self.profile} » inconnu ({', '.join(PROFILES)})")
        if not self.chest_opener_slots:
            errors.append("chest_opener_slots est vide")
        if any(s not in range(1, 7) for s in self.chest_opener_slots):
            errors.append("chest_opener_slots : cases de 1 à 6 uniquement")
        if not 0 <= self.opener_min_heart <= 100:
            errors.append("opener_min_heart : de 0 (désactivé) à 100")
        if not 1 <= self.opener_resume_heart <= 100:
            errors.append("opener_resume_heart : de 1 à 100")
        if self.opener_min_heart and self.opener_resume_heart < self.opener_min_heart:
            errors.append("opener_resume_heart doit être au moins égal à opener_min_heart")
        if self.flame_recharge_h <= 0:
            errors.append("flame_recharge_h doit être positif")
        if self.flames_max not in (3, 4):
            errors.append("flames_max : 3 ou 4")
        if not 1 <= self.flames_before_wait <= self.flames_max - 1:
            errors.append(f"flames_before_wait : de 1 à {self.flames_max - 1} "
                          "(la dernière flamme reste en réserve)")
        if self.cure_poison and not self.healer_slots:
            errors.append("healer_slots est vide")
        if any(s not in range(1, 7) for s in self.healer_slots):
            errors.append("healer_slots : cases de 1 à 6 uniquement")
        if len(set(self.healer_slots)) != len(self.healer_slots):
            errors.append("healer_slots : une case en double")
        if self.revive not in ("auto", "observe", "off"):
            errors.append('revive : "auto", "observe" ou "off"')
        if not 0 < self.revive_min_hp <= 1:
            errors.append("revive_min_hp : part de la barre de PV, entre 0 et 1")
        if not 1 <= self.revive_max_attempts <= 5:
            errors.append("revive_max_attempts : de 1 à 5")
        if self.when_no_opener not in ("wait", "stop"):
            errors.append('when_no_opener : "wait" ou "stop"')
        if len(set(self.chest_opener_slots)) != len(self.chest_opener_slots):
            errors.append("chest_opener_slots : une case en double")
        if self.opener_refused_cooldown_min < 0:
            errors.append("opener_refused_cooldown_min ne peut pas être négatif")
        for name in ("reward_click_interval_s", "idle_detect_s", "max_battle_duration_s",
                     "disarm_bet_after_s", "disarm_retry_bet_after_s"):
            if getattr(self, name) <= 0:
                errors.append(f"{name} doit être positif")
        if self.stop_after_runs < 0 or self.stop_after_minutes < 0:
            errors.append("stop_after_runs / stop_after_minutes : 0 (jamais) ou plus")
        keys = [k.upper() for k in self.hotkeys.values()]
        if set(self.hotkeys) != {"start_pause", "stop", "stop_after_run"}:
            errors.append('hotkeys : "start_pause", "stop" et "stop_after_run"')
        if any(k not in [f"F{i}" for i in range(1, 13)] for k in keys):
            errors.append("hotkeys : touches F1 à F12")
        if len(set(keys)) != len(keys):
            errors.append("hotkeys : la même touche pour deux actions")
        if self.theme not in THEMES:
            errors.append("theme : " + ", ".join(THEMES))
        if self.language not in ("fr", "en"):
            errors.append('language : "fr" ou "en"')
        if not self.game_window_title.strip():
            errors.append("game_window_title est vide")
        return errors


LEGACY_FLOORS = {"B1F": "alabaster_b1f", "B2F": "alabaster_b2f"}


def _migrate(raw: dict, path: Path) -> bool:
    """Anciens réglages « floors » / « floor_rotation » (avant les profils,
    14/12) → profil Alabaster de l'étage choisi. La rotation disparaît : on
    garde le premier étage. Une copie de l'ancien fichier est gardée à côté
    (config.json.bak). Renvoie True si le fichier doit être réécrit."""
    if "floors" not in raw and "floor_rotation" not in raw:
        return False
    floors = raw.pop("floors", None) or ["B1F"]
    raw.pop("floor_rotation", None)
    raw.setdefault("profile", LEGACY_FLOORS.get(str(floors[0]).strip().upper(), DEFAULT_PROFILE))
    backup = path.with_name(path.name + ".bak")
    if not backup.exists():
        shutil.copyfile(path, backup)
    return True


def _add_stop_after_run(raw: dict) -> None:
    """Réglages d'avant la v1.5 : pas de touche « arrêt à la fin du tour ».
    F10, ou la première touche libre si F10 sert déjà à autre chose."""
    keys = raw.get("hotkeys")
    if not isinstance(keys, dict) or set(keys) != {"start_pause", "stop"}:
        return
    used = {str(k).upper() for k in keys.values()}
    keys["stop_after_run"] = next(k for k in ("F10", "F11", "F7") if k not in used)


def load(path: Path = CONFIG_PATH) -> Config:
    if not path.exists():
        return Config()
    raw = json.loads(path.read_text(encoding="utf-8"))
    migrated = _migrate(raw, path)
    _add_stop_after_run(raw)
    known = {f.name: f for f in fields(Config)}
    unknown = sorted(set(raw) - set(known))
    if unknown:
        raise ValueError(f"Réglages inconnus dans {path.name} : {', '.join(unknown)}")
    defaults = Config()
    for k, v in raw.items():
        ref = getattr(defaults, k)
        ok = isinstance(v, type(ref)) or (isinstance(ref, float) and isinstance(v, int)
                                           and not isinstance(v, bool))
        if not ok:
            raise ValueError(f"{path.name} : « {k} » devrait être du type {type(ref).__name__}")
    cfg = Config(**{k: (float(v) if isinstance(getattr(defaults, k), float) else v)
                    for k, v in raw.items()})
    errors = cfg.validate()
    if errors:
        raise ValueError(f"{path.name} : " + " ; ".join(errors))
    if migrated:
        save(cfg, path)
    return cfg


def save(cfg: Config, path: Path = CONFIG_PATH) -> None:
    """Écrit tous les réglages (fichier temporaire puis remplacement : un
    arrêt brutal ne laisse jamais un config.json à moitié écrit)."""
    errors = cfg.validate()
    if errors:
        raise ValueError(" ; ".join(errors))
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(cfg), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def write_default(path: Path = CONFIG_PATH) -> None:
    save(Config(), path)
