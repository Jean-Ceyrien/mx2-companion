# MX2 Companion

Use a Native Instruments Traktor MX2 with djay through the companion bridge and its mapping. The bridge handles the controls, touch-sensitive jog wheels, pad banks, and RGB lights. djay handles playback and audio.

The mapping contains **451 action rows**, plus four dedicated meter/end-warning outputs. That count includes SHIFT actions and intentional effect macros; it is not a count of hardware buttons. A mapping file alone cannot provide this integration: keep the bridge running while you use djay.

The native integration has been physically tested with an MX2 on macOS with djay 5.6.9 and 6, and on Windows 11 with djay Pro for Windows; see [Validation and limitations](VALIDATION.md). This is a community integration, not an official Native Instruments or Algoriddim product.

## First setup on Mac

1. Connect the MX2 by USB. Close other controller bridges and Traktor so that only this bridge controls the MX2.
2. Open **MX2 Companion.app**, then click **Start connection**. Keep Companion running while mixing.
3. Choose **Native** or **MIDI** in Companion and use that mode on the MX2. If the app reports a different mode, press the two physical SHIFT buttons together once, then move a control to confirm. Do not repeatedly switch modes. Pressing both SHIFT buttons together is a hardware mode switch, not a DJ command. Stop the bridge before changing the selection in Companion.
4. Click **Install djay mapping** and confirm the import in djay. Select the virtual device **MX2 for djay** and the configuration **Traktor MX2 - Native RGB** for Native or **Traktor MX2 - Visual Complete** for MIDI in djay's MIDI settings. The button opens the supplied file for djay to import; it does not silently replace files in your mapping folder.
5. Disable djay's direct MIDI connection to **Traktor MX2** if it is enabled. Use the virtual device for controls to avoid duplicate actions.
6. In djay's audio device settings, choose MX2 channels **1–2 for the main output** and **3–4 for headphone monitoring**, then apply the settings. These settings are separate from the MIDI mapping.
7. Load a track on each deck. Check PLAY and CUE on each side, then turn the volume up gradually.

The MIDI choice uses the original CoreMIDI bridge and Visual Complete mapping. Native retains the RGB HID bridge. Only one bridge can run at a time; Stop & quit closes the selected bridge.

The Mac package targets **Apple silicon (arm64), macOS 11 or later** and includes its Python runtime, web interface and native transport. You do not need to install Python or use Terminal. Intel Macs need a separately built and tested package. If macOS displays a security message for an unsigned build, review the source and the release you downloaded before using the system's **Open Anyway** option. Signing status is recorded in the release notes.

For later sessions, connect the MX2, open the app, and click **Start connection**. djay should remember the installed mapping. **Stop & quit** shows the shutdown progress while the bridge and device monitor stop, then closes Companion. Do not run the older Terminal bridge at the same time.

## Keep the connection running in the background

Turn on **Run in background** below **Start connection**. Closing the window keeps the current connection active. Use the Companion icon in the macOS menu bar or the Windows notification area to reopen the window or select **Stop connection and quit**. On Windows, the icon may be under the hidden-icons arrow. On macOS, **Command-Q** also stops the connection and quits Companion. The setting is off by default.

## Hear a different track in your headphones

Plug your headphones into the MX2. In djay's monitoring panel, turn automatic deck selection off. Set **CUE MIX toward CUE**, and set **CUE VOL** to a moderate level. Enable the small headphone button for the deck you want to preview; disable it for the other deck.

At the MIX end of CUE MIX, the headphones play the main output. In the middle they blend the preview and main outputs. If you only hear the live track, check both this knob and the channels 3–4 monitor assignment.

## First setup on Windows

Companion for Windows needs **Windows 11 25H2 or later** (64-bit). It creates the **MX2 for djay** MIDI port itself with the Windows MIDI loopback, so loopMIDI and other virtual MIDI drivers are not needed.

1. Run **MX2-Companion-0.9.4-Windows-amd64-Setup.exe**. It installs Companion for your user account, without administrator rights. The installer is not code-signed: if SmartScreen appears, choose **More info**, then **Run anyway**.
2. Connect the MX2 by USB and put it in Native mode (press both SHIFT buttons together once if Companion asks). Windows always uses Native mode.
3. Open **MX2 Companion** and click **Start connection**.
4. Next to **djay mapping**, click **Install** and confirm the import in djay. Then quit and reopen djay while the connection keeps running, and select **MX2 for djay** with **Traktor MX2 - Windows RGB** (or **Windows RGB Hot Cue Sync** with Hot Cue color sync).
5. Turn off djay's direct **Traktor MX2** MIDI connection, then choose MX2 channels **1–2** for the main output and **3–4** for headphones.

