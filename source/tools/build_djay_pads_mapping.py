#!/usr/bin/env python3
"""Pads managed by djay: djay's own pad modes (software layering) on top of the Hot Cue Sync mappings.

djay 6.0.1 only honors `padConfiguration` with software layering for a built-in controller class.
`ReloopBuddy` is a MIDI-only class: it switches pad modes on fixed notes of channels 4/5 (DJAY_PAD_MODES)
and exposes the active mode as `modifier1`. The bridge translates the MX2 mode buttons to those notes.
"""
import copy
import plistlib
import uuid

from build_djay_mapping import ROOT
from mx2_desktop import DJAY_PADS_MAPPING, WINDOWS_DJAY_PADS_MAPPING
from mx2_bridge import DJAY_PAD_MODES
from mx2_native import DJAY_HOTCUE_ACTIVE, DJAY_HOTCUE_DIMMED, DJAY_HOTCUE_PALETTE, PALETTE

MAPPINGS = ROOT / 'mappings'
BOUNCE = ('1', '05', '025', '0125', '075', '066', '033', '0083')
AUTO_LOOP = ('00625', '0125', '025', '05', '1', '2', '4', '8')
TOOLS = {56: 'CuePoints', 57: 'Unmixer', 58: 'Effects', 59: 'Looping'}  # Deck notes, see DJAY_MODE_TOOLS.


def pad_actions(deck):
    """keyPath per pad for each djay pad mode (modifier<deck> 0-7), and the mode's color (None: djay's cue colors)."""
    t = f'turntable{deck + 1}'
    stems = [f'{t}.unmixerGenericChannel{n}Active' for n in range(1, 5)]
    stems += [f'{t}.unmixerGenericChannel{n}SoloExclusive' for n in range(1, 5)]
    return (
        # Colors follow the mode button: HOTCUE blue, STEMS purple, PATTERN orange, FLUX LOOP green.
        ([f'{t}.cueOrJumpIfAlreadySet{n}' for n in range(1, 9)], None),
        ([f'{t}.autoLoop{size}BeatInterval' for size in AUTO_LOOP], 'blue'),
        ([f'{t}.instantFx{n}' for n in range(1, 9)], 'magenta'),
        ([f'sampler.{t}.player{n}.playingConsideringHoldSetting' for n in range(1, 9)], 'orange'),
        ([f'{t}.slicer8Slice{n}' for n in range(1, 9)], 'cyan'),
        ([f'{t}.bounceLoop{size}BeatInterval' for size in BOUNCE], 'green'),
        (stems, 'purple'),
        ([f'looper.track{deck * 4 + n % 4 + 1}.sample{n // 4 + 1}.trigger' for n in range(8)], 'yellow'),
    )


def shift_actions(deck):
    """SHIFT + pad per mode. Hot cue follows djay's Shift + Hot Cue setting; loops and stems wait for the
    next section like Shift-click in djay; sampler stops; other modes keep their normal action."""
    t = f'turntable{deck + 1}'
    normal = [actions for actions, color in pad_actions(deck)]
    stems = [f'{t}.unmixerGenericChannel{n}ScheduleActive' for n in range(1, 5)]
    stems += [f'{t}.unmixerGenericChannel{n}ScheduleSoloExclusive' for n in range(1, 5)]
    return (
        [f'{t}.clearCuePoint{n}' for n in range(1, 9)],
        [f'{t}.autoLoop{size}BeatIntervalScheduled' for size in AUTO_LOOP],
        normal[2],
        [f'sampler.{t}.player{n}.paused' for n in range(1, 9)],
        normal[4],
        normal[5],
        stems,
        normal[7],
    )


def palette_output(color):
    """Off/on values the bridge decodes like djay's hot cue palette."""
    index = DJAY_HOTCUE_PALETTE.index(PALETTE[color])
    return {'midiMinValue': DJAY_HOTCUE_DIMMED[index], 'midiMaxValue': DJAY_HOTCUE_ACTIVE[index]}


