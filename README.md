# Bot Daphne

Bot de farm automatique pour **Wizardry Variants Daphne (PC)** : il enchaîne les tours de donjon, les combats (Spd et Auto), ouvre les coffres et réussit leur mini-jeu de désamorçage, soigne le poison et la pétrification, relève un compagnon mort, vide les inventaires et décline la bénédiction du jour. Une fenêtre (PySide6) le lance et montre la séance en direct.

## Utilisation (le programme livré)

1. Télécharger [BotDaphne.zip](https://github.com/Cxxlkid/bot-daphne/releases/latest/download/BotDaphne.zip) (dernière version publiée), le décompresser où on veut. Ensuite, à partir de la v1.5, le bouton **Mettre à jour** du bot suffit.
2. Lancer `BotDaphne.exe` (programme non signé : « Informations complémentaires » → « Exécuter quand même »).
3. Premier lancement : l'onglet **Installation** s'ouvre. Suivre les 3 étapes, jeu lancé.
4. Onglet **Réglages** : profil de farm, cases des ouvreurs et des healers.
5. Jeu sur un écran, fenêtre du bot sur l'autre, puis **▷ Démarrer**. **F8** = pause / reprise, **F9** = arrêt, **F10** = arrêt à la fin du tour.

Détails dans `LISEZ-MOI.txt`, livré avec le programme ([tools/LISEZ-MOI.txt](tools/LISEZ-MOI.txt)).

Profils de farm : Alabaster Wolf Den B1F, B2F, B1F → B2F ; Ghost Castle of the Northcleft Zone 3 → 4.
Jeu attendu : en anglais, image 16:9 (1920×1080, 2560×1440…).

## Développement

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python run_gui.py                 # la fenêtre du bot
.venv\Scripts\python run_bot.py                 # le bot en ligne de commande
```

Tests (sans fenêtre visible) :

```powershell
$env:QT_QPA_PLATFORM = "offscreen"; .venv\Scripts\python -m unittest discover -s tests -q
```

Certains tests lisent des enregistrements de `captures/` (non versionné) et sont sautés s'ils manquent.

Fabriquer le programme livré (PyInstaller, à installer dans le venv) :

```powershell
.venv\Scripts\python -m pip install pyinstaller
.venv\Scripts\python tools\build_exe.py         # → dist\BotDaphne\ et dist\BotDaphne_<date>.zip
```

### Organisation

| Dossier | Contenu |
|---|---|
| `app/core` | fenêtre du jeu, capture d'écran, souris et clavier, positions (référence 1920×1080) |
| `app/vision` | reconnaissance des écrans (modèles d'images), cœurs, poison, mini-jeu |
| `app/bot` | machine à états du bot, profils de farm, réglages, apprentissages, récap |
| `app/gui` | fenêtre : tableau de bord, Réglages, Récap, Installation |
| `assets/templates` | images de reconnaissance |
| `tools` | `snap.py` (capture), `recorder.py` (enregistrer une séance, F10), `watch.py` (reconnaissance en direct), `make_templates.py` et `make_digit_templates.py` (refaire les images), `build_exe.py` |
| `docs` | [CONCEPTION.md](docs/CONCEPTION.md) (conception du bot), [INTERFACE.md](docs/INTERFACE.md) (fenêtre, profils, phase 6), captures de référence |

### Données écrites (à côté de l'exe, ou à la racine en développement)

`config.json` (réglages), `flammes.json`, `calibration.json` (mini-jeu appris), `revive.json` (résurrection apprise), `logs/` (journaux, récap, captures d'incidents).
