# bot-wizardry-autoeme — Document de conception

> Bot de farm automatique pour **Wizardry Variants Daphne (version PC)**.
> Cible initiale : *Alabaster Wolf Den* (B1F / B2F), puis tout étage farmable en combat auto.
> Version du document : v0.1 (12/12/2026), avant le moindre code.

---

## 1. Objectif et principes

- Boucler sans intervention : entrer dans l'étage → aller aux coffres → gérer les combats (auto) → ouvrir les coffres (mini-jeu inclus) → sortir → recommencer.
- **Fonctionner sur plusieurs PC** (le tien, celui de ton frère) sans retoucher le code : résolution, échelle Windows, langue du clavier différentes.
- **Bot 100 % « pixels »** : il regarde l'écran et clique comme un joueur. Aucune lecture mémoire, aucune injection dans le jeu, aucun fichier du jeu modifié.
- **Piloté par la reconnaissance d'écran, pas par une séquence aveugle** : à chaque instant le bot identifie l'écran affiché (sélection de donjon, exploration, combat, coffre…) et choisit l'action correspondante. S'il est perdu, il s'arrête proprement au lieu de cliquer au hasard.

---

## 2. Analyse des écrans fournis

Les captures sont rangées dans `docs/reference-screens/`. Résolution des captures : 2000×1125 (16:9).

| # | Écran | Éléments repérables (ancres visuelles) | Action du bot |
|---|---|---|---|
| 01 / 19 | **Sélection du donjon** | Titre « Dungeon Select », boutons d'étage empilés (B1F, B2F), « Open World Map », bandes noires sur les côtés | Cliquer le bouton d'étage configuré |
| 02 / 16 | **Exploration** | Minimap en haut à droite + **panneau de 4 icônes** dessous, barre d'outils + 6 cartes de perso en bas au centre | Lancer le déplacement auto vers coffre / sortie |
| 03 | **Carte plein écran** | Titre de l'étage, légende « Move to Treasure Chest (E) / Move to Exit (Shift) / … », « Close » | Pas utilisé normalement (option clavier, voir §6.4) |
| 04 | **Combat — menu de commandes** | « Active » + portraits en haut à gauche, boutons Attack/Skills/Spells/Defend/Item/Flee, boutons **Spd** et **Auto** gris | Activer Spd + Auto |
| 05 | Zoom **Spd actif** | Double flèche **orange** + texte « Spd » orange | Vérif. couleur |
| 06 | Zoom **Auto** | Icône Auto | Vérif. couleur |
| 07 | **Combat auto en cours** | Bouton central « × Auto-Cancel », Spd et Auto orange, menu de commandes masqué | Attendre, ne rien toucher |
| 12 | **Coffre (drop) — choix** | Coffre + 2 boutons « Open » / « Do nothing » | Cliquer « Open » |
| 08 / 13 | **Qui ouvre ?** | Panneau « Who will open it? », grille 3×2 des persos (Find / Disarm), « Close » | Cliquer le perso configuré |
| 09 / 10 / 14 | **Mini-jeu de désamorçage** | Jauge rouge avec **2 carrés orange** (zones cibles) + **curseur blanc** mobile ; dessous une **mèche rouge** (minuteur) avec icône coffre-tête de mort et un **« 2 »** ; gros bouton « Disarm » ; bouton « × » | Solveur temps réel (§5) |
| 15 | **Récompense** | Panneau marron avec l'objet, texte « You received … xN! », petite flèche ▼, bouton « AUTO » en bas à gauche | Cliquer toutes les 0,5 s jusqu'à disparition |
| 17 | **Plus de coffre** | Bandeau « No treasure chests can be found. » au centre ; l'icône coffre de la minimap est cerclée | Passer en mode « sortie » |
| 11 / 18 | **Panneau d'icônes minimap** | Haut-gauche : retour/recentrer ; **haut-droite : SORTIE** ; bas-gauche : aller au marqueur ; **bas-droite : COFFRE** | — |

Observations utiles :

- **Le panneau d'icônes est une ancre parfaite** pour reconnaître l'exploration : toujours au même endroit, contraste élevé, présent uniquement hors combat / hors menus.
- **Les cartes de persos en bas** sont présentes sur presque tous les écrans (sélection, exploration, combat, mini-jeu) → bonne ancre pour calculer l'échelle de l'interface, mais pas pour distinguer les écrans.
- Ton clavier est en **AZERTY** (le jeu affiche « Echap ») ; à prendre en compte si on utilise des raccourcis (§6.4).
- Les coffres posés sur la carte (doré, capture 08) semblent ouvrir directement « Who will open it? », alors que les coffres lâchés par les monstres (capture 12) passent d'abord par « Open / Do nothing ». **Le bot gère les deux** puisqu'il réagit à l'écran affiché, quel que soit l'enchaînement.

---

## 3. Architecture technique

### 3.1 Choix techniques

| Besoin | Outil | Pourquoi |
|---|---|---|
| Langage | **Python 3.12** | Écosystème vision/automatisation, déjà installé ici |
| Trouver la fenêtre du jeu | `ctypes` / `pywin32` (FindWindow, GetClientRect, ClientToScreen) | Récupère la zone de jeu exacte, sans les bordures de la fenêtre |
| Capture d'écran | **`dxcam`** (DXGI Desktop Duplication, jusqu'à 240 i/s) ; secours : `mss` | Le mini-jeu demande une capture très rapide et à faible latence |
| Vision | **OpenCV** + NumPy | Recherche de motifs (*template matching*), seuils de couleur HSV, comparaison d'images |
| Lecture de texte (option) | OCR Windows intégré (`winsdk`, `Windows.Media.Ocr`) | Seulement en secours : le bot ne doit **pas** dépendre de la langue du jeu |
| Clics / touches | `SendInput` via `ctypes` (codes de scan matériels) | Unity ignore souvent les messages Windows simulés ; `SendInput` passe comme une vraie souris ou un vrai clavier. Les codes de scan rendent les touches indépendantes de la disposition AZERTY/QWERTY |
| Échelle Windows (125 %, 150 %) | `SetProcessDpiAwareness(2)` au démarrage | Sinon toutes les coordonnées sont décalées sur un PC en 125 % |
| Interface utilisateur | **CustomTkinter** | Légère, jolie, suffisante pour des réglages + Start/Stop + statistiques |
| Raccourcis globaux | `RegisterHotKey` (ctypes) | **F8** = démarrer/pause, **F9** = arrêt d'urgence, même quand le jeu est au premier plan |
| Configuration | `config.json` + profils de donjon en JSON | Lisible, modifiable à la main |
| Distribution | **PyInstaller** → dossier avec `BotWizardry.exe` zippé | Ton frère n'a pas besoin d'installer Python |

### 3.2 Organisation du code (prévue)

```
bot-wizardry-autoeme/
├─ app/
│  ├─ main.py                 # point d'entrée (GUI ou --headless)
│  ├─ gui/                    # fenêtre CustomTkinter : réglages, start/stop, stats, logs
│  ├─ core/
│  │  ├─ window.py            # trouver la fenêtre, client rect, focus, DPI
│  │  ├─ capture.py           # dxcam / mss, capture d'une région
│  │  ├─ input.py             # SendInput souris + clavier (scancodes)
│  │  ├─ layout.py            # coordonnées relatives + ancres → pixels réels
│  │  └─ vision.py            # template matching, couleurs, détection d'immobilité
│  ├─ screens/                # un détecteur par écran (is_exploration, is_battle…)
│  ├─ bot/
│  │  ├─ state_machine.py     # boucle principale, objectifs, timeouts
│  │  ├─ battle.py            # Spd / Auto
│  │  ├─ chest.py             # Open → qui ouvre → mini-jeu → récompenses
│  │  └─ disarm_solver.py     # mini-jeu temps réel
│  └─ calibration/            # assistant de calibrage par PC
├─ assets/templates/1080p/    # images de référence (icônes, boutons) en 1920×1080
├─ profiles/alabaster_wolf_den.json
├─ config.json
├─ tests/                     # tests des détecteurs sur captures réelles
├─ tools/recorder.py          # enregistreur de captures / vidéo pour le dev
└─ docs/
```

### 3.3 Fonctionner sur plusieurs PC

C'est le point qui fait échouer la plupart des bots. Stratégie en 4 couches :

