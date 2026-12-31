#!/usr/bin/env python3
"""English desktop launcher. Frozen workers reuse the same signed app executable."""
import json
import os
import plistlib
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time

VERSION = '0.9.4'
HOTCUE_MAPPING = 'Traktor MX2 - Native RGB Hot Cue Sync'
WINDOWS_HOTCUE_MAPPING = 'Traktor MX2 - Windows RGB Hot Cue Sync'
DJAY_PADS_MAPPING = 'Traktor MX2 - Native RGB djay Pads'
WINDOWS_DJAY_PADS_MAPPING = 'Traktor MX2 - Windows RGB djay Pads'
UPDATE_PREVIEW = False

if sys.platform == 'darwin' and getattr(sys, 'frozen', False):
    with (Path(sys.executable).parent.parent / 'Info.plist').open('rb') as info:
        metadata = plistlib.load(info)
        VERSION = metadata.get('MX2CompanionVersion', VERSION)
        UPDATE_PREVIEW = VERSION.endswith('-preview') and bool(metadata.get('SUPublicEDKey'))


def resources():
    return Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent.parent))


def user_state():
    if sys.platform == 'win32':
        base = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData/Local'))
    else:
        base = Path.home() / 'Library/Application Support'
    return base / ('MX2 Companion Preview' if UPDATE_PREVIEW else 'MX2 for djay')


def command(mode):
    if getattr(sys, 'frozen', False):
        executable = Path(sys.executable)
        if sys.platform == 'win32' and executable.stem != 'MX2BridgeWorker':
            executable = executable.parent / 'MX2BridgeWorker/MX2BridgeWorker.exe'
        return [str(executable), mode]
    return [sys.executable, str(Path(__file__).resolve()), mode]


def open_item(path):
    if sys.platform == 'win32':
        os.startfile(str(path))
    else:
        subprocess.Popen(['/usr/bin/open', str(path)])


def worker(mode='native'):
    if sys.stdout is None or sys.stderr is None:
        user_state().mkdir(parents=True, exist_ok=True)
        diagnostic = (user_state() / 'worker.log').open('a', encoding='utf-8', buffering=1)
        sys.stdout = diagnostic
        sys.stderr = diagnostic
    if mode == 'midi':
        if sys.platform != 'darwin':
            raise RuntimeError('MIDI bridge is available only on macOS.')
        from mx2_bridge import main
        return main(resources(), user_state(), [str(resources() / 'tools/mx2-midi-transport')], argv=[])
    from mx2_native_bridge import main
    transport = None
    decode = None
    if sys.platform == 'win32':
        from mx2_windows_feedback import decode_feedback
        transport, decode = command('--portable-transport'), decode_feedback
    return main(resources(), user_state(), transport, decode)


def self_check():
    import plistlib
    import mx2_native
    from mx2_bridge import Router
    from mx2_windows_feedback import decode_feedback
    root = resources()
    profile = json.loads((root / 'evidence/midi-profile.json').read_text())
    native_map = json.loads((root / 'evidence/native-protocol-map.json').read_text())
    lights = mx2_native.NativeLEDs(profile, native_map).render(Router(profile), 0)
    if any(lights[i] != 46 for i in (*range(4, 8), *range(34, 38))):
        raise RuntimeError('Both decks must keep FAV, star, Preview and View lit.')
    for name, rows in [('Traktor MX2 - Native RGB', 451), ('Traktor MX2 - Windows RGB', 451),
                       ('Traktor MX2 - Visual Complete', 451), (HOTCUE_MAPPING, 451),
                       (WINDOWS_HOTCUE_MAPPING, 451), (DJAY_PADS_MAPPING, 555),
                       (WINDOWS_DJAY_PADS_MAPPING, 551)]:
        mapping = plistlib.loads((root / 'mappings' / (name + '.djayMidiMapping')).read_bytes())
        assert len(mapping['controls']) == rows
    for filename in ['index.html', 'app.js', 'app-icon.png', 'style.css',
                     'cheatsheet.html', 'cheatsheet.js', 'cheat.css', 'light-show.js',
                     'mx2.png', 'mx2-wordmark.svg', 'control-actions.js', 'controls.js',
                     'controls-window.html', 'leds.js', 'leds.css', 'pad-memory.js',
                     'mx2-glow.png', 'select.js',
                     'overlay.html', 'overlay.js', 'pad-banks.js']:
        if not (root / 'distribution/ui' / filename).is_file():
            raise RuntimeError('Missing UI resource: ' + filename)
    controls = json.loads((root / 'distribution/ui/controls.json').read_text())['controls']
    assert len(controls) == 116
    for filename in ['Manrope-Variable.ttf', 'SpaceGrotesk-Variable.ttf',
                     'OFL-Manrope.txt', 'OFL-SpaceGrotesk.txt']:
        if not (root / 'distribution/ui/fonts' / filename).is_file():
            raise RuntimeError('Missing font resource: ' + filename)
    if sys.platform == 'darwin':
        for name in ('mx2-native-transport', 'mx2-midi-transport'):
            result = subprocess.run([str(root / 'tools' / name), '--self-test'], capture_output=True)
            if result.returncode:
                raise RuntimeError(result.stderr.decode())
    result = {'version': VERSION, 'platform': sys.platform, 'architecture': platform.machine(), 'resources': 'OK'}
    if sys.platform == 'darwin':
        from mx2_sparkle import load_controller_class
        if load_controller_class():
            result['sparkle'] = 'OK'
    return result


def main():
    from mx2_webapp import run
    run()


def dispatch(launch, check):
    if '--portable-transport' in sys.argv:
        from mx2_portable_transport import main as transport_main
        sys.exit(transport_main())
    elif '--bridge-worker' in sys.argv:
        sys.exit(worker())
    elif '--bridge-worker-midi' in sys.argv:
        sys.exit(worker('midi'))
    elif '--self-check' in sys.argv:
        result = check()
        if '--check-output' in sys.argv:
            Path(sys.argv[sys.argv.index('--check-output') + 1]).write_text(json.dumps(result))
        elif sys.stdout is not None:
            print(json.dumps(result))
    else:
        launch()


if __name__ == '__main__':
    dispatch(main, self_check)
