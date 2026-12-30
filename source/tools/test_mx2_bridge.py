import json
from pathlib import Path
import unittest

from mx2_bridge import Router, ROOT


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.router = Router(json.loads((ROOT / 'evidence/midi-profile.json').read_text()))

    def input(self, ch, n, v=127, family=0x90):
        return self.router.input(family | ch, [n, v])

    @staticmethod
    def virtual(messages):
        return [data for to, data in messages if to == 'virtual']

    def test_shift_move_push_hands_the_jog_to_the_loop_end(self):
        turn = lambda d=0: self.virtual(self.input(d, 19, 65, 0xb0))
        self.input(0, 12)
        self.assertEqual(self.virtual(self.input(0, 31)), [[0x92, 31, 127]])  # no loop: loop in/out as before
        self.input(0, 31, 0)
        self.input(0, 12, 0)
        self.router.feedback(0x90, [32, 127])
        self.input(0, 33)
        self.input(0, 12)
        self.assertEqual(self.virtual(self.input(0, 31)), [[0x80, 33, 0]])  # a scratch in progress is let go
        self.assertEqual(self.virtual(self.input(0, 31, 0)), [])
        self.input(0, 12, 0)
        self.assertEqual((self.router.last_led[(0, 10)], self.router.last_led[(0, 11)]), (127, 127))
        self.assertEqual(turn(), [[0xb0, 21, 65]])
        self.assertEqual(turn(1), [[0xb1, 20, 65]])  # other deck unaffected
        self.input(0, 33, 0)
        self.assertEqual(self.virtual(self.input(0, 33)), [])  # touching doesn't scratch
        self.assertEqual(self.virtual(self.input(0, 31)), [])  # MOVE push alone ends it, the loop stays
        self.assertEqual(turn(), [[0xb0, 20, 65]])
        self.input(0, 31, 0)
        for end in (lambda: self.router.feedback(0x90, [32, 0]), lambda: self.input(0, 10), self.router.panic):
            self.router.feedback(0x90, [32, 127])
            self.input(0, 12)
            self.input(0, 31)
            self.input(0, 31, 0)
            self.assertTrue(self.router.loop_jog[0])
            self.input(0, 12, 0)
            end()  # loop over, TT button, bridge stop
            self.assertFalse(self.router.loop_jog[0])
            self.assertEqual(self.router.last_led[(0, 11)], 0)

    def test_two_independent_shifts(self):
        self.input(0, 12)
        self.assertEqual(self.virtual(self.input(0, 29)), [[0x92, 29, 127]])
        self.assertEqual(self.virtual(self.input(1, 29)), [[0x91, 29, 127]])

    def test_release_keeps_press_route_when_shift_changes(self):
        self.input(0, 12)
        self.input(0, 28)
        self.input(0, 12, 0)
        self.assertEqual(self.virtual(self.input(0, 28, 0)), [[0x82, 28, 0]])

    def test_pad_release_survives_bank_and_shift_change(self):
        self.input(1, 18)  # sampler
        self.input(1, 20)
        self.input(1, 16)  # hotcue
        self.input(1, 12)
        self.assertEqual(self.virtual(self.input(1, 20, 0)), [[0x87, 32, 0]])

    def test_led_paint_keeps_presses_out_of_djay(self):
        self.assertTrue(self.input(0, 29))  # PLAY reaches djay normally
        self.input(0, 29, 0)
        self.router.learn(2)
        self.assertEqual(self.input(0, 29), [])
        self.assertEqual(self.router.pads_surface()['press'][:2], ['left.play', False])
        self.assertTrue(self.router.pads_surface()['learning'])
        self.router.learn(0)
        self.assertEqual(self.input(0, 29, 0), [])  # the release of a painted press stays out too
        self.assertTrue(self.input(0, 29))

    def test_pad_press_is_published_for_the_pads_page(self):
        self.input(1, 12)  # shift on deck B
        self.input(1, 22)
        surface = self.router.pads_surface()
        self.assertEqual(surface['touch'], [1, 2, True, 1])
        self.assertEqual(surface['held'], [[1, 2]])
        self.input(1, 22)  # repeat while held: not a new touch
        self.assertEqual(self.router.pads_surface()['touch'][3], 1)
        self.input(1, 22, 0)
        self.assertEqual(self.router.pads_surface()['held'], [])
        self.assertIn('pads', self.router.snapshot())

    def test_repeat_touch_ignored_and_jog_mode_releases_scratch(self):
        self.assertEqual(self.virtual(self.input(0, 33)), [[0x90, 33, 127]])
        self.assertEqual(self.virtual(self.input(0, 33)), [])
        self.assertEqual(self.virtual(self.input(0, 11)), [[0x80, 34, 0], [0x80, 35, 0], [0x80, 33, 0]])
        self.assertEqual(self.virtual(self.input(0, 33)), [])

    def test_relative_kept_absolute_sweep_reaches_zero(self):
        self.assertEqual(self.virtual(self.input(0, 19, 63, 0xb0)), [[0xb0, 20, 63]])
        self.assertEqual(self.virtual(self.input(2, 40, 1, 0xb0)), [[0xb4, 40, 0]])

    def test_jog_scratches_only_while_vinyl_touched(self):
        turn = lambda d=0: self.virtual(self.input(d, 19, 65, 0xb0))
        self.assertEqual(turn(), [[0xb0, 20, 65]])  # untouched: nudge
        self.input(0, 33)
        self.assertEqual(turn(), [[0xb0, 19, 65]])  # touched vinyl: scratch
        self.assertEqual(turn(1), [[0xb1, 20, 65]])  # other deck unaffected
        self.input(0, 33, 0, 0x80)
        self.assertEqual(turn(), [[0xb0, 20, 65]])
        self.input(0, 12)
        self.assertEqual(turn(), [[0xb2, 19, 65]])  # shift: seek unchanged
        self.input(0, 12, 0, 0x80)
        self.input(0, 11)  # CDJ mode: touch ignored, turns nudge
        self.input(0, 33)
        self.assertEqual(turn(), [[0xb0, 20, 65]])
        self.assertEqual(self.virtual(self.input(2, 40, 127, 0xb0)), [[0xb4, 40, 127]])

    def test_fx_selector_routes_both_decks_and_holds_release(self):
        self.input(4, 1)  # FX2
        self.assertEqual(self.virtual(self.input(2, 36, 127, 0xb0)), [[0xb4, 38, 127]])
        self.assertEqual(self.virtual(self.input(3, 2)), [[0x95, 42, 127]])
        self.input(4, 4)
        self.assertEqual(self.virtual(self.input(3, 2, 0)), [[0x85, 42, 0]])

    def test_feedback_hidden_bank_cached_and_restored(self):
        self.router.refresh_modes()
        self.assertEqual(self.router.feedback(0x96, [16, 127]), [])
        result = self.input(0, 17)
        self.assertIn(('hardware', [0x90, 20, 127]), result)
        result = self.input(0, 16)
        self.assertIn(('hardware', [0x90, 20, 0]), result)

    def test_shift_feedback_cannot_overwrite_normal_play_led(self):
        self.assertEqual(self.router.feedback(0x92, [29, 127]), [])
        self.assertEqual(self.router.feedback(0x90, [29, 127]), [('hardware', [0x90, 29, 127])])

    def test_pickup_uses_live_target_then_relocks_after_external_change(self):
        from unittest.mock import patch

        with patch('mx2_pickup.time.monotonic', side_effect=[1.0, 1.1, 1.2, 2.0, 3.0, 3.1]):
            self.router.pickup.set_enabled(True)
            self.router.feedback(0xbc, [36, 82])
            self.assertFalse(self.router.pickup.accept((4, 36), 20))
            self.assertTrue(self.router.pickup.accept((4, 36), 84))
            self.router.feedback(0xbc, [36, 84])
            self.assertTrue(self.router.pickup.accept((4, 36), 98))
            self.router.feedback(0xbc, [36, 41])
            self.assertFalse(self.router.pickup.accept((4, 36), 94))
            self.assertTrue(self.router.pickup.accept((4, 36), 35))
        self.assertTrue(self.router.pickup.accept((0, 20), 63))

    def test_pickup_applies_after_channel_fx_routing_and_relocks_on_switch(self):
        self.router.pickup.set_enabled(True)
        self.router.feedback(0xbc, [37, 127])
        self.assertEqual(self.router.input(0xb2, [36, 0]), [])
        self.router.input(0x94, [0, 127])
        self.assertEqual(self.router.input(0xb2, [36, 20]), [])
        self.assertEqual(self.router.input(0xb2, [36, 127]), [('virtual', [0xb4, 37, 127])])
        self.router.input(0x94, [4, 127])
        self.router.input(0x94, [0, 127])
        self.assertEqual(self.router.input(0xb2, [36, 15]), [])

    def test_neural_mix_eq_routes_separately_and_fx4_drives_every_fx(self):
        self.router.apply_options({'layout': 'stems', 'stems_eq': 'on'})
        self.assertEqual(self.virtual(self.input(0, 32, 127, 0xb0)), [[0xb0, 56, 127]])
        self.assertEqual(self.virtual(self.input(1, 35, 127, 0xb0)), [[0xb1, 59, 127]])
        self.input(4, 3)
        amount = lambda v: [m[1] for m in self.virtual(self.input(2, 36, v, 0xb0))]
        self.assertEqual(amount(90), [37, 38, 39])  # dry/wet of all three
        self.input(0, 12)
        self.assertEqual(amount(90), [49, 50, 51])  # SHIFT: their parameters
        self.input(0, 12, 0)
        self.assertEqual(self.virtual(self.input(2, 2)), [[0x94, 41, 127], [0x84, 41, 0]])  # nothing used yet: FX1
        self.input(2, 2, 0)
        self.router.feedback(0x94, [41, 127])
        self.router.feedback(0x94, [42, 0])
        self.router.feedback(0x94, [43, 127])
        self.assertEqual(self.virtual(self.input(2, 2)), [[0x94, 41, 127], [0x84, 41, 0],
                                                          [0x94, 43, 127], [0x84, 43, 0]])
        self.assertEqual(self.virtual(self.input(2, 2, 0)), [])
        for slot in (41, 43):
            self.router.feedback(0x94, [slot, 0])
        self.assertEqual(self.virtual(self.input(2, 2)), [[0x94, 41, 127], [0x84, 41, 0],  # the last ones return
                                                          [0x94, 43, 127], [0x84, 43, 0]])
        self.input(2, 2, 0)
        self.router.apply_options({'layout': 'stems'})
        self.assertEqual(self.virtual(self.input(0, 32, 127, 0xb0)), [[0xb0, 48, 127]])

    def test_fx4_amount_picks_up_each_effect_and_shift_never_makes_one_jump(self):
        self.router.apply_options({'layout': 'stems', 'stems_eq': 'on', 'pickup': 'on'})
        amount = lambda v: [m[1] for m in self.virtual(self.input(2, 36, v, 0xb0))]
        for number, value in ((37, 20), (38, 60), (39, 100)):
            self.router.feedback(0xbc, [number, value])
        self.input(4, 3)
        self.assertEqual([amount(v) for v in (0, 30, 70, 110)], [[], [37], [37, 38], [37, 38, 39]])
        self.input(0, 12)
        amount(110), amount(10)  # SHIFT moves the parameters, the knob ends far away
        self.input(0, 12, 0)
        self.assertEqual(amount(12), [])

    def test_shift_mixer_fx_steps_effects_both_ways(self):
        self.assertEqual(self.virtual(self.input(4, 2)), [])
        self.input(1, 12)
        self.assertEqual(self.virtual(self.input(4, 2)), [[0x93, 3, 127], [0x83, 3, 0]])  # next, deck B only
        self.assertEqual(self.virtual(self.input(3, 2)), [[0x93, 51, 127], [0x83, 51, 0]])  # SHIFT + ON: previous
        self.assertEqual(self.virtual(self.input(3, 2, 0)), [])
        self.assertEqual(self.virtual(self.input(2, 2)), [[0x94, 43, 127]])  # deck A without SHIFT: on/off
        self.input(4, 3)
        self.assertEqual(self.virtual(self.input(2, 2, 0)), [[0x84, 43, 0]])  # released where it was pressed

    def test_browse_can_turn_the_other_way(self):
        self.assertEqual(self.virtual(self.input(0, 16, 65, 0xb0)), [[0xb0, 16, 65]])
        self.router.apply_options({'browse_direction': 'inverted'})
        self.assertEqual(self.virtual(self.input(0, 16, 65, 0xb0)), [[0xb0, 16, 63]])
        self.assertEqual(self.virtual(self.input(0, 17, 65, 0xb0)), [[0xb0, 17, 65]])  # MOVE is unchanged

    def test_browse_moves_through_the_preview_with_shift_and_the_sources_with_favorite(self):
        for buttons in ('standard', 'swapped'):
            self.router.apply_options({'browse_direction': 'inverted', 'library_buttons': buttons})
            for deck in (0, 1):
                self.input(deck, 12)  # SHIFT: right = forward, whatever the BROWSE option.
                self.assertEqual(self.virtual(self.input(deck, 16, 65, 0xb0)), [[0xb2 + deck, 22, 63]])
                self.assertEqual(self.virtual(self.input(deck, 16, 63, 0xb0)), [[0xb2 + deck, 22, 65]])
                self.input(deck, 12, 0)
                self.assertEqual(self.virtual(self.input(deck, 4)), [])
                self.assertEqual(self.virtual(self.input(deck, 16, 65, 0xb0)), [[0xb2 + deck, 16, 63]])  # sources
                self.assertEqual(self.virtual(self.input(deck, 4, 0)), [])  # it was a turn, not a tap
                self.assertEqual(self.virtual(self.input(deck, 16, 65, 0xb0)), [[0xb0 + deck, 16, 63]])
                self.input(deck, 4)
                self.assertEqual(self.virtual(self.input(deck, 4, 0)), [[0x90 + deck, 4, 127], [0x80 + deck, 4, 0]])
        self.router.apply_options({'preview_speed': 3})
        self.input(0, 12)
        self.assertEqual(self.virtual(self.input(0, 16, 65, 0xb0)), [[0xb2, 22, 63]] * 3)
        self.router.apply_options({'preview_speed': 0})  # by song part, right = next
        self.assertEqual(self.virtual(self.input(0, 16, 65, 0xb0)), [[0xb2, 23, 63]])
        self.assertEqual(self.virtual(self.input(0, 4)), [[0x92, 4, 127]])  # SHIFT + FAVORITE is unchanged
        self.input(0, 12, 0)
        self.assertEqual(self.virtual(self.input(0, 4, 0)), [[0x82, 4, 0]])

    def test_interactive_show_controls_stay_local_while_the_show_is_playing(self):
        self.router.native = True
        self.router.apply_options({'interactive_show': 'on'})
        self.router.show_active = True
        self.assertEqual(self.input(0, 17, 65, 0xb0), [])
        self.assertGreater(self.router.show_speed, 1)
        self.assertEqual(self.input(0, 18, 65, 0xb0), [])  # Left LOOP SIZE: palette by default.
        self.assertEqual(self.router.show_palette, 1)
        self.assertEqual(self.input(0, 2), [])
        self.assertEqual(self.input(0, 2, 0), [])
        self.assertEqual(self.router.live_show_mode, 3)
        self.assertEqual(self.input(1, 28), [])
        self.assertEqual(self.input(1, 28, 0), [])
        self.assertEqual(self.router.live_show_mode, 4)
        self.router.show_active = False
        self.assertEqual(self.virtual(self.input(1, 28)), [[0x91, 28, 127]])

    def test_touched_follows_presses_and_moves_once_per_control(self):
        self.input(0, 2), self.input(0, 2, 0)
        first = self.router.touched
        self.assertIsNotNone(first)
        self.input(0, 17, 65, 0xb0), self.input(0, 17, 66, 0xb0)  # A knob turning counts once.
        self.assertEqual(self.router.touched[2], first[2] + 1)
        self.assertNotEqual(self.router.touched[0], first[0])
        self.input(0, 2), self.input(0, 2, 0)
        self.input(0, 2), self.input(0, 2, 0)  # The same button pressed twice counts twice.
        self.assertEqual(self.router.touched[2], first[2] + 3)

    def test_show_order_moves_shows_to_other_pads(self):
        import mx2_options
        order = [19] + [m for m in mx2_options.SHOW_ORDER if m != 19]  # K2000 dragged to the first slot.
        order.remove(5)
        order.insert(16, 5)  # Show 5 dragged onto FILTER.
        self.router.native = True
        self.router.apply_options({'interactive_show': 'on', 'show_order': order})
        self.router.show_active = True
        self.input(0, 20), self.input(0, 20, 0)
        self.assertEqual(self.router.live_show_mode, 19)
        self.input(4, 4), self.input(4, 4, 0)
        self.assertEqual(self.router.live_show_mode, 5)
        self.input(1, 28), self.input(1, 28, 0)  # CUE ▶ goes to the slot after FILTER.
        self.assertEqual(self.router.live_show_mode, order[17])
        self.router.apply_options({'show_order': [1, 1]})  # Invalid: back to the default order.
        self.assertEqual(self.router.show_order, mx2_options.SHOW_ORDER)

    def test_pad_game_consumes_pads_and_shift_without_leaking_to_djay(self):
        import time

        self.router.pad_game.start(time.monotonic())
        self.router.game_buttons = {(0, 22): 22}
        self.router.pad_game.sequence = [22]
        self.router.pad_game.replay(time.monotonic() - 2)
        self.assertEqual(self.input(0, 22), [])
        self.assertEqual(self.router.pad_game.score, 15)
        self.assertEqual(self.input(0, 22, 0), [])
        self.assertEqual(self.input(0, 12), [])
        self.assertFalse(self.router.pad_game.active)
        self.assertEqual(self.input(0, 12, 0), [])
        self.assertEqual(self.virtual(self.input(0, 29)), [[0x90, 29, 127]])

    def test_pickup_high_eq_waits_for_djay_on_both_decks(self):
        self.router.apply_options({'pickup': 'on'})
        for deck in (0, 1):
            self.router.feedback(0xbc + deck, [33, 75])
            first = self.input(2 + deck, 33, 0, 0xb0)
            self.assertEqual(self.virtual(first), [])
            after_crossing = self.input(2 + deck, 33, 127, 0xb0)
            self.assertEqual(self.virtual(after_crossing), [[0xb4 + deck, 33, 127]])

    def test_pickup_reads_pickup_mode_from_custom_mappings(self):
        import plistlib
        import tempfile
        from unittest.mock import patch

        rows = [dict(keyPath='turntable1.unmixerFourTrackChannel1VolumeEQ', midiChannel=0, midiData=32,
                     midiMessageType=3, pickupMode=True, output={}),
                dict(keyPath='turntable1.fx1ParameterValue', midiChannel=0, midiData=33, midiMessageType=3),
                dict(keyPath='turntable1.skipRotary', midiChannel=0, midiData=17, midiMessageType=3,
                     controlType='rotary-64', pickupMode=True)]
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / 'Custom.djayMidiMapping').write_bytes(
                plistlib.dumps({'endpointName': 'MX2 for djay', 'controls': rows}))
            (folder / 'Other.djayMidiMapping').write_bytes(
                plistlib.dumps({'endpointName': 'Other', 'controls': [dict(rows[1], pickupMode=True)]}))
            with patch('mx2_pickup.mapping_folders', return_value=[folder]):
                self.router.apply_options({'pickup': 'on'})
        self.assertNotIn((0, 17), self.router.pickup.targets)
        self.assertEqual(self.virtual(self.input(0, 32, 0, 0xb0)), [])  # Locked until it meets djay's 64.
        self.assertEqual(self.virtual(self.input(0, 32, 127, 0xb0)), [[0xb0, 32, 127]])
        self.router.feedback(0xb0, [32, 20])  # djay moved it: relock on the new value.
        self.assertEqual(self.virtual(self.input(0, 32, 127, 0xb0)), [])
        self.assertEqual(self.virtual(self.input(0, 33, 0, 0xb0)), [[0xb0, 33, 0]])  # No pickupMode.

    def test_fixed_mixer_eq_sends_high_mid_low_to_the_deck_eq(self):
        self.assertEqual(self.virtual(self.input(2, 33, 127, 0xb0)), [[0xb4, 33, 127]])  # Follows djay's EQ/N.
        self.router.apply_options({'mixer_eq': 'fixed'})
        for number, dest in ((33, 52), (34, 53), (35, 54)):
            self.assertEqual(self.virtual(self.input(3, number, 127, 0xb0)), [[0xb5, dest, 127]])
        self.assertEqual(self.virtual(self.input(2, 32, 127, 0xb0)), [[0xb4, 32, 127]])  # GAIN is unchanged.
        self.router.apply_options({'mixer_eq': 'fixed', 'pickup': 'on'})
        self.assertEqual(self.virtual(self.input(2, 34, 0, 0xb0)), [])  # Pickup: waits for the EQ's 64.

    def test_pickup_covers_main_and_optionally_the_crossfader(self):
        events = []
        self.router.pickup.log = events.append
        self.router.apply_options({'pickup': 'on'})
        self.assertEqual(self.virtual(self.input(4, 32, 0, 0xb0)), [])  # MAIN waits for djay's full volume.
        self.router.feedback(0xbe, [32, 2])  # djay reports MAIN at 2 on channel 15's feedback channel.
        self.assertEqual(self.virtual(self.input(4, 32, 0, 0xb0)), [[0xbf, 32, 0]])
        self.assertEqual([e['event'] for e in events], ['pickup_target', 'pickup_engaged'])
        self.assertEqual(self.virtual(self.input(4, 40, 0, 0xb0)), [[0xbf, 40, 0]])  # Crossfader is free by default.
        self.router.apply_options({'pickup': 'on', 'crossfader_pickup': 'on'})
        self.assertEqual(self.virtual(self.input(4, 40, 127, 0xb0)), [])
        self.router.feedback(0xbe, [40, 125])
        self.assertEqual(self.virtual(self.input(4, 40, 127, 0xb0)), [[0xbf, 40, 127]])

    def test_panic_releases_all_notes(self):
        self.input(0, 28)
        self.input(1, 33)
        self.assertEqual(sorted(self.virtual(self.router.panic())), [[0x80, 28, 0], [0x81, 33, 0]])
        self.assertFalse(self.router.held)

    def test_every_measured_control_recognized_no_invalid_output(self):
        for c in self.router.profile.values():
            for val in (c['max'], c['min']):
                result = self.router.input(c['family'] | c['channel'], [c['number'], val])
                for to, data in result:
                    self.assertIn(to, ('virtual', 'hardware'))
                    self.assertEqual(len(data), 3)
                    self.assertIn(data[0] & 240, (0x80, 0x90, 0xb0))
                    self.assertTrue(all(0 <= x < 128 for x in data[1:]))
        self.assertEqual(self.router.unknown_count, 0)


if __name__ == '__main__':
    unittest.main()


class PickupFolderTests(unittest.TestCase):
    def test_a_refused_mappings_folder_counts_as_empty(self):
        # macOS privacy can refuse ~/Music/djay/MIDI Mappings: pickup must carry on, not crash the bridge.
        import mx2_pickup

        class Refused:
            def glob(self, pattern):
                raise PermissionError(1, 'Operation not permitted')

        self.assertEqual(mx2_pickup.custom_controls([Refused()]), {})
