# Validation and limitations

This document records the scope of the integration, rather than a claim that every machine or combination is supported.

## Hardware-tested development setup

- macOS, with a Native Instruments Traktor MX2 connected by USB.
- djay Pro 5.6.9.
- Native HID bridge, virtual MIDI endpoint `MX2 for djay`, mapping `Traktor MX2 - Native RGB`.
- 293 control action rows preserved from the calibrated mapping, two jog-nudge rows (untouched jog turns), plus two deck-meter and two end-warning outputs.
- The visual calibration recorded 116 distinct controls, with no duplicate physical MIDI addresses.

The following checks were confirmed by the operator on both decks unless a narrower scope is stated:

| Family | Confirmed behavior |
|---|---|
| Transport | PLAY/CUE operate their own deck; SYNC works with roles reversed |
| Jogs | Touch, rotate, release, direction/speed and SHIFT seek; native input check confirmed operation |
| Mixer | Own-channel volume, normal EQ, crossfader; gain audibly changes the correct track |
| Tempo | Both faders change the owning BPM progressively and return to original tempo at center |
| Library | BROWSE selection and press-to-load on the owning paused deck |
| Headphones | Manual A-only/B-only preview and corresponding lights; main channels 1–2 and preview 3–4 |
| HOTCUES | All eight pads create/return to cues; SHIFT clear tested with one disposable cue per deck |
| STEMS | All eight mute/solo pads; second press restores the part or full mix |
| PATTERN | All eight occupied sample slots; SHIFT stop tested with one sample per deck |
| FLUX LOOP | All eight held durations release correctly; SHIFT persistent one-beat loop tested on pad 6 |
| Deck FX | Slot buttons/parameters for FX1–FX3 and SHIFT next-effect selection |
| Mixer FX | FILTER, FX1–FX3 enable/Wet-Dry routing independently on each channel |
| FX4 | Operator found that djay HOLD must be off for apply-while-held/release-to-stop behavior |
| Loop encoders | SIZE/autoloop behavior; isolated SHIFT + left encoder tests confirm moving a loop without changing duration on A and B; SHIFT + right rotation changes beatjump interval |
| RGB/feedback | Playback/headphone/mode states, mode-colored pads, moving meters, green loop shell, red end warning and return to blue independently on both sides |
| USB reconnect | Controls/lights recover while bridge and djay remain open; some knobs need repositioning |
| djay restart | Controls, jogs, and lights recover without reselecting mapping while bridge remains open |

The original development suite had 38 passing software checks for mapping contracts, decoding, routing, releases, feedback, and transport behavior. This historical count is not the current release test count; use the release build report for new packaging and platform checks. Automated tests cannot replace controller, audio, or app routing checks.

## MIDI mode in Companion 0.5.0

The previously validated CoreMIDI bridge and 295-row Visual Complete mapping are selectable in the Mac app. The packaged MIDI transport self-test and bridge lifecycle have automated checks. Physical controller and djay routing in this new packaged version still need a manual recheck; the historical MIDI mapping validation does not prove the packaged app on every Mac. Native mode remains available.

## Jog nudge route (0.6.0)

In TT mode, jog turns without a scratch touch, and every turn in JOG mode, now go to CC 20 → `pitchBendMove` instead of `scratchingMove`. This avoids djay freezing when switching from scratch to jog (fix proposed by cslacks in GitHub issue 3). Turns while the jog is touched still scratch, and SHIFT turns still seek. Automated routing tests cover this. Checked on hardware on 2026-12-02 in Native mode, using the Native RGB mapping (295 rows) and djay Pro on macOS. On both decks: untouched turns nudge, touched TT turns scratch and release back to playback, no freeze when turning right after a scratch, JOG mode nudges, and SHIFT + jog seeks. MIDI mode uses the same router but was not rechecked on hardware.

## Run in background

Verified on macOS on 2026-12-03 with the development sources, a physical MX2 in Native mode and the packaged Swift transport. With the option off, closing the window stopped the bridge. With the option on, the menu bar icon appeared and the same bridge PID stayed ready while the window was hidden. The icon menu and Dock reopened the window. Quitting from the icon or through the macOS app quit action stopped the bridge with exit code 0. No djay playback or mapped control was tested during this check. The Windows notification-area behavior still needs a Windows test.

## Pickup, Neural Mix EQ and Native extras

**Knob and fader pickup** uses the first reported djay value for gain, mixer EQ, filter, line volume, channel FX and the deck stem controls. Moving within three MIDI steps or crossing that position releases the control. A feedback change of at least six steps that does not match a recent outgoing value re-arms pickup. Changing Channel FX mode or the Stems layout also re-arms the affected controls. Both decks reported initial gain, filter and line volume through djay Pro 6.0.1 in the Mac virtual-endpoint test. An isolated mapping also reported mouse changes to deck A gain, filter and line volume. Automated tests cover gating and Windows feedback translation. A complete physical sweep in a djay session and the Windows runtime remain unverified.

**Neural Mix EQ** is optional within Stems layout. The eight extra mapping rows bring the count to 343. In this layout, FX4 parks the Amount knob and the channel FX ON button turns off the active slot effects known from djay feedback. Routes and feedback addresses are covered by automated tests. The audio effect still needs a loaded-track check.

