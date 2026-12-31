# Pads overlay

A small window that stays above djay and shows the pads of both MX2 decks as they are right now. Open it with **Overlay** on the Pads page, or from the Companion icon in the menu bar. It needs no new djay mapping. It has not been tried on Windows or in MIDI mode yet.

## What it shows

- The left and right decks, kept apart by a wide gap with a light line down the middle. Each deck starts with a light plate, **◀ LEFT** or **RIGHT ▶**, that points to its side. In a tall window, where the decks are stacked, the line runs across. The smallest windows drop the arrows.
- Each pad in its MX2 color: dim when off, bright when on. djay sends every change, so a pad blinks when it blinks on the MX2 and goes off when its effect ends.
- The bank of each deck, and what its eight pads do. Hold SHIFT to see the SHIFT actions.
- In Instant FX, the effect chosen in djay for each slot, its length in beats and the part it plays on. Change one in djay and the overlay follows (macOS only). Companion reads these names from djay's settings. Since macOS 27, macOS blocks this and no longer asks: Companion notices it and says so, and **Open System Settings** there, or **Show names** in the overlay's bar, opens the page. In **System Settings → Privacy & Security → Files & Folders**, click the info button of **MX2 Companion** and turn **djay Pro** on. If it turns itself off, select **djay Pro**, click **−**, then turn it on again. If the names still do not appear, quit and reopen Companion. On earlier versions, allow it when macOS asks. Without this access, and on Windows, the pads read Instant FX 1 to 8. **STAYS ON** (**STAYS** in a small window) means djay keeps an effect on until its pad is pressed again.
- In Magic Cues (Native mode), the section each cue is in: Intro, Verse, Chorus, Post-Chorus, Instrumental, Groove, Break, Buildup, Drop or Outro. djay names and colors Magic Cues after their section but sends only the color, so Companion reads the name from it. It needs no permission. Intro and Outro share a color: only a cue at that end of the row gets the name. Groove and Instrumental share one too: it reads Groove beside a Buildup or Drop, Instrumental beside a Verse or Chorus, and **Groove / Instr.** when the other cues do not settle it. A Buildup beside a Verse or Chorus, with no Drop, reads **Buildup / Pre**: it may be a Pre-Chorus. Break and Breakdown share a color and both read Break. A section without a known color, or a cue whose color you changed to an unknown one, shows its number; a color that belongs to another section shows that section. Your own Hot Cues always show their number. With SHIFT, the section stays on the pad and the SHIFT action is written below it.
- **LOOP** while a loop is active, and a deck header that flashes red near the end of the track. The plate stays light while it flashes.

## Playing it

Click a pad, a mode button or SHIFT: it does what the same control does on the MX2. Holding the mouse holds the pad. Shift-click a pad for its SHIFT action.

Click **SHIFT** to turn it on for the next pad or mode button. Push it up to lock it: the key stays up, its lamp lights and a padlock shows. A click, a push down, or SHIFT pressed and released on that deck of the MX2 lets it go.

With djay's Shift + Hot Cue setting on (Settings → MIDI Devices → Phrase Triggers), a short Shift-click on a hot cue pre-triggers or pre-aligns it; Shift-click and keep the mouse button down to delete it, like holding SHIFT and the pad on the MX2. A click does not bring Companion in front of djay.

## Making it yours

- Drag an edge to resize; names and pads scale. A tall window stacks the two decks. S, M and L are ready-made sizes.
- Opacity goes from 25 to 100%.
- Show both decks, or only the left or right one. **Pads only** hides the mode buttons.
- The padlock fixes the overlay's place and size; click it again to unlock. The pads, mode buttons and SHIFT still play while it is locked.
- **Open with the connection** shows it each time you start the connection.
- On macOS it remembers its place and size. It is made to stay above djay in full screen too, but this has not been checked yet.

## How it works

The bridge adds each pad's light to `bridge-status.json` and the overlay reads it as soon as it changes. Clicks go through `overlay-press.request` to the bridge, which plays them like pads pressed on the controller and releases any hold the window stops renewing for 1.5 seconds. Effect names are read, never written, from djay's own preferences (`DJInstantFXType1` to `8`).
