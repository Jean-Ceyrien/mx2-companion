#!/usr/bin/env python3
"""Stems layout variants of the Mac mappings (idea by cslacks, GitHub issue 3).

Deck FX unit, normal layer: buttons 1-4 toggle stems 1-4 (lit while active),
knobs 1-4 set stem volumes. SHIFT layer keeps the FX: button 1 = FX on/off for
the deck, buttons 2-4 = FX 1-3 on/off, knobs = wet/dry and FX 1-3 parameters.
Only "select next FX" is not available in this layout.
"""
from copy import deepcopy
import json
import plistlib
import uuid

import build_djay_mapping
import build_djay_native_mapping
from build_djay_mapping import ROOT, validate

VARIANTS = {'Traktor MX2 - Visual Complete Stems': (build_djay_mapping.build, 'visual-complete-stems'),
            'Traktor MX2 - Native RGB Stems': (build_djay_native_mapping.build, 'native-rgb-stems')}


def stems(mapping, key):
    mapping = deepcopy(mapping)
    mapping['uuid'] = str(uuid.uuid5(uuid.NAMESPACE_URL, f'mx2-for-djay/{key}/v3')).upper()
    replaced = {(kind, ch, n) for ch in (0, 1) for kind, numbers in ((1, range(4)), (3, range(32, 36))) for n in numbers}
    controls = [row for row in mapping['controls']
                if (row['midiMessageType'], row['midiChannel'], row['midiData']) not in replaced]
    for side in (0, 1):
        deck = f'turntable{side + 1}'
        for stem in range(4):  # Button/knob 1 = djay stem 4 (drums): same left-to-right order as djay's screen.
            channel = 4 - stem
            controls.append(dict(keyPath=f'{deck}.unmixerFourTrackChannel{channel}Active', midiChannel=side,
                                 midiData=stem, midiMessageType=1, output=dict(midiMinValue=0.0, midiMaxValue=127.0)))
            controls.append(dict(keyPath=f'{deck}.unmixerFourTrackChannel{channel}Volume', midiChannel=side,
                                 midiData=32 + stem, midiMessageType=3))
        for row in controls:  # SHIFT buttons 2-4: FX on/off instead of "select next FX".
            if row['midiChannel'] == side + 2 and row['midiMessageType'] == 1 and row['midiData'] in (1, 2, 3):
                row['keyPath'] = f"{deck}.fx{row['midiData']}Enabled"
    mapping['controls'] = controls
    return mapping


def build():
    return {name: stems(make(), key) for name, (make, key) in VARIANTS.items()}


def main(valid=None):
    for name, mapping in build().items():
        validate(mapping, valid)
        (ROOT / 'mappings' / (name + '.djayMidiMapping')).write_bytes(plistlib.dumps(mapping, sort_keys=False))
        print(json.dumps({'output': name, 'controls': len(mapping['controls'])}))


if __name__ == '__main__':
    main()