The Native LED editor can edit colors for each pad bank and the SHIFT layer. Existing presets still apply across all pad banks. Pad Memory starts from Bonus with a three-second countdown, runs on the controller and exits from the app or via SHIFT. Its per-session best is shown by the bridge and completed scores are kept in the local leaderboard. The real Mac Native bridge entered and exited the game from the app, and the editor saved a SHIFT/Stems override without replacing the base color. Game inputs, LED priority and return to deck control are covered by automated tests.

Pad Memory offers Deck A, both decks, Decks + transport + FX, the full board of 72 buttons, and Endless progression. Five difficulties set the flash speed, starting length, time per answer and points. Start in Bonus or arm the game and press either PLAY button. After a round ends, PLAY can start another round and either SHIFT restores djay controls. Four synthesized sound profiles and mute use the computer’s audio output. Scores are saved locally by mode and can be sorted, renamed, removed individually or cleared by mode. The full flow was checked in a simulated HID transport against the Native bridge, including score storage, LED output and the return to djay MIDI routing. The Bonus UI and sound events were checked separately with a simulated desktop API.

During the interactive light show, the pads and deck FX buttons select patterns, left/right CUE steps through them, and the loop knobs change speed and palette. Speed and palette are remembered when the bridge restarts. Added gestures are covered by software tests. The jog trails can reset on a pattern change, after two seconds without jog input, on both events or on neither. Each jog trail can keep its own color, chosen in the app or by turning that deck's BROWSE encoder during the interactive show; the bridge saves it and the app follows. Cycle keeps the color following the jog and the palette knob. The optional live label reports the pattern being rendered, including a pattern selected from the controller or by shuffle. The app reflects the effective side meter state after SHIFT + mixer FX4. Choosing the meter explicitly in the app replaces the shortcut override. SHIFT + mixer FX1/2/3 select Off, Dim and Normal for the steady side lights. The enabled meter and loop/end warnings remain visible.

## LED brightness option (0.7.0)

Companion has an Options tab. Dimmed LEDs (Native mode only) is a switch: off keeps the normal brightness (default, unchanged); on lowers lit LEDs by one hardware level for dark rooms. Idle pads keep their dim assignment color. The bridge reads `options.json` from the app state folder and applies a change on the next light frame, without a restart. The idea of dimmer club lighting comes from cslacks in GitHub issue 3.

Checked on hardware on 2026-12-02 in Native mode: Low is visibly dimmer. A third, brighter level was tried and looked identical to Normal, so it is not offered.

When Dimmed is on, a lit pad and an idle pad have the same brightness, so idle (empty) pads switch to a neutral white while set pads keep their color.

Colorful LEDs (Native mode only, scheme by cslacks) gives each hot cue pad its own color (red, orange-red, blue, amber, green, magenta, cyan, violet; dim when empty, bright when set) and colors the FX, FLUX, REVERSE, MASTER and browse buttons. SHIFT shows the hardware mode, white in Native and blue in MIDI, and ignores the host LED report (checked on hardware on 2026-12-03: every index of report 0x80 set to red left SHIFT white), so the LED editor does not offer it.

LED color scheme (Native mode, added 2026-12-03, not yet checked on hardware) replaces the Colorful LEDs switch with Classic, Colorful or Traktor. Traktor uses the colors of Traktor Pro 4's MX2 mapping (`qml/CSI/MX2`, `Common/ChannelFX`): SYNC, MASTER, KEY LOCK, TT, JOG, pad modes and headphone CUE blue; FLUX and REVERSE red; deck FX buttons, FX assign arrows and FILTER light orange; mixer FX1 red, FX2 green, FX3 blue, FX4 yellow; each channel FX ON button in the selected FX's color. PLAY and MIC have no color in Traktor's QML and use blue, as on the controller under Traktor. In every scheme, unlit function buttons now glow dimly in their color, as under Traktor (whose `dimmedBrightness` is 0, the MX2's dim state); with Dimmed LEDs they stay dark, because dimmed lit and dim look alike. Other pad banks keep their classic colors. Colorful LEDs uses fixed hot cue colors. The optional Hot Cue Sync setting takes priority on pads with incoming cue colors.

Checked on hardware on 2026-12-02 in Native mode: Colorful, Dimmed with neutral idle pads, and both together.

Level meter under the jogs (Native mode only, idea by cslacks): the four middle jog-ring LEDs show the deck level from djay's deck meter (blue, green, yellow, red, low to high; off when silent). The two corner LEDs keep the loop (green) and blinking end-of-track (red) warnings, blue otherwise. Off by default. The contributed version also lit the master clip LED from a deck level; that is not included, because the bridge does not invent a master clip.

Checked on hardware on 2026-12-02 in Native mode: the meter follows the level in the right direction, and corner warnings still show.

## Stems layout option (0.7.0)

