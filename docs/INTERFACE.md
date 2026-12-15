# Phase 5 : interface du bot

Rédigée le 13/12/2026, après la séance longue (≈ 1 h 25 sans blocage une fois les 3 corrections faites). Le bot marche ; il se lance aujourd'hui en ligne de commande (`run_bot.py`), se règle en éditant `config.json` et ne montre ses chiffres que dans la console. Cette phase lui donne une fenêtre, pour ton frère qui ne touchera jamais un fichier JSON.

Tes réponses du 13/12 sont intégrées (§7). Avancement (§6) : G1 et G2 faites et vérifiées en jeu le 13/12 (§8) ; G3 faite (§9) ; direction artistique « Daphne » (§10).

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

Les réglages de `config.json`, en français, rangés par thème, avec une aide d'une ligne sous chacun. Modifiables seulement bot arrêté (le bot lit ses réglages au démarrage ; décidé au codage de G3, plus simple et plus sûr que de les changer en pause). Vérification immédiate (même règles que `Config.validate`) : message rouge sous le champ fautif, bouton « Enregistrer » grisé tant qu'une erreur reste.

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
| G3 ✅ | Onglet Réglages (grille des cases, validation, enregistrement), français / anglais | tests : chaque réglage aller-retour fenêtre → `config.json` → `Config` ; valeurs fausses refusées |
| G4 ✅ (code) | Onglets Récap et Vérification (§12) | tests ; reste : vérification à la main sur le jeu |
| G5 | Profils (structure, migration du `config.json` actuel) | tests de migration |
| G6 ✅ (château) | Séance longue lancée depuis la fenêtre | Ghost Castle clos le 15/12 : 55 min (12 tours puis blocage torche, corrigé) + 20 min / 10 tours sans blocage, bénédiction du jour gérée |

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

## 9. G3 : onglet Réglages (13/12 au soir)

- `app/gui/settings_tab.py` : tous les champs de `config.json`, en 9 groupes (Farm, Ouvreurs, Poison, Résurrection, Défaite, Arrêt automatique, Touches, Interface, Avancé replié), une ligne d'aide chacun.
- Les champs bornent les valeurs ; les règles entre champs (cœur de reprise ≥ cœur minimal, au moins un ouvreur, un soigneur si le soin est coché, deux touches différentes, titre non vide) s'affichent en rouge sous le champ et grisent « Enregistrer ». `Config.validate()` repasse derrière, et `config.save()` refuse d'écrire une config fausse (écriture atomique).
- Grille 3 × 2 des cases dessinée comme dans le jeu : clic = ajouter dans l'ordre, re-clic = retirer ; losange orange numéroté.
- Boutons Enregistrer / Annuler les modifications / Valeurs par défaut (confirmation). Onglet verrouillé pendant que le bot tourne. Démarrer avec des modifications non enregistrées → proposition de les enregistrer.
- Nouveaux réglages : `language` (fr / en, appliquée tout de suite à toute la fenêtre) et `notify_involuntary_pause`. Nouvelles règles dans `Config.validate()` (ouvreur en double, durées positives, touches F1–F12 distinctes…).
- Tests : `tests/test_settings.py` (aller-retour de chaque champ fenêtre → fichier → Config, erreurs, verrouillage, défaut, fichier illisible, passage en anglais). 125 tests OK.
- Aperçus : `docs/interface/g3_tableau_de_bord.png`, `docs/interface/g3_reglages.png`.

## 10. Direction artistique « Daphne » (13/12)

Sources : les écrans du jeu (`docs/reference-screens/`) et le guide de la communauté (wizardry.fasterthoughts.io). On s'en inspire sans rien copier (aucune image du jeu dans l'interface).

