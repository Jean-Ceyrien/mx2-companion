#!/usr/bin/env python3
"""Measured MX2 MIDI -> stateful virtual djay endpoint, with feedback routing.

No HID writes or SysEx. Modes are bridge design choices, not recovered Traktor code.
"""
import argparse
import os
import json
from pathlib import Path
import signal
import subprocess
import sys
import time
import threading

from summarize_midi import Stream
from mx2_runtime_lock import acquire_lock
import mx2_options
from mx2_pad_game import PadGame
import mx2_light_show
import mx2_overlay
from mx2_pickup import AMOUNT_ADDRESSES, STEM_ADDRESSES, Pickup
from mx2_pad_layout import MODES as PAD_MODES, STEM_HOLD

ROOT = Path(__file__).resolve().parent.parent
STEMS_EQ = 56
STEMS = 48  # Deck-channel notes/CCs 48-51: stems 1-4 rows of the mapping (Stems layout).
RIPPLE_PER_TICK = 0.004  # Jog ripple growth per jog tick: about a quarter turn to cover the deck (tune on hardware).
LIBRARY = {30: 52, 6: 53, 7: 54}  # Swapped library buttons: knob push, preview, view -> notes 52-54.
# Pads managed by djay (ReloopBuddy class): djay's mode notes on channels 4/5, in its modifier1 order:
# hot cue, auto loop, instant FX, sampler, slicer, bounce loop, Neural Mix, looper.
DJAY_PAD_MODES = (0, 17, 2, 11, 15, 9, 8, 18)
EFFECTS_MODE = PAD_MODES.index('effects')  # The bridge's own mode: pad notes 16-23 (pad_mode 1), djay stays in its last mode.
DJAY_MODE_BUTTONS = {16: (0, 1), 17: (6, 2), 18: (3, 7), 19: (5, 4)}  # Default: mode button -> (mode, SHIFT mode).
DJAY_BUTTON_NAMES = {16: 'hotcue', 17: 'stems', 18: 'pattern', 19: 'flux_loop'}  # mx2_options djay_<name>[_shift].
# Deck note that shows the mode's tool on djay's screen (mapping: 56 cues, 57 Neural Mix, 58 FX, 59 loops).
# djay has no sampler or looper tool for a controller.
DJAY_MODE_TOOLS = (56, 59, 58, None, 59, 59, 57, None, 58)
EFFECTS_SETTLE = 0.6  # Seconds djay may take to answer the bridge opening its effects tool.
DJAY_MODE_ACTIVE = 0x5c  # djay lights the active mode note with 0x5c, the others with 0x70.
FAVORITE = 4  # Deck note: a tap focuses the queue; held, BROWSE selects sources.
PREVIEW_SKIP = 22  # Deck+SHIFT CC: move through the previewed track, 20 s per message (fixed by djay).
PREVIEW_PART = 23  # Deck+SHIFT CC: previous/next part of the previewed track.
FX_TAB = 41  # Channel 15 CC: tab of djay's on-screen FX bar, by djay's own tool numbers.
INSTANT_TAB, MANUAL_TAB = 12, 13
LOOP_END = 21  # Deck CC: jog turns that move the end of the active loop.
MAGIC_CUES = 60  # Deck note: djay's Magic Cue Points on/off, and its state.
STEM_VOLUME = 100  # Deck CCs 100-103: djay stem channel 1-4 volume (Traktor preset, LOOP MOVE on a held Stems pad).
STEM_VOLUME_STEP = 6  # Per LOOP MOVE click: Traktor's StemDeckStreams encoderStep 0.05 of 127.