Stems layout (idea by cslacks) is a live switch handled by the bridge, like the light options. The standard mappings gained 16 rows (311 each): on each deck channel, notes 48–51 → `unmixerFourTrackChannel4…1Active` (lit while active) and CCs 48–51 → `unmixerFourTrackChannel4…1Volume`, so left to right matches djay's on-screen order (drums, bass, melody, vocals). The `…VolumeEQ` target did not move djay's stem slider, so the plain volume target is used. With the option on, the bridge sends FX buttons 1–4 and FX knobs 1–4 to those rows and lights the buttons from stem state; with SHIFT held, button 1 turns the deck's FX on and off, buttons 2–4 toggle FX 1–3, and the knobs keep wet/dry and FX 1–3 parameters. Only "select next FX" is unavailable in this layout. With the option off, the FX unit is unchanged. The contributed version moved FX to the mixer FX section; this version keeps them on SHIFT.

Checked on hardware on 2026-12-02 in Native mode with an earlier build that used a separate Stems mapping with the same targets: leftmost button toggles drums, and the knobs move djay's stem sliders. The live switch is covered by automated routing tests and was checked on hardware the same day in Native mode with the 311-row Native RGB mapping: switching the option while the bridge runs swaps the FX unit between FX and stems without restarting djay. MIDI mode was not rechecked on hardware.

## Remove djay mappings

Connection → Remove djay mappings (two clicks within 4 seconds) moves every `Traktor MX2 - *.djayMidiMapping` file whose endpoint is MX2 for djay out of djay's MIDI Mappings folder into `Removed mappings/<date time>/` in the app state folder. Nothing is deleted; other mappings are left alone. djay needs a quit and reopen afterwards. Covered by an automated test.

## Known limits

