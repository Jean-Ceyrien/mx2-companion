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
import sqlite3
import subprocess
import sys
import threading
import time

from mx2_desktop import DJAY_PADS_MAPPING, HOTCUE_MAPPING, WINDOWS_DJAY_PADS_MAPPING, WINDOWS_HOTCUE_MAPPING, UPDATE_PREVIEW, command, open_item, resources, user_state, VERSION
import mx2_instant_fx
import mx2_led_colors
import mx2_options
import mx2_overlay
import mx2_pad_layout
from mx2_pickup import mapping_folders
from mx2_pad_game import DIFFICULTIES, MODES as GAME_MODES, change_score, clear_scores, list_scores, valid_name
import mx2_sparkle
import mx2_tray
import mx2_updates



def djay_running():
    try:  # Best effort: a failed check must never block the connection.
        if sys.platform == 'win32':
            out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq djayApp.exe', '/NH'], capture_output=True,
                                 text=True, creationflags=0x08000000, timeout=5).stdout
            return 'djayApp.exe' in out
        return subprocess.run(['/usr/bin/pgrep', '-x', 'djay Pro'], capture_output=True, timeout=5).returncode == 0
    except Exception:
        return False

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
        self._tray = None
        self._controls_window = None  # The floating Controls window, while it is open.
        self._controls_opening = False  # Set while it is being created, so a second click cannot make another.
        self._instant_fx = mx2_instant_fx.Watcher(self._log_instant_fx)
        self._overlay_window = None  # The pads overlay, while it is open.
        self._overlay_opening = False
        self._overlay_closing = False
        self._overlay_locked = False  # Locked: keeps its place and size. Never saved, so it always opens unlocked.
        self._overlay_presses = None
        self._overlay_press_lock = threading.Lock()
        self._status_cache = None  # (inputs, result) of the last mapping_status.
        self._update = {'status': 'idle', 'manual': False}
        self._release_notes = ''

    def _djay_blocked(self):
        """Whether macOS hides djay's effect names, looked at most every two seconds, overlay open or not."""
        if (sys.platform != 'darwin' or self._connection_mode != 'native'
                or mx2_options.load(user_state() / 'options.json')['pad_engine'] == 'companion'):
            return False
        if time.monotonic() - self._instant_fx.read_at >= self._instant_fx.RETRY:
            self._instant_fx.latest()
        return self._instant_fx.blocked

    def get_state(self):
        blocked = self._djay_blocked()  # Before the lock: a held read may take a moment.
        with self._lock:
            process = self._process
            alive = process is not None and process.poll() is None
            report = {}
            if process is not None:
                try:
                    state = json.loads((user_state() / 'bridge-status.json').read_text())
                    if state.get('pid') == process.pid and state.get('updated_unix_time', 0) >= self._started:
                        report = state
                except (OSError, ValueError):
                    pass
            if process is not None and not alive:
                if process.returncode:
                    self._error = report.get('error') or 'The bridge stopped. Close any other MX2 bridge and try again.'
                self._process = None
                if self._log:
                    self._log.close(); self._log = None
            hardware = self._monitor.snapshot() if self._monitor else {
                'running': False, 'connected': False, 'mode': 'unknown', 'error': 'Device monitor is unavailable.'}
            bridge = {}
            if alive and report.get('running') and 0 <= time.time() - report['updated_unix_time'] < 4:
                bridge = dict(report, fresh=True)
                if bridge.get('hid_connected'):
                    hardware['connected'] = True
                    if bridge.get('native_mode_confirmed'):
                        hardware.update(mode='native', stale=False, last_observed_mode='native')
            return {'version': VERSION, 'platform': sys.platform,
                    'connection_mode': self._connection_mode,
                    'midi_available': sys.platform == 'darwin',
                    'hardware': hardware, 'bridge': {'running': alive, 'ready': bool(bridge.get('ready')),
                    'fresh': bool(bridge.get('fresh')), 'feedback_messages': bridge.get('feedback_messages', 0),
                    'decode_errors': bridge.get('decode_errors', 0), 'hid_frames': bridge.get('hid_frames', 0),
                    'timing': bridge.get('timing')}, 'mapping_opened': self._mapping_opened,
                    'mapping': self.mapping_status(), 'error': self._error,
                    'djay_blocked': blocked,
                    'side_meter': bridge.get('side_meter'),
                    'live_show_mode': bridge.get('live_show_mode'),
                    'pad_game': bridge.get('pad_game', {'phase': 'idle', 'score': 0, 'best': 0}),
                    'background_available': self._tray is not None,
                    'options': mx2_options.load(user_state() / 'options.json'),
                    'option_defaults': mx2_options.DEFAULTS,
                    'hotcue_sync_available': self._hotcue_sync_available(),
                    'update': dict(self._update),
                    'controls_window': self._controls_window is not None,
                    'overlay': {'open': self._overlay_window is not None and not self._overlay_closing},
                    'installer': {'available': self._installer is not None,
                                  'busy': bool(self._installer and self._installer.busy.is_set()),
                                  'waiting': bool(self._installer and self._installer.waiting.is_set()),
                                  'phase': self._installer.phase if self._installer else None}}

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
            return {'ok': True, 'version': self._update['version'], 'major': mx2_updates.major_changes(self._release_notes)}

    def open_update_release(self, version):
        with self._lock:
            if (self._closed or self._quitting or self._update['status'] != 'available'
                    or version != self._update['version']):
                return {'ok': False}
            url = mx2_updates.release_url(version)
        try:
            open_item(url)
        except OSError:
            return {'ok': False, 'message': 'Could not open the release notes.'}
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

    def set_chrome(self, theme):
        """Windows 11 paints the title bar in the sidebar color so the window reads as one surface."""
        if sys.platform != 'win32' or self._window is None:
            return
        from mx2_windows_setup import paint_title_bar
        paint_title_bar(self._window, theme)

    def set_option(self, name, value):
        """Store one validated controller option; the running bridge picks it up live."""
        with self._lock:
            if name == 'run_in_background' and self._tray is None:
                return {'ok': False, 'message': 'The Companion status icon is unavailable.'}
            if name in ('hotcue_sync', 'pad_engine') and not self._hotcue_sync_available():
                return {'ok': False, 'message': 'This option requires Native mode.'}
            before = self._mapping_name() if name in ('hotcue_sync', 'pad_engine') else None
            preset_before = self._pad_preset()
            try:
                mx2_options.save(user_state() / 'options.json', name, value)
            except (OSError, ValueError) as error:
                return {'ok': False, 'message': 'Could not save this option: ' + str(error)}
            if before is not None and before != self._mapping_name():
                self._mapping_opened = False
            if name == 'auto_update' and self._installer:
                self._installer.set_automatic(value == 'on')
            if name == 'run_in_background':
                self._tray.set_visible(value == 'on')
            # Traktor and djay Pro share the mapping name but not its pads. Installing is the caller's choice
            # (Pads: Install now or Later); until then mapping_status reports the old mapping as outdated.
            if name == 'pad_engine' and preset_before != self._pad_preset():
                self._mapping_opened = False
        return {'ok': True}

    def _register_tray(self, tray):
        with self._lock:
            self._tray = tray
            tray.set_visible(self._should_hide_window())

    def _should_hide_window(self):
        with self._lock:
            return (self._tray is not None and not self._quitting and not self._closed
                    and mx2_options.load(user_state() / 'options.json')['run_in_background'] == 'on')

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

    def get_pad_game(self):
        with self._lock:
            process = self._process
            if self._connection_mode != 'native' or process is None or process.poll() is not None:
                return {'phase': 'idle'}
            try:
                state = json.loads((user_state() / 'bridge-status.json').read_text())
                if state['pid'] == process.pid and state['running'] and time.time() - state['updated_unix_time'] < 4:
                    return dict(state['pad_game'], bridge_pid=process.pid, available=state['ready'] and state['hid_connected'])
            except (OSError, ValueError, KeyError, TypeError):
                pass
            return {'phase': 'idle'}

    def get_pad_scores(self, mode):
        if not isinstance(mode, str) or mode not in GAME_MODES:
            return {'ok': False}
        folder = user_state()
        if not (folder / 'pad-memory.sqlite3').exists():
            return {'ok': True, 'scores': []}
        try:
            return {'ok': True, 'scores': list_scores(folder, mode)}
        except sqlite3.Error:
            return {'ok': False, 'message': 'The local scores could not be opened.'}

    def clear_pad_scores(self, mode):
        if not isinstance(mode, str) or mode not in GAME_MODES:
            return {'ok': False}
        folder = user_state()
        if not (folder / 'pad-memory.sqlite3').exists():
            return {'ok': True}
        try:
            clear_scores(folder, mode)
            return {'ok': True}
        except sqlite3.Error:
            return {'ok': False, 'message': 'The local scores could not be cleared.'}

    def update_pad_score(self, score_id, name=None):
        if type(score_id) is not int or not 1 <= score_id < 2**53 or (name is not None and not valid_name(name)):
            return {'ok': False, 'message': 'Choose a name of 1–24 characters.'}
        try:
            return {'ok': change_score(user_state(), score_id, name.strip() if name else None)}
        except sqlite3.Error:
            return {'ok': False, 'message': 'The local score could not be updated.'}

    def set_pad_game(self, enabled, mode='pads_ab', difficulty='medium', player='Player 1', arm=False):
        with self._lock:
            if type(enabled) is not bool or type(arm) is not bool or self._closed or self._quitting:
                return {'ok': False}
            if enabled and (not isinstance(mode, str) or mode not in GAME_MODES
                            or not isinstance(difficulty, str) or difficulty not in DIFFICULTIES
                            or not valid_name(player)):
                return {'ok': False, 'message': 'Choose a mode, difficulty and a name of 1–24 characters.'}
            state = self.get_state()
            if self._connection_mode != 'native' or not state['bridge']['ready'] or not state['hardware']['connected']:
                return {'ok': False, 'message': 'Start a Native connection to the MX2 first.'}
            request = user_state() / 'pad-game.request'
            temporary = request.with_suffix('.tmp')
            try:
                action = ('arm' if arm else 'start') if enabled else 'stop'
                temporary.write_text(json.dumps({'pid': self._process.pid, 'action': action,
                                                 'mode': mode, 'difficulty': difficulty, 'player': player}))
                temporary.replace(request)
            except OSError as error:
                return {'ok': False, 'message': str(error)}
        return {'ok': True}

    def set_led_learn(self, seconds):
        """LED colors page: while it paints from the MX2, the bridge keeps presses out of djay. 0 ends it."""
        with self._lock:
            if type(seconds) not in (int, float) or not 0 <= seconds <= 5 or self._closed or self._quitting:
                return {'ok': False}
            if self._connection_mode != 'native' or not self._process or self._process.poll() is not None:
                return {'ok': False, 'message': 'Start a Native connection to paint from the MX2.'}
            request = user_state() / 'led-learn.request'
            temporary = request.with_suffix('.tmp')
            try:
                temporary.write_text(json.dumps({'pid': self._process.pid, 'seconds': seconds}))
                temporary.replace(request)
            except OSError as error:
                return {'ok': False, 'message': str(error)}
        return {'ok': True}

    def play_show(self, play):
        """Light show page: Play now or Stop. The show plays only with "Play when idle" on, as with SHIFT + MIC."""
        with self._lock:
            if type(play) is not bool or self._closed or self._quitting:
                return {'ok': False}
            if self._connection_mode != 'native' or not self._process or self._process.poll() is not None:
                return {'ok': False, 'message': 'Start a Native connection to play the show on the MX2.'}
            request = user_state() / 'show.request'
            temporary = request.with_suffix('.tmp')
            try:
                temporary.write_text(json.dumps({'pid': self._process.pid, 'play': play}))
                temporary.replace(request)
            except OSError as error:
                return {'ok': False, 'message': str(error)}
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
                self._started = time.time()
                self._process = subprocess.Popen(command(worker_mode), stdout=self._log,
                                                 stderr=self._log, **options)
                self._error = None
                if self._overlay_window is None and mx2_overlay.load(self._overlay_path())['auto_open']:
                    threading.Thread(target=self._auto_open_overlay, daemon=True).start()
                if djay_running():
                    # djay binds the MX2 for djay port badly when it appears while djay is open: jog moves then
                    # reach its crossfader (reproduced on Windows, reported on macOS). A djay restart clears it.
                    return {'ok': True, 'message': 'djay Pro was already open: quit and reopen it now, '
                                                   'or the jogs can move its crossfader.'}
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
        # djay Pro on Windows is a Microsoft Store app: find it in the Start menu's app list, whatever its package id.
        try:  # A stuck PowerShell must not freeze the button (djay_running uses the same limit).
            app = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command',
                                  "(Get-StartApps | Where-Object Name -like 'djay*' | Select-Object -First 1).AppID"],
                                 capture_output=True, text=True, creationflags=0x08000000, timeout=10).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            app = ''
        if not app:
            return {'ok': False, 'message': 'djay Pro was not found. Install it from the Microsoft Store.'}
        subprocess.Popen(['explorer.exe', 'shell:AppsFolder\\' + app])
        return {'ok': True}

    def get_pad_live(self):
        """The Pads page polls this often: only the bridge's pad surface, no mapping check."""
        return self._read_pads()[1]

    def _read_pads(self):
        """(status file date, the bridge's pad surface or None without a live bridge)."""
        with self._lock:
            process = self._process
        path = user_state() / 'bridge-status.json'
        stamp = self._mtime(path)
        try:
            state = json.loads(path.read_text())
        except (OSError, ValueError):
            return stamp, None
        fresh = (process is not None and process.poll() is None and state.get('pid') == process.pid
                 and 0 <= time.time() - state.get('updated_unix_time', 0) < 4)
        return stamp, state.get('pads') if fresh else None

    # The pads overlay (mx2_overlay): a small window above djay with both decks' pads.
    @staticmethod
    def _log_instant_fx(message):
        try:
            with (user_state() / 'launcher.log').open('a', encoding='utf-8') as log:
                log.write(time.strftime('%Y-%m-%d %H:%M:%S ') + message + '\n')
        except OSError:
            pass

    @staticmethod
    def _overlay_path():
        return user_state() / mx2_overlay.FILENAME

    def wait_pad_live(self, stamp=None):
        """The pad surface as soon as the bridge publishes a change, or after a second without one.
        The overlay calls it again and again: a blinking pad shows at once, and nothing polls while all is still."""
        path, end = user_state() / 'bridge-status.json', time.monotonic() + 1
        while str(self._mtime(path)) == stamp and time.monotonic() < end and not self._overlay_closing:
            time.sleep(0.015)
        if self._overlay_closing:
            return {'closing': True}
        found, pads = self._read_pads()
        return {'stamp': str(found), 'pads': pads}  # A string: the date has more digits than a JavaScript number.

    def get_overlay_info(self):
        """What the overlay writes on the pads: modes, actions, the Instant FX chosen in djay, and its own settings."""
        options = mx2_options.load(user_state() / 'options.json')
        editor = self.get_pad_editor()
        engine = options['pad_engine'] if self._connection_mode == 'native' else 'companion'
        effects = engine != 'companion'  # As _djay_blocked: without djay's pads no effect name shows, so none is read.
        fx = self._instant_fx.latest() if effects else None
        used = {action for layers in editor['layout'].values() for pads in layers.values() for action in pads}
        return {'engine': engine,
                'modes': editor['modes'], 'layout': editor['layout'],
                'labels': {action: mx2_pad_layout.ACTIONS[action][1] for action in used},
                'buttons': [[options[f'djay_{name}'], options[f'djay_{name}_shift']]
                            for name in ('hotcue', 'stems', 'pattern', 'flux_loop')],
                'fx': fx, 'fx_blocked': sys.platform == 'darwin' and effects and self._instant_fx.blocked,
                'settings': mx2_overlay.load(self._overlay_path()),
                'locked': self._overlay_locked}

    def open_overlay_window(self):
        end = time.monotonic() + 1
        while self._overlay_closing and self._overlay_window is not None and time.monotonic() < end:
            time.sleep(0.02)  # Closed a moment ago: open it again once the old window is gone.
        with self._lock:
            if self._closed or self._quitting:
                return {'ok': False, 'message': 'The companion is closing.'}
            if self._overlay_window is not None or self._overlay_opening:
                return {'ok': True}
            self._overlay_opening = True
        try:
            window = mx2_overlay.create_window(self, resources() / mx2_overlay.HTML)
            window.events.closed += lambda: self._forget_overlay_window(window)
            with self._lock:
                self._overlay_window, self._overlay_locked, self._overlay_closing = window, False, False
        except Exception as error:
            logging.getLogger(__name__).exception('Could not open the pads overlay')
            return {'ok': False, 'message': 'Could not open the overlay: ' + str(error)}
        finally:
            with self._lock:
                self._overlay_opening = False
        threading.Thread(target=self._finish_overlay, args=(window,), daemon=True).start()
        return {'ok': True}

    def _finish_overlay(self, window):
        if not window.events.shown.wait(10):
            return
        fix_drag(window)
        if self._tray is not None:
            self._tray.reclaim()
        mx2_overlay.set_opacity(window, mx2_overlay.load(self._overlay_path())['opacity'])

    def _auto_open_overlay(self):
        try:
            self.open_overlay_window()
        except Exception:  # The overlay must never get in the way of the connection.
            logging.getLogger(__name__).exception('Could not open the pads overlay')

    def _forget_overlay_window(self, window):
        with self._lock:
            if self._overlay_window is not window:
                return
            self._overlay_window, self._overlay_locked = None, False
        with self._overlay_press_lock:
            if self._overlay_presses is not None:
                try:
                    self._overlay_presses.release_all()  # Closed with a pad held down.
                    self._overlay_presses.path.unlink(missing_ok=True)
                except OSError:
                    pass
                self._overlay_presses = None

    def close_overlay_window(self):
        """Tell the page to stop calling, then close: pywebview never ends a call answered while its window closes."""
        with self._lock:
            window = self._overlay_window
            if window is not None and not self._overlay_closing:
                self._overlay_closing = True
                threading.Timer(0.25, window.destroy).start()
        return {'ok': True}

    def toggle_overlay(self):
        """One command for the Pads page and the status icon: show it or hide it."""
        if self._overlay_window is None or self._overlay_closing:
            return self.open_overlay_window()
        return self.close_overlay_window()

    def lock_overlay(self, locked):
        window = self._overlay_window
        if type(locked) is not bool or window is None:
            return {'ok': False}
        mx2_overlay.set_fixed(window, locked)
        self._overlay_locked = locked
        return {'ok': True}

    def set_overlay(self, name, value):
        """Store one overlay setting; opacity shows on the window at once."""
        with self._lock:
            try:
                mx2_overlay.save(self._overlay_path(), name, value)
            except (OSError, ValueError) as error:
                return {'ok': False, 'message': str(error)}
        if name == 'opacity' and self._overlay_window is not None:
            mx2_overlay.set_opacity(self._overlay_window, value)
        return {'ok': True}

    def open_privacy(self):
        """Open the System Settings page where the user allows a read. macOS shows no prompt for djay's data."""
        if sys.platform != 'darwin':
            return {'ok': False}
        subprocess.Popen(['/usr/bin/open', 'x-apple.systempreferences:com.apple.settings.PrivacySecurity.extension?Privacy_FilesAndFolders'])
        return {'ok': True}

    def resize_overlay(self, size):
        window = self._overlay_window
        if not isinstance(size, str) or size not in mx2_overlay.SIZES or window is None or self._overlay_locked:
            return {'ok': False}
        window.resize(*mx2_overlay.SIZES[size])
        return {'ok': True}

    def overlay_press(self, deck, number, down):
        """A click on the overlay: SHIFT, a mode button or a pad goes down or up, as on the MX2."""
        if (type(deck) is not int or deck not in (0, 1) or type(number) is not int
                or number not in mx2_overlay.CONTROLS or type(down) is not bool):
            return {'ok': False}
        with self._lock:
            process = self._process
            if self._closed or process is None or process.poll() is not None:
                return {'ok': False, 'message': 'Start the connection to play the pads here.'}
        with self._overlay_press_lock:
            if self._overlay_presses is None:
                self._overlay_presses = mx2_overlay.PressWriter(user_state() / mx2_overlay.REQUEST)
            try:
                self._overlay_presses.press(process.pid, deck, number, down)
            except OSError as error:
                return {'ok': False, 'message': str(error)}
        return {'ok': True}

    def renew_overlay_presses(self):
        """The overlay calls this while something is held down: the bridge lets go of a hold nobody renews."""
        with self._overlay_press_lock:
            if self._overlay_presses is not None:
                try:
                    self._overlay_presses.renew()
                except OSError:
                    return {'ok': False}
        return {'ok': True}

    def get_pad_editor(self, preset=None):
        """djay pad modes, the action catalog grouped for menus, and a pad layout (the saved preset unless `preset` asks to preview another)."""
        preset = preset if preset in mx2_pad_layout.PRESETS else self._pad_preset()
        groups = {}
        for action, (group, label, _) in mx2_pad_layout.ACTIONS.items():
            groups.setdefault(group, []).append({'id': action, 'label': label})
        return {'modes': [{'id': m, 'label': label, 'color': color or 'blue'}
                          for m, label, color in zip(mx2_pad_layout.MODES, mx2_pad_layout.MODE_LABELS, mx2_pad_layout.MODE_COLORS)],
                'groups': [{'group': group, 'actions': actions} for group, actions in groups.items()],
                'preset': preset,
                'layout': mx2_pad_layout.load(user_state() / 'pad-layout.json', preset)}

    @staticmethod
    def _pad_preset():
        """The pad layout preset being edited: Traktor or djay Pro (the Companion engine has no djay layout)."""
        engine = mx2_options.load(user_state() / 'options.json')['pad_engine']
        return engine if engine in mx2_pad_layout.PRESETS else 'djay'

    def set_pad_action(self, mode, layer, pad, action):
        """Change one pad of a djay mode; Install then puts the regenerated mapping in djay."""
        if type(pad) is not int or not 0 <= pad < 8:
            return {'ok': False, 'message': 'Could not change this pad.'}
        path = user_state() / 'pad-layout.json'
        with self._lock:
            preset = self._pad_preset()
            layout = mx2_pad_layout.load(path, preset)
            try:
                layout[mode][layer][pad] = action
                mx2_pad_layout.save(path, layout, preset)
            except (KeyError, IndexError, TypeError, ValueError, OSError):
                return {'ok': False, 'message': 'Could not change this pad.'}
            self._mapping_opened = False
        return {'ok': True}

    def reset_pads(self, mode):
        path = user_state() / 'pad-layout.json'
        with self._lock:
            preset = self._pad_preset()
            layout = mx2_pad_layout.load(path, preset)
            if mode not in layout:
                return {'ok': False, 'message': 'Unknown pad mode.'}
            layout[mode] = json.loads(json.dumps(mx2_pad_layout.PRESETS[preset][mode]))
            try:
                mx2_pad_layout.save(path, layout, preset)
            except OSError as error:
                return {'ok': False, 'message': str(error)}
            self._mapping_opened = False
        return {'ok': True}

    @staticmethod
    def _mapping_bytes(name):
        """The mapping file to install; djay pad modes are generated from the user's pad layout."""
        if name not in (DJAY_PADS_MAPPING, WINDOWS_DJAY_PADS_MAPPING):
            return (resources() / 'mappings' / (name + '.djayMidiMapping')).read_bytes()
        from build_djay_pads_mapping import build, build_windows
        windows = name == WINDOWS_DJAY_PADS_MAPPING
        base = WINDOWS_HOTCUE_MAPPING if windows else HOTCUE_MAPPING
        layout = mx2_pad_layout.load(user_state() / 'pad-layout.json', DesktopAPI._pad_preset())
        mapping = (build_windows if windows else build)(
            plistlib.loads((resources() / 'mappings' / (base + '.djayMidiMapping')).read_bytes()), layout)
        return plistlib.dumps(mapping, sort_keys=False)

    def mapping_status(self):
        """Detect a matching installed mapping without altering djay's files."""
        name = self._mapping_name()
        folders = self._mapping_folders()
        # get_state asks several times a second: rebuild and reparse only when an input changed
        # (the mapping wanted, the user's pad layout, or the installed candidates and their dates).
        key = [name, self._pad_preset(), self._mtime(user_state() / 'pad-layout.json')]
        for folder in folders:
            try:
                key += sorted((str(c), c.stat().st_mtime_ns) for c in folder.glob('Traktor MX2 - *.djayMidiMapping'))
            except OSError:
                key.append((str(folder), None))
        if self._status_cache and self._status_cache[0] == key:
            return dict(self._status_cache[1])
        status = self._mapping_status(name, folders)
        self._status_cache = (key, status)
        return dict(status)

    @staticmethod
    def _mtime(path):
        try:
            return path.stat().st_mtime_ns
        except OSError:
            return None

    def _mapping_status(self, name, folders):
        try:
            expected = plistlib.loads(self._mapping_bytes(name))
            keys = ('endpointName', 'controls', 'outputs')
            if name in (HOTCUE_MAPPING, WINDOWS_HOTCUE_MAPPING, DJAY_PADS_MAPPING, WINDOWS_DJAY_PADS_MAPPING):
                keys += ('userInfo', 'customClassName', 'padConfiguration')
            for folder in folders:
                for candidate in folder.glob(name + '*.djayMidiMapping'):
                    try:
                        actual = plistlib.loads(candidate.read_bytes())
                        if all(actual.get(key) == expected.get(key) for key in keys):
                            return {'installed': True, 'outdated': False, 'selection_verified': False, 'name': name}
                    except (OSError, ValueError, plistlib.InvalidFileException):
                        continue
        except (OSError, ValueError, plistlib.InvalidFileException):
            pass
        # An older Companion mapping is still in djay: the pad choice (or a pad) changed since it was installed.
        try:
            outdated = any(next(folder.glob('Traktor MX2 - *.djayMidiMapping'), None) for folder in folders if folder.is_dir())
        except OSError:
            outdated = False
        return {'installed': False, 'outdated': outdated, 'selection_verified': False, 'name': name}

    def import_mapping(self):
        if self.mapping_status()['installed']:
            return {'ok': True, 'message': 'The matching mapping is already installed. In djay select MX2 for djay, then close the MIDI editor. No duplicate was imported.'}
        name = self._mapping_name()
        try:
            # One Companion mapping at a time, so djay never offers a stale one next to it. No installed
            # copy matches (checked above), so a same-named file is outdated too; djay would import ours as "… 1".
            self._move_mappings()
            target = user_state() / 'Import' / (name + '.djayMidiMapping')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self._mapping_bytes(name))
            open_item(target)
            self._mapping_opened = True
            return {'ok': True, 'message': 'Finish importing in djay, then quit and reopen djay once while keeping Companion open. Select ' + name + ' for MX2 for djay. Older MX2 mappings were moved to Companion’s Removed mappings folder.'}
        except OSError as error:
            return {'ok': False, 'message': str(error)}

    @staticmethod
    def _mapping_folders():
        return mapping_folders()

    def _move_mappings(self, keep=None):
        """Move installed MX2 mappings (except `keep`) into a dated backup folder; never deletes."""
        backup = user_state() / 'Removed mappings' / time.strftime('%Y-%m-%d %H-%M-%S')
        moved, seen = [], set()
        for folder in self._mapping_folders():
            try:  # A folder macOS refuses must not stop the other one from being handled.
                candidates = list(folder.glob('Traktor MX2 - *.djayMidiMapping'))
            except OSError:
                continue
            for candidate in candidates:
                real = candidate.resolve()
                if real in seen or real.name == keep:  # The djay container folder can link to the same files.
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
        return moved

    def remove_mappings(self):
        """Move every installed MX2 mapping out of djay into a dated backup folder (never deletes)."""
        try:
            moved = self._move_mappings()
        except OSError as error:
            return {'ok': False, 'message': 'Could not remove the mappings: ' + str(error)}
        self._mapping_opened = False
        if not moved:
            return {'ok': True, 'message': 'No MX2 mapping is installed in djay.'}
        return {'ok': True, 'message': f'Removed {len(moved)} MX2 mapping(s) from djay. Quit and reopen djay, then install it again.'}

    def _mapping_name(self):
        options = mx2_options.load(user_state() / 'options.json')
        if self._hotcue_sync_available() and options['pad_engine'] != 'companion':
            return WINDOWS_DJAY_PADS_MAPPING if sys.platform == 'win32' else DJAY_PADS_MAPPING
        if self._hotcue_sync_available() and options['hotcue_sync'] == 'on':
            return WINDOWS_HOTCUE_MAPPING if sys.platform == 'win32' else HOTCUE_MAPPING
        if sys.platform == 'win32':
            return 'Traktor MX2 - Windows RGB'
        return 'Traktor MX2 - Visual Complete' if self._connection_mode == 'midi' else 'Traktor MX2 - Native RGB'

    def _hotcue_sync_available(self):
        return sys.platform == 'win32' or (sys.platform == 'darwin' and self._connection_mode == 'native')

    def open_controls_window(self):
        """Unpin Controls from the app: a small window beside djay, kept above other apps until its own pin is off."""
        with self._lock:
            if self._closed or self._quitting:
                return {'ok': False, 'message': 'The companion is closing.'}
            window = self._controls_window
            if window is None and self._controls_opening:  # A second click while the first one builds it.
                return {'ok': True, 'pinned': True}
            self._controls_opening = window is None
        if window is not None:
            window.show()
            return {'ok': True, 'pinned': window.on_top}
        import webview
        mac = sys.platform == 'darwin'
        try:
            window = webview.create_window('MX2 Controls', str(resources() / 'distribution/ui/controls-window.html'),
                                           js_api=self, width=620, height=470, min_size=(480, 380), on_top=True,
                                           background_color=window_background(), text_select=False, frameless=mac, easy_drag=False)
        finally:
            with self._lock:
                self._controls_opening = False
        window.events.closed += lambda: self._forget_controls_window(window)
        with self._lock:
            self._controls_window = window
        if mac:
            threading.Thread(target=show_traffic_lights, args=(window,), daemon=True).start()
        tray = self._tray
        if tray is not None:  # Once shown, the new window has taken the app delegate: give it back.
            threading.Thread(target=lambda: window.events.shown.wait(10) and tray.reclaim(), daemon=True).start()
        return {'ok': True, 'pinned': True}

    def _forget_controls_window(self, window):
        with self._lock:
            if self._controls_window is window:
                self._controls_window = None

    def close_controls_window(self):
        """Pin Controls back into the app."""
        window = self._controls_window
        if window is not None:
            window.destroy()
        return {'ok': True}

    def pin_controls_window(self, pinned):
        """Pinned: the Controls window stays above every app. Unpinned: it goes behind like any window."""
        window = self._controls_window
        if type(pinned) is not bool or window is None:
            return {'ok': False}
        window.on_top = pinned
        return {'ok': True, 'pinned': pinned}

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
        self.close_overlay_window()
        # Let the completed state render before the native window closes.
        time.sleep(0.45)
        if self._controls_window is not None:
            self._controls_window.destroy()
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
        self._set_quit_progress('bridge', 30, 'Waiting for the connection to stop…')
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


