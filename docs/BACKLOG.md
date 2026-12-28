# Backlog

## v1.5 (en cours, pas publiée : d'autres ajouts sont prévus)

- [x] **Arrêt à la fin du tour (F10)**, demandé et codé le 22/12/2026, pas
  encore essayé en jeu. Le bot finit son tour, puis s'arrête à la sélection du
  niveau. S'il y attend déjà (flammes, fortitude), il s'arrête tout de suite.
  Un 2e appui annule. Bouton « Fin du tour » sur le tableau de bord, touche
  modifiable dans les Réglages. Les anciens `config.json` (deux touches) sont
  complétés à la lecture : F10, ou F11 / F7 si elle est déjà prise.
- [x] **Message sur le jeu à l'appui sur F10** (22/12) : 3 s en haut à gauche,
  sans focus, clics traversants, exclu des captures. Pas une notification
  Windows : elle couvrirait « ⊗ » (bas droit), lu pendant une résurrection.
- [x] **Défaite prise pour le mini-jeu des coffres** (22/12) : écran tout rouge
  + flammes jaunes = fausse jauge. 2 pauses chez le frère le 19/12 (52 min et
  6 h 33). Présent dans la v1.4 publiée.
- [x] **Erreur réseau du jeu** (22/12) : clic « Retry » tout seul, de plus en
  plus espacé (10 clics, ~6 min), puis pause.
- [x] **Reprise automatique** (22/12), option décochée par défaut : 5 min après
  une pause décidée par le bot, s'il reconnaît l'écran ; 3 fois au plus par
  tour ; jamais après F8, la souris, une défaite ou un compagnon mort.
- [x] **Mini-jeu** (22/12) : réaction régulière à 90 % : clic sûr d'abord, pari dès 1,5 s au lieu de 4 s.

Proposé, pas retenu pour l'instant : alerte Discord sur le téléphone.
À essayer en jeu : tout ce qui précède.

- [x] **Mise à jour en un clic** (22/12) : bouton du bandeau, zip vérifié (SHA-256),
  retour arrière automatique. Essayée avec le vrai exe : normale, nouvelle version
  qui plante, fichier verrouillé, installeur abîmé. Sert à partir de la v1.5.

- [x] **Écran rouge, perso principal bas en PV** (22/12) : à 16 % de PV, la
  jauge du mini-jeu devenait illisible (0 bande sur 1 498 avec la teinte
  mesurée, 1 498 après correction). Couleurs rétablies aussi pour le poison.
  Le bot garde quelques captures « ecran rouge » : presque aucun vrai exemple.

## Plus tard (idées, à valider)

- Soigner le groupe hors combat quand un perso est bas en PV, pour éviter des
  défaites (3 chez le frère le 19/12). Il faut des captures du sort de soin.
- Alerte Discord sur le téléphone à chaque pause ou arrêt.

## Essai réel de la v1.5 (22/12, 3 tours B1F → B2F)

21 coffres, 16 mini-jeux : 15 réussis du 1er coup, 1 piège (réaction pas encore
réapprise sur ce PC, code du clic inchangé). F10 : message et arrêt corrects.
Un vrai écran rouge (24 % de PV) : jauge perdue en route, corrigé ensuite
(seuil 25) et testé sur les bandes de ce coffre, pas revu en jeu. En combat
rouge, « Auto » actif était pris pour éteint et recliqué : corrigé aussi.

## v1.5.1 (rapport du frère, 22/12 : 7 h 50, 103 tours)

- [x] **Cadre violet (fortitude basse) pris pour du poison** : 2 blocages,
  46 min perdues. Les vraies bulles forment une seule tache (≥ 219 px), le
  cadre des miettes (≤ 51 px) : seuil à 110. En plus, si la fenêtre du sort ne
  montre personne d'atteint, c'est une fausse alerte : case ignorée 10 min, pas
  de pause.
- [ ] Captures « ecran rouge » de l'exploration : les 3 reçues sont l'effet
  visuel de rencontre d'un combat, pas un perso bas en PV (sans conséquence).
- Vu fonctionner : « Retry » réseau 4 fois sur 4, menu de défaite, F10,
  2 résurrections du 1er coup, 246 mini-jeux sans piège.

## v1.5.3 (rapport de l'utilisateur, 29/12)

- [x] **Pause « 5 clics coffre sans mouvement »** : petit détour vers la sortie, puis
  nouvel essai coffre (3 fois avant la pause). Cause exacte non prouvée.
- [x] Messages « plus de coffre » / « route introuvable » mieux lus sur décor clair.
- [ ] À voir en jeu : l'icône coffre est-elle prise en compte pendant la marche ?

## v1.5.2 (rapport de l'utilisateur, 26/12)

- [x] **Résurrection bloquée 3 h 40** : 110 attentes d'affilée sans pause.
  Maintenant : nouvel essai si un raté ne peut pas tuer, sinon pause avec alerte.
- [x] Clic de résurrection trop tôt après un trou de capture : vitesse bornée.
- [x] Récap : un compagnon resté mort n'est compté qu'une fois.