1. **Capturer uniquement la zone client de la fenêtre du jeu** (pas tout l'écran) → indépendant de la position de la fenêtre et du nombre d'écrans.
2. **Coordonnées relatives + ancres** : chaque zone (icône coffre, bouton Spd, jauge…) est décrite pour une référence 1920×1080 avec son ancrage (haut-droite pour la minimap, bas-centre pour les persos, centre pour les dialogues). Au lancement : `échelle = hauteur_fenêtre / 1080`, puis on replace chaque zone par rapport à son ancre. Cela suit la façon dont Unity redimensionne son interface, et tient même si le format n'est pas 16:9 (ex. 16:10 ou ultra-large).
3. **Modèles multi-échelles** : la recherche d'icônes se fait à l'échelle calculée ±10 %, donc une petite différence de rendu ne casse rien.
4. **Assistant de calibrage** (1re utilisation sur un PC) : le bot vérifie qu'il reconnaît chaque écran ; si un élément n'est pas trouvé, l'utilisateur le montre d'un clic et le bot enregistre un modèle local. Un fichier `calibration.json` par PC.

Recommandation pour ton frère : jeu en **fenêtré ou plein écran fenêtré (borderless), 16:9**, résolution ≥ 1280×720.

---

## 4. Machine à états (le cœur du bot)

### 4.1 Principe

Boucle toutes les ~100–150 ms :
1. capture de la fenêtre ;
2. **classification** de l'écran (le premier détecteur qui répond « oui », par ordre de priorité) ;
3. action selon *écran × objectif courant* ;
4. surveillance des délais (chaque état a un délai maximum).

**Anti-rebond (constaté en direct le 12/12)** : pendant les fondus, la reconnaissance voit des écrans parasites pendant 0,1 à 0,4 s. Par exemple « inconnu », ou un faux « combat » d'une image en plein coffre. Un écran n'est donc accepté qu'après **~0,3 s de stabilité** avant qu'on agisse dessus.

Le bot garde une petite mémoire : **objectif** (`COFFRE` ou `SORTIE`), compteurs, horodatage de la dernière action, nombre de relances.

### 4.2 Écrans reconnus (par priorité)

| Priorité | Écran | Détection |
|---|---|---|
| 1 | `DISARM_MINIGAME` | Jauge rouge + carrés orange (couleur) + bouton Disarm (motif) |
| 2 | `CHEST_WHO_OPENS` | Panneau « Who will open it? » (motif du cadre + grille 3×2) |
| 3 | `CHEST_OPEN_PROMPT` | 2 boutons empilés au bas-centre, sans cartes de persos visibles |
| 4 | `REWARD_POPUP` | Panneau marron centré + flèche ▼ + bouton « AUTO » |
| 5 | `BATTLE_AUTO` | Bouton « Auto-Cancel » au centre |
| 6 | `BATTLE_COMMAND` | Rangée Attack/Skills/Spells… + « Active » en haut à gauche |
| 7 | `BATTLE_RESULT` | *à définir — capture manquante* |
| 8 | `NO_CHEST_MESSAGE` | Bandeau rouge-brun centré (forme + couleur) |
| 9 | `EXIT_CONFIRM` | *à définir — capture manquante* |
| 10 | `EXPLORATION` | Panneau des 4 icônes de la minimap |
| 11 | `DUNGEON_SELECT` | Titre « Dungeon Select » + bandes noires latérales + boutons d'étage |
| 12 | `LOADING` | Écran quasi uniforme (noir) |
| — | `UNKNOWN` | Rien ne correspond |

### 4.3 Le cycle de farm, étape par étape

```
           ┌─────────────────────────────────────────────────────────┐
           ▼                                                         │
 [1] DUNGEON_SELECT ──clic étage──► LOADING ──► [2] EXPLORATION      │
                                                   │ objectif=COFFRE │
                                                   │ clic icône coffre
                                                   ▼                 │
                          ┌──────── en marche vers le coffre ───────┐│
                          │                                         ││
                  combat ? ──► [3] COMBAT (Spd+Auto) ──► fin        ││
                          │          │                              ││
                          │   pas de coffre ─► [3A] reprise marche  ││
                          │   coffre drop  ─► [3B] OUVERTURE ───────┤│
                          │                                         ││
                  arrivé au coffre ─► [4] OUVERTURE ─► récompenses ─┘│
                          │                                          │
     « No treasure chests » ─► [5] objectif=SORTIE, clic icône sortie│
                          │   (combats possibles → [3], puis reprise)│
                          └─► arrivée sortie ─► (confirmation?) ─────┘
```

**Étape 1 — Sélection de l'étage**
- Écran `DUNGEON_SELECT` détecté → clic sur le bouton d'étage configuré (B1F, B2F…).
- Le bouton est repéré par sa position (1er, 2e bouton de la liste) **et** vérifié par motif, au cas où la liste change.
- Option « rotation » : B1F puis B2F puis B1F…
- Délai max avant l'exploration : 45 s, sinon nouvel essai (×3) puis pause + alerte.

**Étape 2 — Aller au coffre**
- `EXPLORATION` + objectif `COFFRE` → clic sur l'icône coffre (bas-droite du panneau minimap).
- **Détection d'immobilité** : on compare la minimap (position/orientation de la flèche jaune) et la vue 3D entre plusieurs captures. Si rien ne bouge pendant ~3 s alors qu'on est en exploration → le perso est arrêté → **nouveau clic sur l'icône coffre**. Ce mécanisme unique couvre : la reprise après un combat, après un coffre drop raté, après un piège, etc.
- On ne quitte l'étage **que** sur le message « No treasure chests can be found », jamais par supposition sur le nombre de coffres.
- Au-delà de 5 relances sans mouvement ni message (ou de 3 « route introuvable ») : **petit détour**, clic sur l'icône sortie, 3 s de marche, puis nouvel essai coffre. Si le groupe arrive quand même à la sortie, le tour est compté et le suivant démarre.
- Garde-fou : après 3 détours sans trouver de coffre ni voir le message → **pause du bot** et capture enregistrée pour analyse (situation anormale, on ne sort pas en laissant des coffres).

**Étape 3 — Combat**
- `BATTLE_COMMAND` détecté :
  1. lire la couleur de l'icône **Spd** ; si grise → clic ; vérifier qu'elle passe à l'orange ;
  2. lire la couleur de l'icône **Auto** ; si grise → clic ; vérifier l'apparition de « Auto-Cancel ».
- `BATTLE_AUTO` → on attend, en ne touchant à rien (surtout pas à « Auto-Cancel »).
- Délai max d'un combat : 5 min (configurable), puis alerte.
- Fin de combat : disparition des éléments de combat, puis selon l'écran suivant :
  - **3A** → `EXPLORATION` : le perso reprend normalement sa route ; sinon l'immobilité relance le clic coffre.
  - **3B** → `CHEST_OPEN_PROMPT` : procédure d'ouverture (ci-dessous). Ensuite, retour au cas 3A.
  - `BATTLE_RESULT` (écran de gains/XP, si le jeu en affiche un) → clic pour passer.

**Étape 3B / 4 — Ouverture d'un coffre** (identique pour coffre drop et coffre de carte)
1. `CHEST_OPEN_PROMPT` → clic « Open » (bouton du haut).
2. `CHEST_WHO_OPENS` → clic sur la carte du perso configuré (case 1 à 6 de la grille 3×2).
3. `DISARM_MINIGAME` → solveur (§5).
4. `REWARD_POPUP` → un clic toutes les **0,5 s** tant que le panneau est visible (une récompense par clic). Délai max 30 s.
5. Retour en exploration → l'étape 2 reprend toute seule (le perso repart, ou l'immobilité relance le clic coffre).

**Étape 5 — Plus de coffre → sortie**
- `NO_CHEST_MESSAGE` détecté juste après un clic coffre → objectif = `SORTIE`.
- `EXPLORATION` + objectif `SORTIE` → clic sur l'icône **sortie** (haut-droite du panneau). Même détection d'immobilité pour relancer après un combat.
- Arrivée : écran de confirmation éventuel (« Leave the dungeon? » → Yes), puis `DUNGEON_SELECT` → **compteur de tours +1** → retour à l'étape 1.

### 4.4 Gestion des erreurs

