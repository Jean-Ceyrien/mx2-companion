# Plan : compatibilité complète MX2 × djay Pro 6

Dernière mise à jour : 2026-12-14. Cible : djay Pro 6.0.2 (Mac et Windows), Companion 0.9.3.
Sources : catalogue MIDI de djay (`MidiMappingMenu.plist`, `MidiModelKeyPath.strings`), notes de version djay 6.0 → 6.0.2, S4 MK3 Bridge 0.6.0 de jtoronto, retour forum de wate (Magic Cues), analyse Codex [ANALYSE-DJAY6.md](ANALYSE-DJAY6.md).

## En une phrase

« 100 % compatible » veut dire : **tout ce que djay sait faire et qui a du sens sur une MX2 à deux platines est accessible depuis le contrôleur**. Soit sur un geste par défaut bien choisi, soit par un choix dans Companion, soit par l'éditeur de mapping (dernière phase) pour tout le reste.

## Où on en est

djay 6.0.2 propose **1 361 actions MIDI**. Les mappings de Companion en utilisent **218**. Ce chiffre est trompeur : une grande partie des actions manquantes concerne les platines 3 et 4, la vidéo, le DVS, ou ce sont des variantes numérotées d'une même fonction (cue 1 à 16, boucle 1/32 à 128…). Le tableau ci-dessous raisonne par **fonction**.

Légende : ✅ intégré · 🟡 en partie · ⬜ pas encore · ⛔ sans objet sur la MX2.

| Famille djay | État | Ce qui manque |
|---|---|---|
| Lecture, cue, sync, tempo, key lock | ✅ | Plage de tempo, pitch bend +/−, tempo fin : peu utiles avec un fader et un jog |
| Jogs (scratch, nudge, seek) | ✅ | — |
| Mixeur (gain, EQ, volume, crossfader, casque) | ✅ | Reset EQ/gain : pas de bouton poussoir sur les potards |
| Bibliothèque (parcourir, charger, préécoute) | ✅ | Charger suivant/précédent, préécoute par section, zoom de forme d'onde |
| Hot cues 1–8 | ✅ | — |
| **Hot cues 9–16 (banque B)** | ⬜ | `cuePointPageToggle` existe dans djay : bascule A/B |
| **Magic Cue Points** | 🟡 | Codé sur `experimental` (SHIFT + HOTCUES), testé en logiciel ; reste l'essai sur la MX2 |
| **Pré-déclenchement (Pre-Trigger)** | 🟡 | SHIFT + PLAY et pads djay OK ; manque cues programmés (`scheduleCuePoint`), geste « maintenir pour programmer » |
| **Pre-Align** | ⬜ | `phraseAlignCuePoint` |
| **Sections / phrases** | ⬜ | Section suivante/précédente, Phrase Sync, Phrase Nudge, aller à la 1re section |
| **Beat Jump** | 🟡 | Taille = taille de boucle, taille = phrase, jusqu'à 128 temps |
| Boucles auto | 🟡 | Boucles calées sur la phrase, boucle de section, tailles 16–128, ½ / ×2 |
| Boucles manuelles et boucles sauvegardées | 🟡 | Fin de boucle au jog codée sur `experimental` (SHIFT + appui MOVE), testée en logiciel ; restent Loop In / Loop Out séparés, 8 boucles sauvegardées |
| Loop Roll, Slicer, Sampler, Looper | ✅ | Slicer : réglages de répétition |
| Deck FX (3 slots) | 🟡 | **Favoris**, effet précédent, choix par molette |
| **Filter FX** (filtre + écho/reverb…) | ⬜ | Choix du Filter FX, on/off, **résonance** |
| **Mixer FX / Instant FX** | 🟡 | Seulement Instant FX4 ; manque le choix des effets et l'armement par platine |
| **Stem FX** (effet sur une partie du morceau) | ⬜ | `fxNRouting` vers voix / instruments / batterie |
| Neural Mix (stems) | 🟡 | Bascule EQ stems sur la MX2, Echo Out, Split, Switch |
| Modes de pads djay | 🟡 | 8 modes du Buddy ; manquent Pitch Play, Sections, Saved Loop, Cue Loop, Beat Jump… comme actions de pad |
| Pitch Play / Pitch Cue | ⬜ | 40 actions (pads de hauteur, glide) |
| Crossfader FX et transitions auto | ⬜ | Pas de bouton dédié sur la MX2 : via l'éditeur |
| Grille et BPM (tap, décaler la grille) | ⬜ | Préparation, pas pour le live : via l'éditeur |
| Vue (Phrase Meter, mode 2/4 platines, zoom) | ⬜ | Via l'éditeur |
| Enregistrement du mix | ⬜ | Pas de bouton REC : via l'éditeur |
| Annuler / rétablir | ⬜ | Via l'éditeur |
| Retours lumineux nouveaux | 🟡 | État Magic Cues, clignotement « programmé », alerte de fin réglable |
| Platines 3 et 4, sélection de platine | ⛔ | La MX2 a deux platines |
| Vidéo (crossfader, transitions) | ⛔ | Pas pertinent sur la MX2 |
| DVS (modes timecode) | ⛔ | Pas d'entrée timecode |
| Platine motorisée, bande tactile, écran | ⛔ | Absents de la MX2 |

## Les contraintes de la MX2

