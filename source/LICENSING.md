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

## Source for version 0.8.0

The public repository provides the application and Classic MIDI sources in
`source/`, including Python and Swift code, interface assets, mappings,
reference data, dependency requirements and build/install scripts.
The website offers the same source kit next to the application downloads:

https://jean-ceyrien.github.io/mx2-companion/downloads/MX2-Companion-0.8.0-source.zip

Use the source corresponding to the binary version you redistribute. This
release is built from the archived 0.5.0 application sources, rather than
the later investigation workspace, with a redesigned interface: new icon,
light and dark themes, and English shutdown messages. The bridge now sends
untouched jog turns to a pitch-bend (nudge) route and the djay mappings
gain the matching two rows (proposed by cslacks, issue 3); the transport
is unchanged from 0.5.0.

## Third-party material

Third-party components retain their own copyright and license notices;
this GPL declaration does not replace their licenses. See `NOTICES.md`,
`source/distribution/docs/THIRD-PARTY-NOTICES.md`, and the bundled license texts.
In a standalone source kit those documents are under `distribution/`.

Manrope and Space Grotesk remain under SIL OFL 1.1. Python, pywebview,
PyObjC, PyInstaller and other dependencies retain their documented terms.
Mac builds with native updates include Sparkle. Its license is provided in
`Licenses/Sparkle-LICENSE.txt` and inside the application bundle.
The Native Instruments product photograph and third-party trademarks are
excluded from this project's GPL grant. Their presence or attribution does
not grant permission to reuse them. This is an independent community project,
not an official Native Instruments or Algoriddim product.