class Router:
    def __init__(self, profile, native=False):
        self.profile = profile['controls']
        self.names = {(c['channel'], c['family'], c['number']): n for n, c in self.profile.items()}
        self.shift = [False, False]
        self.loop_jog = [False, False]  # SHIFT + MOVE push on an active loop: the jog moves the loop's end.
        self.pickup = Pickup()
        self.pad_game = PadGame()
        self.game_buttons = {}
        self.game_held = set()
        self.pad_mode = [0, 0]
        self.djay_pads = False  # Option: djay manages the pads; pad_mode is 0, or 1 in Effects.
        self.djay_mode = [0, 0]
        self.djay_buttons = dict(DJAY_MODE_BUTTONS)
        self.stem_hold = False  # Traktor preset: a held Stems pad 5-8 turns LOOP MOVE into that stem's volume.
        self.held_stem = [None, None]
        self.effects_until = [0.0, 0.0]
        self.favorite = [None, None]  # FAVORITE per deck: None = up, True = held, False = held and BROWSE turned.
        self.pad_touch = None  # Last physical pad press [deck, pad, shift, count]: Companion's Pads page follows it.
        self.press = None  # Last button pressed [control name, SHIFT held, count]: LED colors paints it.
        self.touched = None  # Last control pressed or moved, same shape: Controls follows the MX2 with it.
        self.learn_until = 0.0  # While Companion's LED colors page paints from the MX2, presses stay out of djay.
        self.learn_held = set()
        # ponytail: starts at full and only knows its own turns; a change made in djay's window is not read back.
        self.stem_volume = {}
        self.vinyl = [True, True]
        self.fx_mode = 4  # Filter
        self.stems = False  # Stems layout: deck FX buttons/knobs 1-4 drive djay's stems instead.
        self.stems_eq = False
        self.fixed_eq = False  # Option: HIGH/MID/LOW drive the deck EQ (CC 52-54), not djay's EQ/N mixer knobs.
        self.fx_kill_held = set()
        self.shift_wetdry = False  # Option: SHIFT + FX knobs 2-4 set each FX's own wet/dry.
        self.browse_inverted = False  # Option: turn BROWSE the other way.
        self.preview_speed = 1  # Option: 20 s preview steps per SHIFT + BROWSE click, 0 = by song part.
        self.library_swapped = False  # Option: knob push = panels, ▶ = load, VIEW = preview.
        self.held = {}  # physical address -> virtual address at press (release cannot drift)
        self.feedback_cache = {}
        self.last_led = {}
        self.input_count = self.feedback_count = self.unknown_count = 0
        self.activity = 0  # Presses and moves only (releases don't count): ends the idle light show.
        self.native = native
        self.led_policy = None  # Native mode: NativeLEDs, which knows the pads' colors.
        self.interactive_show = False
        self.show_active = False
        self.live_show_mode = None
        self.active_show_mode = None
        self.jog_show_reset = 'both'
        self.jog_color_names = ['cycle', 'cycle']  # Jog trail color per deck, from mx2_options.
        self.last_show_jog = [0.0, 0.0]
        self.show_jog_ticks = [0, 0]
        self.show_jog_touch = [False, False]
        self.show_jog_reach = [0.0, 0.0]  # Jog ripple: grows as a jog turns, shrinks in show_frame.
        self.show_speed = 1.0
        self.show_palette = 0
        self.show_brightness = 1  # 0 low (all dim), 1 normal, 2 high (trails lit too).
        self.show_loop_size = 'palette_left'
        self.show_order = mx2_options.SHOW_ORDER
        self.lighting_held = set()
        self.undercarriage_controls = False
        self.under_level = None
        self.under_solid = None
        self.under_default_solid = True
        self.under_preference = None
        self.show_requested = False  # SHIFT + MIC asks the LED renderer to start the light show.

    def led(self, channel, number, value, force=False):
        value = 127 if value else 0
        key = (channel, number)
        if not force and self.last_led.get(key) == value:
            return []
        self.last_led[key] = value
        return [('hardware', [0x90 | channel, number, value])]

    def refresh_modes(self):
        out = []
        for d in range(2):
            out += self.led(d, 12, self.shift[d])
            out += self.led(d, 10, self.vinyl[d] or self.loop_jog[d])  # Both lit: the jog adjusts the loop.
            out += self.led(d, 11, not self.vinyl[d] or self.loop_jog[d])
            for mode in range(4):
                lit = self.djay_mode[d] in self.djay_buttons[16 + mode] if self.djay_pads else self.pad_mode[d] == mode
                if self.shift[d] and self.toggles_magic_cues(16 + mode):  # SHIFT held: the button shows Magic Cues.
                    lit = self.feedback_cache.get((d, MAGIC_CUES), 0)
                out += self.led(d, 16 + mode, lit)
            for pad in range(8):
                key = (6 + d, self.pad_mode[d] * 16 + pad)
                # A held pad remains visibly active until its corresponding release.
                pressed = any(k[0] == d and k[2] == 20 + pad for k in self.held)
                out += self.led(d, 20 + pad, pressed or self.feedback_cache.get(key, 0))
        for mode in range(5):
            out += self.led(4, mode, self.fx_mode == mode)
        for d in range(2):
            out += self.led(d + 2, 2, self.channel_fx_light(d + 4))
        return out

    def open_hot_cues(self, d):
        self.held_stem[d], self.pad_mode[d], self.djay_mode[d] = None, 0, PAD_MODES.index('hotcue')
        notes = [(0x94, DJAY_PAD_MODES[0]), (0x90, DJAY_MODE_TOOLS[0])] if self.djay_pads else [(0x90, 16), (0x90, 56)]
        return [('virtual', [status + d - up, number, 0 if up else 127]) for status, number in notes for up in (0, 16)]

    def toggles_magic_cues(self, number):
        """SHIFT + this mode button: always HOTCUES with Companion's banks, the user's choice with djay's modes."""
        return self.djay_buttons[number][1] == 'magic_cues' if self.djay_pads else number == 16

    def channel_fx_light(self, strip):
        if self.stems_eq and self.fx_mode == 3:
            return all(self.feedback_cache.get((strip, slot), 0) for slot in (41, 42, 43))
        return self.feedback_cache.get((strip, 40 + (0 if self.fx_mode == 4 else self.fx_mode + 1)), 0)

    def apply_options(self, options):
        self.pickup.set_enabled(options.get('pickup') == 'on')
        self.pickup.set_crossfader(options.get('crossfader_pickup') == 'on')
        self.shift_wetdry = options.get('shift_knobs') == 'wetdry'
        self.fixed_eq = options.get('mixer_eq') == 'fixed'
        self.library_swapped = options.get('library_buttons') == 'swapped'
        self.browse_inverted = options.get('browse_direction') == 'inverted'
        self.preview_speed = options.get('preview_speed', 1)
        djay_pads = self.native and options.get('pad_engine', 'companion') != 'companion'
        self.stem_hold = djay_pads and options.get('pad_engine') == 'traktor'
        for number, name in DJAY_BUTTON_NAMES.items():
            default = DJAY_MODE_BUTTONS[number]
            self.djay_buttons[number] = tuple(
                PAD_MODES.index(options[key]) if options.get(key) in PAD_MODES
                else 'magic_cues' if options.get(key) == 'magic_cues' else fallback
                for key, fallback in ((f'djay_{name}', default[0]), (f'djay_{name}_shift', default[1])))
        switched = djay_pads != self.djay_pads
        self.djay_pads = djay_pads
        if switched:
            self.pad_mode = [0, 0]
        if switched and djay_pads:
            for d in range(2):  # djay keeps its mode; read its last mode LED.
                active = [m for m, n in enumerate(DJAY_PAD_MODES) if self.feedback_cache.get((4 + d, n)) == DJAY_MODE_ACTIVE]
                self.djay_mode[d] = active[0] if active else 0
        self.interactive_show = self.native and options.get('interactive_show') == 'on'
        self.undercarriage_controls = self.native and options.get('undercarriage_controls') == 'on'
        self.jog_show_reset = options.get('jog_show_reset', 'both')
        self.show_loop_size = options.get('show_loop_size', 'palette_left')
        order = options.get('show_order')
        self.show_order = order if mx2_options.valid('show_order', order) else mx2_options.SHOW_ORDER
        self.jog_color_names = [options.get(f'jog_color_{side}', 'cycle') for side in ('left', 'right')]
        preference = (options.get('jog_ring'), options.get('jog_ring_revision'))
        if preference != self.under_preference:
            self.under_preference = preference
            self.under_solid = None
        self.under_default_solid = options.get('jog_ring') != 'meter'
        if not self.undercarriage_controls:
            self.under_level = self.under_solid = None
        eq = options.get('layout') == 'stems' and options.get('stems_eq') == 'on'
        if self.stems_eq != eq:
            self.pickup.relock(STEM_ADDRESSES | AMOUNT_ADDRESSES)
        self.stems_eq = eq
        return self.set_stems(options.get('layout') == 'stems') + (self.refresh_modes() if switched else [])

    def set_stems(self, on):
        """Switch the deck FX unit between FX and stems; relight its buttons from djay's last state."""
        if self.stems != on:
            self.pickup.relock(STEM_ADDRESSES | AMOUNT_ADDRESSES)
        self.stems = on
        out = []
        for d in range(2):
            for button in range(4):
                number = STEMS + button if on else button
                out += self.led(d, button, self.feedback_cache.get((d, number), 0))
        return out

    @property
    def jog_colors(self):
        """Fixed trail color enum per deck, None = cycle."""
        return [None if name == 'cycle' else getattr(mx2_light_show, name.upper()) for name in self.jog_color_names]

    def reset_jogs(self):
        return [('virtual', [0x80 | d, n, 0]) for d in range(2) for n in (33, 34, 35)]

    def release(self, key):
        dest = self.held.pop(key, None)
        return [] if dest is None else [('virtual', [0x80 | dest[0], dest[1], 0])]

    def lighting_input(self, key, note, number, value, pressed):
        channel = key[0]
        if note and not pressed and key in self.lighting_held:
            self.lighting_held.discard(key)
            if channel < 2 and number == 33:
                self.show_jog_touch[channel] = False
            return True
        if note and pressed and self.undercarriage_controls and channel == 4 and number < 4 and any(self.shift):
            if key not in self.lighting_held:
                if number == 3:
                    solid = self.under_default_solid if self.under_solid is None else self.under_solid
                    self.under_solid = not solid
                else:
                    # Hardware levels 0 and 1 are visually almost identical.
                    self.under_level = (-1, 0, 2)[number]
                self.lighting_held.add(key)
            return True
        if not (self.interactive_show and self.show_active):
            return False
        if channel < 2 and not note and number in (16, 17, 18, 19):
            ticks = value - 64
            if number == 16:  # BROWSE steps this deck's jog trail color: cycle, then each color (idea by cslacks).
                choices = mx2_options.CHOICES['jog_color_left']
                index = choices.index(self.jog_color_names[channel]) + (1 if ticks > 0 else -1)
                self.jog_color_names[channel] = choices[index % len(choices)]
            elif number == 17:
                self.show_speed = min(3.0, max(0.35, self.show_speed + ticks / 20))
            elif number == 18 and channel == (1 if self.show_loop_size == 'palette_left' else 0):  # Brightness deck.
                self.show_brightness = min(2, max(0, self.show_brightness + (1 if ticks > 0 else -1)))
            elif number == 18:
                self.show_palette = (self.show_palette + ticks) % len(mx2_light_show.RAINBOW)
            else:
                self.show_jog_ticks[channel] = (self.show_jog_ticks[channel] + ticks) % 192
                self.show_jog_reach[channel] = min(2.0, self.show_jog_reach[channel] + abs(ticks) * RIPPLE_PER_TICK)
                self.last_show_jog[channel] = time.monotonic()
            return True
        if not (note and pressed):
            return False
        order = self.show_order  # Slot n (1-based) opens show order[n - 1].
        if channel == 4 and number == 4:
            self.live_show_mode = order[16]
        elif channel < 2 and number < 4:
            self.live_show_mode = order[channel * 4 + number]
        elif channel < 2 and number == 28:  # CUE ◀ ▶ steps through the slots, the ones past FILTER included.
            current = self.live_show_mode or self.active_show_mode or order[0]
            slot = order.index(current) if current in order else 0
            self.live_show_mode = order[(slot + (-1 if channel == 0 else 1)) % len(order)]
        elif channel < 2 and number == 33:
            self.show_jog_touch[channel] = True
            self.last_show_jog[channel] = time.monotonic()
        elif channel < 2 and 20 <= number <= 27:
            self.live_show_mode = order[channel * 8 + number - 20]
        else:
            return False
        self.lighting_held.add(key)
        return True

    def input(self, status, data):
        family, channel = status & 0xf0, status & 0x0f
        if family not in (0x80, 0x90, 0xb0) or len(data) != 2:
            return []
        number, value = data
        note = family in (0x80, 0x90)
        key = (channel, 0x90 if note else family, number)
        name = self.names.get(key)
        if name is None:
            self.unknown_count += 1
            return []
        self.input_count += 1
        pressed = family == 0x90 and value > 0
        if pressed or not note:
            shift = self.shift[channel] if channel < 2 else any(self.shift)
            # Every press counts, so pressing the same button again shows it again; a turning knob counts once.
            if pressed or not (self.touched and self.touched[0] == name and self.touched[1] == shift):
                self.touched = [name, shift, (self.touched or [0, 0, 0])[2] + 1]
        if key in self.learn_held:
            if not pressed:
                self.learn_held.discard(key)
            return []
        if pressed and note:
            shift = self.shift[channel] if channel < 2 else any(self.shift)
            self.press = [name, shift, (self.press or [0, 0, 0])[2] + 1]
            if time.monotonic() < self.learn_until and not (channel < 2 and number == 12):  # SHIFT still works.
                self.learn_held.add(key)
                return []
        if key in self.game_held:
            if not pressed:
                self.game_held.discard(key)
            return []
        if self.pad_game.active:
            if pressed:
                self.game_held.add(key)
                if channel < 2 and number == 12:
                    self.pad_game.stop()
                else:
                    led = self.game_buttons.get((channel, number))
                    if led is not None:
                        self.pad_game.press(led, time.monotonic())
            return []
        if not pressed and key in self.fx_kill_held:
            self.fx_kill_held.discard(key)
            return []
        if self.lighting_input(key, note, number, value, pressed):
            return []
        if pressed or not note:
            self.activity += 1
        out = self.route(key, name, value, pressed)
        return out + self.fx_tab(channel, number) if pressed and self.djay_pads else out

    def fx_tab(self, channel, number):
        """djay's FX bar follows the last press: Instant FX pads, or a manual FX button."""
        if channel < 2:
            instant = 16 <= number <= 27 and self.djay_mode[channel] == PAD_MODES.index('instant_fx')
            manual = number < 4 and (self.shift[channel] or not self.stems)
        else:  # Mixer FX 1-3, and FX4 where it means all of them.
            instant = False
            button = number < 5 if channel == 4 else number == 2  # On channels 2 and 3, only ON: 3 is the headphones.
            manual = button and self.fx_mode < 3 + self.stems_eq or channel < 4 and number < 2
        return [('virtual', [0xbf, FX_TAB, INSTANT_TAB if instant else MANUAL_TAB])] if instant or manual else []

    def route(self, key, name, value, pressed):
        channel, family, number = key
        note = family == 0x90
        if channel < 2:
            d = channel
            if note and number == 12:
                self.shift[d] = pressed
                return self.refresh_modes()
            if note and number in (10, 11, 16, 17, 18, 19):
                out = []
                if pressed:
                    if number in (10, 11):
                        self.vinyl[d] = number == 10
                        self.loop_jog[d] = False
                        # Clear djay seek/pitch-bend modes left latched by older configurations.
                        out += [('virtual', [0x80 | d, n, 0]) for n in (34, 35)]
                        if not self.vinyl[d]:
                            out += self.release((d, 0x90, 33))
                    elif self.shift[d] and self.toggles_magic_cues(number):
                        # On other pads, Magic Cues come on and the Hot Cues pads that show them open.
                        elsewhere = self.djay_mode[d] != PAD_MODES.index('hotcue') if self.djay_pads else self.pad_mode[d] != 0
                        if not (elsewhere and self.feedback_cache.get((d, MAGIC_CUES), 0)):
                            out += [('virtual', [0x90 | d, MAGIC_CUES, 127]), ('virtual', [0x80 | d, MAGIC_CUES, 0])]
                        if elsewhere:
                            out += self.open_hot_cues(d)
                    elif self.djay_pads:
                        self.djay_mode[d] = self.djay_buttons[number][self.shift[d]]
                        self.held_stem[d] = None
                        self.pad_mode[d] = int(self.djay_mode[d] == EFFECTS_MODE)
                        if not self.pad_mode[d]:
                            mode_note = DJAY_PAD_MODES[self.djay_mode[d]]
                            out += [('virtual', [0x94 + d, mode_note, 127]), ('virtual', [0x84 + d, mode_note, 0])]
                        if self.djay_mode[d] == EFFECTS_MODE:
                            self.effects_until[d] = time.monotonic() + EFFECTS_SETTLE
                        tool = DJAY_MODE_TOOLS[self.djay_mode[d]]
                        if tool is not None:
                            out += [('virtual', [0x90 | d, tool, 127]), ('virtual', [0x80 | d, tool, 0])]
                    else:
                        self.pad_mode[d] = number - 16
                        # Tell djay too (padMode* rows): unlocks its "Pad mode for Stems" option.
                        # Notes 56-59: djay's on-screen tool follows the bank (selectTool1*Section).
                        for echo in (number, number + 40):
                            out += [('virtual', [0x90 | d, echo, 127]), ('virtual', [0x80 | d, echo, 0])]
                return out + self.refresh_modes()
            if note and number == 31 and pressed and (self.loop_jog[d] or (self.shift[d] and self.feedback_cache.get((d, 32), 0))):
                self.loop_jog[d] = not self.loop_jog[d]
                return (self.release((d, 0x90, 33)) if self.loop_jog[d] else []) + self.refresh_modes()
            if self.loop_jog[d] and not note and number == 19:
                return [('virtual', [0xb0 | d, LOOP_END, value])]
            dest_channel, dest_number = d + (2 if self.shift[d] else 0), number
            if note and pressed and 20 <= number <= 27 and (d, 0x90, number) not in self.held:
                self.pad_touch = [d, number - 20, self.shift[d], (self.pad_touch or [0, 0, 0, 0])[3] + 1]
            if self.stem_hold and self.djay_mode[d] == PAD_MODES.index('neural_mix'):
                if note and number - 20 in STEM_HOLD and not self.shift[d]:
                    self.held_stem[d] = STEM_HOLD[number - 20] if pressed else None
                elif not note and number == 17 and self.held_stem[d] is not None and not self.shift[d]:
                    stem = self.held_stem[d]
                    level = self.stem_volume.get((d, stem), 127) + (value - 64) * STEM_VOLUME_STEP
                    self.stem_volume[(d, stem)] = level = max(0, min(127, level))
                    return [('virtual', [0xb0 | d, STEM_VOLUME + stem - 1, level])]
            if note and 20 <= number <= 27:
                dest_channel = 6 + d + (2 if self.shift[d] else 0)
                dest_number = self.pad_mode[d] * 16 + number - 20
            if note and number == 33:
                dest_channel = d  # Scratch touch must always release to this same route.
                if pressed and (not self.vinyl[d] or self.shift[d] or self.loop_jog[d]):
                    return []
            if note and number == FAVORITE and (self.favorite[d] is not None or pressed and not self.shift[d]):
                tap, self.favorite[d] = self.favorite[d], True if pressed else None
                return self.tap(d, FAVORITE) if tap and not pressed else []
            if not note and number == 19 and not self.shift[d] and (d, 0x90, 33) not in self.held:
                # Untouched (or CDJ-mode) turns nudge via pitchBendMove on CC 20; sending them to
                # scratchingMove made djay freeze when switching from scratch to jog.
                dest_number = 20
            if not note and number == 16:
                if self.favorite[d] is not None:
                    self.favorite[d] = False
                    dest_channel = d + 2  # Sources.
                elif self.shift[d]:  # Always: djay doesn't tell whether a preview is playing.
                    # djay moves back on 65; right must go forward (seen on the MX2).
                    target = PREVIEW_SKIP if self.preview_speed else PREVIEW_PART
                    return [('virtual', [0xb0 | (d + 2), target, 128 - value])] * (self.preview_speed or 1)
                if self.browse_inverted:
                    value = 128 - value
            if note and number in LIBRARY and (self.library_swapped or (number == 30 and self.shift[d])):  # SHIFT + push: back.
                dest_number = LIBRARY[number]
            if self.stems and not self.shift[d]:
                if note and number < 4:
                    dest_number = STEMS + number
                elif not note and 32 <= number <= 35:
                    dest_number = (STEMS_EQ if self.stems_eq else STEMS) + number - 32
            elif self.shift[d] and self.shift_wetdry and not note and 33 <= number <= 35:
                dest_number = number + 16  # SHIFT CCs 49-51: FX 1-3 wet/dry rows.
            elif self.stems and note and 1 <= number <= 3:
                dest_channel = d  # SHIFT + 2-4 turn FX 1-3 on/off (stems took the normal layer).
        elif channel in (2, 3):
            dest_channel, dest_number = channel + 2, number
            if self.fixed_eq and not note and 33 <= number <= 35:
                dest_number = number + 19
            shift = self.shift[channel - 2]
            if note and number == 2 and pressed:
                if key in self.fx_kill_held:
                    return []
                if self.stems_eq and self.fx_mode == 3:  # All FX: the missing ones on, or all off.
                    self.fx_kill_held.add(key)
                    # Each FX toggle is addressed separately. An unknown state counts as off.
                    off = [n for n in (41, 42, 43) if not self.feedback_cache.get((dest_channel, n), 0)]
                    return self.tap(dest_channel, *(off or (41, 42, 43)))
                if shift and self.fx_mode < 3 and not self.undercarriage_controls:
                    self.fx_kill_held.add(key)
                    return self.tap(channel, 49 + self.fx_mode)  # Previous effect of the selected FX.
            if not note and number == 36:
                numbers = [{4: 36, 0: 37, 1: 38, 2: 39, 3: 36}[self.fx_mode]]
                if self.stems and shift and self.fx_mode < 3:
                    numbers = [49 + self.fx_mode]  # Stems: SHIFT + AMOUNT moves the FX slider (deck knobs are stems).
                if self.stems_eq and self.fx_mode == 3:
                    numbers = [49, 50, 51] if shift else [37, 38, 39]
                value = self.sweep(name, value)
                # One knob, several functions: those it isn't moving wait for it again, so SHIFT never makes them jump.
                self.pickup.relock([a for a in AMOUNT_ADDRESSES if a[0] == dest_channel and a[1] not in numbers])
                return [('virtual', [0xb0 | dest_channel, n, value]) for n in numbers
                        if self.pickup.accept((dest_channel, n), value)]
            if note and number == 2:
                dest_number = 40 + (0 if self.fx_mode == 4 else self.fx_mode + 1)
            if self.djay_pads and note and number == 0:
                dest_number = 41  # Note 0 selects djay's hot cue mode; 41 is the same FX1 toggle.
        else:
            if note and number < 5:
                if pressed and self.fx_mode != number:
                    self.fx_mode = number
                    self.pickup.relock(AMOUNT_ADDRESSES)
                out = []
                if pressed and number < 3:  # SHIFT + FX1-3: that deck's next effect.
                    for d in range(2):
                        if self.shift[d]:
                            out += self.tap(d + 2, number + 1)
                return out + self.refresh_modes()
            if note and number == 5 and any(self.shift):  # SHIFT + MIC: light show, mic untouched.
                self.show_requested = self.show_requested or pressed
                return []
            dest_channel, dest_number = 15, number
        if note:
            if not pressed:
                out = self.release(key)
                return out + self.refresh_modes()
            if key in self.held:  # Touch sensors can repeat on-events; don't retrigger actions.
                return []
            self.held[key] = (dest_channel, dest_number)
            return [('virtual', [0x90 | dest_channel, dest_number, value])] + self.refresh_modes()
        value = self.sweep(name, value)
        if not self.pickup.accept((dest_channel, dest_number), value):
            return []
        return [('virtual', [0xb0 | dest_channel, dest_number, value])]

    def sweep(self, name, value):
        """Normalize absolute pots using the full visually confirmed sweep. Relative 63/65
        must be preserved; interpreting them as absolute would reverse encoder behavior."""
        c = self.profile[name]
        if c['values'] == [63, 65]:
            return value
        low, high = c['min'], c['max']
        return max(0, min(127, round((value - low) * 127 / (high - low))))

    @staticmethod
    def tap(channel, *numbers):
        return [('virtual', data) for n in numbers for data in ([0x90 | channel, n, 127], [0x80 | channel, n, 0])]

    def feedback(self, status, data):
        family, ch = status & 0xf0, status & 15
        if len(data) != 2:
            return []
        number, value = data
        if family == 0xb0:
            self.pickup.feedback(ch, number, value)
            return []
        if family not in (0x80, 0x90):
            return []
        value = 0 if family == 0x80 else value
        self.feedback_count += 1
        previous = self.feedback_cache.get((ch, number))
        self.feedback_cache[(ch, number)] = value
        if ch in (0, 1):
            if number == MAGIC_CUES:
                return self.refresh_modes()
            if number == 32 and not value and self.loop_jog[ch]:  # The loop ended: the jog plays the deck again.
                self.loop_jog[ch] = False
                return self.led(ch, 32, 0) + self.refresh_modes()
            if number < 4 or STEMS <= number < STEMS + 4:  # FX unit buttons show the active layout.
                if (number >= STEMS) != self.stems:
                    return []
                number %= STEMS
            return self.led(ch, number, value)
        if ch in (6, 7):
            d = ch - 6
            if number // 16 == self.pad_mode[d] and number % 16 < 8:
                return self.led(d, 20 + number % 16, value)
        if ch in (4, 5) and self.djay_pads:
            if number in DJAY_PAD_MODES:
                # In Effects, djay repeating the mode it is still in changes nothing.
                # Entering Effects opens djay's effects tool, and djay may answer with its Instant FX mode: not the user's choice.
                echo = number == DJAY_PAD_MODES[PAD_MODES.index('instant_fx')] and time.monotonic() < self.effects_until[ch - 4]
                if value != DJAY_MODE_ACTIVE or (self.pad_mode[ch - 4] and (previous == value or echo)):
                    return []
                self.pad_mode[ch - 4] = 0
                self.djay_mode[ch - 4] = DJAY_PAD_MODES.index(number)
                return self.refresh_modes()
            if number == 41:
                return self.led(ch - 2, 0, value) + self.led(ch - 2, 2, self.channel_fx_light(ch))
        if ch in (4, 5):
            if number in (0, 1, 3):
                return self.led(ch - 2, number, value)
            if 40 <= number <= 44:
                return self.led(ch - 2, 2, self.channel_fx_light(ch))
        if ch == 15 and number == 5:
            return self.led(4, 5, value)
        return []

    def panic(self):
        self.pickup.relock(list(self.pickup.targets))
        out = []
        for key in list(self.held):
            out += self.release(key)
        self.shift = [False, False]
        self.favorite = [None, None]
        self.loop_jog = [False, False]
        self.lighting_held.clear()
        self.fx_kill_held.clear()
        self.game_held.clear()
        self.pad_game.stop()
        self.show_jog_touch[:] = [False, False]
        for (ch, number), value in list(self.last_led.items()):
            if value:
                out += self.led(ch, number, 0)
        return out

    def learn(self, seconds):
        """Paint from the MX2 for the next few seconds; Companion renews this while its LED page paints."""
        self.learn_until = time.monotonic() + max(0.0, min(float(seconds), 5.0))

    def pads_surface(self):
        """What the Pads page mirrors: each deck's mode, SHIFT, held pads and the last pad touched."""
        held = sorted([k[0], k[2] - 20] for k in self.held if k[0] < 2 and k[1] == 0x90 and 20 <= k[2] <= 27)
        return {'djay': self.djay_pads, 'djay_mode': list(self.djay_mode), 'pad_mode': list(self.pad_mode),
                'shift': list(self.shift), 'held': held, 'touch': self.pad_touch, 'press': self.press, 'touched': self.touched,
                **self.pad_lights(), 'learning': time.monotonic() < self.learn_until}

    def pad_lights(self):
        """For the overlay: each pad's [LED color, lit] (None: its bank's color), the lit mode buttons and the deck's warnings.
        djay blinks a pad by sending its light on and off, and turns it off when an effect ends: both show here."""
        policy = self.led_policy
        return {'lights': policy.pad_lights(self) if policy else
                [[[None, self.last_led.get((d, 20 + pad), 0) > 0] for pad in range(8)] for d in range(2)],
                'cue_colors': policy.cue_colors(self) if policy else None,
                'mode_lights': [[self.last_led.get((d, 16 + n), 0) > 0 for n in range(4)] for d in range(2)],
                'magic': [self.feedback_cache.get((d, MAGIC_CUES), 0) > 0 for d in range(2)],
                'looping': [self.feedback_cache.get((d, 32), 0) > 0 for d in range(2)],
                'ending': list(policy.end_warning) if policy else [False, False]}

    def snapshot(self):
        return {'pads': self.pads_surface(), 'shift': list(self.shift), 'pad_mode': list(self.pad_mode), 'vinyl': list(self.vinyl),
                'channel_fx_mode': self.fx_mode, 'held_notes': len(self.held),
                'pad_game': self.pad_game.snapshot(),
                'input_messages': self.input_count, 'feedback_messages': self.feedback_count,
                'unmapped_messages': self.unknown_count}