- **2 platines**, pas d'écran, pas de bouton REC, pas de bande tactile, pas de poussoir sur les potards.
- Par platine : 15 boutons, 3 encodeurs (BROWSE, MOVE, SIZE, chacun avec appui), 4 boutons + 4 potards FX, 4 boutons de mode, 8 pads, jog, fader de tempo.
- Gestes **libres ou faciles à libérer** (doublons actuels) : SHIFT + TT, SHIFT + JOG, SHIFT + FLUX, SHIFT + appui MOVE, SHIFT + ON de voie, SHIFT + Assign 1/2, 2e appui sur le bouton de mode actif, bouton de mode maintenu + encodeur, sélecteur FX central maintenu + ON.
- Gestes **à ne pas toucher** : les deux SHIFT ensemble (bascule Native/MIDI), SHIFT + MIC (light show), PLAY/CUE/pads (doivent réagir sans délai).
- En mode « djay pad modes », les canaux 4/5 appartiennent à la classe Reloop Buddy de djay : aucune autre action ne peut y vivre.

## Le plan

Chaque phase est livrable seule. Une nouveauté n'est annoncée « validée » qu'après un essai sur la MX2 dans djay, pas sur la seule base du mapping.

### Phase 0 — Vérifier que djay répond (1 session de test)
Beaucoup d'actions de djay 6 n'apparaissent dans **aucun** mapping officiel. Avant de coder, un mapping d'essai les envoie une par une et on note : djay réagit ? la LED reçoit un état ?
À tester : `toggleMagicCuePoints`, `cuePointPageToggle`, `skipForwardLoop` / `skipForwardSegment`, `phraseSync`, `jumpToNextSongSegment`, `filterFXSelect` (global et par platine), `toggleFilterEnabled`, `filterResonance`, `fxNSelectNextFavorite`, `toggleUnmixerEQMode`, `scheduleCuePoint1`, `phraseAlignCuePoint1`.
Résultat : la liste de ce qui est réellement faisable, consignée dans `VALIDATION.md`.

### Phase 1 — Les gestes rapides et très demandés
| Fonction | Geste MX2 proposé | Remarque |
|---|---|---|
| Magic Cues on/off | SHIFT + HOTCUES (choix ajouté aux boutons de mode, page Pads)  ; en banques Companion : SHIFT + HOTCUES d'office | **Codé le 30/12/2026.** LED du bouton = Magic actif tant que SHIFT est tenu |
| Hot cues 9–16 | HOTCUES maintenu + SIZE, ou option « 2e appui = banque B » | Couleurs Hot Cue Sync par banque |
| Beat Jump musical | Option : MOVE saute de la taille du saut / de la boucle / d'une phrase | Comme Traktor et jtoronto |
| Favoris Deck FX | SHIFT + bouton FX 2–4 parcourt les favoris (option) | Au lieu de « effet suivant » |
| EQ des stems par platine | SHIFT + Assign 1 | Avec l'option Neural Mix EQ existante |

### Phase 2 — Phrases et pré-déclenchement (le cœur de djay 6)
| Fonction | Geste MX2 proposé |
|---|---|
| Phrase Sync | SHIFT + TT (option) |
| Section suivante / précédente | SHIFT + JOG active la navigation ; MOVE tourne d'une section |
| Programmer à la phrase suivante (équivalent du REC de jtoronto) | FLUX maintenu + PLAY / pad / boucle / stem (option ; la MX2 n'a pas de REC) |
| Pre-Align | Action de pad dans l'éditeur de pads |
| Boucles calées sur la phrase | Option sur l'appui SIZE, et actions de pad |

### Phase 3 — Effets comme Traktor
| Fonction | Geste MX2 proposé |
|---|---|
| Mixer FX : FILTER / FX1–4 choisissent un Filter FX | Sélecteur central ; Amount et ON de voie inchangés |
| Choisir les 5 effets du sélecteur | Menu dans Companion (remplace l'écran du S4) |
| Résonance du filtre | SHIFT + Amount en position FILTER |
| Armer l'Instant FX par platine | SHIFT + ON de voie, LED = armé / actif |
| Stem FX (effet sur les voix seulement…) | 2e appui sur STEMS : pads 5–7 = slot, 1–4 = stems, 8 = toute la piste |
| Echo Out sur mute/solo | Sur la page Stem FX |
| Reprise des potards FX et du tempo | Extension du pickup existant |

### Phase 4 — Plus de modes de pads
Ajouter au catalogue de l'éditeur de pads : Pitch Play (+ glide), Sections 1–8 et 9–16, Saved Loops, Cue Loops, Beat Jump, Loop In/Out manuels, Pre-Align, cues programmés. Ils se placent dans n'importe lequel des 8 modes du Buddy.

### Phase 5 — Retours lumineux
Alerte de fin de piste réglable (seuil, couleur, cadence), clignotement des actions programmées, état Magic Cues, puis option OSC (temps restant, section en cours, nom du Filter FX).

### Phase 6 — Liberté totale : l'éditeur de mapping
C'est ce qui couvre tout le reste (crossfader FX, enregistrement, grille, vue, annuler…) sans imposer de choix par défaut.
1. **Garder les ajouts faits dans djay** : chaque geste libre envoie une note stable que le « MIDI Learn » de djay peut capter, et Companion conserve ces lignes quand il réinstalle le mapping au lieu de les écraser.
2. **Page « Mapping » dans Companion** : cliquer un contrôle de la MX2, choisir pour chaque couche (normal, SHIFT, bouton maintenu) une action dans le catalogue lu dans djay installé, avec recherche. La LED se branche toute seule si djay renvoie un état. Presets enregistrables et partageables (Défaut, Traktor, Phrases…).
Restent gérés par la passerelle et seulement réglables : jogs, pickup, banques, couleurs, light show, bascule Native/MIDI.

## Ordre conseillé

Phase 0 → 1 → 2 → 3 → 6.1 → 4 → 5 → 6.2. Les phases 1 à 3 couvrent ce que les DJ demandent (wate, jtoronto, nouveautés djay 6). La phase 6.1 est petite et débloque tout de suite les utilisateurs avancés.