Stop the connection before unplugging the MX2. To update, quit Companion and run the new installer. To remove it, use **Installed apps** in Windows Settings.

## Controls and lights

Read the [complete control guide](CONTROL-GUIDE.md). Both sides control their own decks. The four pad modes are HOTCUES, STEMS, PATTERN (djay samples), and FLUX LOOP. Pads use mode colors by default. [Hot Cue Sync](HOT-CUE-SYNC.md) is available in Native mode. To let djay play the pads with its own pad modes, see [Who plays the pads](#who-plays-the-pads).

For the mixer selector's **FX4**, disable the effect's **HOLD** option inside djay if you want momentary operation. Hold the channel's round FX ON button to apply the instant effect; release it to stop. The channel amount knob remains a filter in this adapted mode.

## Who plays the pads

Open **Pads** to choose who plays the eight pads on each deck.

- **Companion** (default) plays four fixed banks: HOTCUES, STEMS, PATTERN and FLUX LOOP. It works in MIDI and Native mode. The [control guide](CONTROL-GUIDE.md#pad-banks) lists what each pad does.
- **djay** plays its own eight pad modes, in its own colors. By default the MX2 mode buttons open Hot Cues, Neural Mix, Sampler and Bounce Loop, and with SHIFT Auto Loop, Instant FX, Looper and Slicer. You can give any button a ninth mode, **Effects**: Echo Out, Brake, Backspin, Instant FX stay on, and rolls of the vocals or the drums alone (shorter with SHIFT). djay's pad screen follows the MX2. This needs Native mode. On a Mac, djay's on-screen FX bar shows INSTANT with the Instant FX pads and goes back to MANUAL when you press a manual FX button.

With djay playing the pads:

- **Traktor layout** makes Stems and Bounce Loop work as on the MX2 in Traktor. Stems pads 1–4 mute Drums, Bass, Other and Vocals. Hold pads 5–8 and turn LOOP MOVE to set that stem's volume.
- Click a pad, or press it on the MX2, to see what it does. The pad editor changes what each pad does in each djay mode, and which mode each MX2 mode button opens, with and without SHIFT. SHIFT + a mode button can also turn djay's **Magic Cues** on or off instead of opening a mode; with Companion's banks, SHIFT + HOTCUES always does.
- djay's **Shift + Play** and **Pad mode for Stems** settings work with the MX2.

A change is only a preview until you click **Save**. Save asks whether to install the new djay mapping now or later. Until it is installed, Connection, Options and Help say that djay has an older mapping.

## Pads overlay

**Overlay** on the Pads page opens a small window that stays above djay and shows both decks' pads live. You can also play them from it. See [Pads overlay](PAD-OVERLAY.md) for its settings, and for the macOS 27 permission that lets it name your Instant FX.

## Browse and preview

- Turn **BROWSE** to pick a track, press it to load. **SHIFT + press** goes back in the library.
- **Hold FAV and turn BROWSE** to move through library sources. A tap on FAV focuses the queue.
- Start a preview, then turn **SHIFT + BROWSE** to move through it. **Options → Controls → Preview jump** sets each click: 20 to 200 seconds, or by song part at the far left. It applies right away.
- **Invert BROWSE** reverses the scroll direction of the library.

## Resize a loop with the jog

With a loop on, press **SHIFT + MOVE**, then turn the jog: forward lengthens the loop, backward shortens it. TT and JOG both light while the jog does this. Press MOVE again to keep the new length.

## If something does not work

| Symptom | Check |
|---|---|
| No controls respond | Bridge is started, the MX2 mode matches Companion, and djay uses the virtual endpoint and matching mapping |
| A button triggers twice | Disable the raw Traktor MX2 MIDI connection and stop any second bridge |
| Controls work but lights do not | Check that djay uses the mapping that matches your platform: Native RGB on Mac, Windows RGB on Windows |
| Headphones play only the live mix | Select monitor channels 3–4, turn off automatic selection, set CUE MIX toward CUE, and enable the intended deck's headphone button |
| SHIFT + a pad does not delete a hot cue | Hold SHIFT and press the pad longer: with djay's **Shift + Hot Cue** setting on, a short press pre-triggers or pre-aligns the cue. See [SHIFT + a Hot Cues pad](CONTROL-GUIDE.md#shift--a-hot-cues-pad) |
| FX4 stays on after release | Turn off the instant effect's HOLD option in djay |
| macOS 27: the overlay reads Instant FX 1 to 8 instead of your effects, or Companion does not find the MX2 mappings installed in djay | macOS refuses access to another app's data without asking. Open **System Settings → Privacy & Security → Files & Folders**, find MX2 Companion (or add it with **+**), click its info button (**i**) and turn on **djay Pro**. If the switch turns itself off after an update, select **djay Pro**, click **−**, then turn it on when it comes back. |
| Some knobs jump when first touched | Turn on **Knob and fader pickup** in Options and reinstall the mapping |

USB reconnect and a normal djay restart were tested successfully on the development Mac while the bridge stayed open. Recheck these behaviors on your own machine before a session. See [Validation and limitations](VALIDATION.md) for the exact scope.

## Share this integration

Share the release archive with its companion app, mappings, and these guides together. Do not share just the `.djayMidiMapping` file as a stand-alone controller solution. Keep the mapping filenames and port names intact. The package does not require the developer's personal calibration recordings or session logs.

## Build on Windows

Build the Windows package inside Windows, not in a shared Mac folder. Install Python 3.12 (64-bit) with Tcl/Tk and the Python launcher, and the .NET 10 SDK, then run `distribution/BUILD-WINDOWS.ps1` from PowerShell. The installer is written to `release`.

## Live device status and the Controls page

The guided desktop interface starts a passive monitor when the app opens and keeps it active even if the bridge is stopped. USB presence and actual incoming reports determine the status. Native/MIDI mode is confirmed only from positive live input; if evidence becomes stale, move a control to confirm the current mode. No firmware command changes modes. Press both physical SHIFT buttons together once when instructed.

Choose **Controls** in the sidebar or press Command-K (Mac) / Ctrl-K (Windows). Click a control on the photo, search for it, or switch to the SHIFT layer. An offline sheet also lives in the release folder under Cheat sheet/cheatsheet.html and can be opened separately at any time.

Companion supports djay Pro only. The **Stop & quit** action shows progress while stopping its bridge, then closes Companion. It does not close djay Pro.

Windows uses Microsoft Edge WebView2 Runtime for the new interface. Windows 11 includes it. Intel Mac builds remain unvalidated.

## The Companion window

The sidebar opens each page. **Connection** shows the controller, its mode and the bridge, and installs or removes the djay mappings. **Options** changes how the controls and lights behave. **Light show** picks and previews the idle patterns, **LED colors** edits each button's color, **Pads** chooses who plays the pads, **Controls** is the interactive MX2 photo, **Pad Memory** is a game played on the pads, and **Help** covers setup and common problems. If the supplied mapping is already installed, **Install** does not create another copy. Select MX2 for djay inside djay and close its MIDI editor after setup.

If the crossfader follows a jog, quit and reopen djay while Companion keeps the connection running. This happens when the MX2 for djay port appears while djay is already open, for example after starting the connection, reinstalling Companion or importing a mapping: djay then applies jog moves to its crossfader even though Companion sends no crossfader messages. Companion warns you when you start the connection with djay open. If it persists, check MIDI > Options > Crossfader Cutting Mode and turn off the direct Traktor MX2 MIDI connection.

## Companion updates

With **Automatic updates** on (Options, on by default), Companion looks for the latest stable GitHub release once, when it opens. It does not check again while it stays open. Turn it off to check only with **Check for updates** in Options. The update window shows the installed version, the new version and the major changes. During a live connection, the update waits in the sidebar instead of opening the window.

On a Mac build with the signed update feed, **Install update** opens the macOS update window. Choose **Install and Relaunch** when the bridge is stopped. With **Automatic updates** on, the launch check also downloads the update in the background and installs it when you quit Companion. **Later** closes the update window and **Details** opens every release note on the release page. The Mac updater starts with 0.9.3: install that version once from the DMG. On Windows, quit Companion and run the new installer from the release page.


## Native LED preview

The RGB editor by cslacks is the **LED colors** page. It shows every LED lit on the controller photo, in its saved or classic color, with the same rendering as the light show preview. It supports deck mirroring and saved presets. Hot Cue Sync, active loop and end warnings, and the light show retain priority.

- Enable **Idle light show** and **Interactive light show**. Use **SHIFT + MIC** to start the show. Jog wheels move the lights. The pads select modes 1–16 and the mixer **FILTER** button selects mode 17 while the show is running. Other controls exit the show.
- Enable **Side light shortcuts**. Hold either SHIFT and press the **mixer** FX buttons 1, 2 or 3 for side-light brightness. SHIFT + mixer FX 4 switches between solid side lights and a deck level meter. The deck FX buttons keep their mapping.
- Enable **Peak indicator** to light the LED below the main volume knob when either deck's level reaches the top of its range. It uses deck meter feedback.
