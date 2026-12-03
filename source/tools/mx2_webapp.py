"""Desktop controller for the bundled WebKit/WebView2 interface.

Only predefined actions are exposed to the bundled interface. No arbitrary
paths, commands, URLs or incoming MIDI messages are accepted from JavaScript.
"""
import json
import logging
import os
import plistlib
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import threading
import time

from mx2_desktop import HOTCUE_MAPPING, UPDATE_PREVIEW, command, open_item, resources, user_state, VERSION
import mx2_led_colors
import mx2_options
import mx2_sparkle
import mx2_updates


class DesktopAPI:
    def __init__(self, monitor=None, installer=None):
        self._monitor = monitor
        self._installer = installer
        self._lock = threading.RLock()
        self._process = None
        self._log = None
        self._started = 0
        self._error = None
        self._mapping_opened = False
        self._connection_mode = self._load_connection_mode()
        self._closed = False
        self._quitting = False
        self._quit_thread = None
        self._quit_progress = {'stage': 'idle', 'percent': 0, 'message': ''}
        self._window = None
        self._controls_fullscreen = False
        self._update = {'status': 'idle', 'manual': False}
        self._release_notes = ''

    def get_state(self):
        with self._lock:
            process = self._process
            alive = process is not None and process.poll() is None
            if process is not None and not alive:
                if process.returncode:
                    self._error = 'The bridge stopped. Close any other MX2 bridge and try again.'
                self._process = None
                if self._log:
                    self._log.close(); self._log = None
            hardware = self._monitor.snapshot() if self._monitor else {
                'running': False, 'connected': False, 'mode': 'unknown', 'error': 'Device monitor is unavailable.'}
            bridge = {}
            if alive:
                try:
                    state = json.loads((user_state() / 'bridge-status.json').read_text())
                    if (state.get('pid') == process.pid and state.get('running')
                            and state.get('updated_unix_time', 0) >= self._started
                            and 0 <= time.time() - state['updated_unix_time'] < 4):
                        bridge = state
                        bridge['fresh'] = time.time() - state['updated_unix_time'] < 4
                        if bridge['fresh'] and bridge.get('hid_connected'):
                            hardware['connected'] = True
                            if bridge.get('native_mode_confirmed'):
                                hardware.update(mode='native', stale=False, last_observed_mode='native')
                except (OSError, ValueError, KeyError):
                    pass
            return {'version': VERSION, 'platform': sys.platform,
                    'connection_mode': self._connection_mode,
                    'midi_available': sys.platform == 'darwin',
                    'hardware': hardware, 'bridge': {'running': alive, 'ready': bool(bridge.get('ready')),
                    'fresh': bool(bridge.get('fresh')), 'feedback_messages': bridge.get('feedback_messages', 0),
                    'decode_errors': bridge.get('decode_errors', 0)}, 'mapping_opened': self._mapping_opened,
                    'mapping': self.mapping_status(), 'error': self._error,
                    'options': mx2_options.load(user_state() / 'options.json'),
                    'hotcue_sync_available': self._hotcue_sync_available(),
                    'update': dict(self._update),
                    'installer': {'available': self._installer is not None,
                                  'busy': bool(self._installer and self._installer.busy.is_set())}}

    def install_update(self):
        with self._lock:
            if self._closed or self._quitting or self._installer is None:
                return {'ok': False}
            if self._process and self._process.poll() is None:
                return {'ok': False, 'message': 'Stop the bridge before installing an update.'}
            if not self._installer.busy.is_set():
                self._installer.check()
            return {'ok': True}

    def check_for_updates(self, manual=False):
        """Run the release lookup off the UI and bridge threads. Automatic lookups run once, at launch."""
        if UPDATE_PREVIEW and self._installer:
            return {'ok': True}
        if manual is not True and mx2_options.load(user_state() / 'options.json')['auto_update'] == 'off':
            return {'ok': True}
        with self._lock:
            if self._closed or self._quitting:
                return {'ok': False}
            if self._update['status'] == 'checking':
                if manual is True:
                    self._update['manual'] = True
                return {'ok': True}
            self._update = {'status': 'checking', 'manual': manual is True}
            threading.Thread(target=self._check_release, name='MX2 update check', daemon=True).start()
            return {'ok': True}

    def _check_release(self):
        try:
            release = mx2_updates.latest_update(VERSION)
            result = {'status': 'available', 'version': release.version} if release else {'status': 'current'}
        except (OSError, ValueError):
            release = None
            result = {'status': 'unavailable'}
        with self._lock:
            self._update = dict(result, manual=self._update['manual'])
            self._release_notes = release.notes if release else ''

    def get_update_details(self):
        with self._lock:
            if self._closed or self._quitting or self._update['status'] != 'available':
                return {'ok': False}
            return {'ok': True, 'version': self._update['version'], 'notes': self._release_notes}

    def open_update_release(self, version):
        with self._lock:
            if (self._closed or self._quitting or self._update['status'] != 'available'
                    or version != self._update['version']):
                return {'ok': False}
            url = mx2_updates.release_url(version)
        try:
            open_item(url)
        except OSError:
            return {'ok': False, 'message': 'Could not open GitHub.'}
        return {'ok': True}

    def get_led_colors(self):
        return {'ok': True, **mx2_led_colors.load(user_state() / mx2_led_colors.FILENAME)}

    def save_led_colors(self, value):
        with self._lock:
            try:
                mx2_led_colors.save(user_state() / mx2_led_colors.FILENAME, value)
            except (OSError, ValueError) as error:
                return {'ok': False, 'message': str(error)}
        return {'ok': True}

    def set_option(self, name, value):
        """Store one validated controller option; the running bridge picks it up live."""
        with self._lock:
            if name == 'hotcue_sync' and not self._hotcue_sync_available():
                return {'ok': False, 'message': 'Hot Cue color sync requires Native mode on macOS.'}
            before = self._mapping_name() if name == 'hotcue_sync' else None
            try:
                mx2_options.save(user_state() / 'options.json', name, value)
            except (OSError, ValueError) as error:
                return {'ok': False, 'message': 'Could not save this option: ' + str(error)}
            if before is not None and before != self._mapping_name():
                self._mapping_opened = False
            if name == 'auto_update' and self._installer:
                self._installer.set_automatic(value == 'on')
            return {'ok': True}

    @staticmethod
    def _load_connection_mode():
        if sys.platform != 'darwin':
            return 'native'
        try:
            mode = (user_state() / 'connection-mode.txt').read_text().strip()
            return mode if mode in ('native', 'midi') else 'native'
        except OSError:
            return 'native'

    def set_connection_mode(self, mode):
        with self._lock:
            if mode not in ('native', 'midi') or (mode == 'midi' and sys.platform != 'darwin'):
                return {'ok': False, 'message': 'This connection mode is unavailable.'}
            if self._closed or self._quitting:
                return {'ok': False, 'message': 'This window is closing.'}
            if self._process and self._process.poll() is None:
                return {'ok': False, 'message': 'Stop the bridge before changing mode.'}
            try:
                state = user_state()
                state.mkdir(parents=True, exist_ok=True)
                (state / 'connection-mode.txt').write_text(mode + '\n')
            except OSError as error:
                return {'ok': False, 'message': str(error)}
            if mode != self._connection_mode:
                self._mapping_opened = False
            self._connection_mode = mode
            self._error = None
            return {'ok': True}

    def start_bridge(self):
        with self._lock:
            if self._closed or self._quitting:
                return {'ok': False, 'message': 'This window is closing.'}
            if self._installer and self._installer.busy.is_set():
                return {'ok': False, 'message': 'Finish or close the update window first.'}
            if self._process and self._process.poll() is None:
                return {'ok': True}
            state = user_state()
            try:
                state.mkdir(parents=True, exist_ok=True)
                self._log = (state / 'launcher.log').open('a', encoding='utf-8')
                options = {'creationflags': subprocess.CREATE_NO_WINDOW} if sys.platform == 'win32' else {'start_new_session': True}
                worker_mode = '--bridge-worker-midi' if self._connection_mode == 'midi' else '--bridge-worker'
                self._process = subprocess.Popen(command(worker_mode), stdout=self._log,
                                                 stderr=self._log, **options)
                self._started = time.time()
                self._error = None
                return {'ok': True}
            except OSError as error:
                if self._log: self._log.close(); self._log = None
                self._error = str(error)
                return {'ok': False, 'message': 'Could not start the bridge: ' + str(error)}

    def stop_bridge(self):
        with self._lock:
            if self._process and self._process.poll() is None:
                try:
                    (user_state() / 'stop.request').write_text(str(self._process.pid))
                except OSError as error:
                    return {'ok': False, 'message': str(error)}
            return {'ok': True}

    def open_target(self):
        if sys.platform == 'darwin':
            path = Path('/Applications/djay Pro.app')
            if not path.exists():
                return {'ok': False, 'message': 'Open djay Pro from your Applications folder.'}
            open_item(path)
            return {'ok': True}
        return {'ok': False, 'message': 'Open djay Pro from the Windows Start menu.'}

    def mapping_status(self):
        """Detect a matching installed mapping without altering djay's files."""
        name = self._mapping_name()
        source = resources() / 'mappings' / (name + '.djayMidiMapping')
        folders = self._mapping_folders()
        try:
            expected = plistlib.loads(source.read_bytes())
            keys = ('endpointName', 'controls', 'outputs')
            if name == HOTCUE_MAPPING:
                keys += ('userInfo',)
            for folder in folders:
                for candidate in folder.glob(name + '*.djayMidiMapping'):
                    try:
                        actual = plistlib.loads(candidate.read_bytes())
                        if all(actual.get(key) == expected.get(key) for key in keys):
                            return {'installed': True, 'selection_verified': False, 'name': name}
                    except (OSError, ValueError, plistlib.InvalidFileException):
                        continue
        except (OSError, ValueError, plistlib.InvalidFileException):
            pass
        return {'installed': False, 'selection_verified': False, 'name': name}

    def import_mapping(self):
        if self.mapping_status()['installed']:
            return {'ok': True, 'message': 'The matching mapping is already installed. In djay select MX2 for djay, then close the MIDI editor. No duplicate was imported.'}
        name = self._mapping_name()
        try:
            target = user_state() / 'Import' / (name + '.djayMidiMapping')
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(resources() / 'mappings' / target.name, target)
            open_item(target)
            self._mapping_opened = True
            return {'ok': True, 'message': 'Finish importing in djay, then quit and reopen djay once while keeping Companion open. Select this mapping for MX2 for djay.'}
        except OSError as error:
            return {'ok': False, 'message': str(error)}

    @staticmethod
    def _mapping_folders():
        folders = [Path.home() / 'Music/djay/MIDI Mappings']
        if sys.platform == 'darwin':
            folders.append(Path.home() / 'Library/Containers/com.algoriddim.djay-iphone-free/Data/Music/djay/MIDI Mappings')
        return folders

    def remove_mappings(self):
        """Move every installed MX2 mapping out of djay into a dated backup folder (never deletes)."""
        backup = user_state() / 'Removed mappings' / time.strftime('%Y-%m-%d %H-%M-%S')
        moved, seen = [], set()
        try:
            for folder in self._mapping_folders():
                for candidate in folder.glob('Traktor MX2 - *.djayMidiMapping'):
                    real = candidate.resolve()
                    if real in seen:  # The djay container folder can link to the same files.
                        continue
                    seen.add(real)
                    try:
                        if plistlib.loads(real.read_bytes()).get('endpointName') != 'MX2 for djay':
                            continue
                    except (OSError, ValueError, plistlib.InvalidFileException):
                        continue
                    backup.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(real), str(backup / real.name))
                    moved.append(real.name)
        except OSError as error:
            return {'ok': False, 'message': 'Could not remove the mappings: ' + str(error)}
        self._mapping_opened = False
        if not moved:
            return {'ok': True, 'message': 'No MX2 mapping is installed in djay.'}
        return {'ok': True, 'message': f'Removed {len(moved)} MX2 mapping(s) from djay (a copy is kept in Companion’s '
                                       'Removed mappings folder). Quit and reopen djay, then install the mapping again.'}

    def _mapping_name(self):
        if sys.platform == 'win32':
            return 'Traktor MX2 - Windows RGB'
        if self._hotcue_sync_available() and mx2_options.load(user_state() / 'options.json')['hotcue_sync'] == 'on':
            return HOTCUE_MAPPING
        return 'Traktor MX2 - Visual Complete' if self._connection_mode == 'midi' else 'Traktor MX2 - Native RGB'

    def _hotcue_sync_available(self):
        return sys.platform == 'darwin' and self._connection_mode == 'native'

    def open_cheat_sheet(self):
        open_item(resources() / 'distribution/ui/cheatsheet.html')
        return {'ok': True}

    def toggle_controls_fullscreen(self):
        """Toggle the companion window while the controls reference is open."""
        with self._lock:
            if self._closed or self._window is None:
                return {'ok': False, 'message': 'The companion window is unavailable.'}
            try:
                self._window.toggle_fullscreen()
            except Exception as error:
                return {'ok': False, 'message': 'Could not change full screen mode: ' + str(error)}
            self._controls_fullscreen = not self._controls_fullscreen
            return {'ok': True, 'fullscreen': self._controls_fullscreen}

    def quit_app(self):
        """Keep the window responsive while its worker stops every child process."""
        with self._lock:
            if self._quitting:
                return {'ok': True}
            if self._window is None:
                return {'ok': False, 'message': 'The companion window is unavailable.'}
            self._quitting = True
            self._quit_progress = {'stage': 'bridge', 'percent': 5,
                                   'message': 'Stopping the djay connection…'}
            self._quit_thread = threading.Thread(target=self._quit_worker,
                                                 name='MX2 shutdown', daemon=False)
            self._quit_thread.start()
        return {'ok': True}

    def get_quit_progress(self):
        with self._lock:
            return dict(self._quit_progress)

    def _set_quit_progress(self, stage, percent, message):
        with self._lock:
            self._quit_progress = {'stage': stage, 'percent': percent, 'message': message}

    def _quit_worker(self):
        try:
            self._shutdown()
        except Exception as error:
            self._set_quit_progress('error', 100, 'Shutdown error: ' + str(error))
        else:
            self._set_quit_progress('done', 100, 'Everything is stopped. Closing the window…')
        # Let the completed state render before the native window closes.
        time.sleep(0.45)
        if self._window is not None:
            self._window.destroy()

    def _wait_for_bridge_exit(self):
        with self._lock:
            process = self._process
        if process is None or process.poll() is not None:
            return True
        try:
            process.wait(timeout=2)
            return True
        except subprocess.TimeoutExpired:
            return False

    def _shutdown(self):
        with self._lock:
            if self._closed:
                return
            self._closed = True
            process = self._process
        self._set_quit_progress('bridge', 10, 'Asking the djay connection to stop…')
        self.stop_bridge()
        self._set_quit_progress('bridge', 30, 'Attente de la fin de la connexion…')
        try:
            if not self._wait_for_bridge_exit() and process:
                self._set_quit_progress('bridge', 45, 'The connection is slow to stop: forcing it…')
                if sys.platform == 'win32':
                    taskkill = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32/taskkill.exe'
                    subprocess.run([str(taskkill), '/PID', str(process.pid), '/T', '/F'],
                                   creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=5)
                else:
                    try:
                        os.killpg(process.pid, signal.SIGTERM)
                        process.wait(timeout=1)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait(timeout=1)
                    except ProcessLookupError:
                        pass
        finally:
            self._set_quit_progress('monitor', 70, 'Stopping the controller monitor…')
            try:
                if self._monitor:
                    self._monitor.stop()
            finally:
                self._set_quit_progress('final', 95, 'Closing logs…')
                if self._log:
                    self._log.close(); self._log = None