def main(resource_root=None, state_root=None, transport_command=None, argv=None):
    resources = Path(resource_root) if resource_root else ROOT
    state_dir = Path(state_root) if state_root else ROOT / 'evidence'
    state_dir.mkdir(parents=True, exist_ok=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path, default=resources / 'evidence/midi-profile.json')
    parser.add_argument('--log', type=Path, default=state_dir / 'bridge-live.jsonl')
    args = parser.parse_args(argv)
    lock = (state_dir / 'bridge.lock').open('a+')
    try:
        acquire_lock(lock)
    except BlockingIOError:
        lock.close()
        print('La passerelle MX2 est déjà lancée. Gardez la session existante ouverte.', file=sys.stderr)
        return 2
    lock.seek(0)
    lock.truncate()
    lock.write(str(os.getpid()))
    lock.flush()
    try:
        router = Router(json.loads(args.profile.read_text()))
        proc = subprocess.Popen(transport_command or [str(resources / 'tools/mx2-midi-transport')],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)
    except BaseException:
        lock.close()
        raise
    streams = {'input': Stream(), 'feedback': Stream()}
    stopping = threading.Event()
    send_lock = threading.RLock()
    router_lock = threading.RLock()
    log_lock = threading.RLock()
    ready = False
    initialized = False
    log = args.log.open('a')

    def record(row):
        nonlocal log
        with log_lock:
            log.write(json.dumps(row, separators=(',', ':')) + '\n')
            log.flush()
            if log.tell() > 20 * 1024 * 1024:  # Keep the newest 20 MB and one older file.
                log.close()
                args.log.replace(args.log.with_suffix('.old.jsonl'))
                log = args.log.open('a')

    def send(messages):
        with send_lock:
            if proc.stdin.closed:
                return
            for to, data in messages:
                proc.stdin.write(json.dumps({'to': to, 'bytes': data}) + '\n')
                if data[0] & 240 != 0xb0:
                    record({'event': 'route', 'to': to, 'bytes': data, 'unix_time': time.time()})
            if messages:
                proc.stdin.flush()

    def stop(signum, frame):
        if stopping.is_set():
            return
        stopping.set()
        def bound_shutdown():
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
        threading.Thread(target=bound_shutdown, daemon=True).start()
        try:
            with router_lock:
                send(router.panic())
            with send_lock:
                proc.stdin.close()  # Transport drains its serial command queue before EOF cleanup.
        except (BrokenPipeError, ValueError):
            pass

    heartbeat_stop = threading.Event()
    status_path = state_dir / 'bridge-status.json'
    def publish_status(running):
        with router_lock:
            snapshot = router.snapshot()
        state = dict(snapshot, running=running, mode='midi', pid=os.getpid(),
                     transport_pid=proc.pid, updated_unix_time=time.time(),
                     virtual_endpoint='MX2 for djay', ready=ready)
        temporary = status_path.with_suffix('.json.tmp')
        temporary.write_text(json.dumps(state, indent=2) + '\n')
        temporary.replace(status_path)

    options_path = state_dir / 'options.json'

    def heartbeat():
        options_stamp = None
        previous_pads, last_status = None, 0.0
        while not heartbeat_stop.is_set():
            try:
                stamp = options_path.stat().st_mtime_ns
            except OSError:
                stamp = None
            if stamp != options_stamp:  # Companion's layout switch applies without a restart.
                options_stamp = stamp
                options = mx2_options.load(options_path)
                with router_lock:
                    messages = router.apply_options(options)
                try:
                    send(messages)
                except (OSError, ValueError):
                    pass
            request = state_dir / 'stop.request'
            try:
                if request.exists() and request.read_text().strip() == str(os.getpid()):
                    request.unlink()
                    stop(None, None)
            except OSError:
                pass
            now = time.monotonic()
            with router_lock:
                pads = json.dumps(router.pads_surface())
            if pads != previous_pads or now - last_status > 1.0:  # The Pads page and the overlay follow at once.
                previous_pads, last_status = pads, now
                try:
                    publish_status(True)
                except OSError as error:
                    print('Status file unavailable: ' + str(error), file=sys.stderr, flush=True)
            heartbeat_stop.wait(0.05)

    heartbeat_thread = threading.Thread(target=heartbeat, daemon=True)
    heartbeat_thread.start()
    threading.Thread(target=mx2_overlay.run_reader, daemon=True,
                     args=(mx2_overlay.PressReader(state_dir / mx2_overlay.REQUEST), stopping, router_lock, router, send)).start()
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    record({'event': 'bridge_start', 'unix_time': time.time(), 'profile': str(args.profile)})
    try:
        for line in proc.stdout:
            row = json.loads(line)
            event = row.get('event')
            if event in streams and not stopping.is_set():
                with router_lock:
                    if event == 'feedback' and not initialized:
                        send(router.reset_jogs())
                        initialized = True
                    for status, data in streams[event].feed(row['bytes']):
                        messages = getattr(router, event)(status, data)
                        send(messages)
                record(row)
            elif event in ('ready', 'hardware_connected', 'hardware_unavailable', 'error', 'stopped'):
                record(row)
                print(json.dumps(row), flush=True)
                if event == 'ready':
                    ready = True
                with router_lock:
                    if ready and not stopping.is_set() and event in ('ready', 'hardware_connected'):
                        send(router.reset_jogs() + router.refresh_modes())
                    if event == 'hardware_unavailable':
                        send([(to, data) for to, data in router.panic() if to == 'virtual'])
        code = proc.wait()
        record({'event': 'bridge_exit', 'code': code, **router.snapshot()})
        return code
    finally:
        if proc.poll() is None:
            stop(None, None)
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill(); proc.wait(timeout=1)
        heartbeat_stop.set()
        heartbeat_thread.join(timeout=2)
        publish_status(False)
        log.close()
        proc.stdout.close()
        lock.close()


if __name__ == '__main__':
    sys.exit(main())