def build(base):
    mapping = copy.deepcopy(base)
    controls = [row for row in mapping['controls']
                # Old bridge pad banks and SHIFT banks are replaced; mode note 0 was a duplicate FX1 toggle (also note 41).
                if row['midiChannel'] not in (6, 7, 8, 9)
                and not (row['midiChannel'] in (4, 5) and row['midiMessageType'] == 1 and row['midiData'] in DJAY_PAD_MODES)
                and not (row['midiChannel'] in (0, 1) and row['midiMessageType'] == 1 and row['midiData'] in TOOLS)]
    for deck in range(2):
        modifier = f'modifier{deck + 1}'  # ReloopBuddy keeps one mode per deck.
        for number, tool in TOOLS.items():  # The bridge sends these with each mode change.
            controls.append({'keyPath': f'turntable{deck + 1}.selectTool1{tool}Section', 'midiChannel': deck,
                             'midiData': number, 'midiMessageType': 1})
        for mode, (actions, color) in enumerate(pad_actions(deck)):
            for pad, key_path in enumerate(actions):
                output = {} if color is None else palette_output(color)
                if mode == 3:
                    output['controlType'] = 'button-blinking'
                controls.append({'keyPath': key_path, 'midiChannel': 6 + deck, 'midiData': pad,
                                 'midiMessageType': 1, 'condition': f'{modifier} == {mode}', 'output': output})
        for mode, actions in enumerate(shift_actions(deck)):
            for pad, key_path in enumerate(actions):
                controls.append({'keyPath': key_path, 'midiChannel': 8 + deck, 'midiData': pad,
                                 'midiMessageType': 1, 'condition': f'{modifier} == {mode}'})
    for row in controls:
        if row['midiChannel'] in (2, 3) and row['midiMessageType'] == 1 and row['midiData'] == 32:
            # SHIFT + LOOP SIZE push: djay starts the loop (size set by turning) at the next section.
            row['keyPath'] = f'turntable{row["midiChannel"] - 1}.autoLoopOnOffScheduled'
            row.pop('output', None)  # The bridge ignores SHIFT-layer feedback.
    mapping['controls'] = controls
    mapping['customClassName'] = 'ReloopBuddy'
    mapping['padConfiguration'] = [{
        'layeringMechanism': 'software', 'padLayoutHeight': 2, 'padLayoutWidth': 4,
        'turntables': [{'pads': {'midiChannel': 6 + deck, 'midiData': 0, 'midiMessageType': 1,
                                 'repeatCount': 8, 'repeatMidiDataOffset': 1}} for deck in range(2)]}]
    mapping['uuid'] = str(uuid.uuid5(uuid.NAMESPACE_URL, 'mx2-for-djay/djay-pads/v1')).upper()
    return mapping


def build_windows(base):
    from build_djay_windows_mapping import remap
    mapping = build(base)
    for row in mapping['controls']:
        if row['midiChannel'] in (6, 7) and 'output' in row:
            remap(row['output'], row)
    mapping['uuid'] = str(uuid.uuid5(uuid.NAMESPACE_URL, 'mx2-for-djay/windows-djay-pads/v1')).upper()
    return mapping


if __name__ == '__main__':
    from mx2_desktop import HOTCUE_MAPPING, WINDOWS_HOTCUE_MAPPING
    for source, name, builder in ((HOTCUE_MAPPING, DJAY_PADS_MAPPING, build),
                                  (WINDOWS_HOTCUE_MAPPING, WINDOWS_DJAY_PADS_MAPPING, build_windows)):
        base = plistlib.loads((MAPPINGS / (source + '.djayMidiMapping')).read_bytes())
        (MAPPINGS / (name + '.djayMidiMapping')).write_bytes(plistlib.dumps(builder(base), sort_keys=False))
