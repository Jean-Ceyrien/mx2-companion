# MX2 Companion licensing

Copyright (C) 2026 Jean-Ceyrien and contributors.

MX2 Companion's original application code, MIDI/HID bridge code, Swift
transports, mappings, website code, build scripts and project documentation
are licensed under the GNU General Public License, version 3 only
(`GPL-3.0-only`). See [LICENSE](LICENSE) for the complete terms.

You may use, modify and redistribute the covered software, including
commercially, under those terms. When redistributing object code, provide
the Corresponding Source as required by GPLv3. Preserve notices and identify
your modifications and their dates. The software is provided without warranty;
see sections 15 and 16 of the license.

## Source for version 0.9.3

The public repository provides the Mac and Windows application and the
Classic MIDI sources in `source/`, including Python, Swift and C# code,
interface assets, mappings, reference data, dependency requirements and
build/install scripts. Each release is built by GitHub Actions from a
tagged commit; that tag is the corresponding source:

https://github.com/Jean-Ceyrien/mx2-companion/archive/refs/tags/v0.9.3.zip

Use the source corresponding to the binary version you redistribute.

## Third-party material

Third-party components retain their own copyright and license notices;
this GPL declaration does not replace their licenses. See `NOTICES.md`,
`source/distribution/docs/THIRD-PARTY-NOTICES.md`, and the bundled license texts.
In a standalone source kit those documents are under `distribution/`.

Manrope and Space Grotesk remain under SIL OFL 1.1. The Windows MIDI port
helper is adapted from S4 MK3 Bridge for Djay Pro (MIT, Joseph Toronto); its
license is in `MIT-S4MK3-HID-MIDI-BRIDGE.txt` under `LICENSES/` and
`distribution/licenses/`. Python, pywebview,
PyObjC, PyInstaller and other dependencies retain their documented terms.
Mac builds with native updates include Sparkle. Its license is provided in
`Licenses/Sparkle-LICENSE.txt` and inside the application bundle.
The Native Instruments product photograph and third-party trademarks are
excluded from this project's GPL grant. Their presence or attribution does
not grant permission to reuse them. This is an independent community project,
not affiliated with, endorsed by or supported by Native Instruments or Algoriddim.
