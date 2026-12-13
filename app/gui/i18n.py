"""Textes de l'interface, en français (par défaut) et en anglais.

Les messages du journal restent en français : seuls les textes de la fenêtre
passent par ici. `tr("cle", n=3)` renvoie le texte de la langue choisie.
"""
from __future__ import annotations

LANGS = ("fr", "en")
_lang = "fr"

TEXTS: dict[str, dict[str, str]] = {
    "app_title": {"fr": "Farmeur Wizardry", "en": "Wizardry Farmer"},
    "tab_dashboard": {"fr": "Tableau de bord", "en": "Dashboard"},
    "tab_settings": {"fr": "Réglages", "en": "Settings"},
    "tab_recap": {"fr": "Récap", "en": "Summary"},
    "tab_check": {"fr": "Vérification", "en": "Check"},
    "coming_g3": {"fr": "Les réglages arrivent à l'étape G3.\nEn attendant : config.json.",
                  "en": "Settings arrive in step G3.\nMeanwhile: config.json."},
    "coming_g4": {"fr": "Cet onglet arrive à l'étape G4.", "en": "This tab arrives in step G4."},
    "profile": {"fr": "Profil", "en": "Profile"},
    "profile_default": {"fr": "Alabaster Wolf Den — B1F", "en": "Alabaster Wolf Den — B1F"},
    "observation_badge": {"fr": "OBSERVATION : aucun clic", "en": "OBSERVATION: no clicks"},
    "btn_start": {"fr": "Démarrer", "en": "Start"},
    "btn_pause": {"fr": "Pause ({key})", "en": "Pause ({key})"},
    "btn_resume": {"fr": "Reprendre ({key})", "en": "Resume ({key})"},
    "btn_stop": {"fr": "Arrêter ({key})", "en": "Stop ({key})"},
    "state_idle": {"fr": "PRÊT", "en": "READY"},
    "state_demarrage": {"fr": "DÉMARRAGE…", "en": "STARTING…"},
    "state_marche": {"fr": "EN MARCHE", "en": "RUNNING"},
    "state_pause": {"fr": "EN PAUSE", "en": "PAUSED"},
    "state_attente": {"fr": "ATTENTE", "en": "WAITING"},
    "state_arret": {"fr": "ARRÊTÉ", "en": "STOPPED"},
    "since": {"fr": "depuis {t}", "en": "for {t}"},
    "resume_around": {"fr": "reprise vers {h}", "en": "resumes around {h}"},
    "idle_hint": {"fr": "Ouvre le jeu sur l'étage de départ, puis Démarrer.",
                  "en": "Open the game on the starting floor, then Start."},
    "error_stop": {"fr": "Le bot s'est arrêté sur une erreur : {e}",
                   "en": "The bot stopped on an error: {e}"},
    "stat_runs": {"fr": "Tours", "en": "Runs"},
    "per_hour": {"fr": "{n}/h", "en": "{n}/h"},
    "stat_battles": {"fr": "Combats", "en": "Battles"},
    "stat_chests": {"fr": "Coffres", "en": "Chests"},
    "stat_disarm": {"fr": "Mini-jeux réussis", "en": "Mini-games won"},
    "stat_traps": {"fr": "Pièges", "en": "Traps"},
    "stat_revives": {"fr": "Résurrections", "en": "Revives"},
    "stat_poison": {"fr": "Poisons soignés", "en": "Poisons cured"},
    "stat_defeats": {"fr": "Défaites", "en": "Defeats"},
    "flames": {"fr": "Flammes", "en": "Flames"},
    "flames_all": {"fr": "toutes allumées", "en": "all lit"},
    "flames_back": {"fr": "{n} en recharge, retour vers {h}", "en": "{n} recharging, back around {h}"},
    "hearts": {"fr": "Cœur des ouvreurs", "en": "Openers' heart"},
    "hearts_none": {"fr": "pas encore lu", "en": "not read yet"},
    "slot": {"fr": "case {n}", "en": "slot {n}"},
    "events": {"fr": "Derniers événements", "en": "Recent events"},
    "see_capture": {"fr": "double-clic : voir la capture", "en": "double-click: see the capture"},
    "game_missing": {"fr": "Fenêtre du jeu introuvable. Ouvre le jeu (non réduit) puis réessaie.",
                     "en": "Game window not found. Open the game (not minimized) and try again."},
    "config_invalid": {"fr": "Réglages invalides : {e}", "en": "Invalid settings: {e}"},
    "overlap_title": {"fr": "Fenêtre sur le jeu", "en": "Window over the game"},
    "overlap_move": {"fr": "Cette fenêtre recouvre le jeu, ce qui gêne la reconnaissance.\n"
                           "La déplacer sur l'autre écran ?",
                     "en": "This window covers the game, which disturbs recognition.\n"
                           "Move it to the other screen?"},
    "overlap_minimize": {"fr": "Un seul écran : la fenêtre se réduit pendant que le bot tourne "
                               "et revient à chaque pause ou arrêt.",
                         "en": "Single screen: the window minimizes while the bot runs "
                               "and comes back on each pause or stop."},
    "quit_title": {"fr": "Quitter", "en": "Quit"},
    "quit_running": {"fr": "Le bot tourne. L'arrêter et quitter ?",
                     "en": "The bot is running. Stop it and quit?"},
    "notif_pause": {"fr": "Bot en pause", "en": "Bot paused"},
    "notif_error": {"fr": "Bot arrêté sur une erreur", "en": "Bot stopped on an error"},
    "tray_show": {"fr": "Afficher", "en": "Show"},
}


def set_lang(lang: str) -> None:
    global _lang
    if lang not in LANGS:
        raise ValueError(f"langue inconnue : {lang}")
    _lang = lang


def lang() -> str:
    return _lang


def tr(key: str, /, **kw) -> str:
    entry = TEXTS.get(key)
    if entry is None:
        return key
    text = entry.get(_lang) or entry["fr"]
    return text.format(**kw) if kw else text
