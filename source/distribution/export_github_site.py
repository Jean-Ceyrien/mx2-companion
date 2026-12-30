#!/usr/bin/env python3
"""Create the small public repository for the website and its two downloads."""
from pathlib import Path
import argparse
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT.parent / 'docs'  # The live website, one level above source/.
OUTPUT = ROOT / 'release/MX2-Companion-GitHub'

README = """# MX2 Companion

A Mac companion for using the Traktor MX2 with djay Pro. Choose the app for its Native and MIDI modes, or run the original MIDI bridge from Terminal. This release does not include a complete standalone djay mapping for the physical MX2.

**[Open the website](docs/index.html)** · **[Mac app](docs/downloads/MX2-Companion-0.8.0-macOS-arm64.dmg)** · **[Classic MIDI package](docs/downloads/MX2-Classic-MIDI-0.5.0.zip)**

## Install the Mac app

1. Open the DMG and drag MX2 Companion into Applications.
2. Connect the MX2, choose Native or MIDI in Companion, and start the connection.
3. Import the matching mapping in djay and select the virtual `MX2 for djay` device.

The downloadable app is for Apple silicon Macs.
This build is not notarized by Apple. If macOS blocks the first launch, follow [Apple's Open Anyway steps](https://support.apple.com/en-ie/102445) after trying to open it.

## Use Classic MIDI without the app

1. Download and unzip the [Classic MIDI package](docs/downloads/MX2-Classic-MIDI-0.5.0.zip).
2. Switch the MX2 to MIDI mode and run `DEMARRER-MX2.command`. Keep its Terminal window open.
3. Import `Traktor MX2 - Visual Complete.djayMidiMapping` in djay, select the virtual `MX2 for djay` device, and disable djay's direct `Traktor MX2` MIDI input.

The package contains the original 293-action mapping, MIDI bridge and full setup guide. This is the pre-app configuration previously checked on both decks. The mapping file alone does not provide a complete direct MX2 mapping: it needs the bridge for SHIFT, pad modes and feedback.

## Website

The English site is in `docs/`. The GitHub Actions workflow deploys it through GitHub Pages from the `main` branch after Pages is enabled in repository settings.

MX2 Companion is an independent community project. It is not affiliated with, endorsed by or supported by Native Instruments or Algoriddim. Traktor and Traktor MX2 are trademarks of Native Instruments; djay is a trademark of Algoriddim. See [notices](NOTICES.md).

## Credits

- [cslacks](https://github.com/cslacks) shared the jog wheel fix, dimmer club lighting and the Colorful LED scheme in [issue #3](https://github.com/Jean-Ceyrien/mx2-companion/issues/3). They were rewritten and tested here; cslacks is co-author of those commits.

## License and source code

Copyright (C) 2026 Jean-Ceyrien and contributors. Original project code is licensed under **GNU GPL version 3 only (GPL-3.0-only)**, without warranty. See [LICENSE](LICENSE) and [licensing scope](LICENSING.md). Third-party components and assets retain their own terms.

**[Browse the 0.8.0 source](source/)** · **[Download the corresponding source](docs/downloads/MX2-Companion-0.8.0-source.zip)**

The source kit includes the application, Classic MIDI bridge, Swift transports, mappings, interface resources, tests and build instructions. See [source README](source/README.md). Runtime sources match the archived release; packaging and licensing were updated on 22 October 2026.
"""

NOTICES = """# Third-party notices

- Controller photograph: Native Instruments, [Traktor MX2 product page](https://www.native-instruments.com/products/traktor-mx2/). Product reference; no ownership of this photograph is claimed.
- Manrope and Space Grotesk fonts: SIL Open Font License 1.1. Their license texts are in `LICENSES/`.
- The Mac app bundles Python, pywebview, PyObjC and PyInstaller components. Their distribution notices are included inside the app bundle.

MX2 Companion is an independent community project. It is not affiliated with, endorsed by or supported by Native Instruments or Algoriddim. Traktor and Traktor MX2 are trademarks of Native Instruments; djay is a trademark of Algoriddim.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-kit', type=Path, required=True,
                        help='Reviewed corresponding source folder to publish')
    args = parser.parse_args()
    source_kit = args.source_kit.resolve()
    for name in ['LICENSE', 'LICENSING.md', 'README.md', 'tools/mx2_desktop.py']:
        if not (source_kit / name).is_file():
            raise SystemExit(f'Missing source kit file: {name}')
    public_source = OUTPUT / 'source'
    if public_source.exists():
        raise SystemExit('Refusing to replace published source; review it before exporting again.')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    docs = OUTPUT / 'docs'
    if docs.exists():
        shutil.rmtree(docs)
    shutil.copytree(SITE, docs)
    workflows = OUTPUT / '.github/workflows'
    workflows.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'distribution/github/workflows/pages.yml', workflows / 'pages.yml')
    licenses = OUTPUT / 'LICENSES'
    licenses.mkdir(exist_ok=True)
    for name in ('OFL-Manrope.txt', 'OFL-SpaceGrotesk.txt'):
        shutil.copy2(ROOT / 'distribution/ui/fonts' / name, licenses / name)
    for name in ['LICENSE', 'LICENSING.md']:
        shutil.copy2(ROOT / name, OUTPUT / name)
    shutil.copytree(source_kit, public_source,
                    ignore=shutil.ignore_patterns('.git', '__pycache__', '*.pyc', '.DS_Store'))
    (OUTPUT / 'README.md').write_text(README, encoding='utf-8')
    (OUTPUT / 'NOTICES.md').write_text(NOTICES, encoding='utf-8')
    archive = OUTPUT.with_suffix('.zip')
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as package:
        for file in sorted(OUTPUT.rglob('*')):
            if file.is_file() and file.name != '.DS_Store' and '.git' not in file.parts:
                package.write(file, file.relative_to(OUTPUT.parent))
    print(OUTPUT)
    print(archive)


if __name__ == '__main__':
    main()
