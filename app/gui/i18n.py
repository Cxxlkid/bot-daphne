"""Textes de l'interface, en français (par défaut) et en anglais.

Les messages du journal restent en français : seuls les textes de la fenêtre
passent par ici. `tr("cle", n=3)` renvoie le texte de la langue choisie.
"""
from __future__ import annotations

LANGS = ("fr", "en")
_lang = "fr"

TEXTS: dict[str, dict[str, str]] = {
    "app_title": {"fr": "Farmeur Wizardry", "en": "Wizardry Farmer"},
    "crash": {"fr": "Erreur imprévue : {e}\n\nDétails enregistrés dans :\n{path}",
              "en": "Unexpected error: {e}\n\nDetails saved in:\n{path}"},
    "tab_dashboard": {"fr": "Tableau de bord", "en": "Dashboard"},
    "tab_settings": {"fr": "Réglages", "en": "Settings"},
    "tab_recap": {"fr": "Récap", "en": "Summary"},
    "tab_install": {"fr": "Installation", "en": "Setup"},
    "coming_g4": {"fr": "Cet onglet arrive à l'étape G4.", "en": "This tab arrives in step G4."},
    # Onglet Récap (G4)
    "recap_title": {"fr": "Récap de session", "en": "Session summary"},
    "recap_last": {"fr": "Dernière session (en cours ou finie)", "en": "Last session (running or finished)"},
    "recap_dated": {"fr": "Session du {d} à {h}", "en": "Session of {d} at {h}"},
    "recap_none": {"fr": "Pas encore de récap : il s'écrit dès que le bot tourne.",
                   "en": "No summary yet: it is written as soon as the bot runs."},
    "recap_hint": {"fr": "Mis à jour chaque minute pendant la session.",
                   "en": "Updated every minute during the session (written in French by the bot)."},
    "btn_copy": {"fr": "Copier", "en": "Copy"},
    "copied": {"fr": "Copié : tu peux le coller où tu veux.", "en": "Copied: paste it anywhere."},
    "btn_captures": {"fr": "Dossier des captures", "en": "Screenshots folder"},
    "btn_log": {"fr": "Journal complet", "en": "Full log"},
    "learned_title": {"fr": "Ce que le bot a appris", "en": "What the bot has learned"},
    "learn_disarm": {"fr": "Mini-jeu des coffres : {state} ({n} essais notés).",
                     "en": "Chest mini-game: {state} ({n} tries recorded)."},
    "learn_disarm_ok": {"fr": "timing maîtrisé", "en": "timing mastered"},
    "learn_disarm_wip": {"fr": "timing encore en apprentissage", "en": "timing still being learned"},
    "learn_revive": {"fr": "Résurrection : {ok} réussie(s) sur {n} essai(s) ; réglage retenu : {lat} ms.",
                     "en": "Revive: {ok} success(es) out of {n} attempt(s); chosen setting: {lat} ms."},
    "learn_revive_none": {"fr": "Résurrection : pas encore d'essai.", "en": "Revive: no attempt yet."},
    # Onglet Vérification (G4)
    "inst_title": {"fr": "Installation sur ce PC", "en": "Setup on this PC"},
    "inst_intro": {"fr": "Trois étapes pour savoir si le bot va marcher sur ce PC, avant la première "
                         "séance. Le bot ne clique jamais pendant ces étapes. À refaire après une "
                         "mise à jour du jeu si quelque chose coince.",
                   "en": "Three steps to know whether the bot will work on this PC, before the first "
                         "session. The bot never clicks during these steps. Run again after a game "
                         "update if something goes wrong."},
    "inst_s1": {"fr": "1. Contrôles automatiques", "en": "1. Automatic checks"},
    "inst_s1_help": {"fr": "Jeu lancé et visible. Rien à faire pendant le contrôle.",
                     "en": "Game started and visible. Nothing to do during the check."},
    "inst_btn_check": {"fr": "Contrôler", "en": "Check"},
    "inst_btn_move": {"fr": "Mettre la fenêtre du bot sur l'autre écran",
                      "en": "Move the bot window to the other screen"},
    "inst_s2": {"fr": "2. Reconnaissance des écrans", "en": "2. Screen recognition"},
    "inst_s2_help": {"fr": "Clique sur « Commencer », puis joue normalement : un tour de farm avec un "
                           "combat et un coffre suffit. Chaque écran reconnu se coche. L'étape "
                           "s'arrête seule quand tous les écrans obligatoires sont cochés. Avec un "
                           "seul écran, cette fenêtre se réduit pendant l'étape et revient à la fin "
                           "(ou clique sur son icône dans la barre des tâches, puis « Terminer »).",
                     "en": "Click “Start”, then play normally: one farming run with a battle and a "
                           "chest is enough. Each recognized screen gets ticked. The step stops by "
                           "itself once every required screen is ticked. With a single screen, this "
                           "window minimizes during the step and comes back at the end (or click its "
                           "taskbar icon, then “Finish”)."},
    "inst_btn_watch": {"fr": "Commencer", "en": "Start"},
    "inst_btn_watch_stop": {"fr": "Terminer", "en": "Finish"},
    "inst_required": {"fr": "Obligatoires", "en": "Required"},
    "inst_optional": {"fr": "Facultatifs", "en": "Optional"},
    "inst_watch_idle": {"fr": "Pas commencée.", "en": "Not started."},
    "inst_watch_running": {"fr": "En cours — écran vu : {s} · {n}/{t} obligatoires · {u} non reconnu(s)",
                           "en": "Running — screen seen: {s} · {n}/{t} required · {u} unrecognized"},
    "inst_watch_done": {"fr": "Terminée · {u} écran(s) non reconnu(s) en capture.",
                        "en": "Finished · {u} unrecognized screen(s) captured."},
    "inst_s3": {"fr": "3. Bilan", "en": "3. Summary"},
    "inst_s3_help": {"fr": "En cas de souci, « Créer un rapport de dépannage » met sur le Bureau un zip à envoyer "
                           "(journaux, captures, réglages).",
                     "en": "If something is wrong, “Create a troubleshooting report” puts a zip on the Desktop to "
                           "send (logs, screenshots, settings)."},
    "inst_btn_bundle": {"fr": "Créer un rapport de dépannage", "en": "Create a troubleshooting report"},
    "inst_remind": {"fr": "Avant la première séance, dans l'onglet Réglages : profil, cases des ouvreurs et "
                          "des healers.",
                    "en": "Before the first session, in the Settings tab: profile, opener and healer slots."},
    "inst_bundle_done": {"fr": "Zip prêt : {path}", "en": "Zip ready: {path}"},
    "inst_bundle_error": {"fr": "Zip impossible : {e}", "en": "Could not create the zip: {e}"},
    "check_busy": {"fr": "Le bot tourne : la vérification attend qu'il soit arrêté.",
                   "en": "The bot is running: checking waits until it is stopped."},
    "check_covered": {"fr": "Le jeu n'est visible qu'à {p} % : une fenêtre le recouvre.",
                      "en": "The game is only {p}% visible: a window covers it."},
    "check_error": {"fr": "Vérification arrêtée : {e}", "en": "Check stopped: {e}"},
    "profile": {"fr": "Profil", "en": "Profile"},
    "profile_where": {"fr": "Parcours farmé. Se change ici ou dans Réglages, bot arrêté.",
                      "en": "Farming route. Change it here or in Settings, while the bot is stopped."},
    "observation_badge": {"fr": "OBSERVATION : aucun clic", "en": "OBSERVATION: no clicks"},
    "btn_start": {"fr": "Démarrer", "en": "Start"},
    "btn_pause": {"fr": "Pause ({key})", "en": "Pause ({key})"},
    "btn_resume": {"fr": "Reprendre ({key})", "en": "Resume ({key})"},
    "btn_stop": {"fr": "Arrêter ({key})", "en": "Stop ({key})"},
    "btn_last_run": {"fr": "Fin du tour ({key})", "en": "End of run ({key})"},
    "btn_last_run_cancel": {"fr": "Annuler ({key})", "en": "Cancel ({key})"},
    "tip_last_run": {"fr": "Finit le tour en cours, puis s'arrête à la sélection du niveau.",
                     "en": "Finishes the current run, then stops at the level selection."},
    "msg_last_run_on": {"fr": "Bot : arrêt à la fin du tour", "en": "Bot: stopping after this run"},
    "msg_last_run_off": {"fr": "Bot : arrêt annulé, il continue", "en": "Bot: stop cancelled, it continues"},
    "last_run_on": {"fr": "arrêt à la fin du tour", "en": "stopping after this run"},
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
    "flame_ready": {"fr": "prête", "en": "ready"},
    "alert_pause": {"fr": "Pause involontaire : le bot t'attend", "en": "Unplanned pause: the bot is waiting for you"},
    "alert_error": {"fr": "Arrêt sur une erreur du programme", "en": "Stopped on a program error"},
    "alert_since": {"fr": "depuis {h}", "en": "since {h}"},
    "alert_hide": {"fr": "Masquer", "en": "Hide"},
    "alert_open": {"fr": "Clic : ouvrir la capture", "en": "Click: open the screenshot"},
    "alert_no_capture": {"fr": "pas de capture", "en": "no screenshot"},
    "pace": {"fr": "Rythme", "en": "Pace"},
    "chart_chests": {"fr": "Coffres / h", "en": "Chests / h"},
    "chart_hearts": {"fr": "Cœur des ouvreurs", "en": "Openers' heart"},
    "chart_empty": {"fr": "en attente de données", "en": "waiting for data"},
    "chart_min": {"fr": "min {n}", "en": "min {n}"},
    "party": {"fr": "Groupe", "en": "Party"},
    "party_sub": {"fr": "Ouvreurs : {order} · cœur min. {n}", "en": "Openers: {order} · min. heart {n}"},
    "party_sub_nocheck": {"fr": "Ouvreurs : {order} · cœur non contrôlé", "en": "Openers: {order} · heart not checked"},
    "slot_poisoned": {"fr": "empoisonné", "en": "poisoned"},
    "slot_refused": {"fr": "refusé → {h}", "en": "refused → {h}"},
    "flame_in": {"fr": "dans {t}", "en": "in {t}"},
    "flame_back_at": {"fr": "retour {h}", "en": "back {h}"},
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
    "single_title": {"fr": "Un seul écran", "en": "Single screen"},
    "single_text": {"fr": "Pas d'autre écran pour cette fenêtre : elle va se réduire pendant que le "
                          "bot tourne, pour laisser le jeu visible.\n\nElle revient toute seule à "
                          "chaque pause (F8) et à l'arrêt (F9). Pour la rouvrir avant, clique sur son "
                          "icône dans la barre des tâches (le bot continue).",
                    "en": "No other screen for this window: it will minimize while the bot runs, so "
                          "the game stays visible.\n\nIt comes back by itself at each pause (F8) and "
                          "on stop (F9). To open it earlier, click its icon in the taskbar (the bot "
                          "keeps running)."},
    "single_never": {"fr": "Ne plus afficher", "en": "Don't show again"},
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
    # ---- Réglages (G3)
    "sec_farm": {"fr": "Farm", "en": "Farm"},
    "sec_openers": {"fr": "Ouvreurs de coffres", "en": "Chest openers"},
    "sec_defeat": {"fr": "Défaite", "en": "Defeat"},
    "sec_poison": {"fr": "Poison", "en": "Poison"},
    "sec_revive": {"fr": "Résurrection d'un compagnon", "en": "Companion revival"},
    "sec_autostop": {"fr": "Arrêt et reprise automatiques", "en": "Automatic stop and resume"},
    "sec_keys": {"fr": "Touches", "en": "Keys"},
    "sec_interface": {"fr": "Interface", "en": "Interface"},
    "sec_advanced": {"fr": "Avancé", "en": "Advanced"},
    "f_profile": {"fr": "Profil", "en": "Profile"},
    "h_profile": {"fr": "Le parcours d'un tour. Lance le bot depuis l'écran « Dungeon Select » "
                        "de ce donjon.",
                  "en": "The route of one run. Start the bot from this dungeon's "
                        "« Dungeon Select » screen."},
    "f_chest_opener_slots": {"fr": "Ouvreurs, dans l'ordre", "en": "Openers, in order"},
    "h_chest_opener_slots": {"fr": "Clique les cases dans l'ordre de préférence (re-clic = retirer). "
                                   "Disposition du groupe comme dans le jeu.",
                             "en": "Click slots in order of preference (click again = remove). "
                                   "Party layout as in the game."},
    "f_opener_min_heart": {"fr": "Cœur minimal pour ouvrir", "en": "Minimum heart to open"},
    "h_opener_min_heart": {"fr": "Sous ce cœur, l'ouvreur n'ouvre plus (0 = pas de contrôle).",
                           "en": "Below this heart the opener stops opening (0 = no check)."},
    "f_opener_resume_heart": {"fr": "Cœur de reprise", "en": "Heart to resume"},
    "h_opener_resume_heart": {"fr": "Après une attente, le bot repart quand un ouvreur l'atteint.",
                              "en": "After a wait, the bot resumes when an opener reaches it."},
    "f_when_no_opener": {"fr": "Plus aucun ouvreur", "en": "No opener left"},
    "h_when_no_opener": {"fr": "Le tour se finit sans ouvrir, puis…", "en": "The run ends without opening, then…"},
    "no_opener_wait": {"fr": "attendre que le cœur remonte", "en": "wait for the heart to recover"},
    "no_opener_stop": {"fr": "arrêter le bot", "en": "stop the bot"},
    "f_opener_refused_cooldown_min": {"fr": "Ouvreur refusé : mis de côté", "en": "Refused opener: set aside"},
    "h_opener_refused_cooldown_min": {"fr": "Quand le jeu refuse un ouvreur, le bot l'oublie ce temps-là.",
                                      "en": "When the game refuses an opener, the bot skips it for this long."},
    "f_flame_recharge_h": {"fr": "Recharge d'une flamme", "en": "Flame recharge"},
    "h_flame_recharge_h": {"fr": "Temps avant qu'une flamme utilisée (Rise again) revienne.",
                           "en": "Time before a used flame (Rise again) comes back."},
    "f_flames_max": {"fr": "Flammes au maximum", "en": "Maximum flames"},
    "h_flames_max": {"fr": "Nombre de flammes de résurrection de ton compte (3 ou 4).",
                     "en": "Number of resurrection flames on your account (3 or 4)."},
    "f_defeat_never_stop": {"fr": "Ne jamais s'arrêter sur une défaite",
                            "en": "Never stop on a defeat"},
    "h_defeat_never_stop": {"fr": "Utilise toutes les flammes, même la dernière ; sans flamme, attend "
                                  "sur le menu qu'une revienne. Jamais « Accept death ».",
                            "en": "Uses every flame, even the last; with none left, waits on the "
                                  "menu for one to come back. Never \"Accept death\"."},
    "f_revive_even_if_mc_dies": {"fr": "Tenter même si le perso principal peut en mourir",
                                 "en": "Try even if the main character may die"},
    "h_revive_even_if_mc_dies": {"fr": "Ignore le minimum de PV. S'il meurt : défaite, et Rise again "
                                       "contre une flamme (selon les réglages des flammes).",
                                 "en": "Ignores the minimum HP. If they die: defeat, then Rise again "
                                       "for a flame (per the flame settings)."},
    "f_flames_before_wait": {"fr": "Attendre après", "en": "Wait after"},
    "h_flames_before_wait": {"fr": "Flammes en recharge avant que le bot attende (la dernière reste en réserve).",
                             "en": "Flames recharging before the bot waits (the last one is kept in reserve)."},
    "flames_n": {"fr": "{n} flamme(s) en recharge", "en": "{n} flame(s) recharging"},
    "f_cure_poison": {"fr": "Soigner le poison (LATUMOFIS)", "en": "Cure poison (LATUMOFIS)"},
    "h_cure_poison": {"fr": "Hors combat, dès qu'un perso est empoisonné.",
                      "en": "Out of battle, as soon as someone is poisoned."},
    "f_healer_slots": {"fr": "Soigneurs, dans l'ordre", "en": "Healers, in order"},
    "h_healer_slots": {"fr": "Si le premier n'a plus de MP, le suivant soigne.",
                       "en": "If the first is out of MP, the next one heals."},
    "f_revive": {"fr": "Mini-jeu de résurrection", "en": "Revival mini-game"},
    "h_revive": {"fr": "Le bot n'appuie jamais sur Échap ni sur la croix de fermeture (le perso resterait mort).",
                 "en": "The bot never presses Esc or the close cross (the character would stay dead)."},
    "revive_auto": {"fr": "le bot le joue", "en": "the bot plays it"},
    "revive_observe": {"fr": "observer sans cliquer", "en": "watch without clicking"},
    "revive_off": {"fr": "pause, je le fais moi-même", "en": "pause, I do it myself"},
    "f_revive_min_hp": {"fr": "PV minimum du perso principal", "en": "Main character minimum HP"},
    "h_revive_min_hp": {"fr": "Jouer coûte environ 165 PV, chaque raté autant : sous ce seuil, le bot ne lance pas le mini-jeu.",
                        "en": "Playing costs about 165 HP, each miss the same: below this, the bot does not start the mini-game."},
    "f_revive_max_attempts": {"fr": "Ratés au plus", "en": "Maximum misses"},
    "h_revive_max_attempts": {"fr": "Après ce nombre de ratés, le bot abandonne.",
                              "en": "After this many misses, the bot gives up."},
    "f_revive_pause_if_dead": {"fr": "Pause si le compagnon reste mort", "en": "Pause if the companion stays dead"},
    "h_revive_pause_if_dead": {"fr": "À la fin du combat.", "en": "At the end of the battle."},
    "f_stop_after_runs": {"fr": "Après ce nombre de tours", "en": "After this many runs"},
    "h_stop_after_runs": {"fr": "0 = jamais.", "en": "0 = never."},
    "f_stop_after_minutes": {"fr": "Après cette durée", "en": "After this duration"},
    "h_stop_after_minutes": {"fr": "0 = jamais.", "en": "0 = never."},
    "f_auto_resume": {"fr": "Reprise automatique après une pause", "en": "Resume automatically after a pause"},
    "h_auto_resume": {"fr": "Quand le bot s'est mis en pause tout seul, il réessaie après 5 min s'il "
                            "reconnaît l'écran (3 fois au plus par tour). Jamais après F8, une "
                            "défaite ou un compagnon resté mort.",
                      "en": "When the bot paused by itself, it tries again after 5 min if it "
                            "recognizes the screen (at most 3 times per run). Never after F8, a "
                            "defeat or a dead companion."},
    "auto_resume_around": {"fr": "nouvel essai vers {h}", "en": "trying again around {h}"},
    "f_key_start_pause": {"fr": "Pause / reprise", "en": "Pause / resume"},
    "h_key_start_pause": {"fr": "Marche même quand le jeu a le focus.", "en": "Works even when the game has focus."},
    "f_key_stop": {"fr": "Arrêt", "en": "Stop"},
    "h_key_stop": {"fr": "Le bot écrit son récap avant de s'arrêter.", "en": "The bot writes its summary before stopping."},
    "f_key_stop_after_run": {"fr": "Arrêt à la fin du tour", "en": "Stop after this run"},
    "h_key_stop_after_run": {"fr": "Le bot finit son tour, puis s'arrête à la sélection du niveau. "
                                   "Un 2e appui annule.",
                             "en": "The bot finishes its run, then stops at the level selection. "
                                   "Press again to cancel."},
    "f_language": {"fr": "Langue", "en": "Language"},
    "h_language": {"fr": "Textes de la fenêtre (le journal reste en français).",
                   "en": "Window texts (the log stays in French)."},
    "f_theme": {"fr": "Thème", "en": "Theme"},
    "h_theme": {"fr": "Couleurs et polices de la fenêtre.", "en": "Window colours and fonts."},
    "theme_daphne": {"fr": "Daphne : brun, parchemin et or", "en": "Daphne: brown, parchment and gold"},
    "theme_abysse": {"fr": "Abysse : glace et nuit", "en": "Abyss: ice and night"},
    "theme_graphite": {"fr": "Graphite : moderne et neutre", "en": "Graphite: modern and neutral"},
    "lang_fr": {"fr": "Français", "en": "Français"},
    "lang_en": {"fr": "English", "en": "English"},
    "f_check_updates": {"fr": "Mises à jour", "en": "Updates"},
    "h_check_updates": {"fr": "Au démarrage, regarder sur GitHub si une nouvelle version existe "
                              "(rien n'est téléchargé sans ton clic).",
                        "en": "At startup, check GitHub for a new version (nothing is downloaded "
                              "without your click)."},
    "update_title": {"fr": "Nouvelle version disponible : {v}", "en": "New version available: {v}"},
    "update_text": {"fr": "Tu as la {c}. Le bot se met à jour et redémarre tout seul : réglages "
                          "et apprentissages sont gardés.",
                    "en": "You have {c}. The bot updates and restarts by itself: settings and "
                          "learned data are kept."},
    "update_text_page": {"fr": "Tu as la {c}. Télécharge le zip, ferme le bot et décompresse-le "
                               "par-dessus ce dossier : réglages et apprentissages sont gardés.",
                         "en": "You have {c}. Download the zip, close the bot and extract it over "
                               "this folder: settings and learned data are kept."},
    "update_get": {"fr": "Mettre à jour", "en": "Update"},
    "update_page": {"fr": "Page GitHub", "en": "GitHub page"},
    "update_cancel": {"fr": "Annuler", "en": "Cancel"},
    "update_progress": {"fr": "Téléchargement : {d} / {t} Mo", "en": "Downloading: {d} / {t} MB"},
    "update_restarting": {"fr": "Installation : le bot se ferme et redémarre dans moins d'une minute.",
                          "en": "Installing: the bot closes and restarts within a minute."},
    "update_tip_running": {"fr": "Arrête d'abord le bot.", "en": "Stop the bot first."},
    "update_ok": {"fr": "Mise à jour réussie : tu as la {v}.", "en": "Update complete: you have {v}."},
    "update_failed": {"fr": "La mise à jour n'a pas marché : {e}. Rien n'a changé. Tu peux réessayer "
                            "ou prendre le zip sur la page GitHub.",
                      "en": "The update did not work: {e}. Nothing was changed. You can try again or "
                            "get the zip from the GitHub page."},
    "update_rolled_back": {"fr": "La mise à jour n'a pas marché : l'ancienne version a été remise "
                                 "(détail dans logs\\maj.txt). Tu peux prendre le zip sur la page GitHub.",
                           "en": "The update did not work: the previous version was restored (details "
                                 "in logs\\maj.txt). You can get the zip from the GitHub page."},
    "update_err_source": {"fr": "zip introuvable sur GitHub", "en": "zip not found on GitHub"},
    "update_err_place": {"fr": "pas assez de place sur le disque (environ 600 Mo)",
                         "en": "not enough disk space (about 600 MB)"},
    "update_err_ecriture": {"fr": "impossible d'écrire dans le dossier du bot",
                            "en": "cannot write to the bot's folder"},
    "update_err_reseau": {"fr": "téléchargement interrompu", "en": "download interrupted"},
    "update_err_verification": {"fr": "fichier téléchargé abîmé", "en": "downloaded file is damaged"},
    "update_err_lancement": {"fr": "l'installation n'a pas pu démarrer (antivirus ?)",
                             "en": "the installer could not start (antivirus?)"},
    "update_later": {"fr": "Plus tard", "en": "Later"},
    "f_notify_involuntary_pause": {"fr": "Notification de pause", "en": "Pause notification"},
    "h_notify_involuntary_pause": {"fr": "Notification Windows quand le bot se met en pause tout seul (jamais pour F8 / F9).",
                                   "en": "Windows notification when the bot pauses by itself (never for F8 / F9)."},
    "f_debug_save_screens": {"fr": "Captures des incidents", "en": "Incident captures"},
    "h_debug_save_screens": {"fr": "Une image dans logs/incidents à chaque pause ou doute.",
                             "en": "An image in logs/incidents on each pause or doubt."},
    "f_disarm_training": {"fr": "Entraînement du mini-jeu", "en": "Mini-game training"},
    "h_disarm_training": {"fr": "Varier un peu le moment du clic pour apprendre ta réaction.",
                          "en": "Vary the click timing slightly to learn the reaction."},
    "f_disarm_bet_after_s": {"fr": "Coffre dur : parier après", "en": "Hard chest: bet after"},
    "h_disarm_bet_after_s": {"fr": "Sans zone sûre, le bot parie sur la réaction la plus fréquente.",
                             "en": "With no safe zone, the bot bets on the most frequent reaction."},
    "f_disarm_retry_bet_after_s": {"fr": "2e essai : parier après", "en": "2nd try: bet after"},
    "h_disarm_retry_bet_after_s": {"fr": "Même chose au 2e essai.", "en": "Same on the 2nd try."},
    "f_reward_click_interval_s": {"fr": "Clics de récompense", "en": "Reward clicks"},
    "h_reward_click_interval_s": {"fr": "Intervalle entre deux clics sur l'écran de récompense.",
                                  "en": "Interval between two clicks on the reward screen."},
    "f_idle_detect_s": {"fr": "Immobile depuis", "en": "Idle for"},
    "h_idle_detect_s": {"fr": "Le groupe ne bouge plus depuis ce temps : relancer le déplacement.",
                        "en": "The party has not moved for this long: restart moving."},
    "f_max_battle_duration_s": {"fr": "Combat le plus long", "en": "Longest battle"},
    "h_max_battle_duration_s": {"fr": "Au-delà, le bot se met en pause (combat anormal).",
                                "en": "Beyond this, the bot pauses (abnormal battle)."},
    "f_pause_on_mouse_move": {"fr": "Pause si la souris bouge", "en": "Pause on mouse move"},
    "h_pause_on_mouse_move": {"fr": "Désactivé conseillé : un petit geste suffisait à arrêter le bot.",
                              "en": "Off recommended: a small movement was enough to stop the bot."},
    "f_game_window_title": {"fr": "Titre de la fenêtre du jeu", "en": "Game window title"},
    "h_game_window_title": {"fr": "À changer seulement si le jeu n'est pas trouvé.",
                            "en": "Change only if the game is not found."},
    "u_min": {"fr": "min", "en": "min"},
    "u_h": {"fr": "h", "en": "h"},
    "u_s": {"fr": "s", "en": "s"},
    "u_runs": {"fr": "tours", "en": "runs"},
    "slot_card": {"fr": "Case {n}", "en": "Slot {n}"},
    "slot_main": {"fr": "perso principal", "en": "main character"},
    "btn_save": {"fr": "Enregistrer", "en": "Save"},
    "btn_revert": {"fr": "Annuler les modifications", "en": "Undo changes"},
    "btn_defaults": {"fr": "Valeurs par défaut", "en": "Defaults"},
    "defaults_confirm": {"fr": "Remettre tous les réglages à leur valeur par défaut ?\n"
                                "(Rien n'est enregistré avant « Enregistrer ».)",
                         "en": "Reset every setting to its default value?\n"
                               "(Nothing is saved before “Save”.)"},
    "save_before_start": {"fr": "Des réglages ne sont pas enregistrés. Les enregistrer avant de démarrer ?",
                          "en": "Some settings are not saved. Save them before starting?"},
    "saved": {"fr": "Réglages enregistrés.", "en": "Settings saved."},
    "unsaved": {"fr": "Modifications non enregistrées.", "en": "Unsaved changes."},
    "locked": {"fr": "Le bot tourne : arrête-le (F9) pour modifier les réglages.",
               "en": "The bot is running: stop it (F9) to change settings."},
    "load_error": {"fr": "config.json illisible ({e}) : valeurs par défaut affichées.",
                   "en": "config.json unreadable ({e}): defaults shown."},
    "err_openers_empty": {"fr": "Choisis au moins un ouvreur.", "en": "Pick at least one opener."},
    "err_healers_empty": {"fr": "Choisis au moins un soigneur (ou décoche le soin).",
                          "en": "Pick at least one healer (or untick curing)."},
    "err_resume_below_min": {"fr": "Doit être au moins égal au cœur minimal ({n}).",
                             "en": "Must be at least the minimum heart ({n})."},
    "err_keys_same": {"fr": "Deux actions sur la même touche.", "en": "Two actions on the same key."},
    "err_title_empty": {"fr": "Le titre ne peut pas être vide.", "en": "The title cannot be empty."},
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
