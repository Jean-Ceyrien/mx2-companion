"""Pads overlay: what it shows, the clicks it sends to the bridge, and the Instant FX names it reads from djay."""
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch

import mx2_instant_fx
import mx2_options
import mx2_overlay
import mx2_pad_layout
from mx2_bridge import DJAY_MODE_ACTIVE, Router
from mx2_native import NativeLEDs
from mx2_webapp import DesktopAPI

ROOT = Path(__file__).resolve().parent.parent
PROFILE = json.loads((ROOT / 'evidence/midi-profile.json').read_text())
NATIVE_MAP = json.loads((ROOT / 'evidence/native-protocol-map.json').read_text())


def native(**options):
    router, leds = Router(PROFILE, native=True), NativeLEDs(PROFILE, NATIVE_MAP)
    router.led_policy = leds
    options = dict(mx2_options.DEFAULTS, **options)
    leds.apply_options(options)
    router.apply_options(options)
    return router, leds


def run_page(script):
    """What `script` prints with overlay.js loaded as `page`, on a stand-in document; tick() is its renewal timer."""
    setup = '''const fs = require('fs'), vm = require('vm'), window = {addEventListener() {}};
        const any = new Proxy(function () {}, {get: (_, key) => key === Symbol.toPrimitive ? () => '' : any, set: () => true, apply: () => any});
        let tick;
        const page = vm.createContext({window, document: any, getComputedStyle: any, performance, innerWidth: 0, innerHeight: 0,
                                       setTimeout() {}, clearTimeout() {}, setInterval: run => { tick = run; }});
        for (const file of process.argv.slice(1)) vm.runInContext(fs.readFileSync(file, 'utf8'), page);'''
    files = [str(ROOT / 'distribution/ui' / name) for name in ('pad-banks.js', 'overlay.js')]
    return json.loads(subprocess.run(['node', '-e', setup + script, *files], capture_output=True, text=True, check=True).stdout)


class SurfaceTests(unittest.TestCase):
    def feedback(self, router, leds, status, *data):
        leds.feedback(status, list(data))
        router.feedback(status, list(data))

    def test_an_instant_fx_pad_lights_blinks_and_goes_off_with_djay(self):
        router, leds = native(pad_engine='djay')
        self.feedback(router, leds, 0x94, 2, DJAY_MODE_ACTIVE)  # djay: deck A is in Instant FX.
        self.assertEqual(router.pads_surface()['djay_mode'], [2, 0])
        seen = []
        for value in (94, 78, 94, 78, 94):  # Dimmed and active, same palette color.
            self.feedback(router, leds, 0x96, 3, value)
            seen.append(router.pads_surface()['lights'][0][3])
        self.assertEqual([lit for _, lit in seen], [False, True, False, True, False])
        self.assertEqual(len({color for color, _ in seen}), 1)

    def test_lights_match_the_pads_sent_to_the_mx2(self):
        for engine in ('companion', 'djay'):
            router, leds = native(pad_engine=engine, hotcue_sync='on')
            for pad, value in enumerate((64, 81, 96, 97, 0, 127, 70, 90)):
                self.feedback(router, leds, 0x96, pad, value)
            image = leds.render(router, 0)
            for pad, (color, lit) in enumerate(router.pads_surface()['lights'][0]):
                self.assertEqual(image[leds.pad_leds[0, pad]], leds.color(color, lit, leds.level), (engine, pad))

    def test_lights_keep_the_users_led_colors(self):
        router, leds = native()
        led = leds.pad_leds[1, 0]
        leds.color_overrides = {str(led): {'color': 13, 'mode': 'auto'}}
        self.assertEqual(router.pads_surface()['lights'][1][0], [13, False])
        self.feedback(router, leds, 0x97, 0, 127)
        self.assertEqual(router.pads_surface()['lights'][1][0], [13, True])
        leds.color_overrides[str(led)]['mode'] = 'off'
        self.assertFalse(router.pads_surface()['lights'][1][0][1])

    def test_cue_colors_are_djays_lit_or_dimmed_and_nothing_without_a_cue(self):
        for options in ({}, {'hotcue_sync': 'off'}, {'pad_engine': 'djay'}):  # Whatever the user's own LED colors.
            router, leds = native(**options)
            for pad, value in enumerate((66, 82, 78, 94, 0, 127)):  # Blue and red, active then dimmed; none; no color.
                self.feedback(router, leds, 0x96, pad, value)
            self.assertEqual(router.pads_surface()['cue_colors'], [[11, 11, 1, 1, None, None, None, None], [None] * 8])
        self.assertIsNone(Router(PROFILE).pads_surface()['cue_colors'])

    def test_midi_mode_leaves_the_color_to_the_bank(self):
        router = Router(PROFILE)
        router.feedback(0x96, [5, 127])
        surface = router.pads_surface()
        self.assertEqual(surface['lights'][0][5], [None, True])
        self.assertEqual(surface['ending'], [False, False])

    def test_loop_and_end_of_track(self):
        router, leds = native()
        self.feedback(router, leds, 0x91, 32, 127)
        self.feedback(router, leds, 0x9e, 2, 127)
        surface = router.pads_surface()
        self.assertEqual((surface['looping'], surface['ending']), ([False, True], [True, False]))


class PressTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.path = Path(self.temporary.name) / mx2_overlay.REQUEST
        self.router, _ = native(pad_engine='djay')
        self.writer, self.reader = mx2_overlay.PressWriter(self.path), mx2_overlay.PressReader(self.path)

    def play(self, now=0.0):
        return [data for to, data in self.reader.play(self.router, now) if to == 'virtual'] if self.reader.read(now) else []

    def press(self, *event):
        self.writer.press(os.getpid(), *event)

    def test_a_click_plays_like_the_controller(self):
        self.press(1, 22, True)
        self.assertEqual(self.play(), [[0x97, 2, 127]])
        self.assertEqual(self.router.pads_surface()['held'], [[1, 2]])
        self.assertEqual(self.play(), [])  # Once only.
        self.press(1, 22, False)
        self.assertEqual(self.play(), [[0x87, 2, 0]])

    def test_clicks_between_two_looks_all_arrive_in_order(self):
        for event in ((0, 12, True), (0, 20, True), (0, 20, False), (0, 12, False)):
            self.press(*event)
        self.assertEqual(self.play(), [[0x98, 0, 127], [0x88, 0, 0]])
        self.assertEqual(self.router.shift, [False, False])

    def test_a_hold_nobody_renews_is_released(self):
        self.press(0, 20, True)
        self.play(0.0)
        self.assertEqual(self.play(1.4), [])
        time.sleep(0.01)
        self.writer.renew()
        self.assertEqual(self.play(1.45), [])
        self.assertEqual(self.play(2.9), [])
        self.assertEqual(self.play(3.0), [[0x86, 0, 0]])
        self.assertEqual(self.router.held, {})

    def test_closing_releases_everything(self):
        self.press(0, 12, True)
        self.press(0, 20, True)
        self.play()
        self.writer.release_all()
        self.assertEqual(self.play(), [[0x88, 0, 0]])
        self.assertEqual(self.router.shift, [False, False])
        self.press(0, 20, True)
        self.play()
        self.path.unlink()
        self.assertEqual(self.play(), [[0x86, 0, 0]])

    def test_closed_and_reopened_the_first_click_plays(self):
        self.press(0, 20, True)
        self.press(0, 20, False)
        self.play()
        self.path.unlink()
        self.assertEqual(self.play(), [])
        self.writer = mx2_overlay.PressWriter(self.path)  # The same connection, a new window.
        self.press(0, 21, True)
        self.assertEqual(self.play(), [[0x96, 1, 127]])

    def test_a_release_that_could_not_be_written_is_sent_again(self):
        self.press(0, 20, True)
        self.play()
        with patch('mx2_overlay._write', side_effect=PermissionError):  # Windows, while the bridge reads the file.
            for attempt in (lambda: self.press(0, 20, False), self.writer.renew):
                with self.assertRaises(PermissionError):
                    attempt()
        self.writer.renew()
        self.assertEqual(self.play(0.1), [[0x86, 0, 0]])
        with patch('mx2_overlay._write') as write:
            self.writer.renew()
            write.assert_not_called()  # Written: nothing left to renew.

    @unittest.skipUnless(shutil.which('node'), 'node is needed to run the overlay code')
    def test_the_page_renews_until_a_failed_release_is_written(self):
        calls = run_page('''const answers = [true, false, false, true], calls = [];
            const answer = name => async () => { calls.push(name); return {ok: answers.shift()}; };
            window.pywebview = {api: {overlay_press: answer('press'), renew_overlay_presses: answer('renew')}};
            const settle = () => new Promise(done => setTimeout(done, 5));
            (async () => {
              page.send(0, 20, true); page.send(0, 20, false); await settle();
              for (let n = 0; n < 4; n += 1) { tick(); await settle(); }
              console.log(JSON.stringify(calls));
            })();''')
        self.assertEqual(calls, ['press', 'press', 'renew', 'renew'])

    @unittest.skipUnless(shutil.which('node'), 'node is needed to run the overlay code')
    def test_shift_keeps_the_section_and_says_what_the_pad_does(self):
        texts = run_page('''vm.runInContext(`live = {djay: true};
              info = {labels: {cue_delete1: 'SHIFT Cue 1 (hold: delete)', loop_4: 'Loop 4'},
                      layout: {hotcue: {shift: ['cue_delete1', 'loop_4', 'none']}}};`, page);
            const bank = {id: 'hotcue', shift: ['SHIFT Cue 1 (hold: delete)']}, sections = ['Intro', null, 'Drop'];
            const seen = [0, 1, 2].map(pad => page.padText(bank, 'shift', pad, sections));
            seen.push(page.padText(bank, 'normal', 0, sections));
            vm.runInContext('live = {djay: false}', page);
            seen.push(page.padText(bank, 'shift', 0, sections));
            console.log(JSON.stringify(seen));''')
        default = {'name': 'Intro', 'part': 'pre-trigger, hold:\u00a0delete'}
        self.assertEqual(texts, [default, {'name': 'Magic Cue 2', 'part': 'Loop 4'}, {'name': 'Drop', 'part': ''},
                                 {'name': 'Intro'}, default])

    @unittest.skipUnless(shutil.which('node'), 'node is needed to run the overlay code')
    def test_names_too_long_for_the_large_size_keep_the_small_one(self):
        names = [['Buildup', ''], ['Echo Out', 'Vocals'], ['Post-Chorus', ''], ['Post-Chorus', 'x'], ['Underwater', ''], ['Instrumental', ''],
                 ['Ping-Pong Delay', '']]
        found = run_page(f"console.log(JSON.stringify({json.dumps(names)}.map(pair => vm.runInContext('isLong', page)(...pair))));")
        self.assertEqual(found, [False, False, False, True, True, True, True])

    def test_foreign_and_malformed_requests_are_ignored(self):
        self.writer.press(os.getpid() + 1, 0, 20, True)
        self.assertEqual(self.play(), [])
        for events in ([[1, 0, 29, True]], [[1, 2, 20, True]], [[1, 0, 20, 1]], [['1', 0, 20, True]], ['x'], 'x'):
            time.sleep(0.002)
            self.path.write_text(json.dumps({'pid': os.getpid(), 'events': events}))
            self.assertEqual(self.play(), [], events)
        time.sleep(0.002)
        self.path.write_text('{"pid"')
        self.assertEqual(self.play(), [])

    def test_pad_memory_keeps_its_pads_and_the_light_show_gives_way(self):
        self.router.pad_game.arm('pads_ab', 'medium', 'Player')
        self.press(0, 20, True)
        self.assertEqual(self.play(), [])
        self.press(0, 20, False)
        self.play()
        self.router.pad_game.stop()
        self.router.show_active = self.router.interactive_show = True
        before = self.router.activity
        self.press(0, 20, True)
        self.assertEqual(self.play(), [[0x96, 0, 127]])
        self.assertGreater(self.router.activity, before)

    def test_reader_thread_sends_and_stops(self):
        sent, stopping = [], threading.Event()
        worker = threading.Thread(target=mx2_overlay.run_reader,
                                  args=(self.reader, stopping, threading.RLock(), self.router, sent.extend))
        worker.start()
        self.press(0, 21, True)
        deadline = time.monotonic() + 2
        while not sent and time.monotonic() < deadline:
            time.sleep(0.01)
        stopping.set()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertIn(('virtual', [0x96, 1, 127]), sent)


