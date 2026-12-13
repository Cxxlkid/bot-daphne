# Phase 5 : interface du bot

Rédigée le 13/12/2026, après la séance longue (≈ 1 h 25 sans blocage une fois les 3 corrections faites). Le bot marche ; il se lance aujourd'hui en ligne de commande (`run_bot.py`), se règle en éditant `config.json` et ne montre ses chiffres que dans la console. Cette phase lui donne une fenêtre, pour ton frère qui ne touchera jamais un fichier JSON.

Tes réponses du 13/12 sont intégrées (§7). Avancement (§6) : G1 et G2 faites et vérifiées en jeu le 13/12 (§8).

---

## 1. Contraintes qui décident de la forme

1. **Le jeu doit rester visible et au premier plan.** La capture lit l'écran et les clics bougent la vraie souris (test du 13/12, CONCEPTION §11). Une fenêtre posée sur le jeu fausserait la reconnaissance des écrans, et chaque clic dans l'interface prend le focus au jeu.
   → Toi et ton frère avez **deux écrans** : le jeu sur l'un, l'interface reste ouverte sur l'autre et se met à jour en direct. Au démarrage, le bot vérifie que la fenêtre ne chevauche pas le jeu (sinon avertissement, et il la déplace sur l'autre écran si on accepte). Sur un PC à un seul écran, la fenêtre se réduit pendant que le bot tourne et revient à chaque pause ou arrêt.
   Cliquer dans l'interface prend le focus au jeu : le bot le remet déjà devant tout seul (≈ 1 s), comme aujourd'hui.
2. **F8 / F9 restent les commandes principales** : elles marchent même quand le jeu a le focus. Les boutons de la fenêtre font la même chose.
3. **Même cœur que la ligne de commande** : l'interface ne réécrit pas le bot. Elle lance la boucle actuelle dans un fil d'exécution séparé et lit ses événements. `run_bot.py` continue de marcher (utile pour moi pour les tests).
4. **Un seul fichier .exe** à la phase 6 (PyInstaller) : pas de dépendance lourde.

## 2. Technologie et style (choisis le 13/12)