| Élément | Jeu / guide | Interface |
|---|---|---|
| Fond | guide : brun-noir chaud (#29251e), en-tête #1a1814 ; jeu : bords très sombres | #15130f, panneaux #1d1a15 → #221e18 en dégradé |
| Texte | guide : parchemin (#e9e7e2 à 82 %) | #e6dfcf, aide #857d6f |
| Titres | guide : doré #d4ad7a, police à empattements (Zen Old Mincho) ; jeu : empattements fins | doré #d4ad7a, Cinzel embarquée (V5), Palatino Linotype en secours |
| Accent | guide : orange #d48011 ; jeu : losanges orange des repères | ambre #e3952b, losanges numérotés |
| Cadres | jeu : panneaux sombres, filet clair de 1 px, séparateur qui s'estompe sous les titres | filet #3d362b (#8c7651 au survol, doré si choisi), séparateur doré dégradé |
| Boutons | jeu : boutons sombres à filet (Stats / Skills…) | dégradé sombre, filet ; bouton principal à filet doré |
| États | jeu : barres vertes, bandeau rouge sombre (Trait) | marche vert #7cc25c, pause ambre, attente bleu #6f9be0, arrêt rouge #d0573f |

### Thèmes au choix (13/12, demande : « essaye plusieurs DA », simples, sans mèmes)

Réglage « Thème » (onglet Réglages → Interface), appliqué tout de suite. `app/gui/themes.py` : une palette et deux polices par thème ; `theme.qss` est un modèle commun ; flèches et coche dessinées dans la couleur du thème. Planche : `docs/interface/themes_comparaison.png`.

1. **Daphne** (par défaut) : brun-noir, parchemin et or (ci-dessus).
2. **Abysse** (variante) : glace et nuit, bleus et argents de l'Alabaster Wolf Den.
3. **Graphite** (variante) : moderne et neutre, accent ambre, sans empattements (proche de G2).

Un 4e thème clair (« Parchemin ») a été essayé et écarté le 13/12 : beaucoup trop clair.

**Décision du 13/12** : direction artistique simple, **pas de mèmes** dans l'interface. Peut-être plus tard une icône de programme personnalisée.

### Idées pour la suite (à choisir)

1. **Polices du jeu** (Cinzel faite en V5) : embarquer Cinzel (titres gravés, proche de « Alabaster Wolf Den ») et une police à empattements lisible pour le texte (licence libre OFL). Demande un téléchargement : à valider.
2. **Groupe sur le tableau de bord** : la grille 3 × 2 en direct, avec le cœur de chaque case (♥ 90), les ouvreurs repérés par leur losange, un perso empoisonné en violet, un compagnon mort grisé.
3. **Flammes dessinées** : trois vraies flammes (allumée ambre / éteinte grise) avec le compte à rebours de recharge.
4. **Bandeau d'alerte façon « Trait »** : pause involontaire ou erreur dans un bandeau rouge sombre en haut du tableau de bord, avec la capture en miniature.
5. ~~Mèmes~~ : abandonné le 13/12 (DA simple). Reste la bannière optionnelle `perso/banniere.png`.
6. **Fond texturé** : léger vignettage sombre sur les bords (comme l'écran de sélection du donjon).
7. **Petit graphique** : coffres par heure au fil de la session, et courbe du cœur des ouvreurs.
8. **Couleurs d'élément** : losanges rouge / bleu / violet (comme les gemmes devant « Lv.70 ») pour distinguer les types d'événements.
9. **Son** (optionnel, coupable) : un petit son à la pause involontaire.

## 11. Améliorations visuelles (V1 à V5, reprise du 13/12 au soir)

Plan validé : V1 icônes → V2 flammes dessinées → V3 groupe en direct → V4 bandeau d'alerte → V5 finitions. Une étape à la fois, captures des 3 thèmes dans `docs/interface/`, commit par étape sur demande.

Décisions de l'utilisateur : V3 peut ajouter au `Snapshot` de `runner.py` les données que le bot lit déjà (cœurs, poison, morts), **sans toucher à sa logique** ; flammes **fixes** (pas de scintillement) ; icônes **au trait fin**, comme les pictogrammes du jeu.

Captures et tests toujours **hors écran** (`QT_QPA_PLATFORM=offscreen`) : l'utilisateur joue pendant ce temps, aucune fenêtre ne doit prendre le focus.

### V1 : icônes (faite)

`app/gui/icons.py` : 26 icônes dessinées en code (QPainter) sur une grille 24 × 24, au trait fin arrondi, dans une couleur du thème. Aucune image à livrer, aucune image du jeu. Planches : `docs/interface/icones_<thème>.png`.

| Où | Icônes |
|---|---|
| Onglets | boussole (tableau de bord), engrenage (réglages), parchemin (récap), loupe (vérification) ; grises au repos, dorées sur l'onglet choisi |
| Compteurs | boucle (tours), épées croisées (combats), coffre, cadenas (mini-jeux), pointes (pièges), ânkh (résurrections), goutte (poison), crâne (défaites) |
| Sections des réglages | escalier (farm), clé (ouvreurs), goutte (poison), ânkh (résurrection), flamme (défaite), sablier (arrêt auto), touche (raccourcis), écran (interface), curseurs (avancé) |
| Boutons | lecture, pause (devient lecture en pause), arrêt (rouge) |
| Événements | une icône par type (`EVENT_ICONS`), dans la couleur de l'événement |

En réserve pour V2–V4 : flamme, cœur, avertissement, fenêtre, appareil photo. Captures : `v1_tableau_<thème>.png`, `v1_reglages_<thème>.png`.

### V2 : flammes dessinées (faite)

`app/gui/dashboard_widgets.py` (`FlameRow`) : sur le tableau de bord, une carte « Flammes » à côté d'une carte « Cœur des ouvreurs » (que V3 remplacera par le groupe).

- **Flamme prête** : pleine, dégradé de l'accent du thème, cœur clair, halo fixe, « prête » dessous.
- **Flamme en recharge** : contour gris qui **se remplit de bas en haut** à mesure qu'elle revient, avec « retour 23:24 » et le temps restant (« 49 min », « 2 h 33 »).
- Ordre : les prêtes à gauche, puis la plus proche du retour. Aucune animation (choix de l'utilisateur).
- Bot en marche : état du bot (`Snapshot.flames_back`). Bot arrêté : `flammes.json` **lu seulement**, pour voir la recharge avant de lancer le bot.
- Même dessin de flamme que l'icône (`icons.flame_paths()`).

Captures : `v2_tableau_<thème>.png` (1 prête, 2 en recharge).

### V3 : groupe en direct (faite)

`PartyGrid` (`app/gui/dashboard_widgets.py`) remplace la ligne « Cœur des ouvreurs » : carte « Groupe », grille 3 × 2 disposée comme dans le jeu.

- **Ouvreurs** : losange numéroté (rang), cœur avec l'icône ♥. Le cœur est **estimé** avec la remontée (+1 toutes les 5 min) : préfixe « ~ » quand la lecture date de plus de 2 min. Rouge sous le cœur minimal. « — » si pas encore lu.
- **Ouvreur refusé** : losange gris, « refusé → 23:28 » en bas de la carte.
- **Empoisonné** : carte teintée et filet violets (nouvelle couleur `poison` des thèmes), goutte, « empoisonné ».
- Case 2 : « perso principal ». Sous la grille : ordre des ouvreurs et cœur minimal.
- Bot arrêté : ouvreurs des réglages, sans cœurs.
- **Compagnon mort : pas affiché.** Le mini-jeu de résurrection ne dit pas quelle case est morte ; on n'invente rien. À reprendre si un jour le bot lit l'état « mort » sur la barre des persos.

Côté bot (accord de l'utilisateur, sans changer sa logique) : `Snapshot.party` (`runner.party_view`) publie par case `heart`, `heart_read`, `heart_age`, `refused_until`, `poisoned` ; `Bot.seen_poisoned` garde les dernières cases empoisonnées vues en exploration.

Pour garder de la place aux événements : compteurs **compacts** (icône, chiffre, libellé sur une ligne), fenêtre de 920 × 760. Captures : `v3_tableau_<thème>.png`.

### V4 : bandeau d'alerte (fait)

`AlertBanner` (`app/gui/dashboard_widgets.py`) : bandeau rouge sombre en haut du tableau de bord, comme les bandeaux « Trait » du jeu (dégradé `alert_bg`, filet `alert_border`, liseré rouge à gauche ; nouvelles couleurs dans chaque thème).

- **Quand** : mêmes cas que la notification Windows : pause décidée par le bot seul, ou arrêt sur une erreur du programme. Jamais pour F8 / F9 / boutons, ni pour les attentes prévues (fortitude, flammes).
- **Contenu** : icône d'avertissement, titre (« Pause involontaire : le bot t'attend » / « Arrêt sur une erreur du programme »), raison, heure de début.
- **Capture en miniature** : celle que le bot enregistre au moment de la pause (`logs/incidents/`), retrouvée dans le fil des événements ; clic pour l'ouvrir en grand. « pas de capture » sinon.
- **Bouton** : « Reprendre (F8) » pour une pause (comme F8) ; « Masquer » pour une erreur (le bandeau revient si une autre erreur arrive).
- Disparaît dès que le bot repart ou qu'on relance.

Captures : `v4_tableau_<thème>.png` (pause « cœur des ouvreurs illisible »).

### V5 : finitions (faites)

Choix de l'utilisateur : graphique, vignettage, polices Cinzel, et pas de doublon pendant une alerte (le son à la pause n'a pas été retenu).

- **Polices Cinzel** : `app/gui/fonts/Cinzel.ttf` (Google Fonts, licence OFL, `OFL-Cinzel.txt` à côté, 125 Ko), chargée au démarrage (`themes.load_fonts()`), pour les titres de **daphne** et **abysse** ; graphite reste sans empattements. Si la police ne se charge pas : Palatino Linotype. **Phase 6** : penser à livrer `app/gui/fonts/` dans l'exe.
- **Vignettage** : calque transparent aux clics au-dessus de la fenêtre (`widgets.Vignette`), bords légèrement assombris.
- **Pas de doublon** : pendant le bandeau d'alerte, la ligne « EN PAUSE » et sa raison sont masquées (les boutons restent).
- **Carte « Rythme »** (à droite du groupe), deux petites courbes, **jamais deux échelles sur un graphique** :
  - **Coffres / h** sur une fenêtre glissante de 20 min (pas de valeur avant 5 min de recul) ;
  - **Cœur des ouvreurs** (0–100) des 2 premiers ouvreurs, avec la ligne pointillée du cœur minimal.
  - Valeur et n° de case au bout de chaque courbe, infobulle au survol (heure, valeurs).
  - Données : l'interface note l'état du bot toutes les 30 s (ou à chaque coffre) ; rien de plus côté bot. Remis à zéro à chaque démarrage.
  - Couleurs de courbe `series1` / `series2` par thème, vérifiées avec le validateur de palette (luminosité pour fond sombre, écart pour les daltoniens).

Captures : `v5_tableau_<thème>.png` (en marche), `v5_alerte_<thème>.png` (pause), `v5_reglages_<thème>.png`. Les données des captures sont un **exemple fictif** (45 min simulées), pas une vraie séance.

## 12. G4 : onglets Récap et Vérification (14/12)

Codé et testé hors écran (163 tests). **Reste à voir sur le jeu** (l'onglet Vérification avec le vrai jeu).

### Récap (`app/gui/recap_tab.py`)

- Le texte de `logs/recap.txt` (réécrit chaque minute par le bot) ; liste déroulante pour relire les sessions précédentes (`recap_AAAAMMJJ_HHMM.txt`, la plus récente d'abord). Relu toutes les 5 s quand l'onglet est ouvert, seulement s'il a changé (la position de lecture est gardée).
- **Copier** (presse-papiers), **Dossier des captures** (`logs/incidents/`), **Journal complet** (dernier `bot_*.log`).
- **Ce que le bot a appris**, en phrases simples : mini-jeu des coffres (timing maîtrisé ou en apprentissage, nombre d'essais notés, depuis `calibration.json`) et résurrection (réussites / essais, réglage retenu, depuis `revive.json`). Lecture seule.
- Le récap lui-même reste en français (écrit par le bot) ; l'interface le signale en anglais.

### Vérification (`app/gui/check_tab.py`, `app/gui/watcher.py`)

- Même boucle que `tools/watch.py` (qui reste tel quel), dans un fil à part : **ne clique jamais, ne touche pas au clavier** ; on peut jouer pendant la vérification.
- Écran reconnu en grand (orange si « inconnu »), depuis combien de temps, images analysées, taille du jeu ; liste des changements d'écran avec la durée du précédent.
- Écran inconnu affiché ≥ 1 s : image enregistrée dans `captures/watch/<date>/` (une par apparition), bouton **Écrans inconnus** pour ouvrir le dossier.
- Avertissement si le jeu est recouvert (< 90 % visible), ou si le jeu est introuvable.
- **Une seule capture du jeu à la fois** : bouton grisé pendant que le bot tourne ; **Démarrer** arrête d'abord une vérification en cours ; fermer la fenêtre aussi.

Pas encore fait : le réglage « Rester visible pendant que le bot tourne (2e écran) » de §3.4 (aujourd'hui la fenêtre se place seule, `placement.py`).

Captures : `g4_recap_<thème>.png` (vrai récap du 13/12), `g4_verification_<thème>.png` (retirées le 15/12 avec l'onglet).

## 13. Reprise (prévue le 15/12)

État : tout est commité jusqu'à G4 (c439567), 163 tests. Rien n'a encore été vu **en vrai** depuis V1 (icônes, flammes, groupe, bandeau, Rythme, Cinzel, Récap, Vérification) : seulement des captures hors écran.

### 1. Test en jeu de l'onglet Vérification (≈ 10 min, en jouant)

`.venv\Scripts\python run_gui.py` → onglet **Vérification** → « Lancer la vérification », puis jouer normalement (aucun clic du bot).
À noter :
- l'écran affiché suit-il le jeu (sélection d'étage, exploration, combat Spd/Auto, coffre, mini-jeu, récompenses, carte, défaite) ?
- des « inconnu » ? (images dans `captures/watch/<date>/`, bouton « Écrans inconnus ») ;
- l'alerte « jeu recouvert » quand une fenêtre passe devant ;
- au passage : les onglets Récap (récaps des sessions, Copier) et le tableau de bord à l'arrêt (flammes lues dans `flammes.json`, ouvreurs).

### 2. G5 : profils — questions à trancher avec l'utilisateur

1. **Quels réglages par profil ?** Proposition : *par profil* = étage(s) et alternance, ouvreurs et seuils de cœur, refus, healers / poison ; *communs* = touches, résurrection, défaite / flammes, arrêt auto, interface, avancé.
2. **Un profil = un donjon + un étage ?** Ex. « Alabaster Wolf Den — B1F » et « … — B2F » séparés, ou un seul profil par donjon avec le choix de l'étage dedans ?
3. **Gestion dans la fenêtre** : créer / dupliquer / renommer / supprimer un profil depuis l'onglet Réglages (proposé : oui, sauf supprimer le dernier).
4. Changer de profil seulement bot arrêté (comme les réglages) : proposé.
5. Migration : le `config.json` actuel devient le profil « Alabaster Wolf Den — B1F » automatiquement, avec une copie de sauvegarde.

**Décisions du 14/12** (test Vérification en jeu : OK, tous les écrans reconnus, parfois 1–2 images de retard ; Récap OK) :
- un profil = **un parcours** (l'endroit farmé). Tous les autres réglages restent **communs** ;
- les profils sont **écrits par le développeur** et livrés avec l'appli. Dans la fenêtre, on ne fait que **choisir** (bot arrêté). Pas d'éditeur de parcours pour l'instant ;
- migration : `config.json` → profil « Alabaster Wolf Den — B1F », avec une copie de sauvegarde ;
- profils voulus :
  1. Alabaster Wolf Den — B1F (existe) ;
  2. Alabaster Wolf Den — B2F (2e bouton, déjà mesuré) ;
  3. Alabaster Wolf Den — B1F puis B2F : coffres de B1F, escalier vers B2F, coffres de B2F, sortie avec l'outil de téléportation ;
  4. Ghost Castle of the Northcleft : TP de l'étage 3, escalier tout proche vers l'étage 4, tous les coffres, retour au TP de l'étage 3 pour sortir.
- les profils 3 et 4 demandent d'apprendre l'escalier, le changement d'étage et la téléportation : **enregistrement en jeu** par l'utilisateur avant de concevoir.

**Ce que l'utilisateur a montré (14/12, 6 captures)** :
- on lance toujours depuis l'écran « Dungeon Select » du bon donjon : c'est le joueur qui s'y rend. Celui du Ghost Castle a 6 boutons (Entrance, Zone 1 -Baileys-, Zone 2 -Keep 1F-, Zone 3 -Keep 2F-, Zone 4, Zone 5) plus « Open World Map », à d'autres positions que ceux d'Alabaster ;
- **cristal de TP** dans le donjon : un pilier lumineux, une petite étoile sur la minimap. Le bouton « Sortie » y mène s'il est le plus proche. Son menu (nouvel écran) : « Travel » (une ligne par zone), **Return** (retour au Dungeon Select), « Blessing », « Do nothing ». Le bot ne clique que **Return** ;
- **escaliers** : on clique la minimap pour ouvrir la grande carte, on clique la case de l'escalier, puis « Auto move », qui apparaît juste sous la case. Le joueur préfère cette méthode à ZQSD. Arrivé sur la case : chargement, sans question, et on change d'étage ;
- la grande carte affiche le nom de l'étage en titre (« Zone 3 -Keep 2F- ») et les raccourcis E (coffre), A (repère), Shift (sortie), G (destination), R (curseur) ;
- **parcours Ghost Castle** : bouton Zone 3 → escalier proche du cristal → Zone 4 : coffres → Sortie (mène à l'escalier qui redescend) → Zone 3 : Sortie (mène au cristal) → Return ;
- **parcours Alabaster B1F → B2F** : coffres de B1F → escalier vers B2F (par la carte) → coffres de B2F → Sortie (mène au cristal) → Return.

Réponses complémentaires (14/12) :
- Zone 3 : l'escalier vers la Zone 4 est la **porte avec une flèche, en haut au centre** de la carte ;
- la grande carte s'ouvre toujours au même endroit. Elle déborde un peu vers le bas (on peut la faire glisser), mais l'escalier choisi reste visible ;
- Alabaster **B2F seul** : la Sortie mène aussi au cristal, donc Return là aussi.

- défaite : après « Rise again », le groupe réapparaît **au même étage**, juste avant le combat perdu.

**Enregistrement Ghost Castle** (`captures/sessions/20261214_162502`, 14/12), positions en référence 1080p :
- Dungeon Select : bouton Zone 3 ≈ (1115, 480) ;
- arrivée en Zone 3 face au cristal, sans menu ; minimap ≈ (1800, 73) → grande carte « Zone 3 -Keep 2F- » ;
- clic sur la porte-escalier ≈ (957, 162) → bouton « Auto Move » ≈ (979, 236), juste sous la case (≈ +22, +74) ;
- escalier → écran noir (chargement) → Zone 4, exploration normale (coffres, 2 mini-jeux) ;
- Zone 4 : Sortie → escalier → chargement → Zone 3 devant une porte ; Sortie → au cristal, **le menu s'ouvre tout seul** ; Return ≈ (976, 699), sous 4 lignes « Travel ». La position de Return dépend du nombre de zones : à reconnaître par son image ;
- Return → écran noir → Dungeon Select du Ghost Castle.

**Enregistrement Alabaster B1F → B2F** (`captures/sessions/20261214_162723`, 14/12) : l'utilisateur juge ce farm difficile (monstres plus forts, morts fréquentes), il servira peu. **Farms principaux : Alabaster B1F et Ghost Castle.** Ce que l'enregistrement montre, pour plus tard :
- la carte de B1F est **plus grande que l'écran** : il a fallu la faire glisser pour voir l'escalier. Il faudra donc chercher l'icône, et faire glisser la carte si elle n'est pas visible ;
- en B2F, un piège ou un monstre a **pétrifié** 3 persos (« Full-Stone ») : soin à la main avec REINIKUS. Le bot ne sait soigner que le poison ;
- en B2F, la Sortie a affiché « The route to the destination cannot be found » : l'utilisateur a fini au clavier ;
- le menu du cristal d'Alabaster n'a que Return et « Do nothing » : Return ≈ (988, 818), contre (976, 699) au Ghost Castle. Cela confirme qu'il faut le reconnaître par son image.

**Ordre retenu** (révisé le 14/12) : système de profils + Ghost Castle d'abord, puis **Alabaster B1F → B2F**, que l'utilisateur garde finalement, car le groupe de son frère s'en sortira mieux. Pour ce parcours, il faut aussi chercher l'escalier sur la carte en la faisant glisser.

**Réponses du 14/12 (suite)** :
- **Pétrification** (« Full-Stone ») : même méthode que le poison. On cherche **REINIKUS** chez le 1er healer, puis le 2e, le 3e… (les persos qui ont LATUMOFIS l'ont souvent, mais pas toujours). Si personne ne l'a : la pétrification mène à la mort, donc **on sort tout de suite** (Sortie → cristal → Return) et **on arrête le bot**, avec la raison « pétrification » ;
- **« The route to the destination cannot be found »** : l'utilisateur ne l'a pas vu de son côté. Le bot **réessaie 2 fois, à 1,5 s d'intervalle**, puis s'arrête avec une erreur ;
- **carte de B1F** : sa position verticale suit celle du perso (à peu près centrée sur lui). Il faut chercher l'escalier, puis faire glisser la carte vers le haut ou vers le bas.

**Nouveau : vider les inventaires (Ghost Castle)**. Au château, les coffres donnent des objets qui prennent de la place (parchemins, potions…). Chaque perso a 13 emplacements ; quand ils sont pleins, le bot bloquerait. Alabaster n'est pas concerné. Toutes les **5 tours** du château, depuis le Dungeon Select :
1. clic sur la carte du perso 1 → sa fiche → bouton **Inventory** (en bas à droite) → inventaire → bouton **Item List** ;
2. l'Item List montre les objets du perso et, en bas, les onglets Storage, Valuables et les 6 persos (2 rangées de 4 : Storage, perso 1, 2, 3 / Valuables, perso 4, 5, 6) ;
3. cliquer chaque objet **sans « E » jaune à gauche** (non équipé, en pratique les « Consumables »). Il passe en surbrillance orange, et « Selected: N » apparaît ;
4. bouton **Put in Storage** (celui du milieu ; jamais « Discard ») ;
5. ne **jamais** toucher aux objets équipés (« E » jaune) ;
6. onglet du perso suivant, et on recommence. Si **2 persos d'affilée** n'ont rien à vider, on s'arrête : les suivants sont forcément vides.

**Enregistrement du vidage** (`captures/sessions/20261214_165440`, 14/12), positions en référence 1080p :
- Dungeon Select : clic sur la carte du perso 1 ≈ (734, 856) → fiche → **Inventory** ≈ (1211, 1002) → **Item List** ≈ (928, 914) ;
- l'Item List s'ouvre **en bas de la liste** : les objets non équipés (sections « Other » puis « Consumables ») sont toujours visibles, et seuls les premiers équipés peuvent être coupés en haut. Pas besoin de faire défiler ;
- un objet « Other » non équipé (Snow Wolf Trapper Hat, sans E) a lui aussi été rangé. Règle : **tout ce qui n'a pas de E** ;
- les lignes se repèrent par l'image, car leur position dépend du nombre d'objets : fond de ligne, pas de E jaune, puis **orange** une fois sélectionnée ;
- **Put in Storage** ≈ (962, 929) → message « Selected items was put away in storage. », **sans confirmation**. Le compteur passe à « 6/13 » (le nombre d'équipés) ;
- onglets ≈ kawarimono (984, 872), Kevinius-San (1166, 875), AlicUwU (889, 922), NoalshaDesu (1012, 921), Kyara-Meru (1152, 920) ; Joan Darku ≈ (927, 872) par symétrie ;
- Close ≈ (968, 986) → inventaire de Joan → croix ≈ (691, 994) → retour au Dungeon Select.

Réponses sur le vidage (14/12) : le stockage a une limite théorique. **Stockage plein → le bot s'arrête** et prévient. On vide aussi **au lancement**, avant le 1er tour du château. Faire défiler l'Item List ne devrait pas servir, mais on le prévoit au cas où. L'équipement non équipé part au stockage, comme le reste.

**Ordre de travail** : 1. profils dans la fenêtre ; 2. parcours Ghost Castle ; 3. vidage des inventaires ; 4. pétrification ; 5. Alabaster B1F → B2F ; 6. tour réel au château, puis la séance longue.

**Fait le 14/12** (étapes 1 et 2) :
- `app/bot/profiles.py` : 3 profils (Alabaster B1F, Alabaster B2F, Ghost Castle Zone 3 → 4) et `Route`, qui suit l'étage courant, les étages vidés, l'aller et le retour. Liste « Profil » dans Réglages. Migration de `config.json` (copie `config.json.bak`) ;
- nouveaux modèles : titres des donjons, titres de carte (Zone 3, Alabaster B1F/B2F), porte-escalier de la Zone 3, « Auto-Move », « Return » du cristal. Tous sont reconnus sur les enregistrements ;
- **mauvais écran de départ** (demande de l'utilisateur) : sur un Dungeon Select qui n'est pas celui du profil, ou dont le titre n'est pas reconnu, le bot s'arrête en disant depuis quel donjon lancer ce profil ;
- carte de la **Zone 4** reconnue par son titre (capture de l'utilisateur) ; un titre inconnu met le bot en pause.

**Fait ensuite le 14/12** (étapes 3 et 4) :
- **vidage des inventaires** (profil Ghost Castle, au lancement puis tous les 5 tours) : `app/vision/inventory.py` lit l'Item List ligne par ligne. Les lignes sont repérées par l'icône (i), le « E » jaune marque un objet équipé et le fond orange un objet sélectionné. Le bot sélectionne seulement les lignes sans E, clique « Put in Storage » quand son image est visible (jamais Discard), puis passe au perso suivant par les onglets. Il s'arrête après 2 persos vides d'affilée. Si « Put in Storage » ne change rien en 4 s, ou si un écran inattendu dure 8 s, le bot s'arrête (stockage plein ?). Le tout a été vérifié sur l'enregistrement `20261214_165440`, sélection comprise ;
- **pétrification** : l'icône de pierre se lit sur la barre du bas (score ≥ 0,97 ; le cœur normal reste vers 0,77), et les cartes pétrifiées s'éclaircissent dans la fenêtre du sort. La pierre passe avant le poison. Le soin suit le même chemin que le poison, avec REINIKUS et les healers les uns après les autres. Si personne ne soigne, le bot abandonne le tour, prend la Sortie, puis le cristal et Return, et s'arrête sur le Dungeon Select avec la cause « pétrification ». Vérifié sur l'enregistrement `20261214_162723` (images 88–113).

**Conséquences pour le bot** :
- aujourd'hui, la grande carte est fermée d'office (Échap) : il faudra l'utiliser dans les parcours ;
- un parcours = une suite d'étapes : *bouton du Dungeon Select*, *coffres*, *aller à une case de la carte*, *sortie*, *Return du cristal*. Le chargement entre deux étages fait passer à l'étape suivante, et le titre de la carte permet de vérifier l'étage ;
- après un combat sur le chemin de l'escalier, le bot rouvre la carte et relance « Auto move » ;
- la case de l'escalier se retrouve par un **modèle d'icône** sur la carte plutôt que par une position fixe, si la carte peut s'ouvrir décalée.

### 3. G6 : séance longue lancée depuis la fenêtre (≥ 1 h)

C'est aussi la vraie vérification de V1–V5 : compteurs, flammes, groupe (cœurs, poison), bandeau sur une pause involontaire, carte Rythme après 5 min, notification Windows. Jeu sur l'écran principal, fenêtre sur le 2e écran, **sans jouer pendant ce temps** (le bot prend la souris).

### Ensuite

Phase 6 : exe PyInstaller (penser à `app/gui/fonts/`), assistant de calibrage (le niveau « vérification » existe déjà avec l'onglet G4), test chez le frère.

**Fait le 15/12** (étape 5, Alabaster B1F → B2F, code et tests ; **validé en jeu le 15/12 au soir** : 2 tours complets plus un 3e presque fini, 14 coffres, aucune pause du bot, après deux corrections : poison confondu avec la carte bleu-violet d'une fortitude basse, « Auto-Move » semi-transparent reconnu par son texte et son contour). Le parcours a été **revu le 15/12** à la demande de l'utilisateur, et il n'y a plus de cristal :
- **parcours** : coffres de B1F → **escalier de gauche** (vers une zone close de B2F) par la grande carte → coffres de cette zone → **Sortie**. Le jeu ramène seul en B1F, puis jusqu'à la sortie de B1F, d'où l'on revient au Dungeon Select ;
- **B2F** : le message « The route to the destination cannot be found » veut dire qu'il reste des coffres dans l'autre partie de B2F. Les coffres sont donc finis, comme quand il n'y en a plus, et on prend la Sortie. 2 clics sur l'icône coffre sans bouger donnent le même résultat (même règle que la Zone 4 du château) ;
- la carte de B1F a **deux icônes d'escalier identiques**, toutes deux vers B2F. On cherche celle de gauche, dans la moitié gauche seulement : la carte ne bouge qu'en hauteur. Sur l'enregistrement du 14/12, elle est visible dès l'ouverture de la carte ;
- **escalier hors de l'écran** : le bot fait glisser la carte 2 fois vers le bas, puis 4 fois vers le haut, avec 1,5 s entre deux glissements. S'il ne le trouve toujours pas, il se met en pause ;
- « Auto-Move » est cherché par son image, donc sa position (au-dessus ou en dessous de la case) ne change rien.

## 14. Phase 6, étape 1 : l'exe (15/12 au soir)

Conception validée le 15/12 : **un dossier** `BotDaphne\` livré en zip (plutôt qu'un seul `.exe` : démarrage en 1–2 s au lieu de 5–10, moins d'alertes antivirus).
- **Fabrication** : `.venv\Scripts\python tools\build_exe.py` → `dist\BotDaphne\` et `dist\BotDaphne_<date>.zip` (≈ 77 Mo, 206 Mo décompressé). PyInstaller dans le venv seulement.
- **Chemins** : `app/paths.py`. `RES` = ressources en lecture seule (images, thème, polices : `_internal\` dans l'exe) ; `DATA` = données de chaque PC (config.json, flammes.json, calibration.json, revive.json, logs\) à côté de `BotDaphne.exe`. En développement, les deux valent la racine du dépôt.
- **Livré** : le programme, `LISEZ-MOI.txt` (`tools/LISEZ-MOI.txt`), `calibration.json` et `revive.json` comme point de départ des apprentissages. **Pas livrés** : `config.json` (réglages de ce PC) et `flammes.json` (état du compte).
- **Sans console** : stdout / stderr vont dans `logs\console.txt` ; une erreur imprévue est écrite dans `logs\erreur_<date>.txt` et montrée dans une fenêtre.
- **Version** dans le titre de la fenêtre (date et commit, écrits dans `app/_version.py` à la fabrication ; « dev » sinon).
- Retirés du dossier : la vidéo d'OpenCV (40 Mo) et l'OpenGL logiciel de Qt (20 Mo), inutiles au bot.
- Décidé le 15/12 : l'onglet Vérification sera retiré de la fenêtre et fondu dans l'assistant de calibrage (étape 2).

## 15. Phase 6, étape 2 : onglet « Installation » (15/12 au soir)

Remplace l'onglet Vérification. S'ouvre tout seul au premier lancement (pas de `config.json`). Le bot ne clique jamais pendant ces étapes, impossibles pendant qu'il tourne. Code : `app/gui/install.py` (logique, sans Qt) et `app/gui/install_tab.py`.
1. **Contrôles automatiques** (« Contrôler ») : jeu trouvé ; image en 16:9 (⚠ sinon) et assez grande ; mise à l'échelle Windows (info) ; jeu visible à 90 % au moins (❌ sinon) ; fenêtre du bot hors du jeu (⚠ et bouton « Mettre la fenêtre du bot sur l'autre écran », ou réduction s'il n'y a qu'un écran) ; une capture de l'écran et l'écran reconnu.
2. **Reconnaissance guidée** (« Commencer ») : le Watcher compte les écrans vus. Obligatoires : sélection du donjon, exploration, grande carte, combat, coffre Open / Do nothing, choix de l'ouvreur, récompense. Facultatifs : mini-jeu, cristal, « No treasure chests », défaite. L'étape s'arrête seule quand tout l'obligatoire est vu ; un écran inconnu resté 1 s est capturé.
3. **Bilan** : « Prêt » si aucune erreur à l'étape 1 et tout l'obligatoire vu (un ⚠ ne bloque pas). « Créer un rapport de dépannage » : zip sur le Bureau avec le bilan, `config.json`, les 5 derniers journaux, recap, erreurs, console, 60 dernières captures d'incidents et les écrans inconnus de l'étape 2 (pas `flammes.json`).
- Retirée le 15/12 : l'étape « apprendre un bouton d'étage » (le frère a la même progression : boutons au même endroit). À reprendre si un profil vise un étage qu'il n'a pas.
