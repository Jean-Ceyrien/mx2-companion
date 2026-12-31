#!/usr/bin/env python3
"""Export a public-review source kit from an explicit allowlist, never live logs."""
from pathlib import Path
import argparse
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent.parent
VERSION = '0.9.5'
MODULES = ['mx2_desktop.py', 'mx2_windows_desktop.py', 'mx2_webapp.py', 'mx2_tray.py', 'mx2_pickup.py', 'mx2_overlay.py', 'mx2_instant_fx.py', 'mx2_pad_game.py', 'mx2_updates.py', 'mx2_sparkle.py',
           'mx2_device_monitor.py', 'mx2_native_bridge.py', 'mx2_bridge.py', 'mx2_native.py',
           'mx2_led_colors.py', 'mx2_options.py', 'mx2_pad_layout.py', 'mx2_light_show.py', 'decode_mx2.py', 'summarize_midi.py',
           'mx2_runtime_lock.py', 'mx2_portable_transport.py', 'mx2_windows_feedback.py', 'mx2_windows_setup.py',
           'build_djay_mapping.py', 'build_djay_native_mapping.py', 'build_djay_windows_mapping.py',
           'build_djay_hotcue_mapping.py', 'build_djay_pads_mapping.py', 'test_djay_pads.py',
           'mx2_native_transport.swift', 'mx2_midi_transport.swift', 'test_mx2_bridge.py', 'test_pad_game.py', 'test_mx2_native.py',
           'test_decode_mx2.py', 'test_mx2_portable_transport.py', 'test_windows_mapping.py',
           'test_desktop_runtime.py', 'test_webapp.py', 'test_overlay.py', 'test_updates.py', 'test_sparkle.py', 'test_cheat_sheet.py',
           'test_mx2_device_monitor.py', 'test_light_show_port.py', 'test_windows_setup.py']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=ROOT,
                        help='Source snapshot for runtime code and app resources')
    parser.add_argument('--destination', type=Path,
                        default=ROOT / 'release' / ('MX2-Companion-' + VERSION + '-source'))
    args = parser.parse_args()
    source_root = args.source_root.resolve()
    destination = args.destination.resolve()
    if destination.exists():
        raise SystemExit('Refusing to replace an existing source kit; choose a new --destination.')
    destination.mkdir(parents=True, exist_ok=True)
    for folder in ['tools', 'evidence', 'mappings', 'distribution', 'docs', '.github/workflows']:
        (destination / folder).mkdir(parents=True, exist_ok=True)
    for name in MODULES:
        shutil.copy2(source_root / 'tools' / name, destination / 'tools' / name)
    shutil.copy2(source_root / 'tools/mx2-midi-transport', destination / 'tools/mx2-midi-transport')
    (destination / 'tools/windows-midi-port').mkdir()
    for name in ['Program.cs', 'MX2MidiPort.csproj']:
        shutil.copy2(source_root / 'tools/windows-midi-port' / name, destination / 'tools/windows-midi-port' / name)
    shutil.copy2(source_root / 'DEMARRER-MX2.command', destination / 'DEMARRER-MX2.command')
    for name in ['LICENSE', 'LICENSING.md']:
        shutil.copy2(ROOT / name, destination / name)
    for name in ['midi-profile.json', 'native-protocol-map.json', 'djay-capabilities.json']:
        shutil.copy2(source_root / 'evidence' / name, destination / 'evidence' / name)
    for name in ['Traktor MX2 - Native RGB.djayMidiMapping', 'Traktor MX2 - Windows RGB.djayMidiMapping',
                 'Traktor MX2 - Visual Complete.djayMidiMapping', 'Traktor MX2 - Native RGB Hot Cue Sync.djayMidiMapping',
                 'Traktor MX2 - Windows RGB Hot Cue Sync.djayMidiMapping',
                 'Traktor MX2 - Native RGB djay Pads.djayMidiMapping', 'Traktor MX2 - Windows RGB djay Pads.djayMidiMapping']:
        shutil.copy2(source_root / 'mappings' / name, destination / 'mappings' / name)
    for name in ['build_desktop.py', 'sparkle_build.py', 'build_dmg.py', 'build_classic_midi_package.py',
                 'export_source.py', 'export_github_site.py', 'import_signing_certificate.sh', 'check_mac_signing.sh', 'BUILD-WINDOWS.ps1', 'BUILD-MAC.command',
                 'requirements-build.txt', 'requirements-macos-lock.txt', 'requirements-windows.txt']:
        shutil.copy2(ROOT / 'distribution' / name, destination / 'distribution' / name)
    for folder in ['ui', 'windows', 'docs', 'licenses']:
        shutil.copytree(source_root / 'distribution' / folder, destination / 'distribution' / folder,
                        dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '.DS_Store', '*.pyc'))
    shutil.copytree(ROOT / 'distribution/classic-midi', destination / 'distribution/classic-midi',
                    dirs_exist_ok=True)
    # The live website is the repository's docs/ folder, one level above source/.
    shutil.copytree(ROOT.parent / 'docs', destination / 'docs', dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('downloads', '.DS_Store'))
    for folder in (ROOT / 'distribution/github', ROOT.parent / '.github', ROOT / '.github'):
        workflow = folder / 'workflows/pages.yml'
        if workflow.is_file():
            shutil.copy2(workflow, destination / '.github/workflows/pages.yml')
            break
    shutil.copy2(ROOT / '.gitignore', destination / '.gitignore')
    shutil.copy2(ROOT / 'README.md', destination / 'README.md')  # Kept current by hand for each release.
    archive = Path(str(destination) + '.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
        for path in sorted(destination.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.name != '.DS_Store':
                output.write(path, path.relative_to(destination.parent))
    print(archive)


if __name__ == '__main__':
    main()
