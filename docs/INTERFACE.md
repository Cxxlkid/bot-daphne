# Phase 5 : interface du bot (conception à valider)

Rédigée le 13/12/2026, après la séance longue (≈ 1 h 25 sans blocage une fois les 3 corrections faites). Le bot marche ; il se lance aujourd'hui en ligne de commande (`run_bot.py`), se règle en éditant `config.json` et ne montre ses chiffres que dans la console. Cette phase lui donne une fenêtre, pour ton frère qui ne touchera jamais un fichier JSON.

Rien n'est codé. Les choix marqués **(à valider)** attendent ton accord ; les **questions** sont en fin de document.

---

## 1. Contraintes qui décident de la forme

1. **Le jeu doit rester visible et au premier plan.** La capture lit l'écran et les clics bougent la vraie souris (test du 13/12, CONCEPTION §11). Une fenêtre posée sur le jeu fausserait la reconnaissance des écrans, et chaque clic dans l'interface prend le focus au jeu.
   → Pendant que le bot tourne, l'interface **se réduit dans la barre des tâches**. Elle revient au premier plan quand le bot se met en pause (F8, ou pause décidée par le bot) ou s'arrête. Sur un PC à deux écrans, elle peut rester ouverte sur l'autre écran (case à cocher, voir §3.4).
2. **F8 / F9 restent les commandes principales** : elles marchent même quand le jeu a le focus. Les boutons de la fenêtre font la même chose.
3. **Même cœur que la ligne de commande** : l'interface ne réécrit pas le bot. Elle lance la boucle actuelle dans un fil d'exécution séparé et lit ses événements. `run_bot.py` continue de marcher (utile pour moi pour les tests).
4. **Un seul fichier .exe** à la phase 6 (PyInstaller) : pas de dépendance lourde.

## 2. Technologie **(à valider)**

**Tkinter (ttk)**, fourni avec Python : rien à installer, exe plus léger, suffisant pour des formulaires, des compteurs et un journal. Alternative : PySide6 (Qt), plus joli mais ≈ 60 Mo de plus dans l'exe et une dépendance de plus. Je recommande Tkinter ; on pourra changer plus tard car l'interface ne contient aucune logique du bot.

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

Bouton « Valeurs par défaut » (avec confirmation). Les noms des persos ne sont pas lus par le bot : la grille montre « case 1 … case 6 », avec un rappel de la disposition.

### 3.3 Onglet « Récap »

- Le récap de la dernière session (le texte actuel de `logs/recap.txt`) et un bouton « Copier » pour te l'envoyer.
- Boutons « Ouvrir le dossier des captures » (`logs/incidents/`) et « Ouvrir le journal complet ».
- Ce que le bot a appris : mini-jeu (`calibration.json`, résumé en une phrase) et résurrection (`revive.json`).

### 3.4 Onglet « Vérification »

Le mode `tools/watch.py` intégré : bouton « Vérifier la reconnaissance », le bot ne clique jamais et affiche l'écran reconnu en direct (« exploration », « combat (Spd ON, Auto ON) »…). C'est le premier test sur le PC de ton frère, et la base de l'assistant de calibrage de la phase 6.

Réglage de la fenêtre : « Rester visible pendant que le bot tourne (2e écran) ». Si cochée et que la fenêtre chevauche le jeu, avertissement au démarrage.

## 4. Fonctionnement interne

- **Refonte légère de `run_bot.py`** : la boucle passe dans `app/bot/runner.py` (`class BotRunner`, méthodes `start()`, `pause()`, `resume()`, `stop()`, propriété `snapshot()` → état + statistiques). `run_bot.py` ne garde que la lecture des options et appelle `BotRunner`. Aucun changement de comportement : les 96 tests et une courte séance le vérifient.
- **Fil d'exécution** : le bot tourne dans un fil à part ; l'interface reste dans le fil principal (règle de Tkinter). Communication par une file : le bot y dépose ses événements (un `logging.Handler` dédié filtre les lignes importantes) ; l'interface y lit 2 fois par seconde. Les commandes (pause, reprise, arrêt) passent par des indicateurs lus à chaque tour de boucle, comme F8 / F9 aujourd'hui.
- **Fenêtre** : réduite au démarrage du bot ; restaurée (et mise au premier plan) à chaque pause ou arrêt. Le bot remet déjà le jeu devant tout seul quand il perd le focus.
- **Fermeture de la fenêtre pendant que le bot tourne** : demande de confirmation, puis arrêt propre (récap écrit).
- **Erreurs** : une exception dans le fil du bot l'arrête, s'affiche dans l'interface (« Le bot s'est arrêté sur une erreur ») et est écrite dans le journal.

## 5. Profils de farm (backlog, CONCEPTION §6.3)

La phase 5 prépare la place sans faire le travail complet :
- la liste « Profil » du tableau de bord existe, avec un seul profil : « Alabaster Wolf Den — B1F » ;
- les réglages propres au lieu (étages, ouvreurs, healers…) sont rangés **par profil** dans `profiles/<nom>.json`, les réglages généraux (touches, captures, résurrection…) restent dans `config.json`. Le `config.json` actuel devient le premier profil, migré automatiquement ;
- les farms complexes (deux étages d'un coup, autres lieux, passage par la ville ou la carte du monde) demandent une conception à part, avec de nouvelles captures : après la phase 5.

## 6. Étapes de développement

| Étape | Contenu | Vérification |
|---|---|---|
| G1 | `BotRunner` extrait de `run_bot.py`, sans changement de comportement | 96 tests + 10 min de séance en ligne de commande |
| G2 | Fenêtre, tableau de bord, Démarrer / Pause / Arrêter, compteurs et événements en direct | séance de 20 min lancée depuis la fenêtre ; F8 / F9 toujours actifs |
| G3 | Onglet Réglages (grille des cases, validation, enregistrement) | tests : chaque réglage aller-retour fenêtre → `config.json` → `Config` ; valeurs fausses refusées |
| G4 | Onglets Récap et Vérification | vérification à la main sur le jeu |
| G5 | Profils (structure, migration du `config.json` actuel) | tests de migration |
| G6 | Séance longue lancée depuis la fenêtre | ≥ 1 h sans intervention |

Puis phase 6 : exe PyInstaller, assistant de calibrage, test chez ton frère.

## 7. Questions pour toi

1. **Tkinter** (simple, léger) ou **PySide6** (plus joli, exe plus gros) ?
2. Ton frère a-t-il **deux écrans** ? Sinon la fenêtre se réduit pendant que le bot tourne et ne revient qu'à la pause.
3. Langue de l'interface : **français seulement**, ou français + anglais ?
4. Veux-tu une **notification** quand le bot se met en pause tout seul (son, ou message Windows) ? Discord reste en v2.
5. Les réglages « Avancé » : visibles pour ton frère, ou cachés derrière une case « mode expert » ?