| Situation | Réaction |
|---|---|
| `UNKNOWN` pendant > 10 s | capture d'écran sauvegardée dans `logs/`, **pause du bot**, notification |
| Fenêtre du jeu perdue / minimisée | pause, attente de son retour |
| Délai d'un état dépassé | nouvel essai limité, puis pause |
| Défaite (équipe vaincue) | « Rise again » contre une flamme, avec des limites de sécurité, voir §9 « Défaite » |
| Toucher la souris pendant que le bot tourne | **plus de pause** (décision du 13/12 : un chat ou un petit geste arrêtait le bot). Seules F8 / F9 mettent en pause ou arrêtent. Au mini-jeu, la souris est remise sur « Disarm » juste avant le clic si elle a bougé. Réglage `pause_on_mouse_move` (désactivé) |
| Jeu passé derrière une autre fenêtre | pas de pause : le bot ne clique plus et remet le jeu devant toutes les 2 s, puis repart d'un écran frais. Au lancement, il force le premier plan (Windows le refusait depuis l'appli Claude) |
| Spd / Auto sans effet en combat | nouvel essai toutes les 2 s jusqu'à la fin du combat, sans pause : en embuscade, le jeu ignore Auto tant que l'ennemi agit (vu le 13/12). Garde-fou : durée max du combat |
| Grande carte ouverte par erreur | un clic sur la **minimap** elle-même (juste au-dessus des 4 icônes) ouvre la carte plein écran. Le bot la reconnaît (titre de l'étage + « Close ») et la ferme (« Close » ou Échap), puis reprend |
| F9 | arrêt immédiat |

---

## 5. Le mini-jeu de désamorçage (partie la plus délicate)

### 5.1 Ce qu'on voit
- Une jauge horizontale rouge avec **2 zones cibles orange**.
- Un **curseur blanc** qui balaie la jauge (centre sur la capture 09, extrême droite sur la 10 → il fait des allers-retours).
- Une **mèche** qui se consume de droite à gauche = temps limite.
- Un compteur **« 2 »** près de l'icône coffre-tête de mort = **nombre d'essais restants** (confirmé).
- Un bouton **« Disarm »** à presser quand le curseur est dans une zone orange. **Pas de touche clavier** : clic obligatoire.
- **Un seul clic réussi suffit** : le coffre s'ouvre. **1er raté** : l'ouvreur perd **1 point de fortitude**, rien d'autre (confirmé le 12/12). **2e raté** : le piège se déclenche (dégâts, mort, poison, autre altération d'état).
- Le bouton **« × » annule l'ouverture**.

- **Pas de limite de temps** : sans clic, le curseur fait des allers-retours indéfiniment (la mèche ne déclenche rien).
- **« × » sur un coffre au sol** : le coffre reste et peut être rouvert. **« × » sur un coffre lâché par un ennemi : le coffre disparaît.** → en production, le bot n'appuie **jamais** sur « × ».

Conséquence pour le solveur : **la prudence prime sur la vitesse**, et comme le temps est illimité, il peut se le permettre. Il observe d'abord un ou deux allers-retours complets pour mesurer la trajectoire (vitesse, points de rebond, période), puis ne clique que lorsque le curseur est prédit au centre d'une zone, avec une mesure stable. En cas de doute, il attend le passage suivant.

### 5.2 Algorithme
1. Capture **uniquement de la bande de la jauge** (~600×60 px) en très haute fréquence (dxcam, 120–240 i/s) → coût minime.
2. À chaque image :
   - zones orange = masque de couleur HSV → leurs bords gauche/droit ;
   - curseur blanc = colonne la plus claire (pixels quasi blancs) → position x.
3. **Vitesse** du curseur calculée sur les dernières images (gère les allers-retours et les rebonds aux bords).
4. **Prédiction** : on prédit où le curseur **s'arrêtera** après le clic. Il ne se fige pas net : il freine (voir §5.3 quater). On clique quand les deux points d'arrêt possibles tombent dans la zone plus la bordure tolérée.
5. Après le clic : soit la jauge disparaît (succès → récompenses), soit le curseur repart (échec → on retente avec encore plus de marge).
6. **Calibrage** : le bot compare l'arrêt réel à l'arrêt prévu. Il peut ainsi corriger la table de freinage au fil des clics (dans `calibration.json`, propre à chaque PC). Ce n'est pas encore écrit : la table mesurée le 12/12 suffit pour l'instant.

### 5.3 Pourquoi c'est faisable
Sur la capture, une zone orange fait ~3 % de la largeur de la jauge. Si le curseur traverse la jauge en ~1 s, la fenêtre pour viser est de ~50–100 ms. Avec une capture à 120 i/s (8 ms entre images) et une prédiction, la précision attendue est de l'ordre de ±10 ms. Un humain fait ±50 ms.

### 5.3 bis Mesures réelles (séance du 12/12, 11 min, 8 mini-jeux enregistrés)

