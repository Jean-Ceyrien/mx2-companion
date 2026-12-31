# Phase 0 — djay 6 répond-il aux nouvelles commandes MIDI ?

Test du 14/12/2026, djay Pro 6.0.2 sur Mac, **MX2 virtuelle** (aucun matériel branché).
Niveau atteint : **testé en logiciel**. Rien ici n'est « validé sur la MX2 ».
Relu et corrigé le même jour (libellés djay vérifiés, deux tests refaits).

## Méthode

- Le port « MX2 for djay » était créé sans la MX2 physique par une option de test. Elle est retirée :
  depuis la PR #48, le transport démarre toujours sans la MX2 et l'attend.
- `source/tools/djay_probe.py` :
  - `mapping` : copie le mapping installé et ajoute les commandes à tester sur le canal MIDI 13
    (aucune entrée des mappings Mac n'y est ; ses CC 32-54 servent déjà de sorties), platine 1 ;
  - `run` : prend le verrou de passerelle, lance le port virtuel, envoie les commandes reçues
    sur une FIFO et journalise chaque retour de djay (LEDs).
- Le test envoie les messages MIDI directement à djay : il ne passe pas par la passerelle
  `mx2_bridge.py` ni par les gestes MX2 proposés.
- Vérification par capture d'écran de djay (temps restant, taille de boucle, libellés, pads)
  et par le retour LED quand la commande en a un.
- djay ne relit un mapping qu'au démarrage : il faut le redémarrer après chaque changement de mapping.

## Résultats

Légende : ✅ vu à l'écran · 💡 confirmé seulement par la LED renvoyée · 🟡 indirect · ❔ pas vérifié · ❌ pas d'effet.

| Commande djay (libellé djay) | Résultat | Preuve |
|---|---|---|
| `toggleMagicCuePoints` (Toggle Magic Cue Points) | ✅ | pads Intro/Buildup/Drop… ↔ pads vides ; LED 0/127 |
| `cuePointPageToggle` (Toggle Cue Point Range) | ✅ | « Bank A » ↔ « Bank B » ; LED |
| `cuePointPageUp` (Cue Point Range 9-16) | ✅ | passe en banque B ; pas de LED |
| `cuePointPageDown` (Cue Point Range 1-8) | ✅ | revient en banque A ; pas de LED |
| `cueOrJumpIfAlreadySetCuePoint9` (Cue 9) | ✅ | cue 9 posé en banque B ; LED 127. **Seul le cue 9 a été testé, pas 10 à 16.** |
| `deleteCuePointCuePoint9` (Delete Cue 9) | ✅ | pad 9 vidé ; LED 0 |
| `clearCuePointCuePoint9` (Cue 9 (Secondary)) | ❔ | ce n'est **pas** une suppression ; effet non observé |
| `skipForwardLoop` (Beat Jump Loop Size Forward) | ✅ | +1,37 s = 4 temps à 175 BPM (taille de boucle 4) |
| `skipBackwardLoop` | ✅ | −1,37 s |
| `skipForwardSegment` (Beat Jump Phrase Forward) | ✅ | +5,48 s = 16 temps (longueur de phrase par défaut) |
| `skipBackwardSegment` | 🟡 | envoyé juste avant « section suivante » ; la position finale est cohérente mais pas isolée |
| `jumpToNextSongSegment` / `Previous` | ✅ | saute de section en section (+16, +64 temps) et revient |
| `gotoFirstSection` | ✅ | retour au début de l'Intro |
| `turntable.filterFXSelectNext` | ✅ | FILTER → VOC sur la platine 1 seulement |
| `mixer.filterFXSelectNext` | ✅ | les deux platines changent ensemble (BAND, ECHO FX, REVERB FX, GATE FX…) |
| `filterFXSelectRotary` | ✅ | → ECHO FX |
| `toggleFilterEnabled` | 💡 | LED 0/127 |
| `toggleUnmixerEQMode` (Toggle Neural Mix - EQ) | ✅ | potards → VOCALS / HARM. / DRUMS ; LED |
| `mixer.toggleUnmixerMuteFxEnabled` (Neural Mix - Mute/Solo Echo Out) | 💡 | LED 0/127. C'est l'Echo Out des stems, **pas** un « Stem FX » |
| `autoLoop4BeatInterval` | ✅ | boucle 4 temps ; LED |
| `loopOutPointMoveRotary` | ✅ | **réglage continu de la fin de boucle**, voir ci-dessous |
| `loopInPointMoveRotary` | ✅ | le début de boucle bouge (longueur devient libre, « — ») |
| `fx1SelectNextFavorite` | ❔ | aucun changement visible ; peut-être aucun favori défini |
| `phraseSync`, `phraseNudgeRotary` | ❔ | non testés : il faut deux platines qui jouent |
| `scheduleCuePoint1` (Pre-Trigger), `phraseAlignCuePoint1` (Pre-Align), `autoLoopOnOffPhraseAligned` | ❔ | mappés mais jamais déclenchés pendant le test |
| `jumpToSongSegmentRotary` | ❔ | mappé, jamais envoyé |
| `mixer.filterResonance` | ❔ | jamais envoyé |
| `loopOutOrMoveOutPoint` + jog MIDI (méthode CDJ) | ❌ non concluant | après l'appui, 10 crans en pitch bend (CC 20), en scratch avec toucher (note 33 + CC 19), en recherche (canal 3 CC 19) : la boucle reste à 4. On ne sait pas si djay était entré en mode réglage. |

Bilan : 21 commandes confirmées (19 vues à l'écran, 2 seulement par leur LED), 1 indirecte,
9 non vérifiées, la méthode CDJ non concluante. `loopInOrMoveInPoint` est mappée mais n'a pas été testée.

## Réglage de boucle au jog (la question de départ)

`turntable.loopOutPointMoveRotary` en `rotary-64` déplace la fin de boucle **sans saut de taille
fixe**. Le pas d'un cran dépend de `rotarySensitivity` (175 BPM) :

| `rotarySensitivity` | Pas par cran | Précision de la mesure |
|---|---|---|
| 1 | à peine visible après 11 crans | qualitative |
| 20 | ≈ 0,6 temps | mesurée deux fois (allonger 10 crans, raccourcir 10 crans : 19 → 13) |
| 300 | ≈ 9 temps | estimée sur la forme d'onde |
| absent | ≈ 3 temps (environ 1 s) | mesurée (4 → 7 → 4 ; 10 crans : 4 → 199/6) |

**Mise à jour du 30/12/2026 (djay 6.0.3)** : un cran déplace la fin de boucle de 0,01 s × `rotarySensitivity`, et le
jog envoie 960 crans par tour en Native. Réglage retenu : 0,1875, soit 1,8 s par tour. Le paragraphe suivant date de la phase 0.

Le nombre de crans que le jog de la MX2 envoie par tour **n'est pas mesuré**. Le bon réglage se
choisit à la main sur le vrai contrôleur. Le Mixtour Pro (seul mapping officiel) met cette commande
sous la condition `looping1 == 1` avec `rotarySensitivity: 1`.

## Effets de bord du test (état final vérifié)

- Les deux copies du mapping « Hot Cue Sync » sont remises et identiques octet par octet à la sauvegarde.
- Le cue 9 posé sur le morceau de test est effacé (vérifié à l'écran).
- djay est fermé, comme avant le test ; aucun processus de test ne tourne.
- Le filtre de mixage des deux platines est sur **REVERB** : à remettre sur FILTER dans djay
  (menu du potard FILTER, au-dessus de HIGH).
