"""Pads managed by djay: mapping variant, bridge routing and pad colors."""
import json
import plistlib
import unittest
from pathlib import Path

from build_djay_pads_mapping import build, build_windows
from mx2_bridge import DJAY_PAD_MODES, Router
from mx2_desktop import DJAY_PADS_MAPPING, HOTCUE_MAPPING, WINDOWS_DJAY_PADS_MAPPING, WINDOWS_HOTCUE_MAPPING
from mx2_native import NativeLEDs, PALETTE
from mx2_windows_feedback import decode_feedback

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    return plistlib.loads((ROOT / 'mappings' / (name + '.djayMidiMapping')).read_bytes())


def note(router, channel, number, pressed=True):
    return router.input((0x90 if pressed else 0x80) | channel, [number, 127 if pressed else 0])


class MappingTests(unittest.TestCase):
    def test_mac_mapping_layers_the_modes_on_the_pad_notes(self):
        base, mapping = load(HOTCUE_MAPPING), build(load(HOTCUE_MAPPING))
        self.assertEqual(mapping, load(DJAY_PADS_MAPPING))  # The shipped file is up to date.
        self.assertEqual(mapping['customClassName'], 'ReloopBuddy')
        self.assertEqual(mapping['padConfiguration'][0]['layeringMechanism'], 'software')
        pads = [r for r in mapping['controls'] if r['midiChannel'] in (6, 7)]
        self.assertEqual(len(pads), 2 * 9 * 8)
        # Effects isn't a djay mode: its own notes, whatever mode djay is in.
        effects = [r for r in mapping['controls'] if r['midiChannel'] in (6, 7, 8, 9) and r['midiData'] >= 16]
        self.assertEqual(len(effects), 4 * 8)
        self.assertFalse(any('condition' in r for r in effects))
        self.assertIn(('turntable2.echoTransitionEffect', 7, 16), {(r['keyPath'], r['midiChannel'], r['midiData']) for r in effects})
        for deck in (6, 7):
            for pad in range(8):
                for layer in (deck, deck + 2):  # Normal and SHIFT pads: one row per mode of this deck.
                    modes = sorted(r['condition'] for r in mapping['controls']
                                   if (r['midiChannel'], r['midiData']) == (layer, pad))
                    self.assertEqual(modes, [f'modifier{deck - 5} == {m}' for m in range(8)])
        keys = {r['keyPath'] for r in mapping['controls']}
        # Deck 2 has its own looper tracks; SHIFT + stem pad schedules the stem change like Shift-click in djay.
        self.assertIn('looper.track5.sample1.trigger', keys)
        self.assertIn('turntable2.unmixerGenericChannel1ScheduleActive', keys)
        self.assertIn('turntable1.autoLoop1BeatIntervalScheduled', keys)
        shift_bounce = [r['keyPath'] for r in mapping['controls']
                        if r['midiChannel'] == 8 and r.get('condition') == 'modifier1 == 5']
        self.assertEqual(shift_bounce[0], 'turntable1.bounceLoop1BeatInterval')
        # SHIFT + LOOP SIZE push: the loop of the size set by turning starts at the next section.
        shift_push = [r for r in mapping['controls'] if (r['midiChannel'], r['midiData'], r['midiMessageType']) == (3, 32, 1)]
        self.assertEqual([r['keyPath'] for r in shift_push], ['turntable2.autoLoopOnOffScheduled'])
        # Nothing else answers djay's mode notes; every other control is unchanged.
        mode_notes = [r for r in mapping['controls'] if r['midiChannel'] in (4, 5)
                      and r['midiMessageType'] == 1 and r['midiData'] in DJAY_PAD_MODES]
        self.assertEqual(mode_notes, [])
        kept = [r for r in base['controls'] if r['midiChannel'] not in (6, 7, 8, 9)
                and not (r['midiChannel'] in (4, 5) and r['midiMessageType'] == 1 and r['midiData'] == 0)
                and not (r['midiChannel'] in (0, 1) and r['midiMessageType'] == 1 and 56 <= r['midiData'] <= 59)]
        changed = lambda r: (r['midiChannel'], r['midiData'], r['midiMessageType']) in ((2, 32, 1), (3, 32, 1))
        self.assertEqual([r for r in mapping['controls'][:len(kept)] if not changed(r)],
                         [r for r in kept if not changed(r)])
        self.assertEqual(mapping['userInfo'], base['userInfo'])
        cue = next(r for r in pads if r['keyPath'] == 'turntable1.cueOrJumpIfAlreadySet1')
        tools = {(r['midiChannel'], r['midiData']): r['keyPath'] for r in mapping['controls']
                 if r['midiChannel'] < 2 and r['midiMessageType'] == 1 and 56 <= r['midiData'] <= 59}
        self.assertEqual(tools[(1, 58)], 'turntable2.selectTool1EffectsSection')
        self.assertEqual(len(tools), 8)
        self.assertEqual(cue['output'], {})  # djay's own cue colors (userInfo palette).

    def test_windows_mapping_moves_pad_feedback_to_the_loopback_channel(self):
        mapping = build_windows(load(WINDOWS_HOTCUE_MAPPING))
        self.assertEqual(mapping, load(WINDOWS_DJAY_PADS_MAPPING))
        for row in mapping['controls']:
            if row['midiChannel'] in (6, 7):
                out = row['output']
                self.assertEqual(out['midiChannel'], 14)
                self.assertEqual(decode_feedback(0x90 | 14, [out['midiData'], 1]),
                                 (0x90 | row['midiChannel'], [row['midiData'], 1]))


