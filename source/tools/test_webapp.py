"""Offline desktop API tests. No app, controller, or virtual MIDI port is opened."""
import json
import plistlib
import shutil
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from mx2_webapp import DesktopAPI
from mx2_updates import ReleaseUpdate


class FakeMonitor:
    def __init__(self):
        self.running = True
        self.stop = Mock(side_effect=lambda: setattr(self, 'running', False))
        self.start = Mock(side_effect=lambda: setattr(self, 'running', True))
        self.snapshot = Mock(side_effect=lambda: dict(running=self.running, connected=True, mode='unknown', error=None))


class WebAppTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.state = self.root / 'state'
        self.state.mkdir()
        (self.root / 'mappings').mkdir()
        self.monitor = FakeMonitor()
        self.api = DesktopAPI(self.monitor)
        self.api._connection_mode = 'native'
        self.patches = [patch('mx2_webapp.user_state', return_value=self.state),
                        patch('mx2_webapp.resources', return_value=self.root),
                        patch('mx2_webapp.Path.home', return_value=self.root)]
        for item in self.patches:
            item.start()

    def tearDown(self):
        if self.api._log and not self.api._log.closed:
            self.api._log.close()
        for item in reversed(self.patches):
            item.stop()
        self.temporary.cleanup()

    def process(self):
        process = SimpleNamespace(pid=12345, returncode=None, poll=Mock(return_value=None), wait=Mock(), terminate=Mock())
        self.api._process = process
        self.api._started = time.time() - 20
        return process

    def test_pad_game_requests_target_only_a_ready_native_bridge(self):
        self.assertFalse(self.api.set_pad_game(True)['ok'])
        process = self.process()
        self.write_status()
        self.assertFalse(self.api.set_pad_game(True, 'wrong-mode')['ok'])
        self.assertTrue(self.api.set_pad_game(True, 'endless', 'hard', 'DJ', True)['ok'])
        command = json.loads((self.state / 'pad-game.request').read_text())
        self.assertEqual(command, {'pid': process.pid, 'action': 'arm', 'mode': 'endless',
                                   'difficulty': 'hard', 'player': 'DJ'})
        self.assertTrue(self.api.set_pad_game(False)['ok'])
        self.assertEqual(json.loads((self.state / 'pad-game.request').read_text())['action'], 'stop')
        self.api._connection_mode = 'midi'
        self.assertFalse(self.api.set_pad_game(True)['ok'])

    def test_light_show_play_and_stop_target_the_running_native_bridge(self):
        self.assertFalse(self.api.play_show(True)['ok'])  # No bridge yet.
        process = self.process()
        self.assertFalse(self.api.play_show('yes')['ok'])
        self.assertTrue(self.api.play_show(True)['ok'])
        self.assertEqual(json.loads((self.state / 'show.request').read_text()), {'pid': process.pid, 'play': True})
        self.assertTrue(self.api.play_show(False)['ok'])
        self.assertFalse(json.loads((self.state / 'show.request').read_text())['play'])
        self.api._connection_mode = 'midi'
        self.assertFalse(self.api.play_show(True)['ok'])

    def test_led_presets_are_validated_and_persisted(self):
        configuration = {'overrides': {'21': {'color': 3, 'mode': 'auto'},
                                       '51:shift:2': {'color': 7, 'mode': 'dim'}},
                         'presets': {'Amber': {'21': {'color': 4, 'mode': 'bright'}}}}
        self.assertTrue(self.api.save_led_colors(configuration)['ok'])
        self.assertEqual(self.api.get_led_colors(), {'ok': True, **configuration})
        for led, color in [('87', 3), ('21', True), ('21', -1)]:
            malformed = {'overrides': {led: {'color': color, 'mode': 'auto'}}, 'presets': {}}
            self.assertFalse(self.api.save_led_colors(malformed)['ok'])
        self.assertEqual(self.api.get_led_colors(), {'ok': True, **configuration})

    def write_status(self, **overrides):
        status = dict(pid=12345, updated_unix_time=time.time(), ready=True, running=True,
                      hid_connected=True, native_mode_confirmed=True,
                      feedback_messages=123, decode_errors=2)
        status.update(overrides)
        (self.state / 'bridge-status.json').write_text(json.dumps(status))

    def test_exited_bridge_shows_its_own_transport_error(self):
        process = self.process()
        process.poll.return_value = process.returncode = 2
        self.write_status(running=False, ready=False, error='Virtual MIDI port missing.')
        state = self.api.get_state()
        self.assertFalse(state['bridge']['running'])
        self.assertEqual(state['error'], 'Virtual MIDI port missing.')

    def test_exited_bridge_ignores_another_process_report(self):
        process = self.process()
        process.poll.return_value = process.returncode = 2
        self.write_status(pid=1, running=False, error='Old failure.')
        self.assertNotEqual(self.api.get_state()['error'], 'Old failure.')

    def test_native_install_waits_for_the_bridge_and_reserves_the_connection(self):
        busy = threading.Event()
        installer = SimpleNamespace(busy=busy, automatic=False, check=Mock(side_effect=busy.set))
        self.api._installer = installer
        process = self.process()

        self.assertFalse(self.api.install_update()['ok'])
        installer.check.assert_not_called()
        process.poll.return_value = 0
        self.assertTrue(self.api.install_update()['ok'])
        self.assertTrue(self.api.install_update()['ok'])
        installer.check.assert_called_once_with()
        self.assertFalse(self.api.start_bridge()['ok'])

    def test_automatic_updates_switch_drives_launch_check_and_installer(self):
        installer = SimpleNamespace(set_automatic=Mock())
        self.api._installer = installer
        self.assertFalse(self.api.set_option('auto_update', True)['ok'])
        installer.set_automatic.assert_not_called()
        self.assertTrue(self.api.set_option('auto_update', 'off')['ok'])
        installer.set_automatic.assert_called_once_with(False)
        with patch('mx2_webapp.threading.Thread') as thread:
            self.assertTrue(self.api.check_for_updates()['ok'])
            thread.assert_not_called()
            self.assertTrue(self.api.check_for_updates(True)['ok'])
            thread.assert_called_once()

    def test_update_check_is_nonblocking_and_opens_known_release(self):
        started = threading.Event()
        finish = threading.Event()
        done = threading.Event()

        def latest(_):
            started.set()
            finish.wait(2)
            return ReleaseUpdate('0.9.0', '## Changes\n- Everything in the release notes')

        check = self.api._check_release
        def run_check():
            check()
            done.set()

        with patch('mx2_webapp.mx2_updates.latest_update', side_effect=latest) as lookup, \
                patch.object(self.api, '_check_release', side_effect=run_check), \
                patch('mx2_webapp.open_item') as opening:
            self.assertTrue(self.api.check_for_updates()['ok'])
            self.assertTrue(started.wait(1))
            self.assertEqual(self.api.get_state()['update']['status'], 'checking')
            self.assertFalse(self.api.open_update_release('0.9.0')['ok'])
            self.assertTrue(self.api.check_for_updates(True)['ok'])
            finish.set()
            self.assertTrue(done.wait(1))
            self.assertEqual(self.api.get_state()['update'],
                             {'status': 'available', 'version': '0.9.0', 'manual': True})
            self.assertEqual(self.api.get_update_details(),
                             {'ok': True, 'version': '0.9.0', 'major': []})
            lookup.assert_called_once()
            self.assertFalse(self.api.open_update_release('0.9.1')['ok'])
            self.assertTrue(self.api.open_update_release('0.9.0')['ok'])
            opening.assert_called_once_with('https://github.com/Jean-Ceyrien/mx2-companion/releases')

    def test_update_failure_does_not_change_bridge_status(self):
        self.api._update['manual'] = True
        with patch('mx2_webapp.mx2_updates.latest_update', side_effect=OSError):
            self.api._check_release()
        state = self.api.get_state()
        self.assertEqual(state['update'], {'status': 'unavailable', 'manual': True})
        self.assertIsNone(state['error'])

    def test_hotcue_checkbox_selects_mapping_in_native_mode(self):
        original = 'Traktor MX2 - Native RGB'
        sync = 'Traktor MX2 - Native RGB Hot Cue Sync'
        with patch('mx2_webapp.sys.platform', 'darwin'):
            self.assertEqual(self.api.get_state()['mapping']['name'], original)
            self.api._mapping_opened = True
            self.assertTrue(self.api.set_option('hotcue_sync', 'on')['ok'])
            self.assertFalse(self.api.get_state()['mapping_opened'])
            self.assertEqual(self.api.get_state()['mapping']['name'], sync)
            self.assertTrue(self.api.set_connection_mode('midi')['ok'])
            self.assertFalse(self.api.get_state()['hotcue_sync_available'])
            self.assertFalse(self.api.set_option('hotcue_sync', 'off')['ok'])
            self.assertEqual(self.api.get_state()['mapping']['name'], 'Traktor MX2 - Visual Complete')
            self.assertTrue(self.api.set_connection_mode('native')['ok'])
            self.assertEqual(self.api.get_state()['mapping']['name'], sync)
        with patch('mx2_webapp.sys.platform', 'win32'):
            self.assertTrue(self.api.get_state()['hotcue_sync_available'])
            self.assertEqual(self.api.get_state()['mapping']['name'], 'Traktor MX2 - Windows RGB Hot Cue Sync')
            self.assertTrue(self.api.set_option('hotcue_sync', 'off')['ok'])
            self.assertEqual(self.api.get_state()['mapping']['name'], 'Traktor MX2 - Windows RGB')

    def test_djay_pads_switch_saves_without_installing(self):
        with patch('mx2_webapp.sys.platform', 'darwin'), \
                patch.object(self.api, 'import_mapping', return_value={'ok': True, 'message': 'Opened'}) as install:
            self.assertEqual(self.api.set_option('pad_engine', 'djay'), {'ok': True})  # Later: saved, djay untouched.
            self.assertEqual(self.api.get_state()['mapping']['name'], 'Traktor MX2 - Native RGB djay Pads')
            install.reset_mock()
            self.assertTrue(self.api.set_option('pad_engine', 'traktor')['ok'])  # Same mapping name, other pads.
            self.assertEqual(self.api.get_pad_editor()['preset'], 'traktor')
            self.assertTrue(self.api.set_option('pad_engine', 'djay')['ok'])
            self.assertTrue(self.api.set_option('hotcue_sync', 'on')['ok'])  # djay Pads already include cue colors.
            self.assertEqual(self.api.get_state()['mapping']['name'], 'Traktor MX2 - Native RGB djay Pads')
            self.assertTrue(self.api.set_connection_mode('midi')['ok'])
            self.assertFalse(self.api.set_option('pad_engine', 'companion')['ok'])
            self.assertEqual(self.api.get_state()['mapping']['name'], 'Traktor MX2 - Visual Complete')
            self.assertTrue(self.api.set_connection_mode('native')['ok'])
            install.reset_mock()
            self.assertTrue(self.api.set_option('pad_engine', 'companion')['ok'])
            install.assert_not_called()
            self.assertEqual(self.api.get_state()['mapping']['name'], 'Traktor MX2 - Native RGB Hot Cue Sync')
        with patch('mx2_webapp.sys.platform', 'win32'), \
                patch.object(self.api, 'import_mapping', return_value={'ok': True}):
            self.assertTrue(self.api.set_option('pad_engine', 'djay')['ok'])
            self.assertEqual(self.api.get_state()['mapping']['name'], 'Traktor MX2 - Windows RGB djay Pads')

    def test_pad_editor_generates_the_installed_mapping(self):
        name = 'Traktor MX2 - Native RGB Hot Cue Sync.djayMidiMapping'
        shutil.copyfile(Path(__file__).resolve().parent.parent / 'mappings' / name, self.root / 'mappings' / name)
        editor = self.api.get_pad_editor()
        self.assertEqual(editor['modes'][5], {'id': 'bounce_loop', 'label': 'Bounce Loop', 'color': 'green'})
        self.assertIn({'id': 'roll_drums_05', 'label': 'Drums roll 1/2'},
                      next(g['actions'] for g in editor['groups'] if g['group'] == 'Loop rolls'))
        self.assertFalse(self.api.set_pad_action('bounce_loop', 'shift', 0, 'format_disk')['ok'])
        self.assertTrue(self.api.set_pad_action('bounce_loop', 'shift', 0, 'roll_drums_05')['ok'])
        self.assertEqual(self.api.get_pad_editor()['layout']['bounce_loop']['shift'][0], 'roll_drums_05')
        with patch('mx2_webapp.sys.platform', 'darwin'):
            rows = plistlib.loads(self.api._mapping_bytes('Traktor MX2 - Native RGB djay Pads'))['controls']
        self.assertIn({'keyPath': 'turntable2.bounceLoopDrums05BeatInterval', 'midiChannel': 9, 'midiData': 0,
                       'midiMessageType': 1, 'condition': 'modifier2 == 5'}, rows)
        self.assertTrue(self.api.reset_pads('bounce_loop')['ok'])
        self.assertEqual(self.api.get_pad_editor()['layout']['bounce_loop']['shift'][0], 'roll_1')

    def test_open_target_only_opens_djay(self):
        with patch('mx2_webapp.sys.platform', 'darwin'), \
                patch('mx2_webapp.Path.exists', return_value=True), \
                patch('mx2_webapp.open_item') as opening:
            self.assertTrue(self.api.open_target()['ok'])
        opening.assert_called_once_with(Path('/Applications/djay Pro.app'))
        self.assertNotIn('target', self.api.get_state())

    def test_open_target_launches_djay_store_app_on_windows(self):
        found = SimpleNamespace(stdout='59BEBC1A.djay_e3tqh12mt5rj6!App\r\n')
        with patch('mx2_webapp.sys.platform', 'win32'), \
                patch('mx2_webapp.subprocess.run', return_value=found), \
                patch('mx2_webapp.subprocess.Popen') as launching:
            self.assertTrue(self.api.open_target()['ok'])
        launching.assert_called_once_with(['explorer.exe', 'shell:AppsFolder\\59BEBC1A.djay_e3tqh12mt5rj6!App'])
        with patch('mx2_webapp.sys.platform', 'win32'), \
                patch('mx2_webapp.subprocess.run', return_value=SimpleNamespace(stdout='')):
            self.assertIn('Microsoft Store', self.api.open_target()['message'])

    def test_background_option_preserves_the_connection_until_explicit_quit(self):
        process = self.process()
        self.api._window = Mock()
        tray = Mock()
        self.assertFalse(self.api.set_option('run_in_background', 'on')['ok'])
        self.api._register_tray(tray)
        self.assertTrue(self.api.get_state()['background_available'])
        tray.set_visible.assert_called_once_with(False)
        self.assertFalse(self.api._should_hide_window())
        self.assertTrue(self.api.set_option('run_in_background', 'on')['ok'])
        tray.set_visible.assert_called_with(True)
        self.assertTrue(self.api._should_hide_window())
        self.assertTrue(self.api.get_state()['bridge']['running'])
        self.assertFalse((self.state / 'stop.request').exists())
        self.monitor.stop.assert_not_called()

        self.assertTrue(self.api.set_option('run_in_background', 'off')['ok'])
        self.assertFalse(self.api._should_hide_window())
        tray.set_visible.assert_called_with(False)
        self.assertTrue(self.api.set_option('run_in_background', 'on')['ok'])
        self.assertTrue(self.api.quit_app()['ok'])
        self.assertFalse(self.api._should_hide_window())
        self.api._quit_thread.join(timeout=2)
        self.api._window.destroy.assert_called_once_with()
        self.assertEqual((self.state / 'stop.request').read_text(), str(process.pid))
        self.monitor.stop.assert_called_once()

    def test_quit_reports_progress_without_blocking_window(self):
        process = self.process()
        actions = []
        bridge_waiting = threading.Event()
        bridge_release = threading.Event()
        monitor_waiting = threading.Event()
        monitor_release = threading.Event()
        def wait_for_bridge(timeout):
            actions.append('bridge-wait')
            bridge_waiting.set()
            bridge_release.wait(2)
            actions.append('bridge-exit')
        def stop_monitor():
            monitor_waiting.set()
            monitor_release.wait(2)
            actions.append('monitor-exit')
        process.wait.side_effect = wait_for_bridge
        self.monitor.stop.side_effect = stop_monitor
        self.api._window = SimpleNamespace(destroy=lambda: actions.append('window-close'))
        self.assertTrue(self.api.quit_app()['ok'])
        self.assertTrue(bridge_waiting.wait(1))
        self.assertEqual(self.api.get_quit_progress()['stage'], 'bridge')
        self.assertEqual(actions, ['bridge-wait'])
        bridge_release.set()
        self.assertTrue(monitor_waiting.wait(1))
        self.assertEqual(self.api.get_quit_progress()['stage'], 'monitor')
        self.assertNotIn('window-close', actions)
        monitor_release.set()
        self.api._quit_thread.join(timeout=2)
        self.assertFalse(self.api._quit_thread.is_alive())
        self.assertEqual((self.state / 'stop.request').read_text(), str(process.pid))
        self.assertEqual(actions, ['bridge-wait', 'bridge-exit', 'monitor-exit', 'window-close'])
        self.assertEqual(self.api.get_quit_progress()['percent'], 100)
        process.wait.assert_called_once_with(timeout=2)
        self.monitor.stop.assert_called_once()
        self.assertFalse(self.api.start_bridge()['ok'])
        self.api._shutdown()
        self.monitor.stop.assert_called_once()

    def test_controls_window_pins_and_unpins(self):
        self.assertFalse(self.api.pin_controls_window(True)['ok'])  # No window open yet.
        window = SimpleNamespace(on_top=True, show=Mock())
        self.api._controls_window = window
        self.assertEqual(self.api.pin_controls_window(False), {'ok': True, 'pinned': False})
        self.assertFalse(window.on_top)
        self.assertFalse(self.api.pin_controls_window('yes')['ok'])
        self.assertEqual(self.api.open_controls_window(), {'ok': True, 'pinned': False})  # Reuses the open one.
        window.show.assert_called_once()
        self.assertTrue(self.api.get_state()['controls_window'])
        window.destroy = Mock(side_effect=lambda: setattr(self.api, '_controls_window', None))  # As its closed event does.
        self.assertTrue(self.api.close_controls_window()['ok'])
        self.assertFalse(self.api.get_state()['controls_window'])

    def test_wrong_pid_or_previous_run_status_ignored(self):
        self.process()
        for values in (dict(pid=54321), dict(updated_unix_time=self.api._started - 1)):
            self.write_status(**values)
            state = self.api.get_state()
            self.assertTrue(state['bridge']['running'])
            self.assertFalse(state['bridge']['ready'])
            self.assertFalse(state['bridge']['fresh'])
            self.assertEqual(state['bridge']['feedback_messages'], 0)
            self.assertEqual(state['hardware']['mode'], 'unknown')

    def test_stale_status_does_not_publish_ready_or_feedback(self):
        self.process()
        self.write_status(updated_unix_time=time.time() - 10)
        state = self.api.get_state()
        self.assertTrue(state['bridge']['running'])
        self.assertFalse(state['bridge']['ready'])
        self.assertFalse(state['bridge']['fresh'])
        self.assertEqual(state['bridge']['feedback_messages'], 0)
        self.assertEqual(state['hardware']['mode'], 'unknown')

    def test_fresh_matching_status_is_visible(self):
        self.process()
        self.write_status()
        state = self.api.get_state()
        self.assertTrue(state['bridge']['ready'])
        self.assertTrue(state['bridge']['fresh'])
        self.assertEqual(state['bridge']['feedback_messages'], 123)
        self.assertEqual(state['hardware']['mode'], 'native')

    def test_monitor_remains_active_after_bridge_stop(self):
        self.process()
        self.assertTrue(self.api.stop_bridge()['ok'])
        self.api._process = None
        state = self.api.get_state()
        self.assertFalse(state['bridge']['running'])
        self.assertTrue(state['hardware']['running'])
        self.assertTrue(state['hardware']['connected'])
        self.monitor.snapshot.assert_called()
        self.monitor.stop.assert_not_called()

    def test_import_uses_writable_copy_even_if_djay_moves_it(self):
        for platform, title in (('darwin', 'Traktor MX2 - Native RGB'), ('win32', 'Traktor MX2 - Windows RGB')):
            source = self.root / 'mappings' / (title + '.djayMidiMapping')
            source.write_bytes(b'fake mapping')
            seen = []
            def simulate_djay_import(path):
                seen.append(path)
                self.assertNotEqual(path, source)
                self.assertEqual(path.read_bytes(), source.read_bytes())
                path.unlink()
            with patch('mx2_webapp.sys.platform', platform), patch('mx2_webapp.open_item', side_effect=simulate_djay_import):
                self.assertTrue(self.api.import_mapping()['ok'])
            self.assertEqual(seen, [self.state / 'Import' / source.name])
            self.assertEqual(source.read_bytes(), b'fake mapping')
            self.assertTrue(self.api.get_state()['mapping_opened'])

    def test_matching_installed_mapping_does_not_reimport(self):
        title = self.api._mapping_name() + '.djayMidiMapping'
        source = self.root / 'mappings' / title
        mapping = dict(endpointName='MX2 for djay', controls=[dict(keyPath='mixer.crossfade')], outputs=[])
        source.write_bytes(plistlib.dumps(mapping))
        installed = self.root / 'Music/djay/MIDI Mappings'
        installed.mkdir(parents=True)
        (installed / title).write_bytes(plistlib.dumps(dict(mapping, editor='djay')))
        with patch('mx2_webapp.Path.home', return_value=self.root), patch('mx2_webapp.open_item') as opening:
            self.assertTrue(self.api.mapping_status()['installed'])
            self.assertTrue(self.api.import_mapping()['ok'])
            opening.assert_not_called()

    def test_install_replaces_other_companion_mappings(self):
        installed = self.root / 'Music/djay/MIDI Mappings'
        installed.mkdir(parents=True)
        for name, endpoint in (('Traktor MX2 - Old', 'MX2 for djay'), ('Traktor MX2 - Other', 'Traktor MX2')):
            (installed / (name + '.djayMidiMapping')).write_bytes(plistlib.dumps(dict(endpointName=endpoint)))
        (self.root / 'mappings' / (self.api._mapping_name() + '.djayMidiMapping')).write_bytes(b'new mapping')
        with patch('mx2_webapp.Path.home', return_value=self.root), patch('mx2_webapp.open_item'):
            result = self.api.import_mapping()
        self.assertTrue(result['ok'])
        self.assertIn(self.api._mapping_name(), result['message'])
        self.assertEqual([p.name for p in installed.iterdir()], ['Traktor MX2 - Other.djayMidiMapping'])
        self.assertEqual(len(list((self.state / 'Removed mappings').glob('*/Traktor MX2 - Old.djayMidiMapping'))), 1)

    def test_install_moves_an_outdated_mapping_with_the_same_name(self):
        installed = self.root / 'Music/djay/MIDI Mappings'
        installed.mkdir(parents=True)
        title = self.api._mapping_name() + '.djayMidiMapping'
        (installed / title).write_bytes(plistlib.dumps(dict(endpointName='MX2 for djay', controls=[])))
        (self.root / 'mappings' / title).write_bytes(plistlib.dumps(dict(endpointName='MX2 for djay', controls=[{}])))
        with patch('mx2_webapp.Path.home', return_value=self.root), patch('mx2_webapp.open_item'):
            self.assertTrue(self.api.import_mapping()['ok'])
        self.assertEqual(list(installed.iterdir()), [])  # djay imports the new one under its own name.
        self.assertEqual(len(list((self.state / 'Removed mappings').glob('*/' + title))), 1)

    def test_remove_mappings_moves_only_mx2_files_to_backup(self):
        installed = self.root / 'Music/djay/MIDI Mappings'
        installed.mkdir(parents=True)
        for name, endpoint in (('Traktor MX2 - Native RGB', 'MX2 for djay'),
                               ('Traktor MX2 - Native RGB Stems', 'MX2 for djay'),
                               ('Traktor MX2 - Other', 'Traktor MX2'), ('My mapping', 'MX2 for djay')):
            (installed / (name + '.djayMidiMapping')).write_bytes(plistlib.dumps(dict(endpointName=endpoint)))
        with patch('mx2_webapp.Path.home', return_value=self.root):
            self.assertTrue(self.api.remove_mappings()['ok'])
            self.assertFalse(self.api.mapping_status()['installed'])
            self.assertIn('No MX2 mapping', self.api.remove_mappings()['message'])
        left = sorted(path.name for path in installed.iterdir())
        self.assertEqual(left, ['My mapping.djayMidiMapping', 'Traktor MX2 - Other.djayMidiMapping'])
        backups = list((self.state / 'Removed mappings').glob('*/*.djayMidiMapping'))
        self.assertEqual(len(backups), 2)

    def test_midi_selection_persists_uses_visual_mapping_and_worker(self):
        title = 'Traktor MX2 - Visual Complete.djayMidiMapping'
        source = self.root / 'mappings' / title
        source.write_bytes(plistlib.dumps(dict(endpointName='MX2 for djay', controls=[], outputs=[])))
        with patch('mx2_webapp.sys.platform', 'darwin'), patch('mx2_webapp.open_item') as opening, \
                patch('mx2_webapp.subprocess.Popen') as spawning, patch('mx2_webapp.djay_running', return_value=False):
            spawning.return_value.poll.return_value = None
            self.assertTrue(self.api.set_connection_mode('midi')['ok'])
            self.assertEqual((self.state / 'connection-mode.txt').read_text(), 'midi\n')
            self.assertEqual(self.api.get_state()['connection_mode'], 'midi')
            self.assertTrue(self.api.import_mapping()['ok'])
            self.assertEqual(opening.call_args.args[0].name, title)
            self.assertTrue(self.api.start_bridge()['ok'])
            self.assertEqual(spawning.call_args.args[0][-1], '--bridge-worker-midi')
            self.assertFalse(self.api.set_connection_mode('native')['ok'])

    def test_starting_while_djay_is_open_asks_for_a_djay_restart(self):
        with patch('mx2_webapp.subprocess.Popen') as spawning:
            spawning.return_value.poll.return_value = None
            with patch('mx2_webapp.djay_running', return_value=True):
                self.assertIn('quit and reopen', self.api.start_bridge()['message'])
            # The bridge stops: the status poll closes its log, or Windows can't delete the folder.
            self.api._log.close()
            self.api._process = None
            with patch('mx2_webapp.djay_running', return_value=False):
                self.assertNotIn('message', self.api.start_bridge())

    def test_midi_mode_is_unavailable_on_windows(self):
        with patch('mx2_webapp.sys.platform', 'win32'):
            self.assertFalse(self.api.set_connection_mode('midi')['ok'])

    def test_modified_mapping_is_not_reported_as_matching(self):
        title = 'Traktor MX2 - Native RGB.djayMidiMapping'
        source = self.root / 'mappings' / title
        source.write_bytes(plistlib.dumps(dict(endpointName='MX2 for djay', controls=[], outputs=[])))
        installed = self.root / 'Music/djay/MIDI Mappings'
        installed.mkdir(parents=True)
        (installed / title).write_bytes(plistlib.dumps(dict(endpointName='MX2 for djay', controls=[dict(keyPath='wrong')], outputs=[])))
        with patch('mx2_webapp.Path.home', return_value=self.root):
            self.assertFalse(self.api.mapping_status()['installed'])

    def test_pad_editor_previews_a_preset_without_saving_it(self):
        self.assertEqual(self.api.get_pad_editor('traktor')['layout']['neural_mix']['normal'][4], 'none')
        self.assertEqual(self.api.get_pad_editor()['preset'], 'djay')
        self.assertEqual(self.api.get_pad_editor('nope')['preset'], 'djay')

    def test_an_older_companion_mapping_is_reported_as_outdated(self):
        (self.root / 'mappings' / (self.api._mapping_name() + '.djayMidiMapping')).write_bytes(
            plistlib.dumps(dict(endpointName='MX2 for djay', controls=[{}], outputs=[])))
        with patch('mx2_webapp.Path.home', return_value=self.root):
            self.assertFalse(self.api.mapping_status()['outdated'])
            installed = self.root / 'Music/djay/MIDI Mappings'
            installed.mkdir(parents=True)
            (installed / 'Traktor MX2 - Visual Complete.djayMidiMapping').write_bytes(plistlib.dumps(dict(endpointName='MX2 for djay')))
            status = self.api.mapping_status()
        self.assertEqual((status['installed'], status['outdated']), (False, True))

    def test_run_starts_monitor_without_starting_bridge(self):
        import mx2_webapp
        self.monitor.running = False
        def render(*args, **kwargs):
            self.assertTrue(self.monitor.running)
        window = Mock()
        class Event(list):  # pywebview's Event: += adds a handler.
            def __iadd__(self, handler):
                self.append(handler)
                return self
        window.events.closed = Event()
        webview = SimpleNamespace(create_window=Mock(return_value=window), start=Mock(side_effect=render))
        with patch.dict(sys.modules, webview=webview), \
                patch('mx2_device_monitor.DeviceMonitor', return_value=self.monitor) as factory, \
                patch('mx2_webapp.subprocess.Popen') as spawning:
            mx2_webapp.run()
        self.monitor.start.assert_called_once()
        self.monitor.stop.assert_called_once()
        self.assertEqual(factory.call_args.args[0][-1], '--observe')
        spawning.assert_not_called()
        self.assertEqual(len(window.events.closed), 2)  # Closing the main window closes the floating ones too.


if __name__ == '__main__':
    unittest.main()