def fix_drag(window):
    """macOS: dragging the bar sends global coordinates (from the primary screen's top left), but pywebview
    converts them against the screen that had focus at launch: with two screens the window jumped
    to the other one and stuck there. The primary screen's frame makes the conversion global."""
    if sys.platform != 'darwin':
        return
    try:
        import AppKit
        from PyObjCTools import AppHelper
        from webview.platforms.cocoa import BrowserView
    except ImportError:
        return

    def apply():
        try:
            BrowserView.instances[window.uid].screen = AppKit.NSScreen.screens()[0].frame()
        except (KeyError, IndexError, AttributeError):
            pass
    AppHelper.callAfter(apply)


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
    fix_drag(window)


def window_background():
    """The window's color before the page paints, so a light theme opens without a dark flash."""
    appearance = mx2_options.load(user_state() / 'options.json')['appearance']
    if appearance == 'system' and sys.platform == 'darwin':
        try:
            from Foundation import NSUserDefaults
            appearance = 'dark' if NSUserDefaults.standardUserDefaults().stringForKey_('AppleInterfaceStyle') else 'light'
        except ImportError:
            appearance = 'dark'
    return '#f5f6f8' if appearance == 'light' else '#101317'  # --bg in style.css.


def run(ui_page=None, title='MX2 Companion', width=1240, height=820, min_size=(1180, 760)):
    if sys.platform == 'win32':
        from mx2_windows_setup import sharp_text
        sharp_text()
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
                                   background_color=window_background(), text_select=False,
                                   frameless=mac, easy_drag=False)
    api._window = window
    window.events.closed += api.close_controls_window  # Otherwise a floating window keeps the app alive alone.
    window.events.closed += api.close_overlay_window

    def initialize_window():
        if mac:
            show_traffic_lights(window)
        mx2_tray.install(window, api)

    try:
        webview.start(initialize_window, gui='cocoa' if mac else 'edgechromium', debug=False)
    finally:
        try:
            api._shutdown()
        finally:
            if api._tray is not None:
                api._tray.close()