| Mesure | Valeur |
|---|---|
| Fréquence du jeu | 60 i/s (une image toutes les 16,7 ms) ; capture à ~95 i/s, donc chaque image du jeu est vue |
| Mouvement du curseur | **vitesse constante**, rebond aux deux bouts, allers-retours sans fin |
| Vitesse | **variable selon le coffre** : de 0,65 à 1,75 largeur de barre par seconde (traversée en 0,6 à 1,5 s) |
| Position des zones | quasi fixe : vers **23 %** et **77 %** de la barre |
| Largeur des zones, coffres normaux | ~5 % de la barre (≈ 30 px en 1080p) |
| Largeur des zones, coffres « durs » | **~1 % de la barre (4 à 10 px en 1080p)**, de simples traits |
| Après un clic | le curseur **se fige** là où le jeu a enregistré le clic : dans une zone = réussite ; hors zone = échec |
| Délai clic → position retenue | 60 à 110 ms après l'appui (tes clics). **Corrigé le 12/12 au soir** : ce n'est pas un délai, c'est la glissade de freinage du curseur (§5.3 quater). |
| Échec | la mèche brûle de moitié (= compteur d'essais), écran rouge, piège possible (poison constaté) |
| 2e essai | zones légèrement plus larges (mesuré : 63 → 69 px en 1440p) |

#### 2e séance (12/12, 14 mini-jeux, analyse `tools/analyze_disarm.py`)

| Mesure | Valeur |
|---|---|
| Vitesses observées | **5 niveaux fixes** : 0,65 / 0,8 / 1,05 / 1,32 / 1,76 barre par seconde (8,5 à 22,5 px par image en 1440p) |
| Largeur des zones | trois familles : **~1 %** de la barre (dur), **2–3 %**, **5–9 %** |
| Tolérance réelle | un clic figé jusqu'à ~7 px (1440p) **hors** du bord orange compte encore comme réussi : la bordure lumineuse fait partie de la zone. On vise quand même le centre. |
| Échec | le curseur reste figé **~0,55 s**, puis repart (2e essai, zones un peu plus larges) |
| Réussite | le curseur reste figé **~2,5 s**, puis le coffre s'ouvre |
| 2e échec | le curseur reste figé **~1,4 s**, puis le piège se déclenche |
| Bilan humain (16 coffres) | 9 réussis du 1er coup, 3 au 2e essai, **4 pièges** (25 %) |
| Gel du curseur (coffre doré de la 1re séance) | **jamais revu** sur 14 mini-jeux : c'était le bug d'images périmées de l'enregistreur, corrigé |

D'après toi, ce qui rend un coffre difficile, c'est surtout la **vitesse** du curseur, plus rarement des zones fines.

Le cas le plus dur mesuré : vitesse 1,76 et zones de ~1 %. Le curseur avance de 22,5 px par image, alors que la fenêtre de réussite (zone + tolérance) fait ~24 px. Il y a donc toujours une image dans la fenêtre, mais **il faut tomber pile sur cette image** : le clic doit être calé à l'image près.

Conséquences pour le solveur :
- Le résultat se lit sans ambiguïté sur le curseur : s'il repart, le 1er essai a raté ; on attend qu'il bouge de nouveau, puis on retente.
- **Le délai du bot doit être constant à l'image près.** Le bot envoie son clic (appui + relâchement) juste après avoir vu une nouvelle image du jeu, toujours au même moment du cycle. Le nombre d'images de délai est alors fixe ; il est mesuré sur les coffres faciles, en comparant la position figée à la position au moment du clic.
- Sur un coffre dur et rapide, le curseur avance de **plus que la largeur de la zone** entre deux images du jeu : sur certains passages, aucune image ne tombe dans la zone. Le bot connaît la position exacte de chaque image future (vitesse constante + horloge à 60 i/s). Il **attend un passage où une image tombe dans la zone**, ce qu'un humain ne peut pas faire. Le temps étant illimité, il n'y a aucune raison de tenter un passage défavorable.
- Le bot maîtrise son clic (appui et relâchement immédiats). Le délai est mesuré à chaque clic grâce à la position où le curseur se fige, puis corrigé automatiquement.

### 5.3 ter Solveur écrit et testé hors jeu (`app/bot/disarm_solver.py`, `tools/simulate_disarm.py`)
- Les enregistrements montrent que **98 % des images du jeu sont captées à la suite**, sans trou : on peut raisonner image par image.
- **Zones** : on ne les mesure que quand le curseur est loin d'elles (quand il passe dessus, elles s'illuminent et ne sont plus vues orange). Elles sont validées après 0,3 s sans changement, et remesurées après un échec (elles s'élargissent).
- **Mouvement** : droite ajustée sur les dernières images depuis le dernier rebond. Ça donne le sens, le pas par image et une position lissée.
- **Décision** : on prédit la position de l'image n + k. On clique si c'est l'image la plus proche du centre d'une zone et qu'elle est assez proche. Au début, on vise le cœur de la zone (70 %). Cette exigence se relâche en 2,5 s jusqu'à 85 % de la zone plus une partie de la tolérance, car un curseur rapide peut repasser indéfiniment aux mêmes positions.
- **Résultat sur les 22 mini-jeux enregistrés**, en rejouant chaque coffre jusqu'à ton premier clic :

| Délai réel du bot | Solveur bien réglé | Solveur réglé avec 1 image d'erreur |
|---|---|---|
| 2 à 5 images | **21 réussis, 0 raté** (1 non testable : clic humain à 0,8 s) | 14–16 réussis, 2–7 ratés |

  → Le solveur est fiable **à condition que le délai soit bien mesuré**. Le premier test en direct sert donc d'abord à mesurer ce délai (position figée du curseur, calculée à chaque clic).

  **Le test en direct a remplacé ce modèle « k images »** par le modèle « freinage » du §5.3 quater. Le modèle « k » reste dans le code (`model="k"`) uniquement pour `tools/simulate_disarm.py`.

### 5.3 quater Test en direct (12/12 au soir, `tools/disarm_live.py`)

**Ce qui se passe après un clic**, mesuré image par image sur 28 clics (25 humains enregistrés + 3 du bot), puis vérifié sur 5 nouveaux clics du bot :
1. **Réaction** : le jeu prend le clic en compte à l'image suivante (r = 0) ou une image plus tard (r = 1). Pendant ces r images, le curseur continue à pleine vitesse. **C'est aléatoire, même pour le bot**, qui clique pourtant toujours juste après avoir vu une image : sur 8 clics du bot, 3 fois r = 1 et 5 fois r = 0.
2. **Freinage** : ensuite, le curseur ralentit sur ~9 à 15 images puis s'arrête. La distance de freinage est **fixe pour une vitesse donnée, à ±1 px**. Elle n'est **pas** proportionnelle à la vitesse :

| Vitesse (px/image en 1440p) | Freinage (px, barre de 763 px) | Fraction de barre |
|---|---|---|
| 8,5 | ~57 (à confirmer) | 0,0747 |
| 10,5 | 60 (bot : 60,1) | 0,0786 |
| 13,5 | 90,7 (bot : 90,8) | 0,1189 |
| 16,9 | 89 (bot : 88,5 et 89) | 0,1166 |
| 22,5 | 99,2 (bot : 98,5 / 99,6 / 99,6 / 99,7) | 0,1300 |

3. **C'est l'arrêt qui compte** : la réussite se juge sur la position où le curseur s'arrête, pas sur celle du moment du clic. Elle est confirmée par un clic pris hors zone, puis arrêté dans la zone, et réussi. La **bordure tolérée d'environ 7 px** est confirmée aussi : un arrêt 6 px hors du bord orange a réussi.

**Modèle « freinage »** (`app/bot/disarm_solver.py`, par défaut) :
- arrêt = dernière position vue + sens × (freinage(vitesse) + r × pas), avec r = 0 ou 1 ;
- on vise **le milieu des deux arrêts possibles**. Quel que soit r, l'arrêt tombe alors à ½ pas au plus du point visé, plus ~2 px d'erreur de freinage ;
- on ne clique que si ce pire cas tient dans la zone plus la bordure. On demande la moitié de la bordure au début, puis toute la bordure après 2,5 s ;
- la vitesse est arrondie au plus proche des 5 niveaux du jeu (pas d'interpolation).

**Résultats en jeu** : 8 clics du bot, **8 coffres réussis**, dont deux zones fines (16 et 22 px) à la vitesse maximale. L'écart entre l'arrêt visé et l'arrêt réel vaut toujours ~½ pas, comme prévu.

**Limite actuelle : les coffres les plus durs.** Avec une zone de 8 à 10 px et un curseur à 17 ou 22,5 px par image, les deux arrêts possibles sont séparés d'un pas, et ce pas dépasse la fenêtre de réussite (~12 px de chaque côté du centre). Le solveur ne trouve alors aucun passage sûr. Après 12 s, l'outil de test laisse la main. Pistes :
- **Rendre la réaction régulière** : décaler volontairement le clic de quelques ms après chaque image, et chercher le réglage où r est toujours le même. L'outil enregistre déjà le retard de capture de chaque clic (`capture_phase_ms`). Sur 8 clics, il n'explique pas r à lui seul.
- Sinon, sur ces coffres seulement, **parier sur r = 0** (le cas le plus fréquent). Un raté ne coûte qu'1 point de fortitude, et le 2e essai a des zones un peu plus larges.

**Outil de mesure `tools/disarm_live.py`** :
- tu ouvres toi-même un coffre au sol, et le bot ne fait que le mini-jeu ;
- un seul clic, jamais de 2e essai ;
- s'il n'y a pas de passage sûr, ou si la souris bouge, il ne clique pas ;
- chaque mini-jeu est enregistré dans `captures/disarm_live/`, au même format que l'enregistreur.

### 5.4 Collecte des données (sans vidéo OBS)
Pas de vidéo à envoyer : un script d'enregistrement (`tools/recorder.py`) tourne sur le PC pendant qu'on joue et enregistre **uniquement la bande de la jauge** à haute fréquence, avec l'heure exacte de chaque image (quelques Mo par mini-jeu). L'analyse est faite par des scripts : position du curseur image par image, vitesse, régularité, largeur des zones. Seules quelques images clés sont regardées à l'œil.
Collecte sans risque, **uniquement sur les coffres au sol** : ouvrir, enregistrer plusieurs allers-retours du curseur, **annuler avec « × »**, rouvrir, recommencer. On collecte ainsi beaucoup de données sans jamais rater un désamorçage. Ne jamais faire ça sur un coffre lâché par un ennemi (il disparaîtrait).

---

## 6. Réglages utilisateur

### 6.1 `config.json` (exemple)
```json
{
  "game_window_title": "Wizardry Variants Daphne",
  "profile": "alabaster_wolf_den",
  "profile": "alabaster_b1f",
  "chest_opener_slots": [5, 6],
  "opener_min_heart": 40,
  "when_no_opener": "wait",
  "reward_click_interval_s": 0.5,
  "idle_detect_s": 3.0,
  "max_battle_duration_s": 300,
  "stop_after_runs": 0,
  "stop_after_minutes": 0,
  "pause_on_mouse_move": true,
  "hotkeys": { "start_pause": "F8", "stop": "F9" },
  "debug_save_screens": true
}
```

### 6.2 Numérotation des emplacements de persos
```
 1 | 2 | 3      (rangée du haut)
 4 | 5 | 6      (rangée du bas)
```
Sur ton équipe actuelle, le meilleur ouvreur serait **NoalshaDesu (emplacement 5)** : Find 138 / Disarm 81 (ou Kyara-Meru, emplacement 6 : 124 / 81).

### 6.3 Profils de donjon
Un profil = nom du donjon, liste des étages et leur ordre sur l'écran de sélection, délais spécifiques. Ajouter un autre lieu de farm = ajouter un fichier de profil (et éventuellement un modèle du bouton d'étage), sans toucher au code.

**Aujourd'hui (13/12)** : le bot farme le donjon dont l'écran « Dungeon Select » est affiché au lancement. Il ne passe jamais par la carte du monde : en sortant de l'étage, le jeu le ramène sur ce même écran. Testé sur Alabaster Wolf Den. L'étage se réglait dans `config.json` (`floors`, `floor_rotation`). **Depuis le 14/12**, ce sont des **profils** (`app/bot/profiles.py`, réglage `profile`), voir INTERFACE §13 ; les anciens fichiers sont migrés au chargement, et la rotation B1F/B2F a disparu.

**Prévu dans l'interface (demande du 13/12)** :
- phase 5 : choix de l'étage dans une liste (B1F, B2F…) et case « alterner les étages » ;
- phase 6, assistant de calibrage en 3 niveaux :
  1. **vérification** : l'utilisateur va sur chaque écran et l'outil affiche reconnu / pas reconnu (1re installation sur un PC) ;
  2. **apprendre un bouton d'étage** : « clique sur le bouton de l'étage à farmer ». L'outil note la position et l'enregistre dans le profil du donjon. N'importe quel étage de n'importe quel donjon devient possible, sans mesure de notre part. C'est le niveau le plus utile ;
  3. **refaire un modèle d'écran** après une mise à jour du jeu : plus tard, car un mauvais découpage peut faire confondre deux écrans.
- Le mini-jeu ne se calibre pas à la main : le bot l'apprend en jouant (`calibration.json`).

**Backlog : plusieurs profils de farm, au choix dans l'interface (demande du 13/12)** :
- l'utilisateur choisit dans une liste le profil à lancer, par exemple « Alabaster Wolf Den B1F » (l'actuel) ou d'autres étages et d'autres lieux ;
- un profil décrit tout le parcours d'un tour, pas seulement un étage. Il faut donc prévoir des **farms plus complexes**, par exemple **deux étages d'un coup** : descendre de B1F à B2F pendant le tour, farmer les deux, puis sortir ;
- chaque profil garde ses propres réglages (ouvreurs, healers, seuils de cœur…) et ses statistiques ;
- à concevoir avant de coder : comment le bot reconnaît les escaliers et change d'étage, si un lieu demande de passer par la carte du monde ou par la ville, et comment l'assistant de calibrage apprend un nouveau parcours ;
- s'ajoute à la phase 5 (choix du profil) et demandera de nouvelles captures pour chaque nouveau lieu.

