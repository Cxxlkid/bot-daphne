# bot-wizardry-autoeme

Bot de farm automatique pour **Wizardry Variants Daphne (PC)**. Conception complète : [docs/CONCEPTION.md](docs/CONCEPTION.md).

État : **phase 0** (outils de capture et collecte de données). Le bot lui-même n'existe pas encore.

## Installation (développement)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Outils

| Commande | Rôle |
|---|---|
| `.venv\Scripts\python tools\snap.py` | Capture PNG de la fenêtre du jeu → `captures/snaps/` |
| `.venv\Scripts\python tools\recorder.py` | Enregistre une session de jeu → `captures/sessions/<date>/` (arrêt : **F10**) |

Le jeu doit être **visible** (aucune fenêtre par-dessus) : la capture enregistre ce qui est affiché à l'écran.

## Séance de collecte

1. Jeu au premier plan, rien par-dessus (mettre Claude sur l'autre écran).
2. Lancer `tools\recorder.py`.
3. Jouer **2 ou 3 tours complets** normalement sur B1F (combats, coffres lâchés, coffres au sol, sortie, retour à la sélection).
4. Sur un **coffre au sol uniquement** : ouvrir, choisir le perso, laisser le curseur faire 3–4 allers-retours **sans cliquer**, annuler avec « × ». Recommencer 4–5 fois, puis l'ouvrir normalement.
5. Appuyer sur **F10**.

Contenu d'une session :
- `screens/` : images 1920×1080 à chaque changement d'écran et à chaque clic ;
- `disarm/` : un `.npz` + un `.json` par mini-jeu (curseur, zones, clics, horodatage) et quelques images du panneau ;
- `events.csv` : clics, écrans, débuts et fins de mini-jeu.
