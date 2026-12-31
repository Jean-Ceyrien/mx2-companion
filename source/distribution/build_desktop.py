#!/usr/bin/env python3
"""Build on the destination OS. No cross-compilation or user-data collection."""
import argparse
import hashlib
import importlib.metadata
import sysconfig
import tempfile
import html
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import zipfile
import sparkle_build

ROOT = Path(__file__).resolve().parent.parent
NAME = 'MX2 Companion Preview'
VERSION = '0.9.5'


PREVIEW_IDENTITY = 'MX2 Companion Preview Signing'  # Optional, in the builder's keychain: macOS then sees every preview as the same app.


def preview_identity(version):
    if not version.endswith('-preview'):
        return None
    found = subprocess.run(['/usr/bin/security', 'find-identity', '-p', 'codesigning'], capture_output=True, text=True).stdout
    return PREVIEW_IDENTITY if f'"{PREVIEW_IDENTITY}"' in found else None


def check_fixed_identity(app, sha1):
    """macOS ties the user's permissions to this requirement: it must name the certificate, not this one build."""
    found = subprocess.run(['/usr/bin/codesign', '-d', '-r-', str(app)], capture_output=True, text=True, check=True).stdout
    if sha1.lower() not in found.lower():
        raise SystemExit('The app is not tied to the signing certificate: ' + found.strip())


def run(args):
    environment = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(ROOT / 'build/pyinstaller-cache'))
    subprocess.run([str(x) for x in args], cwd=ROOT, check=True, env=environment)


MIDI2_PACKAGE = ('https://github.com/microsoft/MIDI/releases/download/inbox-preview-11/'
                 'Windows.Devices.Midi2.0.99.92-preview.11.nupkg')
MIDI2_SHA256 = '13afc6e6da2adac309ab8c174352f46f1c0ebe2d79e65475bd6274defb73df74'


def build_midi_port(destination, licenses):
    """Self-contained MX2MidiPort.exe: creates the MX2 for djay port with the built-in Windows loopback."""
    import urllib.request
    feed = ROOT / 'build/nuget'
    feed.mkdir(parents=True, exist_ok=True)
    package = feed / MIDI2_PACKAGE.rsplit('/', 1)[1]
    if not package.exists():
        urllib.request.urlretrieve(MIDI2_PACKAGE, package)
    if hashlib.sha256(package.read_bytes()).hexdigest() != MIDI2_SHA256:
        package.unlink()
        raise SystemExit('Windows MIDI Services SDK checksum mismatch.')
    project = ROOT / 'tools/windows-midi-port/MX2MidiPort.csproj'
    config = ROOT / 'build/nuget.config'
    config.write_text('<configuration><packageSources><clear />'
                      f'<add key="midi2" value="{feed}" />'
                      '<add key="nuget.org" value="https://api.nuget.org/v3/index.json" />'
                      '</packageSources></configuration>')
    dotnet = shutil.which('dotnet') or os.environ.get('DOTNET') or 'dotnet'
    runtime = 'win-arm64' if sysconfig.get_platform() == 'win-arm64' else 'win-x64'
    run([dotnet, 'restore', project, '-r', runtime, '--configfile', config])
    packages = Path(os.environ.get('NUGET_PACKAGES', Path.home() / '.nuget/packages'))
    metadata = packages / 'microsoft.windows.sdk.net.ref/10.0.26100.57/winmd'
    run([dotnet, 'publish', project, '--no-restore', '-c', 'Release', '-r', runtime, '-o', destination,
         f'-p:CsWinRTWindowsMetadata={metadata}'])
    for symbols in Path(destination).glob('*.pdb'):
        symbols.unlink()  # package symbols are not needed by users
    leaks = [f.name for f in Path(destination).iterdir() if f.is_file() and b'\\Users\\' in f.read_bytes()]
    if leaks:
        raise SystemExit('Build machine user path found in: ' + ', '.join(leaks))
    # The self-test needs Windows MIDI Services (Windows 11 25H2), which GitHub's build machines lack.
    if not os.environ.get('GITHUB_ACTIONS'):
        run([destination / 'MX2MidiPort.exe', '--self-test'])
    (licenses / 'Windows.Devices.Midi2-and-.NET-runtime-MIT.txt').write_text(
        'MX2MidiPort.exe bundles the Microsoft Windows MIDI Services SDK (Windows.Devices.Midi2 '
        '0.99.92-preview.11), C#/WinRT and the .NET runtime, all under the MIT license.\n'
        'https://github.com/microsoft/MIDI  https://github.com/microsoft/CsWinRT  https://github.com/dotnet/runtime\n'
        'Its source is adapted from S4 MK3 Bridge for Djay Pro (MIT, Joseph Toronto): see MIT-S4MK3-HID-MIDI-BRIDGE.txt.\n')