- Windows (Windows 11 25H2, ARM64 Parallels VM): reconnecting the MX2 while Companion's MX2 for djay port exists stops the built-in Windows MIDI service (preview) until Windows restarts. The MX2's MIDI name becomes unreadable, and no port can be created or removed. Companion then asks for a restart. Unplugging or replugging without Companion running is not affected. Not yet checked on a physical PC.
- Windows was checked with one physical MX2 on Windows 11 25H2 (ARM64) in Parallels Desktop, not yet on a physical Windows PC. See [Windows 0.9.1](#windows-091).
- A single macOS test setup does not establish compatibility with every Mac architecture, OS version, or newer djay release. Inspect the build's architecture and deployment target.
- Some secondary actions and SHIFT variants remain implemented but not individually exercised: library shortcuts, loop in/out, key/master/quantize/slip/reverse variants, all-FX macros, channel FX assignment buttons, microphone, and all eight shifted-pad variants.
- Gain was audibly confirmed on its own deck. djay documents that hardware and on-screen gain can be independent; a stationary on-screen knob alone is not a mapping failure.
- Individual cue colors require the optional Native [Hot Cue Sync mapping](HOT-CUE-SYNC.md). The MX2 approximates some shades with its hardware palette.
- The bridge uses 7-bit MIDI control values after decoding HID; it does not preserve full native analog resolution through djay.
- Soft takeover is opt-in. The updated Companion mappings provide the feedback for supported absolute controls. Older and custom mappings can fall back to the default djay positions.
- PATTERN is djay sampler playback, not Traktor's step sequencer. FX4 amount is a filter fallback, not a continuous instant-effect parameter.
- The main clip light has no validated feedback source. Internal button 82 is unidentified and unmapped.
- djay features depend on the user's installed version and available functionality. Audio routing and microphone input settings are configured in djay, not by the mapping.

## Windows release gate

Before calling a Windows build supported, test and record:

1. Installation/launch on a clean Windows machine, including the required MIDI and audio drivers.
2. Native HID access to the correct MX2 interface without changing or replacing its audio/MIDI driver.
3. Start Companion and verify that the bundled Windows MIDI helper creates one loopback pair with `MX2 for djay` visible in djay and `MX2 Companion` used by the bridge. Confirm djay sends feedback through that pair and that Stop removes both endpoints. The Windows-specific mapping reserves channels 10–14 (zero-based) for feedback, separate from input channels 0–9 and 15; confirm that the transport ignores echoed input messages and no feedback retriggers controls.
4. Mapping import and selection, and prevention of duplicate input from the raw MX2 endpoint.
5. Bilateral PLAY/CUE, jog touch/release and speed/direction, analog endpoints, SHIFT independence, held-pad release, all pad banks, effects, and audio preview.
6. Meter and end-warning feedback, RGB bank colors, loop lights, and no MIDI feedback loop.
7. Stop the connection before unplugging the MX2. Reconnect it, restart the connection, and check djay restart and a second Companion launch. Record recovery and any stuck notes or duplicated ports. Reconnecting with the port active has broken Windows MIDI in the Parallels test VM and required a Windows restart.

## Windows 0.9.1

Checked on 2026-12-04 with a physical MX2 connected to Windows 11 25H2 (ARM64) in Parallels Desktop, djay Pro for Windows and the published installer:

- Installation and update over an earlier build, launch, and the notification-area icon menu.
- Native HID input, the MX2 for djay port created by Companion, mapping install, controls on both decks and RGB feedback from djay. The bridge status showed 719 input messages, 423 feedback messages and no unmapped input.
- The crossfader followed the jogs only when the MX2 for djay port appeared while djay was already open. Restarting djay fixed it; Companion now warns when the connection starts with djay open.

Not yet checked: a physical Windows PC, an x64 processor, and the audio routing of the MX2's Windows driver.

## Companion 0.9.3

Built by the GitHub Actions Release workflow from one commit, with hash-checked dependencies and a build provenance attestation for every download.

- macOS, with an MX2 and djay 6 on 2026-12-04: djay playing the pads with its own pad modes, and djay's Shift + Play and Pad mode for Stems settings, pad LEDs included.
- Windows 11 25H2 (ARM64) in Parallels Desktop, without a controller, on 2026-12-12: update from the earlier build through the installer, the built-in MIDI port self-test and two port open/close cycles, every page of the app, and the 167 unit tests (Node.js present, so none skipped). The Pads page showed a sideways scroll bar on Windows; fixed before release.
- macOS update feed: the signed `appcast.xml` matches the published Sparkle archive (EdDSA signature, length and release notes), and the published app reads that feed with the production key.

Not yet checked: the Traktor layout's stem volume (hold a Stems pad and turn LOOP MOVE) with a controller, the new pages on a physical Windows PC, and a Mac update installed by Companion itself, which needs the next release.

## Companion 0.9.5

Mac updates, checked on macOS 27.3.1 on 2026-12-31 with the real Sparkle 2.10.1 and separate test copies of this code (0.9.5-preview to 0.9.6-preview), a local signed feed and the controller monitor turned off: the background download goes from downloading to ready; the install action, once the update is ready, opens the Sparkle window; a click during the download is kept and opens that window at the end; Install and Relaunch reopens the app in the new version; quitting installs the new version.

Checked with simulated updates only: the message after a failed download, and the one shown while the connection runs. The controller, the djay mapping and the pads are unchanged, so no new MX2 check was made. Nothing new was checked on Windows.

## Companion 0.9.4

With an MX2 in Native mode, macOS and djay Pro 6.0.3, on 2026-12-30: Magic Cues on SHIFT + mode button with djay's pads, loop resizing with the jog, moving through a preview with SHIFT + BROWSE (in seconds), and library sources on FAV held + BROWSE.

Tested in software only: the Effects pad mode, the corrected mixer FX4 + ON, previous effect, Invert BROWSE, back in the library, preview jump by song part, and djay's INSTANT / MANUAL tabs. Nothing new in 0.9.4 has been checked on Windows or in MIDI mode. Details are in the 0.9.4 sections below.

## Recheck a shared release

On a recipient's machine, start with paused tracks and a moderate volume. Check PLAY/CUE on A/B, scratch touch/release, headphone preview, and one held loop per deck before a longer session. Check reconnect and restart recovery. Report the app version, operating system, djay version, selected mapping and port names, plus the exact control/gesture and observed result. Share diagnostics only after reviewing them; personal session logs are not part of the distribution archive.

## Version0.2 desktop interface and passive monitor

The integrated MX2 Companion window, new icon, guided setup and offline 116-control atlas have been observed on the development Mac. Native mode is confirmed inside the app while the bridge is stopped. A real CoreMIDI inventory test showed zero extra virtual sources with the passive observer alone, one source with the bridge running alongside it, and zero sources after shutdown. The integrated Start action reached ready/native state with djay feedback and zero decoder errors.

The full development suite passes 78 checks, and the curated source suite passes 60. MIDI mode was observed in the app after the physical mode toggle, and the user confirmed Native mode after switching back. Monitoring remained active while the bridge was stopped. Windows remains unverified.

## Companion 0.3 regression checks

The new compact desktop window was opened on the development Mac. The native bridge reached ready state with feedback and zero decoder errors. Clicking Mapping installed returned an already-installed message without opening djay or importing another copy. Status continued refreshing after that action. The full development suite passes 78 tests; the curated source suite passes 60.

A user reported crossfader movement during touched jog rotation after mapping import. A passive CoreMIDI capture observed 941 virtual jog CC messages and no crossfader CC messages during the gesture. Crossfader Cutting Mode was confirmed disabled in persisted djay preferences, and a new mapping identity with identical bindings did not resolve the report. The user confirmed the central crossfader was affected. After quitting and reopening djay with Companion kept running, the user confirmed that the crossfader remained stable during touched jog rotation. Restarting djay cleared the observed issue; the exact internal cause is not established. First-import guidance now includes that restart.

## GAIN and MAIN follow-up, 18 October 2026

The physical MAIN knob was swept from minimum to midpoint. Native ADC values 3–1999 decoded to virtual channel 16 CC 32 values 0–62. The Main Volume slider in djay 5.6.9 reached 0.488188982 (62/127), confirming that the physical control reaches the software master. The user subsequently reported that everything was fine; the exact listening output was not specified. Headphone CUE preview is a separate route.

## SHIFT + FX knobs option (0.7.0)

Option "SHIFT + FX knobs set dry/wet" (off by default). The mappings gained 6 rows (317 each): on each deck's SHIFT channel, CCs 49–51 → `fx1…3WetDryValue`. With the option on, the bridge sends SHIFT + FX knobs 2–4 there, so each effect's dry/wet can be set on its own. Without SHIFT, knobs 2–4 still set FX 1–3 parameters (the effect slider), and knob 1 sets the dry/wet of all three. Off: SHIFT leaves the knobs unchanged. Works in both layouts and applies live. Covered by automated routing tests and checked on hardware on 2026-12-02 in Native mode: SHIFT + knobs 2–4 move each effect's dry/wet.

Stems layout, mixer: the mappings gained 6 more rows (323 each): on each strip channel, CCs 49–51 → `fx1…3ParameterValue`. In Stems mode, with the channel FX mode set to FX1–FX3, SHIFT + CHANNEL FX AMOUNT moves that effect's slider instead of its dry/wet, since the deck knobs then set stem volumes. FILTER and FX4 modes, and the standard layout, are unchanged. Covered by automated routing tests and checked on hardware on 2026-12-02 in Native mode.

## Club library buttons option (0.7.0)

Option "Club library buttons" (idea by cslacks, off by default). The mappings gained 12 rows (335 each): on each deck channel, normal and SHIFT, notes 52–54. With the option on, the bridge sends the library knob push to `musicLibrary.toggleLibrarySource`, the ▶ (preview) button to `musicLibrary.loadN` (SHIFT: `loadNNoInstantDouble`), and VIEW to `musicLibrary.togglePreview` (SHIFT: `toggleLibraryVisible`). Off: buttons unchanged. Applies live. Covered by automated routing tests and checked on hardware on 2026-12-02 in Native mode.

## Idle light show option (0.7.0)

Option "Idle light show" (Native mode only, idea by cslacks, off by default). After 10 minutes without a press or a knob move (option "Start after": 1, 2, 5, 10, 15 or 30 minutes, or 1 hour; added 2026-12-03, not yet checked on hardware), or with SHIFT + MIC (which then doesn't toggle the mic in djay), the LEDs play the mode chosen in Options: one of the 16 animations from the contributed version, a 17th (Plasma prism: drifting four-wave plasma with shimmer, a white Lissajous comet with an opposite-hue halo, counter-spinning jog rings), an 18th (Standby woosh: dim drifting blue/cyan/purple/magenta buttons, a slow eased wave along the side lights of both ends, breathing meters) and a 19th (K2000, formerly Red scanner: a red bar sweeping back and forth along the 12 side lights as one strip, down the left end and up the right one, echoed on the pads, with a fading trail), a 20th (Red scanner: a thin white-hot laser line sweeping the whole deck with a short red trail, each end flaring white then red as the beam reaches it) and a 21st (Main stage: a 124 BPM club cycle, a blue groove with pads chasing the beat and meters pumping, an 8-beat build that fills inward in cyan and strobes, then a white drop) (`tools/mx2_light_show.py`, on the LED positions measured on the controller photo), or Shuffle, which changes mode every 8 seconds (default). Brightness follows the Dimmed option. Any press or knob move ends it and is still sent to djay, unlike the contributed version, where the first press was swallowed; releases don't end it. Modes are picked in Companion; the contributed version's live controls on the pads and knobs (mode, speed, smoothness, palette) are not included. Checked on hardware on 2026-12-02 in Native mode with the single-animation version: SHIFT + MIC starts it; the 16 modes then checked the same day. Every mode is covered by automated tests (each lights, animates and differs); Plasma prism checked on hardware the same day; Standby woosh checked on hardware the same day; Red scanner checked on hardware the same day. On 2026-12-03 the modes moved from a rough position map to the measured positions, and Rainbow sweep, Shockwave, V comet, Color bounce, Galaxy vortex, Heartbeat, Aurora, Kaleidoscope, Ocean tide, Starfield and Standby woosh were redrawn (one head, a bright then dim trail, one color at a time); K2000 lights exactly what the old Red scanner lit; the new Red scanner and Main stage were added. Not yet checked on hardware. On 2026-12-04 a 22nd mode was added, Jog ripple (cslacks' mode 19 in the issue 18 bundle): a cyan disc swells from the left jog and a magenta one from the right, twinkling where they overlap. With interactive lights, turning a jog grows its disc (0.004 per tick, up to 2.0, shrinking by 0.9 per second) and the jog trails stay off; when neither jog is moving, the discs swell and shrink by themselves. It is in Shuffle and reachable with CUE (left back, right forward) or the app's arrows, not on a pad. Not yet checked on hardware. A 23rd, Quantum collider (cslacks' Right CUE pattern): a cyan and a magenta beam race in from both ends, accelerating, and collide at the mixer in a white shockwave ring trailed by spinning cyan and magenta sectors. Not yet checked on hardware.

