# MX2 for djay — control guide

Choose Native with the supplied Native RGB mapping or MIDI with the original Visual Complete mapping in Companion. Left controls operate deck A; right controls operate deck B. SHIFT means **hold only the SHIFT button on that side**. Do not press both SHIFT buttons together during a session: that switches the hardware between native and MIDI mode.

These tables describe the default assignments. Companion options can change the controls listed below. They do not imply that every secondary combination has been physically tested. Companion mappings have 451 action rows. The standalone Classic MIDI package has 293. [Validation](VALIDATION.md) separates tested behavior from remaining checks.

## Playback, jogs, and library

| Physical control | Normal action | With same-side SHIFT |
|---|---|---|
| PLAY | Play/pause | Return to start cue and pause |
| CUE | Set/return to the main cue according to playback state | Jump to beginning of track |
| SYNC | Sync tempo/beats | Toggle quantize |
| MASTER | Make this deck the tempo master | Reset tempo |
| KEY | Key lock | Match key |
| FLUX | Toggle slip | Same |
| Reverse | Censor/reverse while held | Toggle reverse |
| TT / JOG mode buttons | Select touch-scratch mode / jog mode | Same |
| Jog wheel | In TT mode, touch to scratch/hold; release resumes normal playback. Rotation without scratch touch moves/nudges the deck | Seek through the track |
| TEMPO fader | Change tempo | Same |
| BROWSE rotation | Select tracks | Move through the track being previewed |
| BROWSE press | Load selected track onto this deck | Go back in the library |
| Favorite/library queue button | Tap: focus queue. Hold and turn BROWSE: select library sources | Focus sources |
| Preparation/add-to-list button | Mark selected songs | Unmark selected songs |
| Preview button | Toggle preview | Same |
| View button | Show/hide library | Same |

## Two encoders below each jog

Rotation and pressing are separate actions. The **left encoder** is MOVE; the **right encoder** is SIZE.

| Gesture | Action |
|---|---|
| Turn left encoder | Beatjump forward/backward |
| SHIFT + turn left encoder | Move an active loop earlier/later, preserving its duration |
| Press left encoder | Loop in/out action |
| SHIFT + press left encoder | With a loop on: loop adjust with the jog, on/off. Otherwise same loop in/out action |
| Turn right encoder | Change autoloop duration |
| SHIFT + turn right encoder | Change the beatjump distance used by the left encoder |
| Press right encoder | Activate/deactivate autoloop |
| SHIFT + press right encoder | Same autoloop toggle |

**Loop adjust with the jog:** with a loop on, SHIFT + press MOVE, then turn the jog. The end of the loop follows it smoothly, without steps: forward lengthens the loop, backward shortens it, and one turn is 1.8 seconds of music. TT and JOG both light while the jog adjusts the loop, and touching it does not scratch. Press MOVE again to keep the new length; TT, JOG or ending the loop also gives the jog back.

## Four FX buttons and knobs at the top of each deck

Count from left to right. The first button/knob is a three-slot macro; the following three address FX1, FX2, and FX3.

| Control | Normal action | With SHIFT |
|---|---|---|
| Button 1 | Toggle each of the three FX slots | Toggle overall deck FX |
| Buttons 2, 3, 4 | Toggle FX1, FX2, FX3 respectively | Select next effect in the corresponding slot |
| Knob 1 | Set Wet/Dry for all three slots together | Same |
| Knobs 2, 3, 4 | Set FX1, FX2, FX3 parameter respectively | Same |

Button 1 inverts each slot's existing state. If some slots start on and others off, they remain different after the macro. Its light represents FX1 only, because a single button cannot display all three states.

## Pad banks

Pads are numbered across the top row **1–4**, then across the bottom row **5–8**. Each deck has its own bank selection. Press HOTCUES, STEMS, PATTERN, or FLUX LOOP to choose a bank.

**SHIFT + HOTCUES** turns djay 6's Magic Cue Points on or off on that deck. From another bank, it turns them on and opens the Hot Cues pads that show them. While you hold SHIFT, the HOTCUES light shows whether Magic Cues are on.

The table shows the banks Companion plays, the default. If you let djay play the pads on the **Pads** page, the pads follow djay's own pad modes instead: see [Who plays the pads](README.md#who-plays-the-pads).

