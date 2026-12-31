# MX2 Companion for djay Pro

### Use your **Native Instruments Traktor MX2** with **djay Pro** on **Mac or Windows**. Every control, both touch-sensitive jogs, the four pad banks and all the RGB lights, with a guided app instead of a bare mapping file.

> **New in 0.9.4: your pads, above djay.** The new [pads overlay](#pads-overlay) shows both decks' pads live, with their colors and what each one does. Also resize a loop with the jog, turn on djay 6's Magic Cues with SHIFT + HOTCUES, move through a preview with SHIFT + BROWSE, and give any mode button a new **Effects** pad mode with Echo Out, Brake, Backspin and stem rolls. [What changed](source/distribution/release-notes/0.9.4.md).
>
> **Updating from 0.9.3?** Reinstall the djay mapping, and note that [three library gestures moved](#gestures-that-changed-in-094).

**[Download for Mac and Windows](https://github.com/Jean-Ceyrien/mx2-companion/releases/latest)** · **[User guide](source/distribution/docs/README.md)** · **[Windows setup](#install-on-windows)** · **[Website](https://jean-ceyrien.github.io/mx2-companion/)**

## What you need

- A Traktor MX2 connected by USB. Close Traktor and any other controller bridge.
- **Mac:** an Apple silicon Mac with macOS 11 or later. Intel Macs need a separate build that has not been tested.
- **Windows:** a 64-bit PC with **Windows 11 25H2 or later**. Companion uses the Windows MIDI loopback built into these versions. Windows 11 includes the WebView2 runtime the window needs.
- **djay Pro** for Mac or Windows, with the MX2 selected as the audio device: channels **1–2** for the main output and **3–4** for headphones.

## Install on Mac

1. Download **MX2-Companion-0.9.5-macOS-arm64.dmg** from [Releases](https://github.com/Jean-Ceyrien/mx2-companion/releases/latest), open it and drag **MX2 Companion** into **Applications**.
2. Open MX2 Companion. It is not notarized by Apple: if macOS blocks the first launch, choose **Open Anyway** in **System Settings → Privacy & Security** after trying to open it ([Apple's steps](https://support.apple.com/en-ie/102445)). You don't need to turn off Mac security.
3. Choose **Native** (RGB lights, all options) or **MIDI** (the original MIDI bridge) in Companion, and use the same mode on the MX2. Press both SHIFT buttons together once to switch the MX2's mode.

## Install on Windows

1. Download **MX2-Companion-0.9.5-Windows-amd64-Setup.exe** from [Releases](https://github.com/Jean-Ceyrien/mx2-companion/releases/latest) and run it. It installs for your user account, without administrator rights, and adds MX2 Companion to Start.
2. The installer is not code-signed. If SmartScreen appears, choose **More info**, then **Run anyway**.
3. Put the MX2 in Native mode: Windows always uses Native mode. Companion creates the **MX2 for djay** MIDI port itself when you start the connection.

To update, quit Companion and run the new installer. To remove it, use **Installed apps** in Windows Settings.

## Play your first track

1. Connect the MX2 and open MX2 Companion. The status card shows when it sees the controller and in which mode.
2. Click **Start connection**. **Keep Companion running while you mix.**
3. Next to **djay mapping**, click **Install** and confirm the import in djay.
4. **Quit and reopen djay once** while the connection runs. If djay was open when the MX2 for djay port appeared, a jog can move its crossfader until djay restarts. Companion reminds you when you start the connection with djay open.
5. In djay's MIDI settings, select the **MX2 for djay** device with the mapping for your setup: **Traktor MX2 - Native RGB** (Mac, Native), **Traktor MX2 - Visual Complete** (Mac, MIDI) or **Traktor MX2 - Windows RGB** (Windows). Turn off djay's direct **Traktor MX2** device to avoid double commands.
6. In djay's audio settings, choose the MX2 channels **1–2** for the main output and **3–4** for headphones. Keep the volume low while setting up.
7. Turn **BROWSE** to find a track and press it to load the track onto that deck. Press **PLAY**, then a channel's headphone button to hear it in your headphones.

**Updating?** Click **Install** next to djay mapping again after each update: new versions can add rows to the mapping. **Install** moves the previous Companion mapping files to `Removed mappings` in Companion's folder, so give your own edited mappings a different name in djay.

### Gestures that changed in 0.9.4

| Gesture | Before | Now |
| --- | --- | --- |
| SHIFT + turn BROWSE | Move through library sources | Move through the track being previewed |
| SHIFT + press BROWSE | Load without instant double | Go back in the library |
| Hold FAV + turn BROWSE | Nothing special | Move through library sources |
| SHIFT + HOTCUES button | Select the Hot Cues bank | Turn djay's Magic Cues on or off (Companion's pad banks) |
| SHIFT + press MOVE, with a loop on | Loop in/out | Resize the loop with the jog |

To load without instant double, turn on **Club library buttons** and press SHIFT + the play-arrow button.

### Upgrading from the 0.9 previews

The previews installed a separate **MX2 Companion Preview** app on macOS, with its own settings. Install the latest version from the DMG, set your options and LED colors again, then delete MX2 Companion Preview. On Windows, run the latest installer over the preview.

## What Companion adds

![Pads page: djay plays the pads, with the Effects mode open on SHIFT + PATTERN](docs/assets/pads-0.9.4.webp)


| Page | What you can do |
| --- | --- |
| **Connection** | Start and stop the bridge, see the MX2's mode and the bridge status, install or remove the djay mappings. |
| **Light show** | Choose a pattern on a board laid out like the pads, preview it live, and set it to play when the MX2 is idle. With **Interactive**, the jogs paint trails, LOOP SIZE sets colors and brightness, and BROWSE changes the jog colors. |
| **LED colors** | Pick a color and behavior for every button on the controller photo, mirror decks, save presets, or choose the Classic, Colorful or Traktor scheme. |
| **Pads** | Open the [pads overlay](#pads-overlay) and choose who plays the pads. **Companion** plays four fixed banks, in MIDI and Native mode. **djay** plays its own eight pad modes in its own colors, and its pad screen follows the MX2 (Native mode). The **Traktor layout** makes Stems and Bounce Loop work as in Traktor, and the pad editor changes what each pad and mode button does, including the **Effects** mode. Changes are previewed until you click **Save**, which offers to install the new djay mapping now or later. |
| **Controls** | An interactive MX2 photo with every assignment, updated for your options. Press Command-K (Mac) or Ctrl-K (Windows). |
| **Pad Memory** | A memory game played on the MX2 pads, with modes, difficulty levels and a local scoreboard. |
| **Options** | Change how the controls behave: pickup, Stems layout, Neural Mix EQ, SHIFT dry/wet, Club library buttons, BROWSE direction, preview jump, lights, theme, updates and **Run in background**. |
| **Help** | Setup steps, audio routing and answers to common problems. |

| Light show | LED colors |
| --- | --- |
| ![Light show page with the Rainbow sweep pattern](docs/assets/light-show-0.9.4.webp) | ![LED colors page with the Cyberpunk theme](docs/assets/led-colors-0.9.4.webp) |

### Pads overlay

![Pads overlay: both decks' pads with their colors, bank and actions](docs/assets/overlay-0.9.4.webp)

A small window that stays above djay and shows both decks' pads as they are on the MX2. Open it with **Overlay** on the Pads page or from the Companion icon. It needs no new djay mapping.

- **See:** each pad's color and light, blinking included, the open bank, what each pad does, an active loop and the end of the track.
- **Play:** click a pad, a mode button or SHIFT. Shift-click a pad for its SHIFT action.
- **Know your effects:** on Mac, Instant FX pads carry the name of the effect chosen in djay. On macOS 27, [allow it once](#if-something-doesnt-respond).
- **Know your cues:** in Native mode, Magic Cues read Intro, Verse, Chorus, Drop and so on. djay sends only a color, so a cue can read **Groove / Instr.** when two sections share it.
- **Adjust:** size, opacity, one deck or both, pads only, and a padlock that fixes its place.

The [overlay guide](source/distribution/docs/PAD-OVERLAY.md) explains every setting. It has not been checked on Windows, in MIDI mode or beside djay in full screen.

**Run in background** (Options) keeps the connection running when you close the window. The Companion icon in the macOS menu bar or the Windows notification area reopens the window or stops the connection; on Windows it may be under the hidden-icons arrow.

**Automatic updates** (Options, on by default) looks for a new stable release when Companion opens. The update window lists the major changes; **Details** opens every release note. On Mac, from 0.9.3, Companion downloads, checks the signature and installs the update itself: install 0.9.3 once from the DMG. On Windows, quit Companion and run the new installer.

## Use Classic MIDI without the app

1. Download and unzip the [Classic MIDI package](docs/downloads/MX2-Classic-MIDI-0.5.0.zip).
2. Switch the MX2 to MIDI mode and run `DEMARRER-MX2.command`. Keep its Terminal window open.
3. Import `Traktor MX2 - Visual Complete.djayMidiMapping` in djay, select the virtual `MX2 for djay` device, and disable djay's direct `Traktor MX2` MIDI input.

The package contains the original 293-action mapping, MIDI bridge and full setup guide, for Mac only. The mapping file alone does not provide a complete direct MX2 mapping: it needs the bridge for SHIFT, pad modes and feedback.

## Controller overview

![Traktor MX2: deck A, centre mixer and deck B](docs/assets/mx2.png)

Left controls operate deck A; right controls operate deck B. The middle section contains the channel strips, headphone controls and channel FX selector. [Explore the interactive controller overview](https://jean-ceyrien.github.io/mx2-companion/#controller-overview), or open **Controls** in Companion: it shows the assignments of your current options.

## Mapping description

Use the matching djay mapping with Companion or the Classic MIDI bridge running. These tables show the default controls. The Companion options below change the listed assignments and lighting. The Companion mappings have 451 rows (293 in Classic MIDI), including SHIFT layers, effect macros and light outputs; they are not a count of physical controls. Hold only the SHIFT button on the side you are using. Pressing both SHIFT buttons together switches hardware mode.

### Playback & jogs

Transport, tempo and touch-sensitive control of each deck.

| Control | Normal action | Hold same-side SHIFT |
| --- | --- | --- |
| PLAY / CUE | PLAY starts or pauses. CUE sets or returns to the main cue, depending on playback state. | PLAY returns to the start cue and pauses. CUE jumps to the beginning. |
| Jog wheel | In TT mode, touch and turn to scratch; release to resume. Turn without scratch touch to move or nudge. | Turn to seek through the track. |
| TT / JOG | Choose touch-scratch mode or jog mode. | Same mode selection. |
| TEMPO | Change the tempo of the deck on that side. | Same tempo control. |
| SYNC / MASTER | Sync tempo and beats / make this deck the tempo master. | Toggle quantize / reset tempo. |
| KEY / FLUX | Toggle key lock / toggle slip mode. | Match key / toggle slip mode. |
| REV | Censor/reverse while held. | Toggle reverse. |

Hold only the SHIFT button on the side you are using. Pressing both SHIFT buttons together switches the MX2 hardware mode; it is not a mapped DJ action.

### Browse & load

Find a track and load it onto the deck you are working on.

| Control | Normal action | Hold same-side SHIFT |
| --- | --- | --- |
| BROWSE · turn | Move through tracks. | Move through the track being previewed, 20 seconds per click by default. |
| BROWSE · press | Load the selected track onto this deck. | Go back in the library. |
| FAV | Focus the library queue. Hold it and turn BROWSE to move through library sources. | Focus library sources. |
| Star / preparation | Mark selected songs. | Unmark selected songs. |
| Preview / View | Toggle library preview / show or hide the library. | Same preview and view actions. |

### Loops & beatjump

The left encoder moves through the track. The right encoder sets the size.

| Control | Normal action | Hold same-side SHIFT |
| --- | --- | --- |
| MOVE · turn | Beatjump backward or forward. | Move an active loop without changing its length. |
| MOVE · press | Loop in/out action. | With a loop on, turn the jog to shorten or lengthen it smoothly; press MOVE again when done. Otherwise same loop in/out action. |
| SIZE · turn | Change the autoloop length. | Change the beatjump distance used by MOVE. |
| SIZE · press | Turn autoloop on or off. | Same autoloop toggle. |

### Deck effects

Four buttons and four knobs above each jog, read from left to right.

| Control | Normal action | Hold same-side SHIFT |
| --- | --- | --- |
| FX button 1 | Invert the on/off state of each of the three FX slots. | Toggle overall deck FX. |
| FX buttons 2–4 | Toggle FX1, FX2 and FX3 respectively. | Select the next effect in the corresponding slot. |
| FX knob 1 | Set Wet/Dry for all three slots together. | Same combined Wet/Dry control. |
| FX knobs 2–4 | Adjust the parameter of FX1, FX2 and FX3 respectively. | Same parameter controls. |

The first button is a macro: it flips each slot individually, so a mixed on/off state stays mixed. Its light shows FX1 only.

### Performance pads

Each deck has eight pads and its own choice of four banks.

| Control | Normal action | Hold same-side SHIFT |
| --- | --- | --- |
| HOTCUES | Set or jump to cues 1–8. | With djay’s **Shift + Hot Cue** setting on: press to pre-trigger or pre-align the cue, hold the pad longer to delete it. SHIFT + the HOTCUES button itself turns djay’s Magic Cues on or off. |
| STEMS | Pads 1–4 toggle mute; pads 5–8 toggle solo for the same four Neural Mix parts. | Top row toggles solo; bottom row toggles mute. |
| PATTERN | Trigger eight sampler slots for this deck. A sound must be loaded in the slot. | Stop the corresponding sample. |
| FLUX LOOP | Hold a bounce loop: 1/32, 1/16, 1/8, 1/4, 1/2, 1, 2 or 4 beats, in pad order. Release to stop. | Toggle a persistent autoloop of the same length. |

Pads run 1–4 across the top, then 5–8 across the bottom. PATTERN uses djay’s sampler, not a step sequencer. STEMS follows djay’s four-part separation layout, in channel order 4, 3, 2, 1; check the Neural Mix panel to identify the parts.

Native RGB pads use bank colors and state brightness by default. In Native mode, the optional Hot Cue Sync mapping uses the cue colors from djay.

### djay's pad modes

When **djay** plays the pads (Pads page, Native mode), each mode button opens a djay pad mode, and another one with SHIFT. You choose which. Besides djay's own eight modes, Companion adds **Effects**; give it to a button on the Pads page.

| Effects | Pad 1 / 5 | Pad 2 / 6 | Pad 3 / 7 | Pad 4 / 8 |
| --- | --- | --- | --- | --- |
| Top row | Echo Out | Brake | Backspin | Instant FX stay on |
| Bottom row, held | Vocals roll 1/2 | Vocals roll 1/4 | Drums roll 1/2 | Drums roll 1/4 |
| Bottom row with SHIFT, held | Vocals roll 1/8 | Vocals roll 1/16 | Drums roll 1/8 | Drums roll 1/16 |

Echo Out, Brake and Backspin act on the playing track: try them before a set. On a Mac, djay's on-screen FX bar shows INSTANT with the Instant FX pads and returns to MANUAL when you press a manual FX button.

### Mixer & monitoring

Channel strips stay assigned to their own decks. SHIFT exceptions for the mixer are listed below.

| Control | Normal action | Hold same-side SHIFT |
| --- | --- | --- |
| GAIN / HIGH / MID / LOW | Adjust the owning deck’s gain and normal three-band EQ. | Same mixer action. |
| Channel faders / crossfader | Set each channel level / blend deck A and B. | Same mixer action. |
| MAIN | Set the main output level. | Same main output control. |
| Headphone buttons | Toggle preview for the corresponding deck. | Same preview selection. |
| CUE MIX / CUE VOL | Blend preview with the main mix / adjust headphone level. | Same headphone controls. |
| Channel FX assign 1 / 2 | Toggle that deck’s FX1 / FX2 slot. | Same slot toggle. |
| MIC | Toggle microphone activation in djay. Configure the audio input separately. | Start the light show when enabled. Leave the mic state as it is. |

The centre FILTER / FX1–4 selector routes the large channel knobs and round FX ON buttons: FILTER controls the filter; FX1–3 control the selected slot’s Wet/Dry and on/off state. FX4 uses instant FX4 for the button and keeps the amount knob as a filter. Turn HOLD off inside djay for hold-to-apply, release-to-stop FX4. With Neural Mix EQ on, FX4 drives FX1–3 together instead: Amount sets their Wet/Dry (SHIFT: their parameters) and ON turns all three on, or off when all are on.

Hold a deck’s SHIFT and press FX1–3 to load that slot’s next effect; SHIFT + channel FX ON goes back to the previous one.

For audio, select MX2 channels 1–2 for the main mix and 3–4 for headphones in djay. MAIN is separate from CUE VOL. Hardware gain can change the audible level without moving djay’s on-screen gain knob.

The original integration was tested on macOS with djay Pro 5.6.9. Hot Cue color sync was confirmed on the MX2 with djay Pro 6.0.1 and the Companion 0.8.1 test build. Companion 0.9.1 was checked with an MX2 on Windows 11 in Parallels Desktop. djay playing the pads with its own pad modes was checked with an MX2 on macOS with djay 6 for 0.9.3. For 0.9.4, Magic Cues, loop resizing with the jog and the preview gestures were checked with an MX2 on macOS with djay 6.0.3. Not every secondary gesture has been physically checked; Intel Mac builds remain unvalidated. See the [full control guide](source/distribution/docs/CONTROL-GUIDE.md) and [validation scope](source/distribution/docs/VALIDATION.md).

### Companion options

| Companion option | Effect on the controller |
| --- | --- |
| Knob and fader pickup | Gain, mixer EQ, filter, line faders, MAIN, channel FX and stem controls wait until the MX2 meets djay's value, so nothing jumps on first touch. It also applies to controls with pickup turned on in your own MX2 mappings. |
| Crossfader pickup | With knob and fader pickup on, the crossfader also waits for djay's position. Off by default. |
| HIGH, MID, LOW stay on the EQ | Off: the knobs follow djay's mixer, so they control Neural Mix when the deck shows N. On: always the EQ. |
| Stems layout | Deck FX buttons 1–4 toggle drums, bass, melody and vocals; their knobs set stem levels. Same-side SHIFT keeps the effects. |
| Neural Mix EQ | With Stems layout, the FX knobs adjust the mixer's stem EQ instead of the Neural Mix volume sliders. |
| SHIFT + FX knobs set dry/wet | With same-side SHIFT, knobs 2–4 set the individual FX1–3 wet/dry levels, also with Stems layout. |
| Club library buttons | Off: as printed on the MX2. On: BROWSE push switches panels, the play-arrow button loads the track, VIEW previews it. |
| Invert BROWSE | Reverses the direction BROWSE scrolls the library. |
| Preview jump | Each click of SHIFT + BROWSE moves the preview by song part, or by 20 to 200 seconds. |
| Light show | Plays a pattern when the MX2 is idle (1 minute to 1 hour) or with either deck's SHIFT + MIC. With Interactive, jogs, pads, FX and CUE play with the show; other controls end it. |
| Dimmed LEDs and LED color scheme | Dimmed LEDs lowers the brightness. The scheme sets fixed colors: Classic, Colorful or Traktor. Edit single buttons on the LED colors page. |
| Level meter on the side lights | The inner side lights show the deck level. The corner lights keep the loop and end-of-track indications. |
| Side light shortcuts and Peak indicator | SHIFT + mixer FX1–3 set the side lights Off, Dim and Normal; FX4 toggles the meter. The peak LED lights under the volume knob near the top of the range. |
| Sync Hot Cue colors with djay | In Native mode, the Hot Cue Sync mapping shows djay's cue colors on the pads. The LED color scheme still applies to other buttons. |

The light and color options need Native mode. [Compare the djay and MX2 color swatches](https://jean-ceyrien.github.io/mx2-companion/#hot-cue-colors) or view the [color table](source/distribution/docs/HOT-CUE-COLORS.md).

## If something doesn't respond

| What you notice | What to do |
| --- | --- |
| No control responds | Check that the connection runs, the MX2's mode matches Companion, and djay uses the **MX2 for djay** device with the matching mapping. |
| A button acts twice | Turn off djay's direct **Traktor MX2** device and stop any second bridge (Classic MIDI, another Companion). |
| The crossfader follows a jog | Quit and reopen djay while the connection keeps running. djay does this when the MX2 for djay port appears while it is already open. |
| Controls work but lights don't | Select the mapping made for your platform and mode: Native RGB on Mac, Windows RGB on Windows. Click **Install** again after an update. |
| A knob jumps when you first touch it | Turn on **Knob and fader pickup** in Options and reinstall the mapping. |
| Gain doesn't move in djay | Load a track on that deck first. djay can also keep the hardware gain separate from its on-screen knob. |
| Headphones play only the live mix | Select channels 3–4 for headphones, turn off automatic deck selection, set CUE MIX toward CUE and press the deck's headphone button. |
| SHIFT + a pad doesn't delete a hot cue | Hold SHIFT and press the pad longer. With djay's **Shift + Hot Cue** setting on (Settings → MIDI Devices → Phrase Triggers), a short press pre-triggers or pre-aligns the cue instead ([djay's manual](https://help.algoriddim.com/user-manual/djay-pro-windows/settings/midi-devices)). |
| FX4 stays on after release | Turn off the instant effect's HOLD option in djay. |
| macOS 27: the overlay reads Instant FX 1 to 8 instead of your effects, or Companion doesn't find the MX2 mappings installed in djay | macOS 27 refuses access to another app's data [without asking](https://developer.apple.com/documentation/macos-release-notes/macos-27-release-notes). Open **System Settings → Privacy & Security → Files & Folders**, find MX2 Companion (or add it with **+**), click its info button (**i**) and turn on **djay Pro**. If the switch turns itself off after an update, select **djay Pro**, click **−**, then turn it on when it comes back. |
| Windows: Companion says the MIDI port cannot be created | Another app may already provide a port named MX2 for djay (loopMIDI, LoopBe): remove it. If you unplugged the MX2 while the connection ran, restart Windows. |

The [user guide](source/distribution/docs/README.md) covers setup, audio routing and troubleshooting in more detail.

## Known issues and limitations

| What you might notice | What to do |
| --- | --- |
| Unplugging the MX2 while the connection runs on Windows can stop the Windows MIDI service until Windows restarts. | Stop the connection before unplugging the MX2. |
| The INSTANT / MANUAL tabs use an internal djay setting read in djay 6.0.3, on Mac only. | A djay update may stop it; the effects themselves keep working. |
| Preview jump by song part does nothing if djay has no parts for the track. | Move the **Preview jump** slider to seconds. |
| The overlay names Magic Cues from djay's colors, and some sections share one. | **Groove / Instr.** and **Buildup / Pre** mean it could be either; Break also covers Breakdown. Hot Cues you set yourself show their number. |
| Pickup on MAIN and the crossfader depends on djay reporting their position; this is not yet confirmed. | Leave Crossfader pickup off if the crossfader waits too long. |
| PATTERN plays djay's sampler, not Traktor's step sequencer. FX4's amount knob is a filter. | This is how the mapping adapts those controls to djay. |
| The MX2 approximates some djay cue colors with its hardware palette. | See the [color table](source/distribution/docs/HOT-CUE-COLORS.md). |
| The Mac app is not notarized and the Windows installer is not code-signed. | Download only from this project's Releases page. |

### Validation limits

- **Mac:** the integration has been tested with an MX2 on an Apple silicon Mac with djay Pro 5.6.9, 6.0.1 and 6.0.3. The pads overlay was checked there in Native mode, but not beside djay in full screen. The Effects pad mode, mixer FX4 driving all three effects, preview jumps by song part and the INSTANT / MANUAL tabs have only been tested in software. Some secondary SHIFT gestures are implemented but have not each been checked.
- **Windows:** 0.9.1 was checked with an MX2 on Windows 11 25H2 (ARM64) in Parallels Desktop with djay Pro for Windows: installation, controls on both decks, RGB feedback and the notification-area icon. It has not yet been tried on a physical PC or an x64 processor, and the MX2's Windows audio driver has not been checked. The 0.9.3 Windows build was checked without a controller in the same virtual machine. The 0.9.4 additions have not been checked on Windows.

[Validation and limitations](source/distribution/docs/VALIDATION.md) records what was checked, when and how.

## Report a problem

[Open an issue](https://github.com/Jean-Ceyrien/mx2-companion/issues). Include your **Mac or Windows version**, the **Companion and djay versions**, the **connection mode** (Native or MIDI) and the **selected mapping**. Tell us which deck and control you used, what you expected and what happened instead. A short video helps with lights.

Companion's logs are in `~/Library/Application Support/MX2 for djay` on Mac and `%LOCALAPPDATA%\MX2 for djay` on Windows: `bridge-status.json`, `native-bridge-live.jsonl` and `worker.log`. Check them for personal information before you share them.

## Roadmap

Near-term: a test on a physical Windows PC. Later ideas include an Intel Mac build. These are possibilities, not promised features.

## Credits

- [cslacks](https://github.com/cslacks) shared the jog wheel fix, dimmer club lighting and the Colorful LED scheme in [issue #3](https://github.com/Jean-Ceyrien/mx2-companion/issues/3). They were rewritten and tested here; cslacks is co-author of those commits.
- [cslacks](https://github.com/cslacks) also contributed the RGB LED editor and the ideas for interactive jog lighting, side-light shortcuts and the peak indicator in the [LED update](https://github.com/Jean-Ceyrien/mx2-companion/issues/3#issuecomment-7366853061).
- [cslacks](https://github.com/cslacks) proposed knob and fader pickup, run in background and the Neural Mix EQ in [issue #18](https://github.com/Jean-Ceyrien/mx2-companion/issues/18).
- The Windows MIDI port is adapted from the Windows MIDI probes of [S4 MK3 Bridge for Djay Pro](https://github.com/jtoronto/S4MK3-HID-MIDI-BRIDGE) by Joseph Toronto (MIT License), and its Windows research notes guided the choice of the built-in Windows MIDI loopback. Thank you.

## Documentation

- [User guide](source/distribution/docs/README.md): setup on Mac and Windows, audio, headphones, troubleshooting.
- [Control guide](source/distribution/docs/CONTROL-GUIDE.md): every control and SHIFT action, by section.
- [Validation and limitations](source/distribution/docs/VALIDATION.md): what was tested, on which setup, and what was not.
- [Hot Cue Sync](source/distribution/docs/HOT-CUE-SYNC.md) and the [color table](source/distribution/docs/HOT-CUE-COLORS.md).
- Mapping tables: [Native RGB](source/distribution/docs/MAPPING-Native-RGB.csv) and [Windows RGB](source/distribution/docs/MAPPING-Windows-RGB.csv).
- [Publishing macOS updates](source/distribution/docs/APP-UPDATES.md), [source README](source/README.md), and the build scripts [BUILD-MAC.command](source/distribution/BUILD-MAC.command) and [BUILD-WINDOWS.ps1](source/distribution/BUILD-WINDOWS.ps1).
- [Licensing](LICENSING.md), [notices](NOTICES.md) and [third-party components](source/distribution/docs/THIRD-PARTY-NOTICES.md).

MX2 Companion is an independent community project. It is not affiliated with, endorsed by or supported by Native Instruments or Algoriddim. Traktor and Traktor MX2 are trademarks of Native Instruments; djay is a trademark of Algoriddim.

## License and source code

Copyright (C) 2026 Jean-Ceyrien and contributors. Original project code is licensed under **GNU GPL version 3 only (GPL-3.0-only)**, without warranty. See [LICENSE](LICENSE) and [licensing scope](LICENSING.md). Third-party components and assets retain their own terms.

**[Browse the 0.9.5 source](https://github.com/Jean-Ceyrien/mx2-companion/tree/v0.9.5/source)** · **[Download the corresponding source](https://github.com/Jean-Ceyrien/mx2-companion/archive/refs/tags/v0.9.5.zip)**

The source kit includes the Mac and Windows application, the Classic MIDI bridge, Swift transports, the Windows MIDI port helper, mappings, interface resources, tests and build instructions. See the [source README](source/README.md).