## Redesigned window (0.8.0)

One screen replaces the four pages: a status card naming the next step, one Start / Stop connection button, the mapping row (Install, plus a menu to open djay or remove mappings after a confirmation) and a three-step checklist. Options open as a side sheet, Help and Controls as dialogs. The light show mode is picked in a dialog with a live preview of each mode on the controller photo; `distribution/ui/light-show.js` ports `tools/mx2_light_show.py` and `tools/test_light_show_port.py` compares both frame by frame. LEDs 74–85, named jog strips in earlier notes, are the side lights along the left and right edges of each deck. The control reference shows the assignments of the active options (Stems layout, SHIFT + FX knobs dry/wet, Club library buttons, SHIFT + MIC). No bridge, LED or mapping change. Checked in the built Mac app on 2026-12-02 with the MX2 connected in Native mode: status card, Options sheet, light show dialog and Controls with options. Not checked: the light theme, Start / Stop from the new button, Windows.

## Hot Cue color sync (0.8.1)

Hot Cue color sync was confirmed on the MX2 with djay Pro 6.0.1 on macOS and the Companion 0.8.1 test build. The stable release uses the same LED translation. This check covers the color-sync feature. Earlier sections record the djay Pro versions and scope of their own hardware tests.

On-screen LED colors (2026-12-03): the LED colors page and the light show preview draw each MX2 color number with the RGB of Native Instruments' own LED palette, read from Traktor Pro 4 (`qml/Screens/Defines/Colors.qml`), and use its names (Dark orange, Light orange, Warm yellow, Violet, Purple). The MX2 uses the same numbers. This matches the earlier hardware notes (2 orange, 3 a lighter, yellower orange, 13 pinker than djay's blue-violet). Each color side by side with the hardware has not been checked yet.

