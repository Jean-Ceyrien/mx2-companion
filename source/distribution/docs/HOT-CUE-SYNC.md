# Hot Cue color sync

Companion can show djay's Hot Cue colors on the pads, in Native mode, on Mac and Windows. It is off by default. When djay plays the pads (Pads page), they already use djay's colors. Hot Cue color sync was confirmed on the MX2 with djay Pro 6.0.1 and the Companion 0.8.1 test build.

1. Close any other MX2 bridge. Open **MX2 Companion**.
2. Select **Native**, then turn on **Sync Hot Cue colors with djay** in Options.
3. Start the connection. In the **djay mapping** card, click **Install** and complete the import in djay. If prompted, reopen djay with Companion still running.
4. In djay, select **Traktor MX2 - Native RGB Hot Cue Sync** for **MX2 for djay**. Recolor a cue on each deck.

**Windows:** Companion always runs in Native mode, so step 2 only needs the switch. Install and select **Traktor MX2 - Windows RGB Hot Cue Sync** instead. It uses the same colors and the same Windows feedback addresses as **Traktor MX2 - Windows RGB**. Hardware validation on Windows is listed in [Tested features and limitations](VALIDATION.md).

Color sync takes priority on Hot Cue pads. **Colorful LEDs** still applies to the other buttons, and empty cues use the existing pad colors. **Dimmed LEDs** lowers the brightness of synced cues. The idle light show temporarily takes over the LEDs and ends on the next controller action. The side-light meter and other pad modes keep their own colors. Stems layout, SHIFT FX controls, and library button settings retain their existing MIDI assignments.

Turn off the switch to return to the original LED behavior. Select the regular **Traktor MX2 - Native RGB** mapping in djay to restore the usual configuration. Run one MX2 bridge at a time.

See the [djay and MX2 color correspondence](HOT-CUE-COLORS.md) for all 16 swatches and white.