class PresetTests(unittest.TestCase):
    def test_traktor_preset_follows_traktor_pads(self):
        import mx2_pad_layout
        traktor = mx2_pad_layout.PRESETS['traktor']
        self.assertEqual(traktor['neural_mix']['normal'][:4], ['stem_mute4', 'stem_mute3', 'stem_mute2', 'stem_mute1'])
        self.assertEqual(traktor['bounce_loop']['normal'], ['roll_003125', 'roll_00625', 'roll_0125', 'roll_025',
                                                           'roll_05', 'roll_1', 'roll_2', 'roll_4'])
        self.assertEqual(traktor['hotcue'], mx2_pad_layout.DEFAULT['hotcue'])
        rows = build(load(HOTCUE_MAPPING), traktor)['controls']
        self.assertIn({'keyPath': 'turntable2.unmixerGenericChannel4Volume', 'midiChannel': 1, 'midiData': 103,
                       'midiMessageType': 3}, rows)

    def test_each_preset_keeps_its_own_changes(self):
        import tempfile
        import mx2_pad_layout
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'pad-layout.json'
            path.write_text(json.dumps({'hotcue': {'shift': ['none'] * 8}}))  # Before presets: djay Pro changes.
            self.assertEqual(mx2_pad_layout.load(path)['hotcue']['shift'], ['none'] * 8)
            layout = mx2_pad_layout.load(path, 'traktor')
            self.assertEqual(layout, mx2_pad_layout.PRESETS['traktor'])
            layout['slicer']['normal'][0] = 'none'
            mx2_pad_layout.save(path, layout, 'traktor')
            self.assertEqual(mx2_pad_layout.load(path)['hotcue']['shift'], ['none'] * 8)
            self.assertEqual(mx2_pad_layout.load(path)['slicer'], mx2_pad_layout.DEFAULT['slicer'])
            self.assertEqual(mx2_pad_layout.load(path, 'traktor')['slicer']['normal'][0], 'none')