## djay "Shift + Play" option (released in 0.9.3)

Ported onto `main` (branch `feature/djay-options`) on 2026-12-04. Row counts in these djay sections were measured on the older `feature/sidebar-redesign` base (335 rows). On `main` the same additions take each mapping from 349 to 437 rows (+2 Shift + Play, +86 pad modes and tool selection). The hardware checks below were made with that older branch's bridge and mapping.

djay 6.0.1 greys out Settings › MIDI › Shift + Play unless the mapping cites `GlobalReplaceShiftPlayWithSchedulePlayback`, the way Numark Mixtrack Pro (no native class) does. The mappings gained 2 rows (351 each on main). On each deck's SHIFT channel, note 29 now has two exclusive rows: `gotoBeginningAndPause` under `== 0` (unchanged behavior, option off) and `playPauseScheduled` under `== 1` (option on: play or pause at the next phrase, Pre-Trigger). The scheduled row has no feedback, so the PLAY LED keeps a single writer. No bridge change: SHIFT + PLAY already reaches channel 2/3, note 29. The builder validator now accepts only djay `Global…` option conditions, and only as mutually exclusive rows with one feedback writer. It also reads the installed `MidiModelMetadata.plist`, because djay 6 dropped `sampler.turntableN.playerN.paused` from its factory mappings while still declaring it. Automated test `test_shift_play_unlocks_djay_phrase_option`. Checked in djay 6.0.1 on macOS on 2026-12-04 in Native mode: with the patched Hot Cue Sync mapping installed, Settings › MIDI devices › Shift + Play is no longer greyed out and can be switched on. Not yet checked on hardware: SHIFT + PLAY starting at the next phrase, and the return to start with the option off.

## djay "Pad mode for Stems" option (released in 0.9.3)

djay 6.0.1 greys out Settings › MIDI › Pad mode for Stems unless the mapping cites `GlobalPadModeToReplaceWithNeuralMix` on `padMode*` rows. The bridge now also sends each pad mode press to djay, on the deck channel: HOTCUES note 16, STEMS 17, PATTERN 18, FLUX LOOP 19 (note on then off; the bridge still owns the banks and their LEDs). The mappings gained 76 rows (413 each): `padModeHotCue` (16), `padModeUnmixer` (17), and two exclusive pairs taken from the factory mappings, `padModeSampler` under `!= 13` / `padModeUnmixer` under `== 13` (18) and `padModeBounceLoop` under `!= 8` / `padModeUnmixer` under `== 8` (19). The PATTERN and FLUX LOOP pads (normal and SHIFT) got the same pairs: under `== 13` or `== 8` they send the STEMS bank actions (upper pads mute, lower pads solo). Their LEDs keep the replaced bank's feedback (one writer per address), so they don't show stem state in that case. Automated test `test_pad_mode_buttons_unlock_djay_stems_pad_option`. Checked in djay 6.0.1 on macOS on 2026-12-04 in Native mode, with the regenerated Hot Cue Sync mapping (413 rows) installed, the worktree bridge running and djay relaunched: Settings › MIDI devices › Pad mode for Stems is no longer greyed out and offers None, Loop Roll (djay's name for value 8, our FLUX LOOP) and Sampler (13, our PATTERN). No `padConfiguration` or native class is needed. Controller stem order stays greyed out. Hardware, same day, option on None: the bridge switched the left deck to PATTERN (status `pad_mode` [2, 0], 117 inputs, no unmapped message), but djay's on-screen pads kept showing hot cues: djay's screen does not follow the MX2 mode buttons. With the option on Sampler, the PATTERN pads mute or solo the stems depending on the pad pressed (user report, 2026-12-04). With the option on Loop Roll, the FLUX LOOP pads do the same (user report, same day). Not yet checked: the pad LEDs in that case.

## djay on-screen tool follows the MX2 pad mode (unreleased)

djay's screen ignored the `padMode*` rows. The bridge now also sends each mode press as deck note 56–59 (note on then off), and the mapping links them to `turntableN.selectTool1…Section`, targets declared in djay's `MidiModelMetadata.plist` but used by no factory mapping: HOTCUES → `selectTool1CuePointsSection`, STEMS → `selectTool1UnmixerSection`, PATTERN → `selectTool1UnmixerSection` only under `GlobalPadModeToReplaceWithNeuralMix == 13` (djay has no sampler tool there), FLUX LOOP → `selectTool1LoopingSection` under `!= 8` / `selectTool1UnmixerSection` under `== 8`. The mappings gained 10 rows (423 each). Checked in djay 6.0.1 on macOS on 2026-12-04 in Native mode on the left deck: HOTCUES shows the colored hot cues, FLUX LOOP the loop pads and STEMS the Neural Mix panel (VOCALS, HARMONIC, BASS, DRUMS) in the deck's upper pad area. PATTERN with the option on Sampler (user's test, same day): bridge on PATTERN, djay shows the Neural Mix panel. Confirmed by going HOTCUES then PATTERN (bridge counted exactly those four messages): djay shows the Neural Mix panel again. Not yet checked: FLUX LOOP with Loop Roll, and the right deck.

