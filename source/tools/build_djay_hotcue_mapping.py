#!/usr/bin/env python3
"""Extend the Native RGB mapping with djay's per-cue MIDI palette."""
import copy
import plistlib
from pathlib import Path
import uuid

from mx2_desktop import HOTCUE_MAPPING
from mx2_native import (DJAY_HOTCUE_ACTIVE, DJAY_HOTCUE_DIMMED,
                        DJAY_HOTCUE_WHITE_ACTIVE, DJAY_HOTCUE_WHITE_DIMMED)

MAPPINGS = Path(__file__).resolve().parent.parent / 'mappings'
BASE = MAPPINGS / 'Traktor MX2 - Native RGB.djayMidiMapping'
OUTPUT = MAPPINGS / (HOTCUE_MAPPING + '.djayMidiMapping')


def build(base):
    mapping = copy.deepcopy(base)
    addresses = {f'turntable{deck + 1}.cueOrJumpIfAlreadySet{pad + 1}': (6 + deck, pad)
                 for deck in range(2) for pad in range(8)}
    for row in mapping['controls']:
        address = addresses.pop(row.get('keyPath'), None)
        if address is None:
            continue
        if (row['midiChannel'], row['midiData']) != address or row['midiMessageType'] != 1 or 'output' not in row:
            raise ValueError(f'Unexpected Hot Cue MIDI address or output: {row}')
        # Fixed min/max values override djay's palette values.
        for key in ('midiMinValue', 'midiMaxValue'):
            row['output'].pop(key, None)
    if addresses:
        raise ValueError(f'Missing Hot Cue controls: {sorted(addresses)}')
    mapping['uuid'] = str(uuid.uuid5(uuid.NAMESPACE_URL, 'mx2-for-djay/hotcue-color/companion-test-v1')).upper()
    mapping['editor'] = 'MX2 Companion Test'
    mapping.setdefault('userInfo', {}).update(
        padColorOff=0, padColorsActive=list(DJAY_HOTCUE_ACTIVE),
        padColorsDimmed=list(DJAY_HOTCUE_DIMMED), padColorWhiteActive=DJAY_HOTCUE_WHITE_ACTIVE,
        padColorWhiteDimmed=DJAY_HOTCUE_WHITE_DIMMED)
    return mapping


if __name__ == '__main__':
    OUTPUT.write_bytes(plistlib.dumps(build(plistlib.loads(BASE.read_bytes())), sort_keys=False))