class InstantFXTests(unittest.TestCase):
    def test_names_come_from_djay_with_its_defaults(self):
        fx = mx2_instant_fx.slots({'DJInstantFXType3': 'InstantFXVocalEchoOutFull', 'DJInstantFXType4': 'InstantFXSpaceWarp',
                                   'DJInstantFXToggleMode': True})
        self.assertEqual(fx['names'][2], {'name': 'Echo Out', 'beats': '1', 'part': 'Vocals'})
        self.assertEqual(fx['names'][3]['name'], 'Space Warp')  # From a newer djay.
        self.assertEqual(fx['names'][0], {'name': 'Landing', 'beats': '1', 'part': ''})
        self.assertTrue(fx['latch'])

    def test_unreadable_preferences_name_nothing(self):
        self.assertIsNone(mx2_instant_fx.slots(None))
        self.assertIsNone(mx2_instant_fx.slots({}))

    def test_a_read_held_by_macos_blocks_nobody(self):
        answer, watcher = threading.Event(), mx2_instant_fx.Watcher()
        with patch('mx2_instant_fx.read_preferences', side_effect=lambda: answer.wait(2) and {'DJInstantFXType1': 'InstantFXGate'}) as read:
            started = time.monotonic()
            self.assertIsNone(watcher.latest())
            self.assertIsNone(watcher.latest())
            self.assertLess(time.monotonic() - started, 0.5)
            read.assert_called_once()
            answer.set()
            with watcher.busy:
                pass
            self.assertEqual(watcher.value['names'][0]['name'], 'Gate')

    def test_a_change_is_in_the_very_next_answer(self):
        watcher, stored = mx2_instant_fx.Watcher(), {'DJInstantFXType1': 'InstantFXGate'}
        with patch('mx2_instant_fx.read_preferences', side_effect=lambda: dict(stored)):
            for effect, name in (('InstantFXGate', 'Gate'), ('InstantFXPhaser', 'Phaser'), ('InstantFXReverb', 'Reverb')):
                stored['DJInstantFXType1'] = effect
                self.assertEqual(watcher.latest()['names'][0]['name'], name)

    def test_a_change_is_logged_once_with_its_route(self):
        lines, old, new = [], {'DJInstantFXType1': 'InstantFXGate'}, {'DJInstantFXType1': 'InstantFXPhaser'}
        watcher = mx2_instant_fx.Watcher(lines.append)
        with patch('mx2_instant_fx.sys.platform', 'darwin'), patch('mx2_instant_fx.read_live', return_value=old) as live, \
                patch('mx2_instant_fx.read_file', return_value=old):
            for answer in (old, new, new, None):
                live.return_value = answer
                watcher.latest()
                with watcher.busy:
                    pass
        self.assertEqual(lines, ['Instant FX change seen live, before the file.', 'Instant FX change seen in the file only.'])

    def test_shift_hot_cue_pads_do_not_promise_a_plain_delete(self):
        for n in range(1, 9):
            self.assertEqual(mx2_pad_layout.ACTIONS[f'cue_delete{n}'][1], f'SHIFT Cue {n} (hold: delete)')
        self.assertIn('`SHIFT Cue ${n} (hold: delete)`', (ROOT / 'distribution/ui/pad-banks.js').read_text(encoding='utf-8'))

    def test_the_lock_never_lets_clicks_through(self):
        text = (ROOT / 'tools/mx2_overlay.py').read_text(encoding='utf-8')
        for call in ('setIgnoresMouseEvents_', 'SetWindowLong'):
            self.assertNotIn(call, text)

    def test_the_overlay_says_when_the_names_are_blocked(self):
        api = DesktopAPI(Mock())
        with patch('mx2_webapp.sys.platform', 'darwin'), patch('mx2_instant_fx.read_preferences', return_value=None) as read, \
                patch('mx2_webapp.mx2_options.load') as options, \
                patch('mx2_instant_fx.refused', return_value=True), patch.object(mx2_instant_fx.Watcher, 'RETRY', 0):
            for mode, engine in (('midi', 'djay'), ('native', 'companion')):  # No effect name is shown: nothing to read or allow.
                api._connection_mode, options.return_value = mode, mx2_options.DEFAULTS | {'pad_engine': engine}
                self.assertFalse(api.get_overlay_info()['fx_blocked'], (mode, engine))
            read.assert_not_called()
            options.return_value = mx2_options.DEFAULTS | {'pad_engine': 'djay'}
            self.assertTrue(api.get_overlay_info()['fx_blocked'])
            read.return_value = {'DJInstantFXType1': 'InstantFXGate'}
            self.assertFalse(api.get_overlay_info()['fx_blocked'])

    def test_the_button_opens_files_and_folders(self):
        api = DesktopAPI(Mock())
        with patch('mx2_webapp.sys.platform', 'darwin'), patch('mx2_webapp.subprocess.Popen') as run:
            self.assertTrue(api.open_privacy()['ok'])
            self.assertTrue(run.call_args.args[0][1].endswith('?Privacy_FilesAndFolders'))
        with patch('mx2_webapp.sys.platform', 'win32'), patch('mx2_webapp.subprocess.Popen') as run:
            self.assertFalse(api.open_privacy()['ok'])
            run.assert_not_called()

    def test_settings_of_an_older_preview_still_load(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'overlay.json'
            path.write_text('{"opacity": 60, "cue_names": true}', encoding='utf-8')
            self.assertEqual(mx2_overlay.load(path), dict(mx2_overlay.DEFAULTS, opacity=60))
            with self.assertRaises(ValueError):
                mx2_overlay.save(path, 'cue_names', True)

    @unittest.skipUnless(shutil.which('node'), 'node is needed to run the overlay code')
    def test_a_magic_cue_shows_the_section_its_color_stands_for(self):
        rows = [[11, 4, 1, 4, 3, 12, 1, 11], [11, 9, 8, 8, 1, 9, 1, 11],  # Two real tracks, checked against djay's window.
                [None] * 8, [None, None, 11, None, None, None, None, None], [11] + [None] * 7, [11, 14, 1] + [None] * 5,
                [11, 9, 3, 12, 11, None, None, None], [11, 11, 9, 11] + [None] * 4, [9, 1, 12] + [None] * 5,
                [11, None, 11, 1, 11, 1, 11, 11],
                [11, 12, 1, 4, 9, 4, 9, 11], [11, 15, 8, 1, 8, 1, 15, 11], [8, 3, 1] + [None] * 5, [11, 3] + [None] * 6]
        script = ("const {sectionNames, keepColors} = require(process.argv[1]), kept = [];"
                  "const blink = [keepColors(kept, [1], 0), keepColors(kept, [null], 900), keepColors(kept, [null], 1100), keepColors([], [null], 0)];"
                  "console.log(JSON.stringify({names: JSON.parse(process.argv[2]).map(sectionNames), blink}))")
        found = json.loads(subprocess.run(['node', '-e', script, str(ROOT / 'distribution/ui/pad-banks.js'), json.dumps(rows)],
                                          capture_output=True, text=True, check=True).stdout)
        self.assertEqual(found['names'], [
            ['Intro', 'Break', 'Chorus', 'Break', 'Buildup', 'Drop', 'Chorus', 'Outro'],
            ['Intro', 'Instrumental', 'Verse', 'Verse', 'Chorus', 'Instrumental', 'Chorus', 'Outro'],
            [None] * 8, [None] * 8, [None] * 8, ['Intro', None, 'Chorus'] + [None] * 5,
            ['Intro', 'Groove', 'Buildup', 'Drop', 'Outro', None, None, None],  # A real track too.
            ['Intro', 'Intro', 'Groove / Instr.', 'Outro'] + [None] * 4, ['Groove / Instr.', 'Chorus', 'Drop'] + [None] * 5,
            ['Intro', None, None, 'Chorus', None, 'Chorus', 'Outro', 'Outro'],
            ['Intro', 'Drop', 'Chorus', 'Break', 'Groove / Instr.', 'Break', 'Groove / Instr.', 'Outro'],  # Two more real tracks.
            ['Intro', 'Post-Chorus', 'Verse', 'Chorus', 'Verse', 'Chorus', 'Post-Chorus', 'Outro'],
            ['Verse', 'Buildup / Pre', 'Chorus'] + [None] * 5, ['Intro', 'Buildup'] + [None] * 6])
        self.assertEqual(found['blink'], [[1], [1], [None], [None]])

    def test_companion_says_how_to_replace_an_old_permission(self):
        ui = Path(__file__).resolve().parents[1] / 'distribution' / 'ui'
        for name in ('index.html', 'app.js'):  # Off and on again keeps the old one, and macOS turns it off.
            with self.subTest(name):
                self.assertIn('Select djay Pro, click −, then turn it on again.', (ui / name).read_text(encoding='utf-8'))

    def test_companion_notices_that_macos_hides_the_names(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            place = home / mx2_instant_fx.DOMAIN
            with patch('mx2_webapp.user_state', return_value=home), patch('mx2_webapp.sys.platform', 'darwin'), \
                    patch('mx2_instant_fx.sys.platform', 'darwin'), patch('mx2_instant_fx.places', return_value=(place,)), \
                    patch('mx2_instant_fx.read_live', return_value=None):
                api = DesktopAPI(Mock())
                api._connection_mode = 'native'
                (home / 'options.json').write_text(json.dumps(mx2_options.DEFAULTS | {'pad_engine': 'djay'}), encoding='utf-8')
                self.assertFalse(api._djay_blocked())  # No djay, nothing to allow.
                file = place.with_name(place.name + '.plist')
                file.write_bytes(plistlib.dumps({'DJInstantFXType1': 'InstantFXGate'}))
                file.chmod(0)
                api._instant_fx.read_at -= 3
                self.assertTrue(api._djay_blocked())
                with patch.object(mx2_instant_fx, 'read_file') as read:
                    api._djay_blocked(), api.get_overlay_info(), api.get_overlay_info()
                    read.assert_not_called()  # Not again within two seconds.
                with patch('mx2_webapp.mx2_options.load', return_value={'pad_engine': 'companion'}):
                    self.assertFalse(api._djay_blocked())
                file.chmod(0o600)
                api._instant_fx.read_at -= 3
                self.assertFalse(api._djay_blocked())
                self.assertEqual(api._instant_fx.value['names'][0]['name'], 'Gate')

    def test_every_default_has_a_name(self):
        self.assertLessEqual(set(mx2_instant_fx.DEFAULTS), set(mx2_instant_fx.NAMES))


class OverlayAPITests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.state = Path(self.temporary.name)
        self.api = DesktopAPI(Mock())
        self.api._connection_mode = 'native'
        for item in (patch('mx2_webapp.user_state', return_value=self.state),
                     patch('mx2_webapp.mx2_overlay.set_opacity'), patch('mx2_webapp.mx2_overlay.set_fixed')):
            item.start()
            self.addCleanup(item.stop)

    def connect(self):
        self.api._process = SimpleNamespace(pid=4321, poll=Mock(return_value=None))

    def test_settings_are_validated_and_saved(self):
        self.assertTrue(self.api.set_overlay('opacity', 60)['ok'])
        for name, value in (('opacity', 10), ('opacity', True), ('decks', 'none'), ('decks', []), ('compact', 1), ('color', 'red')):
            self.assertFalse(self.api.set_overlay(name, value)['ok'], (name, value))
        self.assertEqual(self.api.get_overlay_info()['settings'], dict(mx2_overlay.DEFAULTS, opacity=60))

    def test_info_names_every_pad_and_mode(self):
        mx2_options.save(self.state / 'options.json', 'pad_engine', 'traktor')
        info = self.api.get_overlay_info()
        self.assertEqual(info['engine'], 'traktor')
        for layers in info['layout'].values():
            for pads in layers.values():
                self.assertTrue(set(pads) <= set(info['labels']))
        json.dumps(info)

    def test_presses_need_a_connection_and_a_known_control(self):
        self.assertFalse(self.api.overlay_press(0, 20, True)['ok'])
        self.connect()
        for event in ((2, 20, True), (0, 29, True), (0, 20, 1), (True, 20, True)):
            self.assertFalse(self.api.overlay_press(*event)['ok'], event)
        self.assertTrue(self.api.overlay_press(0, 20, True)['ok'])
        request = json.loads((self.state / mx2_overlay.REQUEST).read_text())
        self.assertEqual((request['pid'], [event[1:] for event in request['events']]), (4321, [[0, 20, True]]))

    def test_toggle_opens_then_closes_even_locked(self):
        window = MagicMock()
        with patch('mx2_webapp.mx2_overlay.create_window', return_value=window) as create:
            self.api.toggle_overlay()
            self.api.open_overlay_window()
        create.assert_called_once()
        self.assertTrue(self.api.lock_overlay(True)['ok'])
        mx2_overlay.set_fixed.assert_called_once_with(window, True)
        self.connect()
        self.assertTrue(self.api.overlay_press(0, 20, True)['ok'])  # Locked pads still play.
        self.assertFalse(self.api.resize_overlay('large')['ok'])
        self.assertTrue(self.api.lock_overlay(False)['ok'])
        self.assertTrue(self.api.resize_overlay('large')['ok'])
        self.api.lock_overlay(True)
        self.api.toggle_overlay()
        self.assertEqual(self.api.wait_pad_live('None'), {'closing': True})  # The page stops calling first.
        time.sleep(0.4)
        window.destroy.assert_called_once()
        self.api._forget_overlay_window(window)
        self.assertIsNone(self.api._overlay_window)
        self.assertFalse((self.state / mx2_overlay.REQUEST).exists())

    def test_opening_right_after_closing_makes_a_new_window(self):
        first, second = MagicMock(), MagicMock()
        first.destroy.side_effect = lambda: self.api._forget_overlay_window(first)  # As its closed event does.
        with patch('mx2_webapp.mx2_overlay.create_window', side_effect=[first, second]):
            self.api.toggle_overlay()
            self.api.toggle_overlay()
            self.assertTrue(self.api._overlay_closing)
            self.assertTrue(self.api.toggle_overlay()['ok'])
        self.assertIs(self.api._overlay_window, second)
        self.assertFalse(self.api._overlay_closing)

    def test_a_failed_window_can_be_opened_again(self):
        with patch('mx2_webapp.mx2_overlay.create_window', side_effect=RuntimeError('x')), self.assertLogs('mx2_webapp', 'ERROR'):
            self.assertFalse(self.api.open_overlay_window()['ok'])
        with patch('mx2_webapp.mx2_overlay.create_window', return_value=MagicMock()):
            self.assertTrue(self.api.open_overlay_window()['ok'])
            self.assertIsNotNone(self.api._overlay_window)

    def test_wait_pad_live_answers_a_change_at_once(self):
        self.connect()
        path = self.state / 'bridge-status.json'
        report = lambda pads: mx2_overlay._write(path, {'pid': 4321, 'updated_unix_time': time.time(), 'pads': pads})
        report({'n': 1})
        first = self.api.wait_pad_live(None)
        self.assertEqual(first['pads'], {'n': 1})
        threading.Timer(0.1, report, ({'n': 2},)).start()
        started = time.monotonic()
        self.assertEqual(self.api.wait_pad_live(first['stamp'])['pads'], {'n': 2})
        self.assertLess(time.monotonic() - started, 0.8)


if __name__ == '__main__':
    unittest.main()