### 6.4 Clic ou clavier
La carte plein écran affiche des raccourcis (« Move to Treasure Chest : E », « Move to Exit : Shift », carte : G). Le bot utilisera **les clics sur les icônes** par défaut, et le **clavier (codes de scan) en secours**. Avantage du clavier : aucune coordonnée à calculer. À vérifier : ces raccourcis marchent-ils aussi sans ouvrir la carte ?

### 6.5 Statistiques affichées
Tours terminés, coffres ouverts (carte / drop), désamorçages réussis / ratés, combats, durée, tours par heure, dernières erreurs. Journal texte + captures des incidents dans `logs/`.

**Récap pour l'utilisateur** (fait le 13/12, `app/bot/recap.py`) : `logs/recap.txt`, en français clair, pour celui qui revient devant le PC. Réécrit chaque minute (reste à jour même si le bot plante) et à l'arrêt, avec une copie datée `logs/recap_AAAAMMJJ_HHMM.txt` ; affiché aussi dans la console à l'arrêt. L'interface (phase 5) montrera le même texte. Contenu, dans l'ordre :
- début, fin, durée, état (en cours / arrêté, et pourquoi) ;
- **flammes utilisées** (en premier, bien visible), heure de chaque flamme, flammes en recharge et heure de retour, défaites ;
- tours (et par heure), combats (dont refaits après défaite), coffres : réussis du 1er coup, au 2e essai, ratés (piège), taux de réussite, coffres laissés fermés faute d'ouvreur ;
- cœur des ouvreurs, temps d'attente (fortitude, flammes) ;
- **tous** les problèmes (pauses, anomalies) avec l'heure, pour retrouver la capture dans `logs/incidents/`.

---

## 7. Plan de développement

| Phase | Contenu | Validation |
|---|---|---|
| **0. Collecte** | `tools/recorder.py` : captures et vidéo de la fenêtre du jeu à résolution native. Enregistrer 2–3 tours complets | Toutes les captures manquantes récupérées |
| **1. Socle** | Fenêtre, DPI, capture, `SendInput`, système de coordonnées à ancres | Le bot clique au bon endroit en 1080p, 1440p et 125 % |
| **2. Reconnaissance d'écrans** | Un détecteur par écran + **tests automatiques** sur les captures de référence | 100 % des captures bien classées |
| **3. Boucle exploration + combat** | Étapes 1, 2, 3, 3A, 5 (sans coffre : on ferme le coffre avec « Do nothing ») | 1 h de boucle sans blocage |
| **4. Coffres** | Open → qui ouvre → récompenses ; solveur du mini-jeu testé d'abord sur vidéo | Taux de réussite du mini-jeu ≥ 95 % |
| **5. Interface + robustesse** | GUI, réglages, choix du profil de farm (§6.3, backlog), statistiques, raccourcis F8/F9, pause souris, gestion des erreurs | Une nuit complète sans intervention |
| **6. Multi-PC** | Assistant de calibrage, build PyInstaller, test sur le PC de ton frère | Fonctionne chez lui en < 5 min d'installation |

**Avancement au 12/12 :**
- Phase 0 terminée : 2 séances enregistrées, 555 écrans et 22 mini-jeux.
- Phase 1 :
  - capture et coordonnées : faits ;
  - clics `SendInput` (`app/core/input.py`) : **validés en jeu le 12/12** (`tools/click_test.py`) :
    - survol des 4 icônes de la minimap au pixel près en 2560×1440 ;
    - un clic sur l'icône coffre mène bien au coffre.
  - Quand la souris est sur une icône, le jeu l'entoure d'un **cercle en pointillés**. Ça pourra servir de vérification avant un clic important.
- Phase 2 : faite.
  - 14 modèles découpés en 1080p (`assets/templates/`, régénérés par `tools/make_templates.py`) et classement dans `app/vision/screens.py`.
  - Contrôlé sur les planches de `tools/test_screens.py` : aucun écran confondu sur les 555 enregistrés. Les 45 « inconnus » sont des transitions (animations, débuts de combat, menus ouverts à la main). Les 12 captures de référence en 2000×1125 sont toutes bien classées, sauf la grande carte, que le bot n'utilise pas.
  - En 1440p simulé, 1 seul écran change de classe (une image floue de début de combat).
  - 3 à 5 ms par écran.
  - Spd et Auto, allumés ou éteints, sont bien lus.
