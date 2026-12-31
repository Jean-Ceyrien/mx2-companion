# Roadmap djay : options grisées et prochaines intégrations

Dernière mise à jour : 2026-12-12 (étapes 1 à 3 publiées dans Companion 0.9.3). Cible : djay Pro 6.0.1 (macOS), MX2 piloté par Companion (passerelle « MX2 for djay »).

## État pour reprendre (lire d'abord)

| Étape | Statut |
|---|---|
| 1. Shift + Play pré-aligné | **Publié dans 0.9.3** (PR #22). Option activable et vérifiée sur la MX2, Mac et Windows |
| 2. Pad modes visibles par djay | **Publié dans 0.9.3** (PR #22). « Mode de pad pour Stems » activable : Sampler → pads PATTERN, Loop Roll → pads FLUX LOOP. Stems, écran de djay et LEDs des pads vérifiés sur les deux platines, Mac et Windows |
| 3. Pads gérés par djay | **Publié dans 0.9.3** : page Pads (Companion ou djay), disposition Traktor et éditeur de pads. djay jouant les pads vérifié sur la MX2 (macOS, djay 6, 2026-12-04). Reste à vérifier sur la MX2 : le volume des stems de la disposition Traktor (pad Stems maintenu + LOOP MOVE) |
| 4. Pistes ultérieures | À évaluer |

Validation du 2026-12-04, Companion 0.9.2 construit depuis la branche :
- 143 tests et CI verts ;
- sur Mac : les deux options activables dans djay 6, étapes A (PATTERN / Sampler, SHIFT + PLAY) et B (FLUX LOOP / Loop Roll) sur les deux platines ;
- sous Windows (VM Parallels, MX2 branchée sur la VM) : contrôle A/B, les options restent grisées avec l'ancien mapping et deviennent actives avec le nouveau ; test sur la MX2 confirmé par l'utilisateur ;
- LEDs des pads : conformes à l'état des stems (retour utilisateur).

Rappel technique : sur `main`, les **CC** 56–59 servent au volume EQ des stems et les **notes** 56–59 à la sélection d'outil. Les types de message diffèrent, donc pas de collision.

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
| Aligner Needle Search sur les sections | needle search / bande tactile | grisé | grisé | Sans objet : la MX2 n'a pas de bande tactile |
| Démarrage instantané | platine motorisée | grisé | grisé | Hors périmètre |

Avec la passerelle arrêtée, djay ne voit que le port matériel « Traktor MX2 », associé à une configuration utilisateur **vide**, et toutes les options sont grisées. Pour tout relevé, démarrer d'abord la connexion dans Companion.

Pour ouvrir l'écran : menu MIDI › Réglages… de djay. La fenêtre ne s'ouvre pas toujours quand djay est en arrière-plan : mettre djay au premier plan, puis ⌘,.

## Étapes

### 1. Shift + Play pré-aligné : fait (sur `main`)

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

### 2. Pad modes visibles par djay, approche hybride : fait (sur `main`)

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

**Essai du 2026-12-04 (après fusion de la PR #22) : ça marche avec une classe MIDI.**

Recensement : les 92 mappings officiels qui ont une `padConfiguration` déclarent tous un `customClassName` (56 en `hardware`, 36 en `software`). Mais beaucoup de ces classes servent des contrôleurs en MIDI pur, contrairement au S2 MK3 HID. Le **Reloop Buddy** a 8 pads par platine en 2 × 4, comme la MX2.

Binaire (otool + Ghidra 12.1.4 headless) :
- `ReloopBuddyProcessor` hérite de `ARMidiPacketProcessor` et n'ajoute que `setup`, `processEvent:` et `updatePadModeForPad:channel:updatingUI:` ;
- les pads passent par `ARMidiPacketProcessor.padMappingHandler` (`ARMidiPadMappingHandler`, `ARMidiPadMappingTurntableSoftware`, `ARMidiPadMappingTurntableSet keyPathForMessage:controlMappings:`) ;
- `ARMidiPacketSender` lit la palette `padColorsActive`, `padColorsDimmed`, `padColorWhiteActive`, `padColorWhiteDimmed` et `padColorOff` dans `userInfo`.

Essais avec un port virtuel « MX2 for djay » (petit outil Swift qui envoie et journalise du MIDI), djay 6.0.1 :

| Variante | Résultat |
|---|---|
| A. `ReloopBuddy` + `padConfiguration` software sur nos pads HOTCUE (canaux 6/7, notes 0–7), sans lignes sur ces notes | djay accepte (libellés « ≫ mute / solo » sous les stems), mais les pads ne font rien |
| B. Même chose sur le brochage exact du Buddy (canaux 4/5, notes 20–27) | Les pads ne font rien. djay allume les LEDs de mode du Buddy (canal 4, notes 0, 2, 8, 9, 11, 15, 17, 18) : le `Sender` est câblé pour le Buddy |
| C. Brochage MX2 + les 8 lignes par pad du Buddy (une par mode), **sans** classe | djay ignore la `padConfiguration` et exécute la première ligne (hot cue) quel que soit le mode |
| D. C + `ReloopBuddy` | **Fonctionne.** Pad 3 en mode hot cue → saut au cue 3. Note de mode Buddy « Neural Mix » (canal 4, note 8), puis pad 1 → stem Vocals coupé. djay renvoie les couleurs des pads sur canal 6, notes 0–7 (palette de `userInfo`) et la LED du mode actif sur canal 4 |

Conditions trouvées :
1. `customClassName: ReloopBuddy` ;
2. `padConfiguration` software 2 × 4 sur les notes de pad de la MX2 ;
3. pour chaque pad, 8 lignes (hot cue, auto loop, instant FX, sampler, slicer, bounce loop, Neural Mix, looper), copiées du Buddy ;
4. **les boutons de mode doivent arriver aux notes du Buddy** (canal 4/5 : 0 hot cue, 17 auto loop, 2 instant FX, 11 sampler, 15 slicer, 9 bounce loop, 8 Neural Mix, 18 looper). Nos lignes `padMode*` (notes 16–19) changent l'écran, mais pas le mode des pads.

Travail pour l'implémenter (option « Pads gérés par djay », sans retirer le mode actuel) :
- **Mapping** : variante à part (classe, `padConfiguration`, 8 lignes par pad, palette `userInfo` choisie pour la MX2). Libérer les notes du canal 4/5 que le Buddy intercepte : nos lignes FX y occupent 0–3 et 40–47. Revoir le validateur (les lignes du Buddy utilisent `modifier1 == 0`).
- **Pont** :
  - en mode djay, les pads envoient toujours la banque 0 ;
  - HOTCUES / STEMS / PATTERN / FLUX LOOP envoient les notes de mode du Buddy ; SHIFT + mode pourrait atteindre slicer, auto loop, looper…
  - traduire la palette renvoyée (canal 6/7, notes 0–7) en RGB de la MX2, et la LED de mode (canal 4/5) vers les boutons de mode.
- **Risques à vérifier** :
  - effets de bord de `ReloopBuddySender` : `automaticallyAppliesAudioConfiguration`, `systemVolumeOverride`, LEDs Buddy en dur ;
  - comportement de `processEvent:` sur les autres notes du canal 4/5 ;
  - nom de l'appareil affiché dans djay ;
  - Windows.
- Pertes connues : Pad Memory, LEDs personnalisées par banque et Hot Cue Sync, en mode djay seulement.

**Implémenté le 2026-12-04 (branche `research/djay-software-pads`).**

Binaire désassemblé (llvm-objdump ; le décompilateur Ghidra n'a pas de binaire natif arm64 ici) :
- `ReloopBuddyProcessor.processEvent:` ne traite que les canaux 4/5. Table des modes `[0, 17, 2, 11, 15, 9, 8, 18]`, table des pads `[20…27]`. Le mode choisi devient `modifier1` (chaîne `modifier%d`).
- LED de mode : **0x5c = actif**, 0x70 = inactif, envoyée sur chaque note de mode.
- `ReloopBuddySender` : au `setup`, envoie le SysEx `F0 00 20 7F 00 F7` (identifiant Reloop, ignoré par la passerelle) ; `userDefaultOverrides` = `{DJAutoPlay: NO}` ; observe `enableUnmixerEQ`. Aucun appel de volume système vu dans `setup`. `automaticallyAppliesAudioConfiguration` renvoie YES : sans carte son Buddy, rien à appliquer (à confirmer au test).

Ce qui a été fait :
- `tools/build_djay_pads_mapping.py` : variantes « Traktor MX2 - Native RGB djay Pads » et « … Windows RGB djay Pads », construites depuis les mappings Hot Cue Sync. Les canaux 6/7 et 8/9 sont remplacés par 8 lignes par pad (`modifier1 == 0…7`) et des lignes SHIFT (supprimer le cue, arrêter le sample). La ligne FX1 en double sur la note 0 du canal 4/5 est retirée (note 41 identique). Platine 2 : `modifier2` (le Buddy garde un mode par platine) et pistes looper 5–8. SHIFT + pad : cue selon le réglage Shift + Hot Cue de djay, auto loop et stems programmés à la phrase suivante (`…Scheduled`, `…ScheduleActive`), sample arrêté, sinon action normale. Couleurs des modes encodées dans la palette hot cue (vert auto loop, magenta instant FX, orange sampler, jaune slicer, cyan bounce, violet Neural Mix, bleu looper). 497 lignes.
- Passerelle (`Router`, option `pad_engine == 'djay'`, Native et Windows) : HOTCUE = Hot Cues / SHIFT Auto Loop ; STEMS = Neural Mix / SHIFT Instant FX ; PATTERN = Sampler / SHIFT Looper ; FLUX LOOP = Bounce Loop / SHIFT Slicer (disposition revue après le test de l'utilisateur). Couleurs des pads selon le bouton : bleu (auto loop), violet/magenta, orange/jaune, vert/cyan. Chaque changement de mode envoie aussi la note d'onglet (56 cues, 57 Neural Mix, 58 FX, 59 boucles) : djay n'a pas d'onglet sampler ni looper pour un contrôleur. Les pads vont toujours sur canal 6/7 notes 0–7 (SHIFT 8/9). Le bouton mixeur FX1 passe de la note 0 à 41. Les LEDs de mode suivent le retour de djay (0x5c) ; sous Windows (pas de retour canal 4/5), elles suivent l'appui.
- LEDs natives : toutes les couleurs de pads sont décodées avec la palette hot cue.
- Companion : interrupteur « djay pad modes » (Options › Controls). Un clic enregistre l'option et ouvre aussitôt le bon mapping dans djay (anciens mappings MX2 déplacés dans « Removed mappings »). Même port « MX2 for djay » : pas de changement de MIDI. Il reste à importer dans djay puis à le relancer une fois, comme pour tout mapping.
- Tests : `test_djay_pads.py` (mapping, routage, LEDs) et un test webapp ; 151 tests verts.

### 4. Ensuite
- **Plan complet vers la compatibilité djay 6 : [PLAN-COMPATIBILITE-DJAY.md](https://github.com/Jean-Ceyrien/mx2-companion/blob/main/design/notes/PLAN-COMPATIBILITE-DJAY.md)** (phases 0 à 6, gestes MX2 proposés). Analyse détaillée : [ANALYSE-DJAY6.md](https://github.com/Jean-Ceyrien/mx2-companion/blob/main/design/notes/ANALYSE-DJAY6.md).
- Éditeur de mapping djay 6 : enregistrer un mapping depuis l'éditeur et comparer ses clés aux nôtres. La couche SHIFT native (`modifier`) pourrait simplifier la passerelle.
- Windows : les étapes 1 et 2 sont validées en VM Parallels (ARM64). Une étape 3 éventuelle serait à contrôler de la même façon, et idéalement sur un PC physique.
- Mettre à jour `evidence/djay-capabilities.json`, encore basé sur djay 5.6.9.

## Ce qui n'est pas faisable
Faire passer le MX2 pour un autre contrôleur (USBID ou `customClassName` d'un S2 MK3) ferait charger un code natif qui attend le protocole HID de ce contrôleur, pas celui du MX2. Ce n'est ni fiable ni nécessaire : les options s'activent par le contenu du mapping.