| Bank | Pads 1–4 | Pads 5–8 | With SHIFT |
|---|---|---|---|
| HOTCUES | Set/jump to cues 1–4 | Set/jump to cues 5–8 | Press: pre-trigger or pre-align the cue. Hold longer: delete it (see below) |
| STEMS | Toggle mute for four separated parts | Toggle solo for the same four parts | Top row toggles solo; bottom row toggles mute |
| PATTERN | Trigger sampler slots 1–4 for this deck | Trigger sampler slots 5–8 for this deck | Stop the corresponding sample |
| FLUX LOOP | Held bounce loops: 1/32, 1/16, 1/8, 1/4 beat | Held bounce loops: 1/2, 1, 2, 4 beats | Toggle persistent autoloops of the corresponding duration |

STEMS addresses djay's four-track Neural Mix channels in order **4, 3, 2, 1** from left to right. The audible parts depend on djay's selected separation layout; use its panel to identify each part. Solo is a toggle: press again to restore the other parts. The normal EQ knobs keep their EQ functions.

PATTERN is an adaptation to djay's sampler, not a recreation of Traktor's step sequencer. A sampler slot must contain a sound. Playback follows djay's sample hold setting.

### SHIFT + a Hot Cues pad

djay decides what this gesture does, with Companion's pad banks and with djay's own pads. With **Shift + Hot Cue** on in djay (Settings → MIDI Devices → Phrase Triggers):

- **SHIFT + a short press** pre-triggers the cue, so djay jumps to it at the end of the current section, or pre-aligns it with the other deck.
- **SHIFT + a longer press** deletes the cue. Keep holding both until its pad clears, and practice on a test track.