def guide():
    docs = ROOT / 'distribution/docs'
    sections = ''.join('<details><summary>' + html.escape(title) + '</summary><pre>' + html.escape((docs / filename).read_text(encoding='utf-8')) + '</pre></details>'
                       for filename, title in [('README.md', 'Setup and troubleshooting'), ('CONTROL-GUIDE.md', 'All controls'), ('VALIDATION.md', 'Tested features and limitations'), ('HOT-CUE-SYNC.md', 'Optional Hot Cue color sync')])
    (docs / 'START-HERE.html').write_text('''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>MX2 for djay — Start here</title><style>body{font:18px/1.6 system-ui;background:#f4f6fa;color:#172439;max-width:850px;margin:32px auto;padding:24px}h1{font-size:38px}li{margin:12px 0}details{background:white;border-radius:8px;padding:18px;margin:18px 0}summary{cursor:pointer;font-weight:bold}pre{white-space:pre-wrap;font:16px/1.6 system-ui;overflow-wrap:anywhere}</style><h1>MX2 for djay</h1><p>Keep the companion app open while mixing. No Terminal is needed in the packaged Mac app.</p><ol><li>Choose Native or MIDI in Companion and use the same mode on the MX2. Press both SHIFT buttons together once to change the hardware mode.</li><li>Open <b>MX2 Companion</b> and click <b>Start connection</b>.</li><li>Next to <b>djay mapping</b>, click <b>Install</b> if it is not installed. Confirm in djay, quit and reopen djay once while Companion stays open, then select <b>MX2 for djay</b> and the mapping for your selected connection mode: Native RGB or Visual Complete on Mac.</li><li>Disable the direct <b>Traktor MX2</b> MIDI connection in djay.</li><li>Set MX2 main audio to channels <b>1–2</b>, headphones to <b>3–4</b>. For previewing only one deck: manual cue selection, CUE MIX toward CUE.</li></ol><p>The power button at the top right (<b>Stop and quit</b>) shows shutdown progress, stops the bridge and device monitor, then closes Companion. djay Pro stays open.</p><p><b>Mac:</b> Apple Silicon build. Intel needs a separate build. <b>Windows:</b> Windows 11 25H2 or later. Companion creates the <b>MX2 for djay</b> port itself; use the Windows RGB mapping.</p><p>For momentary FX4, turn off the effect's HOLD option in djay. Both SHIFT buttons together switch the hardware mode; do not press them together while mixing.</p>''' + sections + '</html>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sparkle_build.register(parser)
    parser.add_argument('--mac-identity', help='SHA-1 of the fixed certificate that signs public Mac releases')
    options = parser.parse_args()
    version = options.version or VERSION
    if options.version and not options.sparkle_archive:
        parser.error('Overriding the version requires a Sparkle build.')
    try:
        sparkle = sparkle_build.configuration(options, version, sys.platform)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    windows = sys.platform == 'win32'
    name = 'MX2 Companion for Windows' if windows else NAME if version.endswith('-preview') else 'MX2 Companion'
    if sys.platform not in ('darwin', 'win32'):
        raise SystemExit('Build this application on macOS or Windows.')
    guide()
    build_resources = tempfile.TemporaryDirectory(prefix='mx2-resources-')
    resources = Path(build_resources.name)
    licenses = resources / 'licenses'
    shutil.copytree(ROOT / 'distribution/licenses', licenses)
    python_license = Path(sysconfig.get_path('stdlib')) / 'LICENSE.txt'
    if python_license.exists():
        shutil.copy2(python_license, licenses / 'Python-LICENSE.txt')
    # Retain license texts from the isolated build environment, including native UI dependencies.
    for dist in importlib.metadata.distributions():
        package_name = dist.metadata.get('Name', 'component')
        for entry in dist.files or []:
            if (entry.name.lower() in ('license', 'licence', 'copying')
                    or (entry.name.lower().startswith(('license', 'licence', 'copying'))
                        and entry.suffix.lower() in ('.txt', '.md', '.rst', '.rtf', '.html', '.bsd', '.mit', '.apache'))):
                source = Path(dist.locate_file(entry))
                if source.is_file() and source.stat().st_size < 2_000_000:
                    filename = package_name + '-' + '_'.join(entry.parts[-3:])
                    shutil.copy2(source, licenses / filename)
    release = ROOT / 'release'; release.mkdir(exist_ok=True)
    stage = resources / 'stage'
    for folder in ['evidence', 'mappings', 'distribution/docs', 'tools']:
        (stage / folder).mkdir(parents=True, exist_ok=True)
    for filename in ['LICENSE', 'LICENSING.md']:
        shutil.copy2(ROOT / filename, stage / filename)
    for filename in ['midi-profile.json', 'native-protocol-map.json']:
        shutil.copy2(ROOT / 'evidence' / filename, stage / 'evidence' / filename)
    for mapping in ['Traktor MX2 - Native RGB', 'Traktor MX2 - Windows RGB',
                 'Traktor MX2 - Visual Complete', 'Traktor MX2 - Native RGB Hot Cue Sync',
                 'Traktor MX2 - Windows RGB Hot Cue Sync', 'Traktor MX2 - Native RGB djay Pads',
                 'Traktor MX2 - Windows RGB djay Pads']:
        shutil.copy2(ROOT / 'mappings' / (mapping + '.djayMidiMapping'), stage / 'mappings')
    shutil.copytree(licenses, stage / 'distribution/licenses', dirs_exist_ok=True)
    shutil.copytree(ROOT / 'distribution/ui', stage / 'distribution/ui', dirs_exist_ok=True)
    windows_entry = ROOT / 'tools/mx2_windows_desktop.py'
    if windows:
        run([sys.executable, windows_entry, '--stage-ui', stage / 'distribution/ui'])
        build_midi_port(stage / 'tools/mx2-midi-port', stage / 'distribution/licenses')
    for path in (ROOT / 'distribution/docs').iterdir():
        if path.is_file(): shutil.copy2(path, stage / 'distribution/docs')
    dist_dir = Path(tempfile.mkdtemp(prefix='mx2-desktop-build-'))
    args = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--windowed', '--onedir', '--name', name,
            '--distpath', str(dist_dir), '--workpath', str(ROOT / 'build/pyinstaller'),
            '--specpath', str(ROOT / 'build'), '--icon', str(ROOT / 'distribution/ui/app-icon.png'), '--paths', str(ROOT / 'tools'), '--collect-all', 'webview', '--add-data', str(stage) + ':.' ]
    if sys.platform == 'darwin':
        # Toolchain cache stays inside the build tree, not the user's home cache.
        for source, binary_name in [('mx2_native_transport.swift', 'mx2-native-transport'),
                                    ('mx2_midi_transport.swift', 'mx2-midi-transport')]:
            binary = stage / 'tools' / binary_name
            run(['swiftc', '-target', platform.machine() + '-apple-macosx11.0', '-module-cache-path', ROOT / 'build/swift-cache', ROOT / 'tools' / source, '-o', binary])
            run([binary, '--self-test'])
            args += ['--add-binary', str(binary) + ':tools']
        args += ['--osx-bundle-identifier', sparkle_build.TEST_ID if version.endswith('-preview') else sparkle_build.APP_ID]
    else:
        args += ['--hidden-import', 'mido.backends.rtmidi', '--collect-all', 'hid', '--collect-all', 'rtmidi']
    args += [str(windows_entry if windows else ROOT / 'tools/mx2_desktop.py')]
    if windows:
        # Console-mode worker keeps JSON stdin/stdout; GUI spawns it with CREATE_NO_WINDOW.
        worker_args = list(args)
        worker_args.remove('--windowed')
        worker_args[worker_args.index(name)] = 'MX2BridgeWorker'
        run(worker_args)
    run(args)
    if sys.platform == 'win32':
        shutil.copytree(dist_dir / 'MX2BridgeWorker', dist_dir / name / 'MX2BridgeWorker', dirs_exist_ok=True)
    tag = ('Windows-' + sysconfig.get_platform().removeprefix('win-')
           if windows else 'macOS-' + platform.machine())
    suffix = '-workspace' if windows else ''
    package = release / ('MX2-Companion-' + version + '-' + tag + suffix)
    package.mkdir(exist_ok=True)
    product = dist_dir / (name + '.app' if sys.platform == 'darwin' else name)
    destination = package / product.name
    if sys.platform == 'darwin':
        if sparkle:
            sparkle_build.embed(product, options.sparkle_archive, sparkle)
            run(['/usr/bin/codesign', '--force', '--sign', '-', product])
        identity = options.mac_identity or preview_identity(version)
        if identity:
            run(['/usr/bin/codesign', '--force', '--deep', '--preserve-metadata=identifier,entitlements', '--sign', identity, product])
        run(['/usr/bin/codesign', '--verify', '--deep', '--strict', product])
        if options.mac_identity:
            check_fixed_identity(product, options.mac_identity)
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(product, destination, symlinks=True)
    shutil.copytree(ROOT / 'distribution/docs', package / 'Guide', dirs_exist_ok=True)
    shutil.copytree(ROOT / 'distribution/ui', package / 'Cheat sheet', dirs_exist_ok=True)
    shutil.copytree(stage / 'mappings', package / 'Mappings', dirs_exist_ok=True)
    shutil.copytree(licenses, package / 'Licenses', dirs_exist_ok=True)
    if sparkle:
        shutil.copy2(product / 'Contents/Resources/distribution/licenses/Sparkle-LICENSE.txt',
                     package / 'Licenses')
    for filename in ['LICENSE', 'LICENSING.md']:
        shutil.copy2(ROOT / filename, package / filename)
    (package / 'RELEASE-NOTES.txt').write_text('MX2 Companion ' + version + '\nPlatform: ' + tag + '\nIndependent community build, not affiliated with or endorsed by Native Instruments or Algoriddim. No Apple notarization or Windows Authenticode certificate.\nMac controller validation: djay5.6.9, arm64, original MIDI and native bridges. Packaged app verification is recorded separately.\nJog nudge route (0.6.0): checked on hardware in Native mode on 2026-12-02.\nOptions (0.7.0): Dimmed and Colorful LEDs, jog level meter, Stems layout, SHIFT dry/wet, Club library buttons and idle light show checked on hardware in Native mode on 2026-12-02; reinstall the djay mapping once (335 action rows).\nRedesign (0.8.0): single-screen window, light show picker with live previews, control reference that follows the options; no bridge or mapping change.\nHot Cue color sync (0.8.1): optional on macOS in Native mode. See Guide/HOT-CUE-SYNC.md.\nMaintenance (0.8.2): updated Python build dependencies.\nLED colors (0.9.0): sidebar window, LED colors page drawn like the light show, 21 light show modes on measured LED positions, idle time option, Native Instruments LED palette on screen.\nPickup and Windows (0.9.1): knob and fader pickup, run in background, interactive light show, Pad Memory; Windows 11 app with installer and built-in MIDI port, checked with an MX2 on Windows 11 25H2 in Parallels Desktop. Not yet checked on a physical Windows PC.\nFix (0.9.2): the Controls page follows the Dark theme; the Windows MIDI port credits S4 MK3 Bridge for Djay Pro (MIT).\n')
    archive = release / (package.name + '.zip')
    if sys.platform == 'darwin':
        run(['/usr/bin/ditto', '-c', '-k', '--norsrc', '--noextattr', '--keepParent', package, archive])
        # Cloud-backed Documents can reattach FinderInfo to the loose .app. Verify
        # the archive after extraction, which is the artifact users install.
        with tempfile.TemporaryDirectory(prefix='mx2-archive-check-') as check_dir:
            run(['/usr/bin/ditto', '-x', '-k', archive, check_dir])
            extracted = Path(check_dir) / package.name / product.name
            run(['/usr/bin/codesign', '--verify', '--deep', '--strict', extracted])
    else:
        shutil.make_archive(str(archive.with_suffix('')), 'zip', root_dir=release, base_dir=package.name)
    if windows:
        build_setup(product, stage, release / ('MX2-Companion-' + version + '-' + tag + '-Setup'))
    shutil.rmtree(dist_dir)
    build_resources.cleanup()
    print(json.dumps({'package': str(package), 'zip': str(archive), 'sha256': hashlib.sha256(archive.read_bytes()).hexdigest()}))


def build_setup(product, stage, output):
    """One-file per-user installer: the app folder as payload, drawn with Companion's own UI files."""
    work = ROOT / 'build/setup'
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    shutil.make_archive(str(work / 'payload'), 'zip', root_dir=product)
    run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--windowed', '--onefile',
         '--name', output.name, '--distpath', output.parent, '--workpath', work / 'pyinstaller', '--specpath', work,
         '--icon', ROOT / 'distribution/ui/app-icon.png', '--paths', ROOT / 'tools', '--collect-all', 'webview',
         '--add-data', str(work / 'payload.zip') + ':.', '--add-data', str(stage / 'distribution/ui') + ':distribution/ui',
         ROOT / 'tools/mx2_windows_setup.py'])
    shutil.rmtree(work)


if __name__ == '__main__':
    main()
