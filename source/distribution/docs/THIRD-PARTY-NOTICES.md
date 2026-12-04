# Third-party components

The packaged application includes CPython (Python Software Foundation License), pywebview (BSD-3-Clause), PyObjC on macOS, and a PyInstaller bootloader (GPL with its distribution exception). Windows builds also include HIDAPI/cython-hidapi, Mido and python-rtmidi, and the `MX2MidiPort.exe` helper with the Microsoft Windows MIDI Services SDK, C#/WinRT and the .NET runtime (all MIT). Build scripts collect distribution license metadata into the package where supplied.

## S4 MK3 Bridge for Djay Pro

The Windows MIDI port helper (`tools/windows-midi-port`) is adapted from the Windows MIDI probes of [S4 MK3 Bridge for Djay Pro](https://github.com/jtoronto/S4MK3-HID-MIDI-BRIDGE) by Joseph Toronto: its project file comes from `windows/midi-probe`, and the loopback and WinMM code follows `windows/midi-probe` and `windows/loopback-probe`. Its Windows research notes also guided the choice of the built-in Windows MIDI loopback. Copyright (c) 2026 Joseph Toronto, MIT License. The full license text is in `distribution/licenses/MIT-S4MK3-HID-MIDI-BRIDGE.txt`.

## Links

- Python: https://docs.python.org/3/license.html
- Tcl/Tk: https://www.tcl-lang.org/software/tcltk/license.html
- PyInstaller exception: https://pyinstaller.org/en/stable/license.html
- HIDAPI binding: https://github.com/trezor/cython-hidapi
- Mido: https://github.com/mido/mido
- python-rtmidi: https://github.com/SpotlightKid/python-rtmidi
- Windows MIDI Services: https://github.com/microsoft/MIDI
- C#/WinRT: https://github.com/microsoft/CsWinRT
- .NET runtime: https://github.com/dotnet/runtime
- S4 MK3 Bridge for Djay Pro: https://github.com/jtoronto/S4MK3-HID-MIDI-BRIDGE
- Manrope: https://github.com/google/fonts/tree/main/ofl/manrope (SIL Open Font License 1.1)
- Space Grotesk: https://github.com/google/fonts/tree/main/ofl/spacegrotesk (SIL Open Font License 1.1)

The font license texts are bundled in `distribution/ui/fonts/` for offline builds.

Native Instruments, Traktor and Algoriddim/djay names identify compatible products. No Traktor/djay binaries, music, personal calibration logs or account files are redistributed.

Controller photograph: Native Instruments, from https://www.native-instruments.com/products/traktor-mx2 ; the photo is a product reference and is not covered by the project’s code license.