This comes from [djay's manual](https://help.algoriddim.com/user-manual/djay-pro-windows/settings/midi-devices), which does not say what a longer press does to a Magic Cue, or what the gesture does with the setting off.

### Effects, a ninth mode with djay's pads

When djay plays the pads, you can give any mode button the **Effects** mode on the Pads page.

| Pads | Normal | With SHIFT |
|---|---|---|
| 1–4 | Echo Out, Brake, Backspin, Instant FX stay on | Same |
| 5–6, held | Vocals roll: 1/2, 1/4 beat | 1/8, 1/16 beat |
| 7–8, held | Drums roll: 1/2, 1/4 beat | 1/8, 1/16 beat |

SHIFT + a mode button can also turn djay's Magic Cues on or off instead of opening a mode.

## Mixer and channel FX

| Control | Action |
|---|---|
| GAIN, HIGH, MID, LOW | Own deck's gain and normal three-band EQ |
| Channel volume fader | Own channel's volume |
| Crossfader | Blend deck A/B |
| MAIN | Main output level |
| Headphone button | Toggle preview of that deck |
| CUE MIX / CUE VOL | Headphone main/preview blend and headphone level |
| Channel FX assignment buttons 1/2 | Toggle that deck's FX1/FX2 slots |
| MIC | Toggle microphone activation in djay. Either deck SHIFT + MIC starts the light show when enabled and leaves the mic state as it is. |

The global **FILTER / FX1 / FX2 / FX3 / FX4** selector determines what each channel's large effect knob and round FX ON button control. These round ON buttons are above the channel headphone buttons.

| Selected mode | Channel amount knob | Channel FX ON button |
|---|---|---|
| FILTER | Filter | Filter kill/active toggle |
| FX1 | FX1 Wet/Dry | Toggle FX1 |
| FX2 | FX2 Wet/Dry | Toggle FX2 |
| FX3 | FX3 Wet/Dry | Toggle FX3 |
| FX4 | Filter fallback | Instant FX4, following djay's HOLD setting |
| FX4 with Neural Mix EQ on | FX1–3 Wet/Dry together; with the deck's SHIFT, their parameters together | Turn all three effects on, or off when all are on |

**Change effect:** hold a deck's SHIFT and press the central FX1, FX2 or FX3 to load that slot's next effect on that deck. SHIFT + the channel FX ON button goes back to the previous one. With **Side light shortcuts** on, SHIFT + the central buttons control the lights instead. With pickup on, each effect waits for the knob to meet its own value.

For momentary FX4, turn **HOLD off inside djay**. Hold the round channel FX ON button to apply the effect; release it to stop. A short press then does not latch it. There is no mapped continuous instant-FX4 parameter: the amount knob deliberately retains the filter. The channel assignment buttons are a djay adaptation of Traktor's global FX-unit assignments.

## Lights

| Light | Meaning |
|---|---|
| PLAY and headphone buttons | djay's current playback/monitor selection |
| Pad-mode buttons | Selected bank on that side |
| HOTCUES pads | Blue, with state brightness; individual djay cue colors are not copied |
| STEMS pads | Four part colors, with state brightness |
| PATTERN pads | Orange, with state brightness |
| FLUX LOOP pads | Green, with state brightness |
| Channel meters | djay's deck meter feedback |
| Under-deck shell | Blue normally, green for an active loop, blinking red near track end |

Colors are choices made by this bridge. Meter segments reproduce djay's reported level; exact ballistics and clipping behavior are not claimed to match Traktor. The main clip light has no implemented clip feed. Internal native button ID 82 remains unidentified and unmapped.

### Seeing GAIN and MAIN in djay

GAIN changes the level of its own deck. djay can keep hardware gain independent of the on-screen gain knob, so a stationary on-screen knob does not by itself mean the mapping failed. Check the audible level and channel meter. Algoriddim documents this behavior: https://community.algoriddim.com/t/gain-via-midi-doesn-t-move-on-screen/34747

MAIN controls the main mix output, not a deck selected for headphone CUE preview. Open the speaker icon in djay’s top toolbar to see Main Volume. Use CUE VOL for headphone level. MAIN was physically checked from minimum to midpoint; djay’s Main Volume slider followed to about 49%.

## Companion options

| Companion option | Effect on the controller |
| --- | --- |
| Stems layout | Deck FX buttons 1–4 toggle drums, bass, melody and vocals. Their knobs set stem volume. With same-side SHIFT the buttons toggle deck FX or FX1–3 and the knobs return to FX duties. SHIFT + channel FX amount adjusts the selected FX1–3 parameter. |
| Knob and fader pickup | Reinstall and select the current Companion mapping in djay. Gain, mixer EQ, filter, line faders, MAIN, channel effects and stem controls wait until the hardware meets or crosses the djay value. |
| Crossfader pickup | With knob and fader pickup on, the crossfader waits for djay's position too. Off by default. |
| HIGH, MID, LOW stay on the EQ | Off (default): the three mixer knobs control what djay's mixer shows for that deck, the EQ or, when the deck is switched to N, Neural Mix. On: they always control the deck's EQ (djay `equalizerEQHigh/Mid/Low`). Reinstall and select the current Companion mapping. |
| Neural Mix EQ | With Stems layout on, FX knobs 1–4 control the mixer’s stem EQ. Turn Neural Mix EQ off to control the volume sliders in the Neural Mix panel. Mixer FX4 then drives FX1–3 together, see the table above. |
| SHIFT + FX knobs set dry/wet | With same-side SHIFT, knobs 2–4 set the individual FX1–3 wet/dry levels. This also applies with Stems layout enabled. |
| Club library buttons | BROWSE push switches library sources and tracks (SHIFT goes back). Preview loads the track onto its deck (SHIFT loads without instant double). VIEW toggles preview (SHIFT shows or hides the library). |
| Invert BROWSE | Reverses the direction BROWSE scrolls the library; moving through the preview is unchanged. Off by default. |
| Preview jump | What each click of SHIFT + BROWSE does in a preview. Far left: go to the next or previous song part (nothing happens if djay has no parts for the track). Then 20 s to 200 s. djay has no smaller step and no beat step here. 20 s by default. Applies right away. |
| Idle light show | In Native mode it starts after 10 minutes of inactivity (Start after: 1 minute to 1 hour) or with either deck's SHIFT + MIC. The next controller input ends it. |
| Colorful LEDs and Dimmed LEDs | In Native mode, Colorful LEDs sets fixed pad and button colors. Dimmed LEDs lowers the brightness. |
| Side-light level meter | In Native mode, the inner side lights show the deck level. The corner lights keep the loop and end-of-track indications. |
| Sync Hot Cue colors with djay | In Native mode, the Hot Cue Sync mapping uses the djay cue colors on the pads. Colorful LEDs still applies to other buttons. |

[See the Hot Cue Sync setup](HOT-CUE-SYNC.md) and the [djay to MX2 color correspondence](HOT-CUE-COLORS.md).