Controller pad tool (▦), 2026-12-04: a hardware-layered `padConfiguration` modelled on the factory DDJ-FLX4 (4 pages, one per MX2 pad mode) loaded in djay 6.0.1 but did not show the controller pad tab; djay seems to need a native controller class for it. The trial was removed from the builder.

## djay options on `main` build (released in 0.9.3)

Checked on 2026-12-04 with Companion 0.9.2 built from `feature/djay-options` (PR #22, merged), 437-row mappings, MX2 in Native mode:
- macOS, djay 6.0.1: after Install in Companion and a djay restart, Shift + Play and Pad mode for Stems can be switched on. With Sampler, PATTERN shows djay's Stems panel, the four pads mute the four stems and SHIFT + PLAY starts the deck. With Loop Roll, FLUX LOOP does the same on both decks. Bridge: no unmapped message, no error.
- Windows 11 25H2 (ARM64 Parallels VM), djay Pro for Windows, MX2 attached to the VM: both options stay greyed out with the previous Windows RGB Hot Cue Sync mapping and become available with the new one. Hardware test of both steps confirmed by the user.
- Pad LEDs in both stems-replacement modes: confirmed correct by the user.
- Needle Search alignment stays greyed out and is out of scope: the MX2 has no touch strip. Controller stem order also stays greyed out.

## djay pad modes (released in 0.9.3)

Checked on 2026-12-04 on macOS, djay 6.0.1, MX2 in Native mode, both decks, Options › Controls › djay pad modes (497-row mapping, `ReloopBuddy` class):
- HOTCUE: Hot Cues / SHIFT Auto Loop. STEMS: Neural Mix / SHIFT Instant FX. PATTERN: Sampler / SHIFT Looper. FLUX LOOP: Bounce Loop / SHIFT Slicer. Each deck keeps its own mode; pad colors and mode LEDs follow djay.
- SHIFT + pad: stems and auto loops are scheduled for the next section, hot cues follow djay's Shift + Hot Cue setting.
- SHIFT + LOOP SIZE push starts the loop of the size set by turning at the next section.
- djay has no controller tab for the sampler or looper, so its screen only follows the other modes.
- Not yet checked: Windows.

## Pad presets: Companion, Traktor, djay Pro (released in 0.9.3)

Pads page › Preset. Companion keeps the bridge's pad banks. Traktor and djay Pro both use djay's pad modes (505-row mapping); each keeps its own pad edits in `pad-layout.json`. Traktor follows Traktor's MX2 pad mapping (`MX2Deck.qml`, `MX2Stems.qml`):

- STEMS: pads 1–4 mute Drums, Bass, Other, Vocals; hold pad 5–8 and turn LOOP MOVE to set that stem's volume (deck CCs 100–103, absolute, starting at full). djay has no per-stem filter, so LOOP SIZE keeps its loop size.
- FLUX LOOP: held loop rolls 1/32, 1/16, 1/8, 1/4, 1/2, 1, 2, 4 beats.
- HOTCUE and PATTERN as in djay Pro. Traktor's 16-step Pattern Player has no djay equivalent: PATTERN opens the sampler.

Not yet checked with the MX2.

## Magic Cues on SHIFT + HOTCUES (0.9.4)

Deck note 60 (`toggleMagicCuePoints`) turns djay 6's Magic Cue Points on or off and reports their state. Companion's banks: always SHIFT + HOTCUES. djay's pad modes: a choice for any SHIFT + mode button on the Pads page, off by default (SHIFT + HOTCUES keeps Auto Loop).

Checked in software on 2026-12-30, macOS, djay Pro 6.0.3, no controller input: simulated MX2 presses went through the bridge's router into djay, with the installed djay Pads mapping plus the two new rows. On both decks the pads switched between Intro/Buildup/Drop and empty, the pads kept their mode, and the HOTCUES light state followed djay. Pad 3 jumped to the first Drop.

Confirmed by the user on the MX2 the same day (Native mode, macOS, djay 6.0.3). A pad armed with SHIFT (Pre-Trigger) stays armed on its hot cue when Magic Cues are switched on: djay's behavior.

From another pad mode, the button now turns Magic Cues on and opens the Hot Cues pads (unit tests).

Not yet checked: Companion's banks on this version (the same command answered on the Hot Cue Sync mapping with djay 6.0.2, see [phase 0](https://github.com/Jean-Ceyrien/mx2-companion/blob/main/design/notes/PHASE0-RESULTATS.md)); Windows.

## Pads overlay (0.9.4)

Checked by the user on 2026-12-31 with an MX2 in Native mode, macOS 27 and djay Pro 6.0.3: pad lights and open bank, Instant FX names and a change made in djay, Magic Cue section names against djay on six tracks, and the Files & Folders permission.

Unit tests only: requests from the overlay to the bridge, releases when the window stops answering, SHIFT for one press and locked, the padlock and the section name rules. Pre-Chorus was seen in djay's section strip but never on a pad.

Not yet checked: Windows, MIDI mode, djay in full screen, and deleting a cue with a longer press.

## Loop adjust with the jog (0.9.4)

With a loop on, SHIFT + MOVE push sends the deck's jog to deck CC 21 (`loopOutPointMoveRotary`) until MOVE is pushed again, TT or JOG is pressed, or djay reports that the loop ended (note 32). Without a loop, SHIFT + MOVE push stays loop in/out.

Checked in software on 2026-12-30, macOS, djay Pro 6.0.3, simulated MX2 presses through the bridge's router:

- djay moves the loop end by 10 ms x `rotarySensitivity` per tick, the same for one large step or many small ones. At 0.1875, a turn of 960 ticks took an 8-beat loop at 138 BPM to 12.1 beats; a turn and a half back, to about 6.
- Turning far past zero stops at a very short loop; turning forward lengthens it again at once.
- While playing, the shortened loop kept looping. Both decks, the three ways out, and TT + JOG lights as sent by the bridge.

Confirmed by the user on the MX2 the same day, jog speed included (Native mode, macOS, djay 6.0.3).

Not yet checked: MIDI mode, where the number of jog ticks per turn is not measured; Windows.

## Mixer FX4, effect stepping and library changes (0.9.4)

- With Neural Mix EQ on, mixer FX4 drives FX1–3 together: Amount sends each Wet/Dry (SHIFT: each parameter) through that effect's own pickup; ON turns all three on, or off when all are on (it first brought back only the last ones on: the user's log on the MX2 showed FX3 alone toggling, 2026-12-30). Without that option FX4 stays instant FX4 and filter.
- SHIFT + mixer FX1–3 loads the slot's next effect (`fxNSelectNext`), SHIFT + channel FX ON the previous one (`fxNSelectPrev`, 6 new rows).
- Pickup: a channel Amount function that the knob isn't moving locks again, so using SHIFT no longer makes the other one jump.
- **Invert BROWSE** option. SHIFT + BROWSE push goes back in the library (`libraryBack`) instead of loading without instant double, which stays on SHIFT + preview with Club library buttons.
- SHIFT + BROWSE turn moves through the previewed track (`skipPreviewRotary`, 2 new rows; none of djay's own mappings uses this target). Checked by the user on the MX2 on 2026-12-30: it worked but ran backwards; right is now forward. djay's `togglePreview` feedback only echoes the button (127 on press, 0 on release), so it can't tell whether a preview is playing: the gesture no longer depends on it.
- **Preview jump** option (slider). `skipPreviewRotary` moves a fixed 20 s per message, forward or back (read in djay 6.0.3), so the slider sends 1 to 10 of them; djay has no beat step for previews. Its far-left position uses `segmentRotary` (previous/next song part, 2 new rows), which does nothing when djay has no parts for the track. The seconds were used by the user on the MX2 on 2026-12-30; song parts are not yet checked in djay.
- **Effects**, a ninth pad mode for djay's pads (Pads page): Echo Out, Brake, Backspin, Instant FX stay on (`instantFxToggleMode`), vocal and drum rolls. ReloopBuddy has only eight modes, so the bridge plays these pads on notes 16–23 without telling djay (32 new rows, 551 in the djay Pads mappings). Tested in software only.
- djay's on-screen FX bar follows the MX2 (djay's pads, Mac): **INSTANT** when a deck enters the Instant FX pad mode or plays one of its pads, **MANUAL** when a manual FX button is pressed (deck FX buttons, mixer FX1–4 and ON). djay has no MIDI command for these tabs; four rows (555 in the Mac djay Pads mapping) set the deck model's `tool3.type` to 12 or 13, the values djay's own buttons use, read in the 6.0.3 program. Tested in software only; not included for Windows.
- Library sources moved from SHIFT + BROWSE to FAV held + BROWSE (confirmed by the user on the MX2 on 2026-12-30). A FAV tap still focuses the queue, now on release.

Covered by software tests on 2026-12-30. The other targets are ones djay's own mappings use. Not yet checked in djay or with the MX2.