- Phase 4 : solveur **testé en jeu le 12/12** : modèle « freinage », 8 clics sur 8 réussis (§5.3 quater). Restent les coffres les plus durs et l'enchaînement Open → qui ouvre → récompenses.
- Phase 3 + 4 : **machine à états écrite** (`app/bot/machine.py`, lancée par `run_bot.py`, réglages dans `config.json`) :
  - tous les écrans du cycle, plus la grande carte (fermée avec Échap) ;
  - anti-rebond de 0,3 s, garde-fous et pauses ;
  - F8 met en pause ou relance, F9 arrête ;
  - journal dans `logs/` ;
  - module mini-jeu de production (`app/bot/disarm_runner.py`) : 2 essais, pari sur les coffres durs, entraînement sur le décalage du clic (`calibration.json`) ;
  - 16 tests sur écrans simulés (`tests/test_machine.py`) ;
  - étapes C et D faites le 12/12 : observation en jeu, puis un 1er tour réel sur B1F (4 coffres, 3 mini-jeux sur 3 réussis du 1er coup, aucune pause) ;
  - étape E codée : cœur des ouvreurs, refus d'un ouvreur, fin de tour et attente de fortitude ; 32 tests ; validée en jeu ;
  - 13/12 : **défaite** (Rise again, flammes, §9 « Défaite ») et **récap utilisateur** (§6.5) ; 55 tests ;
  - 13/12, séance F de 22 min (arrêtée à la main, jugée suffisante) : 4 tours, 21 combats, 19 coffres, 14 mini-jeux sur 14 réussis du 1er coup. Corrigé ensuite : Auto en embuscade, fausses alertes « cœur douteux » (le doute n'est jugé que sur la lecture stable), noms de captures sans accents, premier plan, plus de pause sur mouvement de souris ;
  - 13/12 : **poison** codé (§9 « Poison ») ; 70 tests ;
  - 13/12 : **résurrection d'un compagnon** codée (§9 « Résurrection ») ;
  - 13/12, **séance longue** (17:37 → 19:04, ≈ 1 h 25 en 3 morceaux, arrêtée à la main) : 22 tours, 94 combats, 87 coffres, 54 mini-jeux sur 54 réussis (1 au 2e essai, 7 paris, aucun piège), **1 résurrection réussie du 1er coup** (1er cas réel pour le bot), 2 poisons soignés, aucune défaite. 3 problèmes, corrigés :
    - pause « cœur des ouvreurs illisible » alors que le 1er ouvreur (90) était lisible : l'icône de poison de Kyara-Meru cachait son cœur. Désormais un ouvreur lisible et assez en forme suffit (une lecture *invraisemblable* met toujours en pause) ;
    - pause « curseur figé » : perso principal bas en PV, écran rouge et trouble, le curseur blanc tombe à ≈ 225 de luminosité au lieu de 255, sous le seuil. Seuil abaissé à 185 : 744 images de plus lues sur les 17 940 enregistrées, aucune position changée ;
    - capture « cœur douteux » à presque chaque coffre (88 sur 87), lectures pourtant justes et sûres : une seule image sous le seuil suffisait (bordure clignotante de la carte choisie). Le doute doit maintenant durer 0,5 s ;
  - reste à faire : l'interface (phase 5), conception à valider dans `docs/INTERFACE.md`.
- `tools/watch.py` : affiche en direct l'écran reconnu, sans jamais cliquer. Les écrans « inconnu » de plus d'1 s sont enregistrés dans `captures/watch/`.
  - **Validé en direct le 12/12** (2560×1440, 7 min de jeu) : tous les écrans du cycle sont reconnus, y compris l'état de Spd et Auto.
  - Les « inconnu » sont tous expliqués : fondus, fin de combat qui enchaîne seule, coffre non piégé qui s'ouvre seul, et grande carte ouverte à la main.
  - C'est aussi le premier test à faire sur le PC de ton frère.

---

## 8. Risques et limites

- **Conditions d'utilisation** : Daphne est un jeu en ligne. L'automatisation est très probablement interdite par ses conditions d'utilisation, avec un **risque de sanction sur le compte de ton frère**. Le bot n'injecte rien, mais un compte qui farme 24 h/24 avec un rythme parfaitement régulier reste repérable. C'est à vous de juger.
- **La souris et le clavier sont pris** pendant que le bot tourne : le PC n'est pas utilisable en même temps (sauf machine virtuelle, à étudier plus tard).
- **Mises à jour du jeu** : un changement d'interface peut casser un détecteur → l'assistant de calibrage et les modèles remplaçables limitent la casse.
- **Usure de l'équipe** : non concernée (en auto, PV/PM ne s'usent pas sur ces étages — confirmé). Seul cas à gérer : un piège raté qui tue ou empoisonne.
- **Mini-jeu** : si le jeu ajoute de l'aléatoire (vitesse variable), le taux de réussite baissera ; on le mesurera.

---

## 9. Réponses obtenues (12/12/2026)

| Sujet | Réponse |
|---|---|
| Mini-jeu « 2 » | 2 essais ; 1 seul clic réussi ouvre le coffre |
| Échec | 1er raté : −1 point de fortitude seulement ; 2e raté : piège (dégâts, mort, poison, altération d'état) |
| Bouton « × » | annule l'ouverture |
| Touche clavier Disarm | aucune |
| PV / PM | ne s'usent pas en auto sur ces étages → pas de gestion de soin |
| Auto | reste actif d'un combat à l'autre |
| Spd | simple marche/arrêt |
| Sortie B2F | mène dehors |
| Coffres au sol | réapparaissent à chaque entrée, nombre variable (souvent 2 à 4, **pas fiable**) → le bot clique sur l'icône coffre **jusqu'au message « No treasure chests »** ; on ne quitte l'étage qu'à ce moment-là |
| Coffres lâchés par les ennemis | **toujours ouverts** (la majorité des coffres du farm) |
| Mèche du mini-jeu | aucune limite de temps, le curseur fait des allers-retours tant qu'on ne clique pas |
| « × » | coffre au sol : rouvrable ; coffre d'ennemi : disparaît |
| Inventaire plein | impossible ici → hors périmètre (v2 si besoin) |
| Perso mort / PV critiques | hors périmètre v1 (v2 : soin ou arrêt sous un seuil) |
| Notifications | inutiles en v1 (lancement et arrêt manuels) |
| PC de dev | jeu installé et lancé ; écran principal **2560×1440**, plein écran sans bordure, échelle 100 % ; 2e écran **1920×1080** |
| PC du frère | plein écran, 1920×1080 (à reconfirmer), échelle **100 %**, jeu en **anglais** |

Conséquence : sur le PC de dev, déplacer le jeu sur le 2e écran (1920×1080) reproduit **exactement** la config du frère → on teste les deux résolutions sur la même machine.

Le jeu étant en anglais sur les deux PC, la lecture de texte (OCR) devient une **vérification de secours fiable** (ex. « No treasure chests can be found », « Who will open it? »), en plus de la reconnaissance d'icônes.

### Ce que la séance d'enregistrement a appris sur le déroulé

- **Fin de combat** : un écran d'XP (« EXP +… » sur les cartes de persos) s'affiche puis disparaît **seul**, sans clic.
- **Coffres lâchés par les ennemis** : ils sont **posés au sol** dans le couloir après le combat. En marchant dessus, on obtient « Open / Do nothing ». L'icône coffre de la minimap y mène aussi.
- **Coffre juste en face sans menu** : cliquer sur le coffre (vue 3D) ouvre directement « Who will open it? ».
- **Sortie** : **aucune confirmation**. Tunnel de sortie, écran de chargement, puis sélection du donjon.
- **Portes** : ouvertes automatiquement pendant le déplacement auto.
- **Bandeau « Mission Clear »** en haut à gauche : ne bloque rien, à ignorer.
- **Récompenses** : 5 à 8 clics par coffre. N'importe où dans le panneau fait avancer.
- **Cœur des persos** (nombre à côté du cœur, « Fortitude » dans la fiche) : celui de l'ouvreur (NoalshaDesu) est passé de 90 à 77 au fil des ouvertures. Probablement lié au malus des ouvreurs.
- **Positions mesurées (1080p)** :
  - icône coffre ≈ (1875, 240) ; icône sortie ≈ (1887, 190) ;
  - bouton B1F ≈ (1090, 535) ; bouton Open ≈ (960, 843) ;
  - perso 5 dans « Who will open it? » ≈ (990, 905) ;
  - bouton Disarm ≈ (960, 672) ; bouton × ≈ (742, 763).

### Ouvreur de secours (demande du 12/12)

Un perso qui rate trop d'ouvertures peut recevoir un malus qui l'empêche d'ouvrir des coffres. Le réglage devient donc une **liste ordonnée de 1 à 6 emplacements**, contenant **uniquement les persos capables d'ouvrir** (dans ton équipe : NoalshaDesu, emplacement 5, et Kyara-Meru, emplacement 6) : `"chest_opener_slots": [5, 6]`.

**Le malus « Trapophobia »** (confirmé) :
- il est lié au **cœur** (Fortitude) affiché sur la carte du perso ; il tombe vers **30** environ (valeur exacte inconnue) ;
- la récupération se fait **avec le temps : +1 point toutes les 5 minutes** (corrigé) ;
- quand il tombe : un message dit explicitement que le perso ne peut plus ouvrir de coffre, et une icône « Trapophobia » apparaît (`docs/reference-screens/20_icone_trapophobia.png`).

**Règle de choix de l'ouvreur** (validée le 12/12, codée à l'étape E : `app/bot/openers.py`, `app/vision/hearts.py`) :
1. **Lecture du cœur** sur « Who will open it? » :
   - le nombre jaune en haut à droite de chaque carte est aligné à droite, en chiffres de largeur fixe : 3 cases (unités, dizaines, centaines) comparées à des modèles de chiffres ;
   - les modèles sont faits par `tools/make_digit_templates.py` à partir des captures relevées à la main ;
   - le chiffre 2 n'a pas encore de modèle : un chiffre douteux est lu comme un 2, et l'écran est enregistré dans `logs/incidents/` pour ajouter le vrai 2 ;
   - une valeur n'est retenue que si elle reste **identique pendant 0,5 s** : une image prise pendant l'animation d'ouverture de la fenêtre est lue de travers ;
   - un cœur illisible n'est pas « trop bas » : le bot attend, puis se met en pause après 5 s.