class RouterTests(unittest.TestCase):
    def setUp(self):
        self.router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()), native=True)
        self.router.apply_options({'pad_engine': 'djay'})

    def virtual(self, out):
        return [m for kind, m in out if kind == 'virtual']

    def test_mode_buttons_select_djay_modes_with_shift_for_the_second_mode(self):
        # STEMS: Neural Mix, and djay's screen shows the Neural Mix tool (deck note 57).
        self.assertEqual(self.virtual(note(self.router, 0, 17)),
                         [[0x94, 8, 127], [0x84, 8, 0], [0x90, 57, 127], [0x80, 57, 0]])
        note(self.router, 0, 17, False)
        note(self.router, 1, 12)  # Right SHIFT.
        self.assertEqual(self.virtual(note(self.router, 1, 18)), [[0x95, 18, 127], [0x85, 18, 0]])  # Looper: no tool.
        note(self.router, 1, 18, False)
        self.assertEqual(self.virtual(note(self.router, 1, 19))[:2], [[0x95, 15, 127], [0x85, 15, 0]])  # Slicer.
        self.assertEqual(self.router.djay_mode, [6, 4])
        self.assertEqual(self.router.pad_mode, [0, 0])

    def test_pads_always_play_the_djay_pad_notes(self):
        note(self.router, 0, 18)
        self.assertEqual(self.virtual(note(self.router, 0, 23)), [[0x96, 3, 127]])
        note(self.router, 0, 23, False)
        note(self.router, 0, 12)
        self.assertEqual(self.virtual(note(self.router, 0, 23)), [[0x98, 3, 127]])

    def test_mode_leds_follow_djay_and_fx1_moves_off_the_mode_note(self):
        self.router.feedback(0x95, [DJAY_PAD_MODES[4], 0x5c])  # djay: right deck in Slicer.
        self.assertEqual(self.router.djay_mode[1], 4)
        self.assertEqual(self.router.last_led[(1, 19)], 127)  # FLUX LOOP (Bounce Loop / SHIFT: Slicer).
        self.assertEqual(self.router.last_led[(1, 16)], 0)
        self.router.feedback(0x95, [DJAY_PAD_MODES[4], 0x70])  # Inactive LEDs change nothing.
        self.assertEqual(self.router.djay_mode[1], 4)
        self.router.feedback(0x94, [0, 0x5c])  # Mode LED on note 0 must not light the mixer FX1 button.
        self.assertEqual(self.router.last_led.get((2, 0), 0), 0)
        self.router.feedback(0x94, [41, 127])
        self.assertEqual(self.router.last_led[(2, 0)], 127)
        self.assertEqual(self.virtual(note(self.router, 2, 0)), [[0x94, 41, 127], [0xbf, 41, 13]])

    def test_live_switch_relights_modes_from_djay_state(self):
        router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()), native=True)
        note(router, 0, 18)  # Companion PATTERN bank.
        router.feedback(0x94, [DJAY_PAD_MODES[5], 0x5c])  # djay already in Bounce Loop.
        out = router.apply_options({'pad_engine': 'djay'})
        self.assertIn(('hardware', [0x90, 19, 127]), out)  # FLUX LOOP lit right away.
        self.assertIn(('hardware', [0x90, 18, 0]), out)
        self.assertEqual(router.djay_mode[0], 5)

    def test_mode_buttons_follow_the_editor(self):
        self.router.apply_options({'pad_engine': 'djay', 'djay_pattern': 'slicer', 'djay_pattern_shift': 'hotcue'})
        self.assertEqual(self.virtual(note(self.router, 0, 18))[:2], [[0x94, 15, 127], [0x84, 15, 0]])  # Slicer.
        note(self.router, 0, 18, False)
        self.router.feedback(0x94, [0, 0x5c])  # djay: Hot Cues, now on SHIFT + PATTERN and still on HOTCUE.
        self.assertEqual((self.router.last_led[(0, 16)], self.router.last_led[(0, 18)]), (127, 127))

    def test_effects_mode_plays_its_own_notes_until_another_mode(self):
        self.router.apply_options({'pad_engine': 'djay', 'djay_pattern_shift': 'effects'})
        self.router.feedback(0x94, [DJAY_PAD_MODES[2], 0x5c])  # djay: Instant FX.
        note(self.router, 0, 12)
        self.assertEqual(self.virtual(note(self.router, 0, 18)), [[0x90, 58, 127], [0x80, 58, 0]])  # Only djay's FX tool.
        self.assertEqual(self.virtual(note(self.router, 0, 20)), [[0x98, 16, 127]])
        note(self.router, 0, 12, False)
        self.assertEqual(self.virtual(note(self.router, 0, 20, False)), [[0x88, 16, 0]])  # Released where it was pressed.
        self.assertEqual(self.virtual(note(self.router, 0, 21)), [[0x96, 17, 127]])
        note(self.router, 0, 21, False)
        self.assertEqual(self.router.last_led[(0, 18)], 127)
        self.router.feedback(0x94, [DJAY_PAD_MODES[2], 0x5c])  # djay repeats its mode: still Effects.
        self.assertEqual((self.router.djay_mode[0], self.router.pad_mode[0]), (8, 1))
        self.router.feedback(0x94, [DJAY_PAD_MODES[4], 0x5c])  # Slicer chosen in djay.
        self.assertEqual((self.router.djay_mode[0], self.router.pad_mode[0]), (4, 0))
        note(self.router, 0, 18, False)
        note(self.router, 0, 12)
        note(self.router, 0, 18)
        note(self.router, 0, 12, False)
        self.assertEqual(self.virtual(note(self.router, 0, 16))[0], [0x94, 0, 127])  # HOTCUE leaves Effects.
        self.assertEqual(self.virtual(note(self.router, 0, 22)), [[0x96, 2, 127]])

    def test_djay_fx_bar_follows_instant_fx_and_manual_fx(self):
        instant, manual = [0xbf, 41, 12], [0xbf, 41, 13]
        tab = lambda out: [m for m in self.virtual(out) if m[:2] == [0xbf, 41]]
        self.router.apply_options({'pad_engine': 'djay', 'djay_pattern': 'instant_fx', 'layout': 'stems', 'stems_eq': 'on'})
        self.assertEqual(tab(note(self.router, 0, 18)), [instant])
        self.assertEqual(tab(note(self.router, 0, 18, False)), [])
        self.assertEqual(tab(note(self.router, 0, 1)), [])  # Stems layout: this button is a stem.
        for number in range(4):  # Mixer FX1-4 (4: all of them), then ON.
            self.assertEqual(tab(note(self.router, 4, number)), [manual])
            self.assertEqual(tab(note(self.router, 2, 2)), [manual])
            note(self.router, 2, 2, False)
        for channel, number in ((2, 3), (3, 3), (4, 5)):  # Headphones and MIC aren't FX buttons.
            self.assertEqual(tab(note(self.router, channel, number)), [], (channel, number))
        self.assertEqual(tab(note(self.router, 0, 20)), [instant])  # Back with the next Instant FX pad.
        note(self.router, 4, 4)
        self.assertEqual(tab(note(self.router, 2, 2)), [])  # Filter isn't in that bar.
        self.assertEqual(tab(note(self.router, 0, 16)) + tab(note(self.router, 0, 21)), [])  # Hot cues.
        note(self.router, 0, 12)
        self.assertEqual(tab(note(self.router, 0, 1)), [manual])  # SHIFT: FX 1 again.
        self.router.apply_options({'pad_engine': 'djay'})
        self.assertEqual(tab(note(self.router, 1, 1)), [manual])  # Standard layout.
        note(self.router, 4, 3)
        self.assertEqual(tab(note(self.router, 3, 2)), [])  # Standard FX4 is an Instant FX.
        self.router.apply_options({'pad_engine': 'companion'})
        self.assertEqual(tab(note(self.router, 1, 2)), [])  # That mapping has no such row.
        rows = [r for r in load(DJAY_PADS_MAPPING)['controls'] if (r['midiChannel'], r['midiData']) == (15, 41)]
        self.assertEqual([r['keyPath'] for r in rows], [f'turntable{d}.turntable.view.state.tool3.type' for d in range(1, 5)])
        self.assertFalse([r for r in load(WINDOWS_DJAY_PADS_MAPPING)['controls'] if 'tool3' in r['keyPath']])

    def test_shift_hotcues_turns_magic_cues_on_and_opens_their_pads(self):
        press = [[0x90, 60, 127], [0x80, 60, 0]]
        self.router.apply_options({'pad_engine': 'companion'})
        note(self.router, 0, 17)  # STEMS bank.
        note(self.router, 0, 17, False)
        note(self.router, 0, 12)
        self.assertEqual(self.router.last_led[(0, 16)], 0)
        self.assertEqual(self.virtual(note(self.router, 0, 16)), press + [[0x90, 16, 127], [0x80, 16, 0], [0x90, 56, 127], [0x80, 56, 0]])
        self.assertEqual(self.router.pad_mode[0], 0)  # The Hot Cues pads, which show them.
        self.assertEqual(self.router.pads_surface()['magic'], [False, False])
        self.router.feedback(0x90, [60, 127])
        self.assertEqual(self.router.pads_surface()['magic'], [True, False])
        self.assertEqual(self.router.last_led[(0, 16)], 127)
        note(self.router, 0, 16, False)
        self.assertEqual(self.virtual(note(self.router, 0, 16)), press)  # Already on Hot Cues: only on or off.
        note(self.router, 0, 16, False)
        note(self.router, 0, 12, False)
        note(self.router, 0, 17)
        note(self.router, 0, 17, False)
        note(self.router, 0, 12)
        self.assertNotIn(press[0], self.virtual(note(self.router, 0, 16)))  # On already: another bank never turns them off.
        self.assertEqual(self.router.pad_mode[0], 0)
        self.router.feedback(0x90, [60, 0])
        note(self.router, 0, 12, False)
        self.assertEqual(self.router.last_led[(0, 16)], 127)  # Without SHIFT: the Hot Cues bank.
        # djay's pad modes: only on the button the user chose; SHIFT + HOTCUES keeps Auto Loop by default.
        self.router.apply_options({'pad_engine': 'djay'})
        note(self.router, 1, 12)
        self.assertEqual(self.virtual(note(self.router, 1, 16))[0], [0x95, DJAY_PAD_MODES[1], 127])
        note(self.router, 1, 16, False)
        self.router.apply_options({'pad_engine': 'djay', 'djay_hotcue_shift': 'magic_cues'})
        hot_cues = [[0x95, DJAY_PAD_MODES[0], 127], [0x85, DJAY_PAD_MODES[0], 0], [0x91, 56, 127], [0x81, 56, 0]]
        self.assertEqual(self.virtual(note(self.router, 1, 16)), [[0x91, 60, 127], [0x81, 60, 0]] + hot_cues)
        self.assertEqual(self.router.djay_mode[1], 0)
        for name in (HOTCUE_MAPPING, WINDOWS_HOTCUE_MAPPING, DJAY_PADS_MAPPING, WINDOWS_DJAY_PADS_MAPPING):
            rows = [(r['keyPath'], r['midiChannel']) for r in load(name)['controls']
                    if r['midiMessageType'] == 1 and r['midiChannel'] < 2 and r['midiData'] == 60]
            self.assertEqual(rows, [(f'turntable{d}.toggleMagicCuePoints', d - 1) for d in (1, 2)])

    def test_effects_survive_the_mode_djay_picks_for_its_effects_tool(self):
        self.router.apply_options({'pad_engine': 'djay', 'djay_pattern_shift': 'effects'})
        note(self.router, 0, 12)
        note(self.router, 0, 18)
        self.router.feedback(0x94, [DJAY_PAD_MODES[2], 0x5c])  # Just after: djay's own answer.
        self.assertEqual((self.router.djay_mode[0], self.router.pad_mode[0]), (8, 1))
        self.router.effects_until[0] = 0
        self.router.feedback(0x94, [DJAY_PAD_MODES[2], 0x70])
        self.router.feedback(0x94, [DJAY_PAD_MODES[2], 0x5c])  # Later: chosen in djay.
        self.assertEqual((self.router.djay_mode[0], self.router.pad_mode[0]), (2, 0))

    def test_companion_pads_unchanged_when_off(self):
        self.router.apply_options({'pad_engine': 'companion'})
        note(self.router, 0, 18)
        self.assertEqual(self.router.pad_mode[0], 2)
        self.assertEqual(self.virtual(note(self.router, 0, 23)), [[0x96, 35, 127]])
        self.assertEqual(self.virtual(note(self.router, 2, 0)), [[0x94, 0, 127]])

    def test_traktor_stems_hold_a_pad_and_turn_loop_move_for_its_volume(self):
        self.router.apply_options({'pad_engine': 'traktor'})
        note(self.router, 0, 17)  # STEMS: Neural Mix.
        note(self.router, 0, 17, False)
        self.assertEqual(self.router.input(0xb0, [17, 65]), [('virtual', [0xb0, 17, 65])])  # Not held: beat jump.
        note(self.router, 0, 24)  # Pad 5: Drums (djay channel 4).
        self.assertEqual(self.router.input(0xb0, [17, 62]), [('virtual', [0xb0, 103, 115])])  # Two clicks down.
        self.assertEqual(self.router.input(0xb0, [17, 70]), [('virtual', [0xb0, 103, 127])])  # Capped at full.
        note(self.router, 0, 24, False)
        self.assertEqual(self.router.input(0xb0, [17, 65]), [('virtual', [0xb0, 17, 65])])
        self.router.apply_options({'pad_engine': 'djay'})  # djay Pro preset: no stem hold.
        note(self.router, 0, 24)
        self.assertEqual(self.router.input(0xb0, [17, 65]), [('virtual', [0xb0, 17, 65])])


class ColorTests(unittest.TestCase):
    def test_every_mode_shows_djay_pad_colors(self):
        profile = json.loads((ROOT / 'evidence/midi-profile.json').read_text())
        native_map = json.loads((ROOT / 'evidence/native-protocol-map.json').read_text())
        router, leds = Router(profile, native=True), NativeLEDs(profile, native_map)
        options = {'pad_engine': 'djay'}
        router.apply_options(options)
        leds.apply_options(options)
        green = next(r for r in build(load(HOTCUE_MAPPING))['controls']  # Bounce Loop: green like FLUX LOOP.
                     if r['keyPath'] == 'turntable1.bounceLoop1BeatInterval')['output']
        router.feedback(0x96, [0, green['midiMaxValue']])
        led = next(i for i, ch, number, name in leds.buttons if name == 'left.pads.1')
        self.assertEqual(leds.render(router, 0)[led], leds.color(PALETTE['green'], True, leds.level))
        router.apply_options(dict(options, djay_pattern='effects'))
        note(router, 0, 18)  # Effects: red, also before djay sends a state.
        self.assertEqual(leds.render(router, 0)[led], leds.color(PALETTE['red'], False, leds.level))


if __name__ == '__main__':
    unittest.main()