- **PySide6 (Qt)** : ton choix, pour un rendu plus joli. Coût accepté : ≈ 60 Mo de plus dans l'exe.
- **Style sobre mais joli** : thème sombre (fond ardoise, une couleur d'accent ambre rappelant les flammes et les zones du mini-jeu), police lisible, coins arrondis, icônes simples. Une seule feuille de style (QSS) dans `app/gui/theme.qss` : on peut tout changer sans toucher au code.
- **Personnalisation prévue, faite plus tard** : la mise en page garde une place pour une image ou un « mème » (bannière du tableau de bord, image affichée à la pause, à une résurrection réussie…), Wizardry ou lié à ton frère. Les images seront de simples fichiers dans un dossier `perso/`, choisis dans l'interface. On y reviendra après la phase 5.

## 3. Écrans

Une seule fenêtre (≈ 900 × 650), 4 onglets.

### 3.1 Onglet « Tableau de bord » (ouvert au lancement)

```
┌──────────────────────────────────────────────────────────────┐
│ Profil : [Alabaster Wolf Den — B1F      ▼]                    │
│                                                              │
│  ● EN MARCHE  depuis 42 min          [ Démarrer ] [ Pause F8 ] [ Arrêter F9 ] │
│  (ou : ⏸ EN PAUSE — cœur des ouvreurs illisible)              │
│  (ou : ⏳ ATTENTE — fortitude, reprise vers 20:15)             │
│                                                              │
│  Tours 13 (17,5/h)   Combats 57   Coffres 50                  │
│  Mini-jeux 29/29 réussis (100 %)   Pièges 0                   │
│  Résurrections 1/1   Poison soigné 1   Défaites 0             │
│  Flammes : ●●○  (1 en recharge, retour vers 20:09)            │
│  Cœur des ouvreurs : case 5 = 90, case 6 = 100                │
│                                                              │
│  Derniers événements                                          │
│  18:31:21  Poison soigné (case 6)                             │
│  18:28:24  PAUSE : mini-jeu, curseur figé  [voir la capture]  │
│  18:00:58  Résurrection réussie (1er essai)                   │
│  …                                                            │
└──────────────────────────────────────────────────────────────┘
```

- **Démarrer** : vérifie que le jeu est ouvert (sinon message clair), enregistre les réglages, réduit la fenêtre, compte 3 s, lance le bot.
- **État** : en marche / en pause (avec la raison) / en attente (fortitude ou flammes, avec l'heure de reprise) / arrêté (avec la raison).
- **Compteurs** : ceux du récap actuel (`Stats`), rafraîchis 2 fois par seconde.
- **Derniers événements** : uniquement ce qui compte (fins de tour, pauses, défaites, résurrections, poison, problèmes), pas le journal complet. Un lien « voir la capture » ouvre l'image de `logs/incidents/`.
- **Profil** : une seule entrée pour l'instant (voir §5).

### 3.2 Onglet « Réglages »

Les réglages de `config.json`, en français, rangés par thème, avec une aide d'une ligne sous chacun. Modifiables seulement bot arrêté ou en pause. Vérification immédiate (même règles que `Config.validate`) : message rouge sous le champ fautif, bouton « Enregistrer » grisé tant qu'une erreur reste.

| Groupe | Réglages | Contrôle |
|---|---|---|
| Farm | étage(s), alterner les étages | liste B1F/B2F, case |
| Ouvreurs | ordre des ouvreurs ; cœur minimal ; cœur de reprise ; si plus d'ouvreur : attendre / s'arrêter ; mise de côté d'un ouvreur refusé (min) | **grille 3 × 2 des cases** (comme dans le jeu) : on clique les cases dans l'ordre voulu, le numéro d'ordre s'affiche ; curseurs pour les cœurs |
| Défaite | heures de recharge d'une flamme ; flammes en recharge avant d'attendre (1 ou 2) | champ, choix |
| Poison | soigner le poison ; healers dans l'ordre | case ; même grille 3 × 2 |
| Résurrection | mode (jouer / observer / désactivé) ; PV minimum du perso principal (%) ; ratés au plus ; pause si le compagnon reste mort | choix, curseur, champ, case |
| Arrêt automatique | après N tours ; après N minutes (0 = jamais) | champs |
| Touches | marche/pause, arrêt | choix F1–F12 |
| Avancé (replié) | captures de débogage ; entraînement du mini-jeu ; délais (récompense, immobilité, combat max) | cases, champs |

Tous les réglages sont **visibles de tous**, y compris « Avancé » (replié par défaut, mais sans mode expert) : le but est que chacun personnalise son farmeur. Bouton « Valeurs par défaut » (avec confirmation). Les noms des persos ne sont pas lus par le bot : la grille montre « case 1 … case 6 », avec un rappel de la disposition.

### 3.3 Onglet « Récap »

- Le récap de la dernière session (le texte actuel de `logs/recap.txt`) et un bouton « Copier » pour te l'envoyer.
- Boutons « Ouvrir le dossier des captures » (`logs/incidents/`) et « Ouvrir le journal complet ».
- Ce que le bot a appris : mini-jeu (`calibration.json`, résumé en une phrase) et résurrection (`revive.json`).

### 3.4 Onglet « Vérification »

Le mode `tools/watch.py` intégré : bouton « Vérifier la reconnaissance », le bot ne clique jamais et affiche l'écran reconnu en direct (« exploration », « combat (Spd ON, Auto ON) »…). C'est le premier test sur le PC de ton frère, et la base de l'assistant de calibrage de la phase 6.

Réglage de la fenêtre : « Rester visible pendant que le bot tourne (2e écran) », cochée par défaut quand le PC a deux écrans.

## 4. Fonctionnement interne

- **Refonte légère de `run_bot.py`** : la boucle passe dans `app/bot/runner.py` (`class BotRunner`, méthodes `start()`, `pause()`, `resume()`, `stop()`, propriété `snapshot()` → état + statistiques). `run_bot.py` ne garde que la lecture des options et appelle `BotRunner`. Aucun changement de comportement : les 96 tests et une courte séance le vérifient.
- **Fil d'exécution** : le bot tourne dans un fil à part ; l'interface reste dans le fil principal (règle de Qt). Communication par une file : le bot y dépose ses événements (un `logging.Handler` dédié filtre les lignes importantes) ; l'interface y lit 2 fois par seconde. Les commandes (pause, reprise, arrêt) passent par une file lue à chaque tour de boucle, au même endroit que F8 / F9.
- **Fenêtre** : réduite au démarrage du bot ; restaurée (et mise au premier plan) à chaque pause ou arrêt. Le bot remet déjà le jeu devant tout seul quand il perd le focus.
- **Fermeture de la fenêtre pendant que le bot tourne** : demande de confirmation, puis arrêt propre (récap écrit).
- **Notification Windows** quand le bot se met en pause **tout seul** (cœur illisible, mini-jeu anormal, compagnon resté mort, défaite gardée…) ou s'arrête sur une erreur : titre « Bot en pause », raison en une ligne. Rien pour une pause ou un arrêt demandés (F8, F9, boutons), ni pour les attentes prévues (fortitude, flammes), qui reprennent seules. Case pour la désactiver dans les réglages.
- **Langues** : français par défaut, anglais au choix dans les réglages. Tous les textes de l'interface passent par un petit dictionnaire (`app/gui/i18n.py`, quelques dizaines d'entrées) ; les messages du journal restent en français.
- **Erreurs** : une exception dans le fil du bot l'arrête, s'affiche dans l'interface (« Le bot s'est arrêté sur une erreur ») et est écrite dans le journal.

## 5. Profils de farm (backlog, CONCEPTION §6.3)