2. **Choix** : le **premier ouvreur de la liste dont le cœur est ≥ `opener_min_heart`** :
   - **30 par défaut**, réglable ;
   - **0 = contrôle désactivé**, l'utilisateur peut pousser jusqu'à 1 s'il le veut ;
   - attention : avec 30, un piège (−6/7) peut faire tomber l'ouvreur sous le niveau du malus.
3. **Ouvreur refusé par le jeu** (Trapophobia) :
   - repéré à son effet : 3 s après le clic, « Who will open it? » est toujours là ;
   - le perso est mis de côté `opener_refused_cooldown_min` (60 min) et le bot essaie le suivant ;
   - une capture est enregistrée pour apprendre le vrai message.
4. **Plus aucun ouvreur** :
   - le bot **finit le tour sans ouvrir** : « Close » sur la fenêtre, objectif sortie, « Do nothing » sur les coffres lâchés. Un coffre au sol reste sur la carte ;
   - à la sélection d'étage :
     - `when_no_opener = "wait"` : **attente**, avec reprise automatique quand le cœur estimé atteint `opener_resume_heart` (50 par défaut). L'estimation part de la dernière lecture, +1 point toutes les 5 min. Le journal fait un point par minute, et F8 relance tout de suite ;
     - `"stop"` : arrêt.
5. **Mesure** : le cœur avant et après chaque coffre est noté (`stats.json` → `heart_changes`), avec le résultat du mini-jeu. D'après l'utilisateur, un piège coûte 6–7 points ; vu 3 fois sur les enregistrements.

Les statistiques afficheront le cœur de chaque ouvreur et les ouvertures ratées par perso.

### Défaite (demande du 13/12)

Rare, mais possible : un monstre peut prendre l'équipe en embuscade et tuer le perso principal d'un coup. Le jeu montre alors une animation de mort (« X has died. », « O spirit that defies death. Rise again. »), puis un menu **« Rise again » / « Accept death »** avec les flammes disponibles au-dessus (3 quand tout est rechargé). « Rise again » renvoie juste avant le combat perdu, contre une flamme, et le combat refait se passe sans embuscade. **Une flamme se recharge en 3 h.** Captures : `docs/reference-screens/21` à `24`.