def show_traffic_lights(window):
    """macOS: the window has no title bar (the sidebar is the title bar), but keeps its close/minimize/zoom buttons."""
    try:
        import AppKit
        from PyObjCTools import AppHelper
    except ImportError:
        return
    window.events.shown.wait(10)
    def apply():
        for button in (AppKit.NSWindowCloseButton, AppKit.NSWindowMiniaturizeButton, AppKit.NSWindowZoomButton):
            window.native.standardWindowButton_(button).setHidden_(False)
    AppHelper.callAfter(apply)


def run(ui_page=None, title='MX2 Companion', width=1240, height=820, min_size=(900, 640)):
    import webview
    from mx2_device_monitor import DeviceMonitor
    transport = (command('--portable-transport') if sys.platform == 'win32' else
                 [str(resources() / 'tools/mx2-native-transport')])
    monitor = DeviceMonitor(transport + ['--observe'])
    try:
        installer = mx2_sparkle.make_installer(
            mx2_options.load(user_state() / 'options.json')['auto_update'] == 'on')
    except (RuntimeError, ValueError) as error:
        logging.getLogger(__name__).error('Sparkle setup failed: %s', error)
        installer = None
    api = DesktopAPI(monitor, installer)
    monitor.start()
    mac = sys.platform == 'darwin'
    window = webview.create_window(title, str(ui_page or resources() / 'distribution/ui/index.html'),
                                   js_api=api, width=width, height=height, min_size=min_size,
                                   background_color='#101317', text_select=False,
                                   frameless=mac, easy_drag=False)
    api._window = window
    try:
        webview.start(show_traffic_lights if mac else None, window,
                      gui='cocoa' if mac else 'edgechromium', debug=False)
    finally:
        api._shutdown()
