# Roadmap djay : options grisées et prochaines intégrations

Dernière mise à jour : 2026-12-04 (étape 2 codée). Cible : djay Pro 6.0.1 (macOS), MX2 piloté par Companion (passerelle « MX2 for djay »).

## État pour reprendre (lire d'abord)

| Étape | Statut | Où en est le code |
|---|---|---|
| 1. Shift + Play pré-aligné | **Fait** (option activable dans djay, retour utilisateur positif le 2026-12-04) | Fait dans ce worktree (`feature/sidebar-redesign`), **pas commité, pas sur `main`** |
| 2. Pad modes visibles par djay | **Option activable dans djay, vérifié** (propose Sampler et Loop Roll). Sur le MX2 : remplacement par les stems **vérifié** avec Sampler (pads PATTERN) et Loop Roll (pads FLUX LOOP). L'écran de djay **suit** les boutons de mode (cibles `selectTool1…Section`, notes 56–59) | Même worktree, pas commité (423 commandes) |
| 3. Pads gérés par djay | À faire (à décider) | — |
| 4. Pistes ultérieures | À évaluer | — |

**Report sur `main` : fait le 2026-12-04, commité sur `feature/djay-options` (PR à relire).** Les étapes 1 et 2 sont reportées sur la branche `feature/djay-options`, partie de `main` (`b6b42da`, v0.9.1). On y trouve :
- le builder et la passerelle, plus les 2 tests djay ;
- les comptes 349 → 437 (`mx2_desktop.py`, `test_desktop_runtime.py`, `README.md`, `docs/index.html`, `docs/site.js`) ;
- les sections djay de `VALIDATION.md` et cette roadmap ;
- les 5 mappings régénérés (437 commandes chacun, Windows Hot Cue Sync compris).

Un seul conflit : sur `main`, les **CC** 56–59 servent au volume EQ des stems, et les **notes** 56–59 servent à la sélection d'outil. Les types de message diffèrent, donc pas de collision ; les deux blocs sont gardés. Résultat : 141 tests OK, et aucune ligne de `main` ne disparaît (66 reçoivent une condition, 88 sont ajoutées). La branche `feature/sidebar-redesign` garde l'ancienne version non commitée : ce n'est plus lui qu'il faut livrer.