1. **Reconnaissance** : écran `DEFEAT` = les deux boutons « Rise again » **et** « Accept death » présents (modèles `defeat_rise` et `defeat_accept`, scores 0,97–1,0 sur le menu, 0,38 au plus sur les 605 autres captures). Les flammes allumées sont comptées comme taches jaune-vert vif au-dessus du menu.
2. **Animation de mort** : écran inconnu ; juste après un combat, le bot attend jusqu'à 60 s (au lieu de 15) avant de se mettre en pause.
3. **Le bot ne clique jamais « Accept death »** : ce bouton n'a même pas de position dans le code. La flamme verte « + » en bas à droite n'est jamais cliquée non plus.
4. **Réaction** : capture dans `logs/incidents/`, clic « Rise again », flamme notée avec son heure dans `flammes.json` (gardé d'une session à l'autre : relancer le bot pendant la recharge ne remet pas le compteur à zéro).
5. **Sécurité des flammes** (règle de l'utilisateur) :
   - 1re défaite : Rise again, on continue normalement ;
   - **2e défaite** alors que la 1re flamme est encore en recharge : Rise again, puis le bot **finit le tour en cours** et **attend à la sélection d'étage jusqu'à 3 h après la 1re flamme** (reprise automatique, ou F8). Si l'attente de fortitude tombe en même temps, il attend la plus longue des deux ;
   - **3e défaite** avec 2 flammes en recharge : **pause sans cliquer**, la dernière flamme est gardée. F8 = Rise again quand même (choix de l'utilisateur) ;
   - menu avec **1 seule flamme allumée** (flammes utilisées hors du bot) : même pause ;
   - réglages : `flame_recharge_h` (3), `flames_before_wait` (2 ; 1 possible, jamais 3).
6. **Pas encore vu en vrai** : l'aspect d'une flamme éteinte (tout ce qui n'est pas jaune-vert vif compte comme éteint, ce qui va dans le sens de la prudence) et le mode de recharge exact (une flamme à la fois ou chacune son compteur : la règle « 3 h après la 1re » marche dans les deux cas). Chaque défaite enregistre une capture pour vérifier.

### Poison (demande du 13/12)

Rare, mais un monstre peut empoisonner un perso. Seul le poison est à gérer (pas d'autre altération sur ces étages, d'après l'utilisateur). Le combat auto ne le soigne pas : le bot le fait en exploration, avec **LATUMOFIS**.

1. **Repérage** : un perso empoisonné a des **bulles violettes** en haut à droite de sa carte, dans la barre du bas, à la place du cœur (icône + nombre, NoalshaDesu le 12/12) ou du nombre (icône seule, kawarimono le 13/12). On compte les pixels violets dans la zone cœur + nombre de chaque carte (`app/vision/status.py`). Résultat : 184 et 273 pixels sur les 2 cas réels, 30 au plus sur les 205 autres écrans d'exploration et de combat, alerte à 60.
2. **Quand** : en exploration, groupe arrêté, avant de relancer un déplacement. Jamais en combat.
3. **Soin**, chaque étape vérifiée à l'écran (séquence faite à la main le 12/12, n° 92 à 107 de la séance `20261212_165054`, entièrement reconnue) :
   1. clic sur la carte du **healer** : le 1er de la liste `healer_slots` (comme les ouvreurs ; 2 par défaut = perso principal, en haut au milieu ; réglé à [2, 3] : kawarimono puis Kevinius-San) ; la fiche s'ouvre sur l'onglet Stats (écran `CHAR_SHEET`, onglet « Skills » reconnu) ;
   2. clic sur l'onglet **Spells** (écran `SPELL_LIST`, titre « Spell List ») ;
   3. recherche du mot **LATUMOFIS** dans la liste et les Favoris. La liste s'ouvre en **bas** et LATUMOFIS est tout en **haut** chez kawarimono (test du 13/12 : 1 cran ≈ ¼ de ligne). S'il n'est pas visible : molette vers le haut, 2 crans toutes les 0,6 s, jusqu'à 80 crans, puis vers le bas ; pause après 160 crans. **Niveau 1 seulement** (demande du 13/12, même si un niveau plus haut existe) : une entrée suivie de « LvN » est écartée (texte clair juste à droite du mot : 0 pixel pour LATUMOFIS seul, 62 à 69 pour « LATUMOFIS Lv3 ») ;
   4. clic sur le sort : fenêtre de cible (écran `SPELL_TARGET`, « (MP Cost » + « Close »), qui montre aussi les icônes de poison ;
   5. clic sur **chaque** perso empoisonné, l'un après l'autre (la fenêtre reste ouverte après un sort), vérification 2,5 s après ;
   6. plus personne d'empoisonné : **Échap** (retour à la liste), **Échap** (retour à l'exploration), et le tour reprend.
4. **Sécurités** :
   - **healer suivant** (Échap jusqu'à l'exploration, puis sa carte) si le healer ne peut pas soigner : perso toujours empoisonné après 2 sorts, LATUMOFIS cliqué 2 fois sans fenêtre de cible (sort grisé, MP insuffisants), ou LATUMOFIS niveau 1 introuvable. Chaque abandon est noté dans les problèmes du récap ;
   - plus de healer dans la liste : pause ;
   - soin complet de plus de 150 s : pause ;
   - poison toujours là après 2 soins complets : pause ;
   - une fiche de perso ouverte hors soin est refermée (Échap).
5. **Récap** : « Poison soigné : N fois ». Une capture est enregistrée à chaque poison repéré.
6. **Réglages** : `cure_poison` (activé), `healer_slots` (liste, dans l'ordre).
7. **Testé en jeu le 13/12** (`run_bot.py --soin` : soigne puis s'arrête sans bouger) : 1er essai, pause « introuvable » (on descendait d'abord, et pas assez loin) ; 2e essai après correction, kawarimono soigné en 17 s. Pas encore vus en vrai : le passage au healer suivant, un sort grisé faute de MP.

### Résurrection d'un compagnon (demande du 13/12)

Quand un compagnon (pas le perso principal) meurt en combat, le jeu ouvre un mini-jeu de résurrection. C'est rare. Mesures du 13/12 en 2560×1440, sur 4 essais faits à la main par Claude (1 réussi) : `docs/reference-screens/31–34`, enregistrements dans `captures/revive_20261213/` (non versionné).

1. **Repérage** : bouton rond **⊗** en bas à droite (modèle `revive_close`, écran `REVIVE`). Score 0,99 sur les 4 captures, 0,39 au plus sur les 702 autres écrans enregistrés. Le bot ne touche **jamais** à ce bouton ni à Échap : le perso resterait mort jusqu'au retour en ville. L'interface ne reste ouverte qu'un **temps limité** (2 essais perdus le 13/12 pour avoir agi trop tard) : le bot agit dès l'écran reconnu.
2. **PV du perso principal** (barre en haut de l'écran) : un clic raté lui coûte ≈ 180 PV. Sous `revive_min_hp` (50 % de la barre par défaut, soit ≈ 326 PV sur 652), le bot ne tente rien et attend que l'interface se ferme seule. Lecture juste à 2 % près sur les captures (278/652 et 104/652, même sur l'écran rouge des PV bas).
3. **Vue large** (sphère bleue autour du corps) : clic sur le corps, ce qui ouvre le gros plan (2 clics au plus).
4. **Gros plan** : un cercle orange fixe au centre (rayon ≈ 60 px pour un cœur de 60, ≈ 12 px pour un cœur de 32 : plus le compagnon avait peu de cœur, plus c'est dur) et des cercles bleus. S'ils s'éloignent du centre, le mini-jeu attend : un clic au centre le lance (1 seul clic). S'ils se resserrent (≈ 390 px → centre en ≈ 0,25 s, en boucle), il est lancé.
5. **Chronométrage** (`app/bot/revive_runner.py`, `RingTimer`) : le cercle est suivi par **mouvement** (différence entre deux images), ce qui marche aussi quand l'écran vire au rouge (les couleurs, elles, ne marchent plus). Sa vitesse est mesurée sur les 3–4 dernières images ; le bot clique à l'instant où le cercle atteint le milieu de l'orange, moins la **latence** (capture + jeu). Si l'orange n'est pas mesuré, le bot vise presque le centre (6 px). Rejoué sur les rayons de l'essai réussi : clic au 1er passage, cercle prévu à 22 px.
6. **Verdict** : l'interface se ferme sans perte de PV : réussi (le compagnon revient avec −20 de cœur). Les PV baissent : raté, les cercles ralentissent, et le bot retente si les PV restent au-dessus du minimum (`revive_max_attempts`, 2 ratés au plus).
7. **Compagnon resté mort** (PV trop bas, essais ratés, interface fermée) : le combat continue en Auto. Le bot se met en **pause à la fin du combat** (`revive_pause_if_dead`) pour que tu décides : retour en ville ou continuer à 5. Si le perso principal meurt pendant l'essai, c'est une défaite normale : Rise again refait le combat, le compagnon revient, donc pas de pause.
8. **Apprentissage** (demande du 13/12 : « t'améliorer si le cas est rencontré ») : chaque passage est enregistré dans `logs/revive/<date>/` (images du gros plan, rayons mesurés, clic, résultat). La latence est choisie parmi 20, 30 et 40 ms selon le taux de réussite de chacune (`revive.json`, gardé d'une séance à l'autre, propre au PC) : une latence qui rate laisse la place à une autre. Un raté sur un orange minuscule n'est pas compté (il ne dit rien sur la latence). Les enregistrements servent aussi à rejouer et corriger le suivi hors jeu.
   **Corrigé le 26/12** : l'interface ne se ferme pas seule (3 h 40 bloqué à 30 % de PV). Après 2 min d'attente, le bot se met en pause avec alerte (4 passages au plus si le mini-jeu n'a pas démarré). Le clic qui lance le mini-jeu coûte toujours ≈ 163 PV ; après un raté les cercles repartent seuls. Sous le minimum, le bot continue donc un mini-jeu déjà lancé tant qu'un raté de plus ne peut pas tuer le perso principal.
9. **Réglages** : `revive` (`"auto"` ; `"observe"` = le bot note ce qu'il ferait sans cliquer ; `"off"` = pause dès l'écran), `revive_min_hp`, `revive_max_attempts`, `revive_pause_if_dead`. Récap : « Compagnons ressuscités : N, restés morts : M ».
10. **Pas encore vu en vrai** avec le code du bot : tout le déroulé. Points incertains : la position du corps dans la vue large (mesurée sur un seul cas), la durée de vie de l'interface, et le fait qu'après un raté les cercles repartent seuls.

## 10. Questions encore ouvertes

Toutes résolues (12/12) :
1. **Cœur / malus** : voir « Ouvreur de secours » ci-dessus.
2. **Coffres durs** : **aléatoires**, n'importe quel coffre peut l'être. Le solveur gère donc toujours les deux cas (zones larges et zones fines), d'après ce qu'il voit.
3. **Coffre doré à 4 min 43** (11 clics sur Disarm, curseur apparemment figé) : cause inconnue. C'est peut-être un bug du jeu, mais **peut-être aussi le bug d'images périmées de l'enregistreur** (corrigé depuis) : les 12 images de ce moment sont strictement identiques. La prochaine séance tranchera. Garde-fou prévu dans le bot : si le curseur reste immobile plus de 3 s sans clic du bot, pause et capture d'écran au lieu de cliquer.
4. **Coffre en face sans menu** : l'icône coffre mène sur la case du coffre et le menu d'ouverture se déclenche à l'arrivée sur la case. Le bot **clique toujours sur l'icône coffre**, il ne clique jamais sur le coffre en 3D.

Prochaine collecte : une séance ciblée sur les **coffres durs** (enregistreur corrigé), en annulant avec « × » sur les coffres au sol pour mesurer leur vitesse sans risque.

## 11. Idées v2 (hors périmètre v1)

- **Bot en arrière-plan** (demande du 12/12) : pouvoir utiliser le PC pendant que le bot joue. Aujourd'hui, c'est impossible :
  - la capture lit l'écran (le jeu doit être visible) ;
  - les clics déplacent la vraie souris (le jeu doit être au premier plan).
  
  Pistes à étudier :
  - capture de la fenêtre seule (Windows Graphics Capture : marche même si elle est recouverte, pas si elle est réduite) ;
  - clics envoyés à la fenêtre sans bouger la souris (messages Windows : à tester, beaucoup de jeux Unity les ignorent) ;
  - à défaut : jeu dans une session Windows séparée ou une machine virtuelle.

  **Test de faisabilité du 13/12** (jeu recouvert par une autre fenêtre) :
  - capture de la fenêtre seule (PrintWindow, rendu complet) : **marche**, écran bien reconnu ;
  - le jeu sans le focus : **continue de s'animer** (il ne se met pas en pause) ;
  - clic envoyé par message (PostMessage, puis SendMessage après un faux « fenêtre active ») : **ignoré** ; un vrai clic au même endroit ouvre bien la fiche du perso ;
  - Échap envoyé par message : **ignoré, même jeu au premier plan** ; le vrai Échap marche.

  Conclusion : le jeu ne lit que la vraie souris et le vrai clavier. Les pistes 1 et 2 ne suffisent pas ; seule une session Windows séparée (machine virtuelle, autre PC) permettrait d'utiliser le PC pendant que le bot joue.

- Surveillance des PV : soin automatique ou arrêt du bot sous un seuil critique.
- Gestion de l'inventaire des persos plein.
- Notifications (Discord ou autre) en cas d'arrêt ou de blocage.

> **Ménage du 15/12** : les outils d'étude du début (`tools/click_test.py`, `analyze_disarm.py`, `simulate_disarm.py`, `disarm_live.py`, `check_layout.py`, `test_screens.py`) ont été retirés du dépôt ; ils restent dans l'historique git. Restent : `snap.py`, `recorder.py`, `make_templates.py`, `make_digit_templates.py`, `watch.py`, `build_exe.py`.