La phase 5 prépare la place sans faire le travail complet :
- la liste « Profil » du tableau de bord existe, avec un seul profil : « Alabaster Wolf Den — B1F » ;
- les réglages propres au lieu (étages, ouvreurs, healers…) sont rangés **par profil** dans `profiles/<nom>.json`, les réglages généraux (touches, captures, résurrection…) restent dans `config.json`. Le `config.json` actuel devient le premier profil, migré automatiquement ;
- les farms complexes (deux étages d'un coup, autres lieux, passage par la ville ou la carte du monde) demandent une conception à part, avec de nouvelles captures : après la phase 5.

## 6. Étapes de développement

| Étape | Contenu | Vérification |
|---|---|---|
| G1 ✅ | `BotRunner` extrait de `run_bot.py`, sans changement de comportement | 96 tests + 10 min de séance en ligne de commande |
| G2 ✅ | Fenêtre PySide6 et thème sombre, tableau de bord, Démarrer / Pause / Arrêter, compteurs et événements en direct, notification de pause involontaire | séance de 20 min lancée depuis la fenêtre ; F8 / F9 toujours actifs |
| G3 | Onglet Réglages (grille des cases, validation, enregistrement), français / anglais | tests : chaque réglage aller-retour fenêtre → `config.json` → `Config` ; valeurs fausses refusées |
| G4 | Onglets Récap et Vérification | vérification à la main sur le jeu |
| G5 | Profils (structure, migration du `config.json` actuel) | tests de migration |
| G6 | Séance longue lancée depuis la fenêtre | ≥ 1 h sans intervention |

Puis phase 6 : exe PyInstaller, assistant de calibrage, test chez ton frère.

## 7. Décisions du 13/12

1. Bibliothèque : **PySide6**, sobre mais joli ; personnalisation par images et mèmes plus tard.
2. Écrans : **deux écrans** chez toi et chez ton frère : l'interface reste visible sur le 2e.
3. Langues : **français par défaut**, anglais au choix.
4. Notification Windows : **oui, seulement pour une pause involontaire** (ou un arrêt sur erreur), jamais pour F8 / F9.
5. Réglages avancés : **visibles pour tous**.

## 8. Ce qui est codé (13/12 au soir)

**G1** : `app/bot/runner.py` (`BotRunner` : `run()`, `request_pause/resume/stop()`, `snapshot()`), `run_bot.py` réduit aux options. Tests : `tests/test_runner.py`.

**G2** : `run_gui.py` lance la fenêtre (`--observation`, `--langue en`).
- `app/gui/main_window.py` : tableau de bord (état, 8 compteurs, flammes, cœurs, derniers événements avec « voir la capture » au double-clic), boutons Démarrer / Pause / Arrêter, icône dans la barre des tâches, notification Windows pour une pause involontaire ou un arrêt sur erreur, confirmation avant de quitter pendant que le bot tourne.
- `app/gui/events.py` : tri des lignes du journal pour « Derniers événements ».
- `app/gui/placement.py` : au démarrage, si la fenêtre recouvre le jeu, proposition de la déplacer sur l'autre écran ; un seul écran → réduite pendant que le bot tourne, revient à chaque pause ou arrêt.
- `app/gui/i18n.py` (FR / EN), `app/gui/theme.qss` (thème sombre, accent ambre). Bannière : `perso/banniere.png` si le fichier existe.
- Onglets Réglages, Récap et Vérification : emplacements vides (G3, G4).
- Tests : `tests/test_gui.py` (la fenêtre pilote un vrai `BotRunner` sur une fausse capture).
- Aperçu : `docs/interface/g2_tableau_de_bord.png`.

### Séance de vérification (jeu ouvert, ≈ 30 min)

1. **G1, 10 min en ligne de commande** : `run_bot.py`, comme avant. Attendu : même comportement que la séance longue (tours, mini-jeux, F8 / F9).
2. **G2, 20 min depuis la fenêtre** : `run_gui.py`, fenêtre sur le 2e écran.
   - Démarrer → compte à rebours, le jeu passe devant, compteurs et événements bougent ;
   - F8 dans le jeu → « EN PAUSE (touche pause) », **pas** de notification ; F8 → reprise ;
   - bouton Pause puis Reprendre (le bot remet le jeu devant tout seul) ;
   - F9 → arrêt, récap écrit, Démarrer redevient actif.
   - Si une pause involontaire arrive d'elle-même : notification Windows attendue.

### Résultat de la vérification (13/12, 20:42 → 21:12)

- **G1** (`run_bot.py --minutes 10`) : 2 tours, 15 combats, 10 coffres, 8/8 mini-jeux, aucun problème, arrêt à 10 min avec récap.
- **G2** (depuis la fenêtre) : 19 min, 7 tours, 26 coffres, 16/16 mini-jeux (4 paris), aucune pause involontaire ; pause puis arrêt demandés, récap écrit. Au démarrage, le jeu a perdu le premier plan 4 fois en 7 s (clics dans la fenêtre pendant qu'on la plaçait) : le bot l'a remis devant à chaque fois.
- Option ajoutée : `run_bot.py --minutes N`.