**Patch posé à la main pour l'étape 2 (2026-12-04, 14 h 21).** Le mapping installé `~/Music/djay/MIDI Mappings/Traktor MX2 - Native RGB Hot Cue Sync.djayMidiMapping` est la version 423 commandes de ce worktree. Sauvegardes durables : hors du dépôt, sur la machine de test (mapping de l'app 0.9.1, puis version 351 avec Shift + Play) ; leur emplacement est noté dans le journal de reprise local. Companion affiche « Not installed » : **ne pas cliquer sur « Install »**, sinon on revient au mapping de l'app. La connexion de Companion a été arrêtée, et la passerelle de ce worktree tourne à la place (`mx2_native_bridge.main(source, ~/Library/Application Support/MX2 for djay, [transport natif de l'app])`, même verrou `bridge.lock`). Pour revenir à la normale : arrêter ce processus, puis « Start connection » dans Companion.

**Prochaine action concrète.**
1. Test matériel de l'étape 2. **Fait le 2026-12-04, option sur Aucun : l'écran de djay ne suit pas les boutons de mode** (passerelle en PATTERN, djay affiche toujours les hot cues). Les cibles `padMode*` ne pilotent sans doute l'affichage qu'avec `padConfiguration` (étape 3). **Option sur Sampler : les pads PATTERN coupent ou isolent bien les stems selon le pad (retour utilisateur, 2026-12-04).** **Loop Roll avec les pads FLUX LOOP : vérifié aussi.** **L'écran suit maintenant le mode** : la passerelle envoie aussi les notes 56–59, reliées à `selectTool1CuePointsSection` / `selectTool1UnmixerSection` / `selectTool1LoopingSection` (déclarées dans `MidiModelMetadata.plist`, utilisées par aucun mapping officiel). Vérifié sur la platine gauche : HOTCUES → hot cues, FLUX LOOP → boucles, STEMS → Neural Mix. PATTERN avec l'option sur Sampler : **vérifié** (HOTCUES puis PATTERN → Neural Mix). À vérifier aussi : FLUX LOOP avec Loop Roll, la platine droite. Reste à faire : regarder les LEDs de ces pads quand l'option est active.
2. Si l'écran suit et que les stems marchent, envisager de donner le feedback aux lignes stems (voir étape 2).
3. Report sur `main` : **fait** dans `feature/djay-options` (voir plus haut). Reste à relire et fusionner la PR, reconstruire l'app depuis ce worktree, la réinstaller, cliquer sur « Install » dans Companion et vérifier dans djay que Shift + Play et Mode de pad pour Stems restent activables. Ensuite, arrêter la passerelle Python de l'ancien worktree et revenir à « Start connection ».

## Pourquoi djay grise les options

djay n'identifie pas le contrôleur par son nom. Il active chaque option de Réglages › Appareils MIDI selon **le contenu du mapping actif**. Les options qui dépendent du contrôleur s'appuient sur deux variables globales, citées dans les `condition` des mappings :

| Variable (binaire djay) | Option dans l'interface | Occurrences dans les mappings officiels |
|---|---|---|
| `GlobalReplaceShiftPlayWithSchedulePlayback` | **Shift + Play** (pré-déclencher à la phrase) | 582 |
| `GlobalPadModeToReplaceWithNeuralMix` | **Mode de pad pour Stems** | 17 661 |

Les autres options suivent les cibles présentes. Par exemple, « Continuer la lecture après la fin » s'active dès qu'un jog est mappé, et « Shift + Hot Cue » dès qu'une cible `clearCuePointN` (cue secondaire) l'est.

À l'origine, les mappings Companion n'avaient **aucune** `condition`, aucun `modifier`, aucune cible `padMode*` et pas de `padConfiguration`. Le validateur du builder les interdisait même (« Bridge handles modes »). La passerelle résout elle-même les banques de pads et SHIFT, et djay ne voit que des notes déjà traduites. Il affiche donc « Non pris en charge par le contrôleur connecté ».

**Pas besoin d'une classe native (`customClassName`) :** Numark Mixtrack Pro et Vestax VCI-100MK2 n'en ont pas et activent quand même Shift + Play, avec une simple ligne conditionnelle. Cela a été confirmé ensuite sur le MX2 (étape 1).

Sources lues (lecture seule) : `/Applications/djay Pro.app/Contents/Resources/` → `en.lproj/MidiConfiguration.strings` (libellés des options), `MidiModelMetadata.plist` (cibles connues), `MidiModelKeyPath.strings`, `MIDI Mappings/*.djayMidiMapping` (215 mappings officiels), et les chaînes du binaire `Contents/MacOS/djay Pro`.

## Inventaire des options MIDI (relevé dans djay 6.0.1)

Relevé du 2026-12-04, passerelle Companion en marche (Native), appareils « MX2 for djay » et « Traktor MX2 » connectés.

| Option | Ce qu'il faut dans le mapping | Avant | Après l'étape 1 | Suite |
|---|---|---|---|---|
| Shift + Play (pré-déclencher) | `turntableN.playPauseScheduled` sous `GlobalReplaceShiftPlayWithSchedulePlayback == 1` sur la note SHIFT + PLAY | grisé | **actif** | Test matériel, puis report sur `main` |
| Mode de pad pour Stems | cibles `padMode*` + paires de conditions `GlobalPadModeToReplaceWithNeuralMix` | grisé | **actif** (Aucun, Loop Roll, Sampler) après l'étape 2 | Sampler et Loop Roll vérifiés sur le MX2 |
| Ordre des Stems du contrôleur | pads Neural Mix pilotés par djay (`padMode*`) | grisé | grisé | Étape 2 ou 3 |
| Switch Tools to Match Pad Modes | cibles `padMode*` | absent de l'écran 6.0.1 | — | Étape 2 |
| Affichage du mode pad sur le matériel (6.0) | `padConfiguration` + `padMode*` | absent | — | Étape 3 |
| Shift + Hot Cue, Pre-Trigger / Pre-Align | `turntableN.clearCuePointN` | actif | actif | — |
| Continuer la lecture après la fin | jog mappé | actif | actif | — |
| Inverser Crossfader / Cutting Mode | `mixer.crossfade` | actif | actif | — |
| Pitch bend pendant la lecture | jog | actif | actif | — |
| Aligner Needle Search sur les sections | needle search / bande tactile | grisé | grisé | Le MX2 n'en a pas, piste en étape 4 |
| Démarrage instantané | platine motorisée | grisé | grisé | Hors périmètre |

Avec la passerelle arrêtée, djay ne voit que le port matériel « Traktor MX2 », associé à une configuration utilisateur **vide**, et toutes les options sont grisées. Pour tout relevé, démarrer d'abord la connexion dans Companion.

Pour ouvrir l'écran : menu MIDI › Réglages… de djay. La fenêtre ne s'ouvre pas toujours quand djay est en arrière-plan : mettre djay au premier plan, puis ⌘,.

## Étapes

### 1. Shift + Play pré-aligné : fait (à reporter sur `main`)

Changements faits dans ce worktree, à reporter tels quels sur `main` :
- `source/tools/build_djay_mapping.py`
  - Constantes `SHIFT_PLAY` et `GLOBAL_CONDITION` (regex qui n'accepte que `Global(ReplaceShiftPlayWithSchedulePlayback|PadModeToReplaceWithNeuralMix) ==/!= n`).
  - Dans `build()`, sur le canal SHIFT (`side + 2`), note 29 : `gotoBeginningAndPause` sous `== 0` (avec feedback), plus `playPauseScheduled` sous `== 1` **sans** `output`, pour que la LED PLAY n'ait qu'une source.
  - Dans `validate()` : `modifier` est toujours refusé, une `condition` n'est acceptée que si elle correspond à `GLOBAL_CONDITION`, et une adresse dupliquée est permise quand toutes ses lignes ont des conditions distinctes et un seul `output`.
  - Correctif d'une dérive antérieure à djay 6 : `target_inventory()` lit aussi le `MidiModelMetadata.plist` installé, et `canonical()` normalise `sampler.turntableN.` en `sampler.turntable.`. Sans ce correctif, la génération échoue sur `sampler.turntable1.player1.paused`, une cible que djay 6 a retirée de ses mappings officiels mais déclare toujours.
- Mappings régénérés : lancer `build_djay_mapping.py`, puis `build_djay_native_mapping.py`, `build_djay_hotcue_mapping.py` et `build_djay_windows_mapping.py`, dans cet ordre, depuis `source/tools`. Seules les 2 lignes SHIFT + PLAY changent, et 2 lignes s'ajoutent.
- Nombre de commandes 335 → 337 dans `mx2_desktop.py` (`self_check`), `test_desktop_runtime.py`, `README.md`, `source/README.md`, `distribution/docs/README.md`, `CONTROL-GUIDE.md`, `source/docs/{index.html,site.js}` et `docs/{index.html,site.js}`. Sur `main`, ce sera 349 → 351.
- Test `test_shift_play_unlocks_djay_phrase_option` dans `test_mx2_native.py` : routage SHIFT + PLAY vers le canal 2 / note 29, les deux lignes sur les mappings Mac et Windows, et refus d'une condition `modifier…`. Les 102 tests passent (`python3 -m unittest discover -p 'test_*.py'` dans `source/tools`).
- Note ajoutée en fin de `distribution/docs/VALIDATION.md`.
- La passerelle n'a pas changé : SHIFT + PLAY arrivait déjà sur le canal SHIFT, note 29.

### 2. Pad modes visibles par djay, approche hybride : option activable vérifiée, test matériel à faire

Fait dans ce worktree (pas commité) :
- `source/tools/mx2_bridge.py`, `Router.input()` : un appui sur HOTCUES / STEMS / PATTERN / FLUX LOOP envoie en plus à djay une note on puis off sur le canal du deck, notes 16 à 19. La passerelle garde ses banques et leurs LEDs.
- `source/tools/build_djay_mapping.py` : constantes `PAD_STEMS`, `PAD_MODES`, `STEMS_REPLACES`. Notes 16–19 → `padModeHotCue`, `padModeUnmixer`, `padModeSampler` (`!= 13`) / `padModeUnmixer` (`== 13`), `padModeBounceLoop` (`!= 8`) / `padModeUnmixer` (`== 8`), sans feedback. Les pads PATTERN (notes 32–39) et FLUX LOOP (48–55), normaux et SHIFT, ont la même paire : sous `== 13` ou `== 8`, ils envoient les actions de la banque STEMS. Leur LED garde le feedback de la banque remplacée (un seul `output` par adresse, règle du validateur).
- Affichage : la passerelle envoie aussi la note 40 + n (56–59). Constante `TOOLS` du builder : HOTCUES → `selectTool1CuePointsSection`, STEMS → `selectTool1UnmixerSection`, PATTERN → `selectTool1UnmixerSection` seulement sous `== 13`, FLUX LOOP → `selectTool1LoopingSection` (`!= 8`) / `selectTool1UnmixerSection` (`== 8`). +10 lignes (423).
- Valeurs relevées dans les 215 mappings officiels : 5 Slicer, 7 Auto Loop, 8 Bounce Loop, 9 Saved Loop, 10 Beat Jump, 11 Instant FX, 13 Sampler, 19 Manual Loop. Le MX2 n'a que Sampler (PATTERN) et Bounce Loop (FLUX LOOP) parmi elles.
- Mappings régénérés (337 → 413 commandes), comptes mis à jour aux mêmes endroits qu'à l'étape 1, test `test_pad_mode_buttons_unlock_djay_stems_pad_option`. Les 103 tests passent.
- Relevé dans djay fait le 2026-12-04 : l'option s'active sans `padConfiguration` ni classe native et propose Aucun / Loop Roll / Sampler. « Ordre des Stems du contrôleur » reste grisé (relève sans doute de l'étape 3). Test matériel à faire. Si l'option s'active et que djay affiche Neural Mix, envisager de donner le feedback aux lignes stems (règle d'un seul `output` à assouplir, le FLX4 en met sur les deux lignes).

Description d'origine :
La passerelle garde ses banques, et envoie en plus une note dédiée à chaque appui sur HOTCUES / STEMS / PATTERN / FLUX LOOP. Le mapping relie ces notes à `padModeHotCue`, `padModeUnmixer`, `padModeSampler` et `padModeBounceLoop`, avec les paires `GlobalPadModeToReplaceWithNeuralMix == n` / `!= n` déjà employées par le FLX4 et le S2 MK3. La regex `GLOBAL_CONDITION` les accepte déjà. Résultat attendu : « Mode de pad pour Stems » et « Ordre des Stems » deviennent disponibles, et l'écran de djay suit le mode choisi sur le MX2.
Pour vérifier, faire un relevé de Réglages › Appareils MIDI avant et après, comme pour l'étape 1.
Risque : djay reçoit les pads sur des notes fixes et non par une page de pads, et il se peut qu'il ne propose pas les modes sans `padConfiguration`. Tester une seule note de mode avant de tout câbler.

### 3. Pads gérés par djay (gros, change l'architecture)
Le mapping officiel du S2 MK3 utilise `padConfiguration` avec `layeringMechanism: software` : 8 notes par deck (`repeatCount: 8`), et c'est djay qui interprète les pads selon son mode. Pour le MX2, la passerelle enverrait les pads bruts et les boutons de mode.
- Gains : les ~20 modes de djay (Slicer, Beat Jump, Loop Roll, Pitch Play, Cue Loop, Song Structure…), les couleurs de pad données par djay, l'affichage du mode (6.0) et l'ordre des stems.
- Pertes : Companion ne maîtrise plus les banques (LEDs par banque, Pad Memory, Hot Cue Sync).
- Proposer une option « Pads gérés par djay » sans retirer le mode actuel.
- **Testé le 2026-12-04 : non.** But : l'onglet ▦ « pads du contrôleur » (capture d'un DDJ-FLX4 : quatre onglets ↷ ⟲ FX ▦, avec « Neural Mix Drums… Solo » sur les pads). Le binaire le masque sans « hardware pad device » (`hideNodeWithoutSelectableHardwarePadDevice`, `selectTool1HardwarePadSectionOrToggle`). Essai : `padConfiguration` en `layeringMechanism: hardware` calqué sur le FLX4 (4 pages, activation note 16 + banque sur le canal de la platine, pads canal 6 à la note banque × 16, `activationMidiChannelOffset` et `padMidiChannelOffset` à 1). djay a chargé le mapping, mais l'onglet n'est pas apparu (piste chargée, HOTCUES puis PATTERN pressés), et le menu de l'onglet Neural Mix ne propose que FX manuels / Instant FX / Pad FX / Neural Mix. Conclusion : il faut une classe native (`customClassName`), ce qui n'est pas faisable (voir en bas). Essai retiré du builder. Reste possible : `layeringMechanism: software` (pas essayé), mais lui aussi n'existe qu'avec une classe native dans les mappings officiels.

### 4. Ensuite
- Éditeur de mapping djay 6 : enregistrer un mapping depuis l'éditeur et comparer ses clés aux nôtres. La couche SHIFT native (`modifier`) pourrait simplifier la passerelle.
- Needle Search par sections : chercher la cible utilisée par la bande tactile dans les mappings officiels, et voir si SHIFT + un encodeur pourrait la piloter. Peu prioritaire.
- Windows : les étapes 1 à 3 s'appliquent au mapping Windows RGB, généré automatiquement, mais doivent être contrôlées sur une vraie machine Windows.
- Mettre à jour `evidence/djay-capabilities.json`, encore basé sur djay 5.6.9.

## Ce qui n'est pas faisable
Faire passer le MX2 pour un autre contrôleur (USBID ou `customClassName` d'un S2 MK3) ferait charger un code natif qui attend le protocole HID de ce contrôleur, pas celui du MX2. Ce n'est ni fiable ni nécessaire : les options s'activent par le contenu du mapping.
