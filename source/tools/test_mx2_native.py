import json
import struct
import unittest
from pathlib import Path
import mx2_light_show
from mx2_native import NativeInput, NativeLEDs
from mx2_bridge import Router, ROOT
from test_decode_mx2 import frame


def validated_djay_mapping():
    """Validate against the mapping's own targets: CI has no djay to prove them."""
    import build_djay_mapping as b
    mapping = b.build()
    return b.validate(mapping, {b.canonical(r['keyPath']) for r in mapping['controls']})


class NativeTests(unittest.TestCase):
    def setUp(self):
        self.profile = json.loads((ROOT / 'evidence/midi-profile.json').read_text())
        self.adapter = NativeInput(self.profile)
        self.router = Router(self.profile)
        self.leds = NativeLEDs(self.profile, json.loads((ROOT / 'evidence/native-protocol-map.json').read_text()))

    def test_baseline_no_actions_then_both_play_and_release(self):
        self.assertEqual(self.adapter.feed(frame(1, [0] * 14)), [])
        data = bytearray(14)
        data[29 // 8] |= 1 << (29 % 8)
        data[59 // 8] |= 1 << (59 % 8)
        self.assertEqual(self.adapter.feed(frame(1, data)), [(0x90, [29, 127]), (0x91, [29, 127])])
        self.assertEqual(self.adapter.feed(frame(1, [0] * 14)), [(0x80, [29, 0]), (0x81, [29, 0])])

    def test_full_analog_sweep_and_quantization(self):
        self.adapter.feed(frame(2, struct.pack('<26H', *([2048] * 26))))
        values = [2048] * 26
        values[21] = 0
        self.assertEqual(self.adapter.feed(frame(2, struct.pack('<26H', *values))), [(0xb2, [40, 1])])
        values[21] = 4095
        self.assertEqual(self.adapter.feed(frame(2, struct.pack('<26H', *values))), [(0xb2, [40, 127])])

    def test_encoder_wrap_and_jog_motion_conserved(self):
        data = bytearray(14); data[11] = 15
        self.adapter.feed(frame(1, data)); data[11] = 0
        self.assertEqual(self.adapter.feed(frame(1, data)), [(0xb0, [16, 65])])
        def jog(left):
            return frame(3, bytes(3) + struct.pack('<IIII', 1, left, 2, 0))
        self.adapter.feed(jog(958))
        self.assertEqual(self.adapter.feed(jog(2)), [(0xb0, [19, 68])])
        moves = self.adapter.feed(jog(202))
        self.assertEqual(sum(d[1] - 64 for _, d in moves), 200)
        self.assertTrue(all(0 < d[1] < 128 for _, d in moves))

    def test_malformed_or_unknown_input_does_not_drive_controls(self):
        self.assertEqual(self.adapter.feed(frame(1, [0] * 13)), [])
        self.adapter.feed(frame(1, [0] * 14))
        data = bytearray(14); data[10] = 4
        self.assertEqual(self.adapter.feed(frame(1, data)), [])

    def test_meters_independent_and_increasing(self):
        self.assertEqual([self.leds.meter_count(x) for x in (0, 1, 64, 127)], [0, 1, 5, 9])
        self.leds.feedback(0xbe, [0, 127])
        self.leds.feedback(0xbe, [1, 0])
        data = self.leds.render(self.router, 0)
        self.assertEqual(data[87:96], [126] * 9)
        self.assertEqual(data[96:105], [0] * 9)
        self.assertEqual(data[86], 0)  # No invented master clip.

    def test_browse_buttons_stay_lit_on_both_decks(self):
        ids = set(range(4, 8)) | set(range(34, 38))
        for value in (0, 127, 0):
            for led_id, channel, number, _ in self.leds.buttons:
                if led_id in ids:
                    self.router.last_led[(channel, number)] = value
            data = self.leds.render(self.router, 0)
            self.assertEqual([data[i] for i in sorted(ids)], [46] * 8)
            self.assertEqual(data[3], 11 * 4)  # unlit neighbours glow dimly
            self.assertEqual(data[33], 11 * 4)

    def test_palette_loop_warning_and_payload_bounds(self):
        self.router.refresh_modes()
        self.assertEqual(self.leds.render(self.router, 0)[20], 44)  # Blue dim.
        self.router.pad_mode[0] = 2
        self.assertEqual(self.leds.render(self.router, 0)[20], 12)  # Orange dim.
        self.leds.feedback(0x9e, [2, 127])
        self.assertEqual(self.leds.render(self.router, 0)[74:80], [6] * 6)
        self.assertEqual(self.leds.render(self.router, 0.3)[74:80], [0] * 6)
        self.router.feedback_cache[(0, 32)] = 127
        data = self.leds.render(self.router, 0.3)
        self.assertEqual(data[74:80], [30] * 6)
        self.assertEqual(len(data), 105)
        self.assertTrue(all(0 <= x < 128 for x in data))


if __name__ == '__main__':
    unittest.main()


class OptionTests(unittest.TestCase):
    def test_dimmed_lowers_lit_level_and_keeps_off_leds_off(self):
        profile = json.loads((ROOT / 'evidence/midi-profile.json').read_text())
        leds = NativeLEDs(profile, json.loads((ROOT / 'evidence/native-protocol-map.json').read_text()))
        router = Router(profile)
        leds.feedback(0xbe, [0, 127])
        normal = leds.render(router, 0)
        leds.apply_options({'led_brightness': 1})
        dimmed = leds.render(router, 0)
        self.assertEqual([dimmed[i] for i in range(4, 8)], [45] * 4)  # browse blue: 11*4+1
        self.assertEqual(dimmed[87:96], [125] * 9)
        self.assertEqual({x & 3 for i, x in enumerate(normal) if x and i < 74 and i not in range(4, 8) and i not in range(34, 38) and x & 3 == 0}, {0})  # unlit glow dimly
        self.assertTrue(set(i for i, x in enumerate(normal) if x == 0) <= set(i for i, x in enumerate(dimmed) if x == 0))  # Dimmed: unlit stay dark
        leds.apply_options({'led_brightness': 2})
        self.assertEqual(leds.render(router, 0), normal)

    def test_options_file_validated_and_saved(self):
        import tempfile, mx2_options
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'options.json'
            self.assertEqual(mx2_options.load(path)['led_brightness'], 2)
            path.write_text('{"led_brightness": true, "other": 1}')
            self.assertEqual(mx2_options.load(path)['led_brightness'], 2)
            path.write_text('[1, 2]')
            self.assertEqual(mx2_options.load(path)['led_brightness'], 2)
            mx2_options.save(path, 'led_brightness', 1)
            self.assertEqual(mx2_options.load(path)['led_brightness'], 1)
            for bad in (3, '1', True):
                with self.assertRaises(ValueError):
                    mx2_options.save(path, 'led_brightness', bad)


class ColorTests(unittest.TestCase):
    def setUp(self):
        profile = json.loads((ROOT / 'evidence/midi-profile.json').read_text())
        self.leds = NativeLEDs(profile, json.loads((ROOT / 'evidence/native-protocol-map.json').read_text()))
        self.router = Router(profile)
        self.ids = {name: (led_id, channel, number) for led_id, channel, number, name in self.leds.buttons}

    def test_classic_is_default_and_unchanged(self):
        before = self.leds.render(self.router, 0)
        self.leds.apply_options({'led_brightness': 2, 'led_colors': 'classic'})
        self.assertEqual(self.leds.render(self.router, 0), before)

    def test_sync_preserves_brightness_other_leds_and_live_disable(self):
        options = dict(led_brightness=1, led_colors='colorful', jog_ring='meter')
        self.leds.feedback(0xbe, [0, 100])
        self.router.feedback(0x96, [0, 71])  # Plum
        self.router.feedback(0x97, [0, 68])  # Green
        self.leds.apply_options(options)
        baseline = self.leds.render(self.router, 0)
        self.leds.apply_options(dict(options, hotcue_sync='on'))
        synced = self.leds.render(self.router, 0)
        self.assertEqual((synced[20], synced[50]), (49, 29))
        self.assertEqual([i for i in range(105) if baseline[i] != synced[i]], [20, 50])
        self.router.pad_mode[0] = 1
        self.router.refresh_modes()
        self.assertEqual(self.leds.render(self.router, 0)[20], 72)
        self.router.pad_mode[0] = 0
        self.router.feedback(0x86, [0, 0])
        self.assertEqual(self.leds.render(self.router, 0)[20], 72)
        self.leds.apply_options(dict(options, hotcue_sync='off'))
        self.assertEqual(self.leds.render(self.router, 0)[50], baseline[50])

    def test_custom_colors_preserve_hardware_indicators_and_djay_sync(self):
        self.leds.color_overrides = {
            '4': {'color': 9, 'mode': 'auto'},
            '20': {'color': 15, 'mode': 'bright'},
            '30': {'color': 11, 'mode': 'dim'},
            '74': {'color': 7, 'mode': 'off'},
            '75': {'color': 14, 'mode': 'bright'},
        }
        self.assertEqual(self.leds.render(self.router, 0)[4], 38)
        self.assertEqual(self.leds.render(self.router, 0)[20], 62)
        self.assertEqual(self.leds.render(self.router, 0)[30], 44)
        self.assertEqual(self.leds.render(self.router, 0)[74:76], [0, 58])
        self.leds.apply_options({'hotcue_sync': 'on', 'jog_ring': 'meter',
                                 'idle_show': 'on', 'show_mode': 1})
        self.router.feedback(0x96, [0, 71])
        self.leds.feedback(0x9e, [2, 127])
        self.assertEqual(self.leds.render(self.router, 0)[20], 50)
        self.assertEqual(self.leds.render(self.router, 0)[74:76], [6, 0])
        self.router.show_requested = True
        self.assertEqual(self.leds.render(self.router, 1), self.leds.show_frame(1))

    def test_interactive_light_show_keeps_filter_and_jogs_normal_outside_show(self):
        router = Router({"controls": self.router.profile}, native=True)
        router.apply_options({'interactive_show': 'on'})
        self.leds.apply_options({'idle_show': 'on', 'show_mode': 1})
        router.fx_mode = 1
        router.input(0x94, [4, 127])
        self.assertEqual(router.fx_mode, 4)
        self.assertIn(('virtual', [0xb0, 20, 66]), router.input(0xb0, [19, 66]))
        router.show_requested = True
        self.leds.render(router, 1)
        router.fx_mode = 1
        self.assertEqual(router.input(0x94, [4, 127]), [])
        self.assertEqual(router.input(0x84, [4, 0]), [])
        self.assertEqual(router.live_show_mode, 17)
        self.assertEqual(router.fx_mode, 1)
        previous = self.leds.render(router, 1)
        self.assertEqual(router.input(0xb0, [19, 72]), [])
        self.assertNotEqual(self.leds.render(router, 1)[74:80], previous[74:80])
        router.input(0x90, [29, 127])
        self.leds.render(router, 2)
        self.assertFalse(router.show_active)
        self.assertIsNone(router.live_show_mode)

    def test_native_mixer_light_shortcuts_keep_deck_fx_and_toggle_meter(self):
        router = Router({"controls": self.router.profile}, native=True)
        router.apply_options({'undercarriage_controls': 'on', 'layout': 'stems'})
        router.input(0x90, [12, 127])
        self.assertIn(('virtual', [0x90, 1, 127]), router.input(0x90, [1, 127]))
        self.assertEqual(router.input(0x94, [0, 127]), [])
        self.assertEqual(router.input(0x84, [0, 0]), [])
        self.assertEqual(self.leds.render(router, 0)[74:80], [0] * 6)
        router.input(0x94, [1, 127])
        router.input(0x84, [1, 0])
        self.assertEqual(self.leds.render(router, 0)[74:80], [44] * 6)
        router.input(0x94, [2, 127])
        router.input(0x84, [2, 0])
        self.assertEqual(self.leds.render(router, 0)[74:80], [46] * 6)
        self.assertEqual(router.input(0x94, [3, 127]), [])
        self.assertFalse(router.under_solid)
        self.leds.feedback(0xbe, [0, 64])
        self.assertNotEqual(self.leds.render(router, 0)[74:80], [44] * 6)
        router.input(0x84, [3, 0])
        router.input(0x94, [3, 127])
        self.assertTrue(router.under_solid)
        router.apply_options({'undercarriage_controls': 'on', 'jog_ring': 'meter', 'jog_ring_revision': 1})
        self.leds.apply_options({'jog_ring': 'meter'})
        self.assertTrue(self.leds.side_meter(router))
        router.input(0x84, [3, 0])
        router.input(0x94, [3, 127])
        self.assertFalse(self.leds.side_meter(router))
        router.apply_options({'undercarriage_controls': 'on', 'jog_ring': 'meter', 'jog_ring_revision': 0})
        self.leds.apply_options({'jog_ring': 'meter'})
        self.assertTrue(self.leds.side_meter(router))

    def test_jog_trails_reset_on_pattern_change_and_idle_or_stay_when_disabled(self):
        router = Router({"controls": self.router.profile}, native=True)
        router.apply_options({'interactive_show': 'on'})
        self.leds.apply_options({'idle_show': 'on', 'show_mode': 1})
        router.show_requested = True
        self.leds.render(router, 1)
        self.assertEqual(router.active_show_mode, 1)
        router.show_jog_ticks[:] = [12, 16]
        router.last_show_jog[:] = [1, 1]
        router.input(0x90, [22, 127])
        self.leds.render(router, 1.2)
        self.assertEqual(router.active_show_mode, 3)
        self.assertEqual(router.show_jog_ticks, [0, 0])
        router.show_jog_ticks[:] = [8, 8]
        router.last_show_jog[:] = [2, 3]
        self.leds.render(router, 4)
        self.assertEqual(router.show_jog_ticks, [0, 8])
        router.apply_options({'interactive_show': 'on', 'jog_show_reset': 'off'})
        self.leds.render(router, 7)
        self.assertEqual(router.show_jog_ticks, [0, 8])

    def test_jog_ripple_follows_each_jog_then_swells_by_itself(self):
        router = Router({"controls": self.router.profile}, native=True)
        router.apply_options({'interactive_show': 'on'})
        self.leds.apply_options({'idle_show': 'on', 'show_mode': 22})
        router.show_requested = True
        self.leds.render(router, 1)
        for _ in range(4):  # Left jog turns 120 ticks.
            self.assertEqual(router.input(0xb0, [19, 94]), [])
        self.assertAlmostEqual(router.show_jog_reach[0], 0.48)
        shades = lambda color: {self.leds.color(color, True, level) for level in (0, self.leds.level)}
        lit = set(self.leds.render(router, 1.1))
        self.assertTrue(lit & shades(mx2_light_show.CYAN))
        self.assertFalse(lit & shades(mx2_light_show.MAGENTA))  # The right jog didn't move.
        self.leds.render(router, 3)
        self.assertEqual(router.show_jog_reach, [0.0, 0.0])  # Shrunk back...
        lit = {self.leds.render(router, 3 + t / 4)[led] for t in range(20) for led in (74, 85)}
        self.assertTrue(lit & shades(mx2_light_show.MAGENTA))  # ...then both swell by themselves.

    def test_jog_trail_colors_are_independent_and_ignore_palette(self):
        router = Router({"controls": self.router.profile}, native=True)
        router.apply_options({'interactive_show': 'on', 'jog_color_left': 'green', 'jog_color_right': 'cycle'})
        self.leds.apply_options({'idle_show': 'on', 'show_mode': 1})
        router.show_requested = True
        self.leds.render(router, 1)
        router.show_jog_ticks[:] = [8, 8]  # Offset 2: the trail head sits on side light 2 of each deck.
        router.show_palette = 3
        router.last_show_jog[:] = [1, 1]
        data = self.leds.render(router, 1.1)
        level = self.leds.level
        self.assertEqual(data[76], self.leds.color(mx2_light_show.GREEN, True, level))  # Left stays green.
        cycled = mx2_light_show.RAINBOW[(2 + 3 + 3) % 8]  # Jog offset, deck B shift, palette knob.
        self.assertEqual(data[82], self.leds.color(cycled, True, level))

    def test_browse_steps_jog_trail_color_only_during_interactive_show(self):
        router = Router({"controls": self.router.profile}, native=True)
        router.apply_options({'interactive_show': 'on', 'jog_color_left': 'cycle', 'jog_color_right': 'magenta'})
        self.assertNotEqual(router.input(0xb0, [16, 65]), None)
        self.assertEqual(router.jog_color_names, ['cycle', 'magenta'])  # Show off: BROWSE stays with djay.
        router.show_active = True
        self.assertEqual(router.input(0xb0, [16, 65]), [])
        router.input(0xb1, [16, 65])  # Wraps from the last color back to cycle.
        router.input(0xb1, [16, 63])
        router.input(0xb1, [16, 63])
        self.assertEqual(router.jog_color_names, ['red', 'purple'])
        self.assertEqual(router.jog_colors, [mx2_light_show.RED, mx2_light_show.PURPLE])

    def test_loop_size_left_sets_palette_right_sets_brightness_and_swaps(self):
        router = Router({"controls": self.router.profile}, native=True)
        router.apply_options({'interactive_show': 'on'})
        self.leds.apply_options({'idle_show': 'on', 'show_mode': 1})
        router.show_requested = True
        normal = self.leds.render(router, 1)
        router.input(0xb0, [18, 65])  # Left: palette.
        self.assertEqual((router.show_palette, router.show_brightness), (1, 1))
        router.input(0xb1, [18, 63])
        router.input(0xb1, [18, 63])  # Right: brightness, stops at low.
        self.assertEqual((router.show_palette, router.show_brightness), (1, 0))
        router.show_palette = 0
        low = self.leds.render(router, 1)
        self.assertTrue(all(v & 3 == 0 for v in low[:87]))
        self.assertEqual([bool(v) for v in low[:87]], [bool(v) for v in normal[:87]])  # Same pattern, dimmed.
        router.input(0xb1, [18, 65]); router.input(0xb1, [18, 65]); router.input(0xb1, [18, 65])
        self.assertEqual(router.show_brightness, 2)
        high = self.leds.render(router, 1)
        self.assertTrue(all(v & 3 == self.leds.level for v in high[:87] if v))
        router.apply_options({'interactive_show': 'on', 'show_loop_size': 'palette_right'})
        router.input(0xb0, [18, 63])  # Swapped: left is brightness now.
        router.input(0xb1, [18, 65])
        self.assertEqual((router.show_palette, router.show_brightness), (1, 1))

    def test_optional_peak_indicator_holds_and_releases(self):
        self.leds.feedback(0xbe, [0, 120])
        self.assertEqual(self.leds.render(self.router, 0)[86], 0)
        self.leds.apply_options({'peak_led': 'on'})
        self.assertEqual(self.leds.render(self.router, 1)[86], 6)
        self.leds.feedback(0xbe, [0, 30])
        self.assertEqual(self.leds.render(self.router, 1.2)[86], 6)
        self.assertEqual(self.leds.render(self.router, 1.3)[86], 0)

    def test_idle_show_temporarily_overrides_synced_colors(self):
        self.router.feedback(0x96, [0, 71])
        self.leds.apply_options({'hotcue_sync': 'on', 'idle_show': 'on', 'show_mode': 1})
        self.assertEqual(self.leds.render(self.router, 0)[20], 50)
        self.router.show_requested = True
        self.assertEqual(self.leds.render(self.router, 1), self.leds.show_frame(1))
        self.router.activity += 1
        self.assertEqual(self.leds.render(self.router, 2)[20], 50)

    def test_colorful_hotcues_buttons_and_glow(self):
        self.leds.apply_options({'led_brightness': 2, 'led_colors': 'colorful'})
        pad1, ch, n = self.ids['left.pads.1']
        data = self.leds.render(self.router, 0)
        self.assertEqual(data[pad1], 1 * 4)  # empty hot cue: dim red
        self.router.last_led[(ch, n)] = 127
        self.assertEqual(self.leds.render(self.router, 0)[pad1], 1 * 4 + 2)
        self.assertEqual(data[self.ids['right.pads.3'][0]], 11 * 4)  # pad 3 blue on both decks
        self.assertEqual(data[self.ids['left.sync'][0]], 2 * 4)  # off but glowing
        self.assertEqual(data[self.ids['left.browse.view'][0]], 4 * 4 + 2)  # always lit, amber
        self.assertEqual(data[self.ids['left.fx.buttons.1'][0]], 15 * 4)  # off glows dimly
        led, ch, n = self.ids['left.fx.buttons.1']
        self.router.last_led[(ch, n)] = 127
        self.assertEqual(self.leds.render(self.router, 0)[led], 15 * 4 + 2)
        self.router.pad_mode[0] = 1  # other banks keep their classic colors
        self.assertEqual(self.leds.render(self.router, 0)[pad1], 14 * 4 + 2)
        self.leds.apply_options({'led_brightness': 1, 'led_colors': 'colorful'})
        dimmed = self.leds.render(self.router, 0)
        for name in ('left.sync', 'left.key_lock'):
            self.assertEqual(dimmed[self.ids[name][0]], 0, name)

    def test_pad_game_frame_uses_only_its_pads_and_restores_normal_render(self):
        self.router.pad_game.start(4)
        self.router.pad_game.sequence = [52]
        self.assertFalse(any(self.leds.render(self.router, 4.1)))
        self.assertEqual(self.router.pad_game.snapshot()['remaining'], 3)
        self.assertFalse(any(self.leds.render(self.router, 6.1)))
        self.assertEqual(self.router.pad_game.snapshot()['remaining'], 1)
        frame = self.leds.render(self.router, 7.1)
        self.assertEqual((frame[52], sum(bool(value) for value in frame)), (46, 1))
        self.assertFalse(any(self.leds.render(self.router, 7.62)))
        self.router.pad_game.stop()
        self.assertTrue(any(self.leds.render(self.router, 7.6)))

    def test_led_overrides_follow_each_deck_bank_and_shift(self):
        self.leds.color_overrides = {
            '20': {'color': 1, 'mode': 'bright'},
            '20:1': {'color': 7, 'mode': 'bright'},
            '20:shift': {'color': 5, 'mode': 'bright'},
            '20:shift:1': {'color': 14, 'mode': 'bright'},
            '50:1': {'color': 9, 'mode': 'bright'},
        }
        self.assertEqual(self.leds.render(self.router, 0)[20], 6)
        self.router.pad_mode[:] = [1, 0]
        self.assertEqual(self.leds.render(self.router, 0)[20], 30)
        self.router.shift[:] = [False, True]
        self.assertEqual(self.leds.render(self.router, 0)[20], 30)
        self.router.shift[:] = [True, False]
        self.router.pad_mode[1] = 1
        frame = self.leds.render(self.router, 0)
        self.assertEqual((frame[20], frame[50]), (58, 38))
        self.router.pad_mode[0] = 0
        self.assertEqual(self.leds.render(self.router, 0)[20], 22)

    def test_traktor_scheme_and_dim_glow(self):
        self.leds.apply_options({'led_brightness': 2, 'led_colors': 'traktor'})
        data = self.leds.render(self.router, 0)
        for name, color in (('left.flux', 1), ('left.sync', 11), ('left.fx.buttons.1', 3), ('mixer.channel_fx.fx4', 5)):
            self.assertEqual(data[self.ids[name][0]], color * 4, name)  # unlit: dim, Traktor color
        led, ch, n = self.ids['right.reverse']
        self.router.last_led[(ch, n)] = 127
        self.assertEqual(self.leds.render(self.router, 0)[led], 1 * 4 + 2)
        on = self.ids['mixer.channels.1.channel_fx.on'][0]
        self.router.fx_mode = 1  # FX2 selected: its green
        self.assertEqual(self.leds.render(self.router, 0)[on], 7 * 4)
        self.leds.apply_options({'led_brightness': 1, 'led_colors': 'traktor'})
        self.assertEqual(self.leds.render(self.router, 0)[self.ids['left.flux'][0]], 0)  # Dimmed: unlit stays dark


class DimmedPadTests(unittest.TestCase):
    def test_dimmed_idle_pads_are_neutral_and_set_pads_keep_color(self):
        profile = json.loads((ROOT / 'evidence/midi-profile.json').read_text())
        leds = NativeLEDs(profile, json.loads((ROOT / 'evidence/native-protocol-map.json').read_text()))
        router = Router(profile)
        ids = {name: (led_id, ch, n) for led_id, ch, n, name in leds.buttons}
        pad1, ch, n = ids['left.pads.1']
        pad2 = ids['left.pads.2'][0]
        router.last_led[(ch, n)] = 127
        for colors, set_color in (('classic', 11), ('colorful', 1)):
            leds.apply_options({'led_brightness': 1, 'led_colors': colors})
            data = leds.render(router, 0)
            self.assertEqual(data[pad1], set_color * 4 + 1)  # set cue: its color, dimmed
            self.assertEqual(data[pad2], 18 * 4)  # empty cue: neutral white, idle level
        leds.apply_options({'led_brightness': 2, 'led_colors': 'classic'})
        self.assertEqual(leds.render(router, 0)[pad2], 11 * 4)  # normal brightness unchanged


class JogRingTests(unittest.TestCase):
    def setUp(self):
        profile = json.loads((ROOT / 'evidence/midi-profile.json').read_text())
        self.leds = NativeLEDs(profile, json.loads((ROOT / 'evidence/native-protocol-map.json').read_text()))
        self.router = Router(profile)

    def test_status_ring_is_default(self):
        self.leds.feedback(0xbe, [0, 127])
        self.assertEqual(self.leds.render(self.router, 0)[74:86], [11 * 4 + 2] * 12)

    def test_meter_ring_levels_and_corner_status(self):
        self.leds.apply_options({'led_brightness': 2, 'jog_ring': 'meter'})
        self.assertEqual([self.leds.ring_count(v) for v in (0, 1, 32, 64, 96, 127)], [0, 1, 2, 3, 4, 4])
        self.leds.feedback(0xbe, [0, 64])  # deck 1 at half level, deck 2 silent
        data = self.leds.render(self.router, 0)
        blue, green, yellow = (c * 4 + 2 for c in (11, 7, 5))
        self.assertEqual(data[74:80], [blue, 0, yellow, green, blue, blue])  # corner, meter (high..low), corner
        self.assertEqual(data[80:86], [blue, 0, 0, 0, 0, blue])
        self.router.feedback_cache[(1, 32)] = 127  # deck 2 looping: corners green, meter untouched
        data = self.leds.render(self.router, 0)
        self.assertEqual((data[80], data[85]), (green, green))
        self.assertEqual(data[81:85], [0] * 4)


class StemsLayoutTests(unittest.TestCase):
    def test_mapping_has_stems_rows_in_screen_order(self):
        import build_djay_mapping
        address = lambda r: (r['midiMessageType'], r['midiChannel'], r['midiData'])
        rows = {address(r): r['keyPath'] for r in build_djay_mapping.build()['controls']}
        for side in (0, 1):
            deck = f'turntable{side + 1}'
            for stem in range(4):
                self.assertEqual(rows[(1, side, 48 + stem)], f'{deck}.unmixerFourTrackChannel{4 - stem}Active')
                self.assertEqual(rows[(3, side, 48 + stem)], f'{deck}.unmixerFourTrackChannel{4 - stem}Volume')

    def test_router_switches_fx_unit_live(self):
        router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()))
        self.assertEqual(router.input(0x90, [1, 127])[0], ('virtual', [0x90, 1, 127]))  # FX 1 on
        router.input(0x80, [1, 0])
        router.feedback(0x90, [1, 127])  # djay: FX 1 enabled
        router.set_stems(True)
        self.assertEqual(router.last_led[(0, 1)], 0)  # Button now shows stem state, not FX.
        self.assertEqual(router.input(0x90, [0, 127])[0], ('virtual', [0x90, 48, 127]))  # drums
        router.input(0x80, [0, 0])
        self.assertEqual(router.input(0xb1, [33, 64]), [('virtual', [0xb1, 49, 64])])  # bass volume
        router.feedback(0x91, [48, 127])  # djay: deck 2 drums active
        self.assertEqual(router.last_led[(1, 0)], 127)
        router.input(0x90, [12, 127])  # SHIFT: buttons 2-4 toggle FX 1-3
        self.assertEqual(router.input(0x90, [2, 127])[0], ('virtual', [0x90, 2, 127]))
        router.input(0x80, [2, 0]); router.input(0x80, [12, 0])
        router.set_stems(False)
        self.assertEqual(router.input(0xb0, [32, 64]), [('virtual', [0xb0, 32, 64])])  # wet/dry again
        self.assertEqual(router.last_led[(0, 1)], 127)

    def test_shift_knobs_option_sets_each_fx_wet_dry(self):
        router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()))
        options = dict(layout='standard', shift_knobs='wetdry')
        router.apply_options(options)
        self.assertEqual(router.input(0xb0, [34, 64]), [('virtual', [0xb0, 34, 64])])  # no SHIFT: FX 2 slider
        router.input(0x90, [12, 127])
        self.assertEqual(router.input(0xb0, [34, 64]), [('virtual', [0xb2, 50, 64])])  # SHIFT: FX 2 wet/dry
        self.assertEqual(router.input(0xb0, [32, 64]), [('virtual', [0xb2, 32, 64])])  # knob 1 unchanged
        router.apply_options(dict(options, shift_knobs='parameters'))
        self.assertEqual(router.input(0xb0, [34, 64]), [('virtual', [0xb2, 34, 64])])
        import build_djay_mapping
        rows = {(r['midiMessageType'], r['midiChannel'], r['midiData']): r['keyPath'] for r in build_djay_mapping.build()['controls']}
        self.assertEqual([rows[(3, 2, 48 + n)] for n in (1, 2, 3)], [f'turntable1.fx{n}WetDryValue' for n in (1, 2, 3)])

    def test_shift_play_unlocks_djay_phrase_option(self):
        import build_djay_mapping
        import build_djay_windows_mapping
        router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()))
        router.input(0x90, [12, 127])  # Left SHIFT held.
        self.assertEqual(router.input(0x90, [29, 127]), [('virtual', [0x92, 29, 127])])
        for mapping in (validated_djay_mapping(), build_djay_windows_mapping.build()):
            for deck in (1, 2):
                rows = {r['keyPath']: r for r in mapping['controls'] if (r['midiChannel'], r['midiData']) == (deck + 1, 29)}
                self.assertEqual(rows[f'turntable{deck}.gotoBeginningAndPause']['condition'],
                                 'GlobalReplaceShiftPlayWithSchedulePlayback == 0')
                scheduled = rows[f'turntable{deck}.playPauseScheduled']
                self.assertEqual(scheduled['condition'], 'GlobalReplaceShiftPlayWithSchedulePlayback == 1')
                self.assertNotIn('output', scheduled)
        bad = build_djay_mapping.build()
        bad['controls'][0]['condition'] = 'modifier1 == 1'
        self.assertRaises(ValueError, build_djay_mapping.validate, bad,
                          {build_djay_mapping.canonical(r['keyPath']) for r in bad['controls']})


    def test_pad_mode_buttons_unlock_djay_stems_pad_option(self):
        import build_djay_mapping
        router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()))
        out = router.input(0x91, [18, 127])  # Right PATTERN.
        self.assertEqual(out[:4], [('virtual', [0x91, 18, 127]), ('virtual', [0x81, 18, 0]),
                                   ('virtual', [0x91, 58, 127]), ('virtual', [0x81, 58, 0])])
        self.assertEqual(router.pad_mode, [0, 2])
        self.assertEqual([m for m in router.input(0x81, [18, 0]) if m[0] == 'virtual'], [])
        rows = validated_djay_mapping()['controls']
        def at(channel, number):
            return {(r['keyPath'], r.get('condition')) for r in rows
                    if (r['midiMessageType'], r['midiChannel'], r['midiData']) == (1, channel, number)}
        self.assertEqual(at(1, 18), {('turntable2.padModeSampler', 'GlobalPadModeToReplaceWithNeuralMix != 13'),
                                     ('turntable2.padModeUnmixer', 'GlobalPadModeToReplaceWithNeuralMix == 13')})
        self.assertEqual(at(0, 16), {('turntable1.padModeHotCue', None)})
        self.assertEqual(at(1, 58), {('turntable2.selectTool1UnmixerSection', 'GlobalPadModeToReplaceWithNeuralMix == 13')})
        # FLUX LOOP pad 1 swaps bounce loop for the bank-1 stem action under value 8.
        self.assertEqual(at(6, 48), {('turntable1.bounceLoop003125BeatInterval', 'GlobalPadModeToReplaceWithNeuralMix != 8'),
                                     ('turntable1.unmixerFourTrackChannel4Muted', 'GlobalPadModeToReplaceWithNeuralMix == 8')})


    def test_djay_option_rows_must_be_exclusive(self):
        import build_djay_mapping as b
        import build_djay_windows_mapping
        def broken(edit):
            mapping = b.build()
            rows = [r for r in mapping['controls'] if (r['midiMessageType'], r['midiChannel'], r['midiData']) == (1, 1, 18)]
            self.assertEqual(len(rows), 2)  # PATTERN: padModeSampler / padModeUnmixer pair
            edit(rows)
            return mapping
        targets = {b.canonical(r['keyPath']) for r in b.build()['controls']}
        for edit in (lambda rows: rows[1].update(condition=rows[0]['condition']),  # same condition twice
                     lambda rows: rows[1].update(condition=b.PAD_STEMS + ' != 8'),  # != 13 and != 8 both hold
                     lambda rows: rows[1].update(condition=b.SHIFT_PLAY + ' == 13'),  # two different Globals
                     lambda rows: rows[1].update(condition=b.PAD_STEMS + ' > 13'),  # not a djay option test
                     lambda rows: [r.update(output={}) for r in rows]):  # two LED writers
            self.assertRaises(ValueError, b.validate, broken(edit), targets)
        # Windows keeps the same conditioned inputs as the Mac mapping.
        key = lambda r: (r['keyPath'], r['midiMessageType'], r['midiChannel'], r['midiData'], r.get('condition'))
        mac = {key(r) for r in b.build()['controls'] if 'condition' in r}
        self.assertEqual({key(r) for r in build_djay_windows_mapping.build()['controls'] if 'condition' in r}, mac)

    def test_pad_mode_echo_reaches_djay_on_both_decks_with_or_without_shift(self):
        for deck in (0, 1):
            for shift in (False, True):
                for number in (17, 18, 19) if shift else (16, 17, 18, 19):  # SHIFT + HOTCUES is Magic Cues.
                    router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()))
                    if shift:
                        router.input(0x90 | deck, [12, 127])
                    out = router.input(0x90 | deck, [number, 127])
                    self.assertEqual(out[:4], [('virtual', [0x90 | deck, number, 127]), ('virtual', [0x80 | deck, number, 0]),
                                               ('virtual', [0x90 | deck, number + 40, 127]), ('virtual', [0x80 | deck, number + 40, 0])],
                                     (deck, shift, number))
                    self.assertEqual(router.pad_mode[deck], number - 16)

    def test_idle_light_show_starts_and_any_press_ends_it(self):
        import mx2_native
        profile = json.loads((ROOT / 'evidence/midi-profile.json').read_text())
        leds = NativeLEDs(profile, json.loads((ROOT / 'evidence/native-protocol-map.json').read_text()))
        router = Router(profile)
        normal = leds.render(router, 0)
        self.assertEqual(leds.render(router, mx2_native.IDLE_SECONDS + 1), normal)  # Option off: never starts.
        leds.apply_options({'idle_show': 'on'})
        self.assertFalse(leds.light_show(router, 10))
        self.assertTrue(leds.light_show(router, 10 + mx2_native.IDLE_SECONDS))
        self.assertEqual(router.input(0x90, [29, 127])[0][1], [0x90, 29, 127])  # PLAY still reaches djay...
        self.assertFalse(leds.light_show(router, 1000))  # ...and ends the show.
        router.input(0x80, [29, 0])
        router.input(0x90, [12, 127])
        self.assertEqual(router.input(0x94, [5, 127]), [])  # SHIFT + MIC: show, mic not toggled.
        router.input(0x84, [5, 0]); router.input(0x80, [12, 0])
        self.assertTrue(leds.light_show(router, 1001))  # Releases don't end it.
        self.assertNotEqual(leds.render(router, 1001), normal)
        leds.apply_options({'idle_show': 'on', 'idle_minutes': 1})
        router.activity += 1
        self.assertFalse(leds.light_show(router, 2000))
        self.assertTrue(leds.light_show(router, 2060))  # Start after: 1 minute.

    def test_every_light_show_mode_draws_something_different(self):
        import mx2_light_show
        leds = NativeLEDs(json.loads((ROOT / 'evidence/midi-profile.json').read_text()),
                          json.loads((ROOT / 'evidence/native-protocol-map.json').read_text()))
        self.assertEqual(len(leds.spots), 74 + 12 + 18)
        frames = []
        for mode in range(1, len(mx2_light_show.MODES) + 1):
            leds.show_mode = mode
            frame = [tuple(leds.show_frame(t / 4)) for t in range(40)]
            self.assertTrue(any(any(f) for f in frame), mx2_light_show.MODES[mode - 1])  # Lights something.
            self.assertGreater(len(set(frame)), 1, mx2_light_show.MODES[mode - 1])  # Animates.
            self.assertTrue(all(v in (0, 124, 125, 126) for f in frame for v in f[87:]))  # Meters stay white.
            frames.append(frame)
        self.assertEqual(len(set(map(tuple, frames))), len(mx2_light_show.MODES))  # All different.
        leds.show_mode = 0
        self.assertEqual(tuple(leds.show_frame(1)), frames[0][4])  # Shuffle starts on mode 1...
        self.assertEqual(tuple(leds.show_frame(9)), frames[1][36])  # ...and moves on after 8 seconds.

    def test_swapped_library_buttons(self):
        router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()))
        options = dict(layout='standard', shift_knobs='parameters', library_buttons='swapped')
        router.apply_options(options)
        for physical, routed in ((30, 52), (6, 53), (7, 54)):
            self.assertEqual(router.input(0x90, [physical, 127])[0], ('virtual', [0x90, routed, 127]))
            router.input(0x80, [physical, 0])
        router.apply_options(dict(options, library_buttons='standard'))
        self.assertEqual(router.input(0x91, [30, 127])[0], ('virtual', [0x91, 30, 127]))
        router.input(0x81, [30, 0])
        router.input(0x91, [12, 127])  # SHIFT + push goes back, with either button layout.
        self.assertEqual(router.input(0x91, [30, 127])[0], ('virtual', [0x93, 52, 127]))
        import build_djay_mapping
        rows = {(r['midiMessageType'], r['midiChannel'], r['midiData']): r['keyPath'] for r in build_djay_mapping.build()['controls']}
        self.assertEqual(rows[(1, 3, 52)], 'musicLibrary.libraryBack')
        self.assertEqual([rows[(1, 0, n)] for n in (52, 53, 54)],
                         ['musicLibrary.toggleLibrarySource', 'musicLibrary.load1', 'musicLibrary.togglePreview'])
        self.assertEqual(rows[(1, 3, 54)], 'musicLibrary.toggleLibraryVisible')

    def test_stems_shift_amount_moves_selected_fx_slider(self):
        router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()))
        router.apply_options(dict(layout='stems', shift_knobs='parameters'))
        router.input(0x94, [1, 127]); router.input(0x84, [1, 0])  # channel FX mode: FX2
        self.assertEqual(router.input(0xb2, [36, 64]), [('virtual', [0xb4, 38, 64])])  # FX2 wet/dry
        router.input(0x90, [12, 127])  # left SHIFT
        self.assertEqual(router.input(0xb2, [36, 64]), [('virtual', [0xb4, 50, 64])])  # FX2 slider
        router.apply_options(dict(layout='standard', shift_knobs='parameters'))
        self.assertEqual(router.input(0xb2, [36, 64]), [('virtual', [0xb4, 38, 64])])
        import build_djay_mapping
        rows = {(r['midiMessageType'], r['midiChannel'], r['midiData']): r['keyPath'] for r in build_djay_mapping.build()['controls']}
        self.assertEqual(rows[(3, 4, 50)], 'turntable1.fx2ParameterValue')
