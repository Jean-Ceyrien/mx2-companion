#!/usr/bin/env python3
"""Pads managed by djay: djay's own pad modes (software layering) on top of the Hot Cue Sync mappings.

djay 6.0.1 only honors `padConfiguration` with software layering for a built-in controller class.
`ReloopBuddy` is a MIDI-only class: it switches pad modes on fixed notes of channels 4/5 (DJAY_PAD_MODES)
and exposes each deck's mode as `modifier1` / `modifier2`. The bridge translates the MX2 mode buttons to
those notes. Companion also runs build() at install time with the user's pad layout (mx2_pad_layout).
"""
import copy
import plistlib
import uuid
from pathlib import Path

from mx2_bridge import DJAY_PAD_MODES, EFFECTS_MODE, FX_TAB, STEM_VOLUME
from mx2_native import DJAY_HOTCUE_ACTIVE, DJAY_HOTCUE_DIMMED, DJAY_HOTCUE_PALETTE, PALETTE
import mx2_pad_layout
from mx2_windows_feedback import encode_feedback

MAPPINGS = Path(__file__).resolve().parent.parent / 'mappings'
TOOLS = {56: 'CuePoints', 57: 'Unmixer', 58: 'Effects', 59: 'Looping'}  # Deck notes, see DJAY_MODE_TOOLS.


def palette_output(color):
    """Off/on values the bridge decodes like djay's hot cue palette."""
    index = DJAY_HOTCUE_PALETTE.index(PALETTE[color])
    return {'midiMinValue': DJAY_HOTCUE_DIMMED[index], 'midiMaxValue': DJAY_HOTCUE_ACTIVE[index]}


def pad_output(action, mode):
    if action.startswith('cue') and not action.startswith('cue_delete'):
        return {}  # djay's own cue colors (userInfo palette).
    output = palette_output(mx2_pad_layout.MODE_COLORS[mode] or 'blue')
    if action.startswith('sample') and not action.startswith('sample_stop'):
        output['controlType'] = 'button-blinking'
    return output


def build(base, layout=mx2_pad_layout.DEFAULT):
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
        for stem in range(1, 5):  # Traktor preset: LOOP MOVE on a held Stems pad (bridge sends absolute levels).
            controls.append({'keyPath': f'turntable{deck + 1}.unmixerGenericChannel{stem}Volume', 'midiChannel': deck,
                             'midiData': STEM_VOLUME + stem - 1, 'midiMessageType': 3})
        for channel, layer in ((6 + deck, 'normal'), (8 + deck, 'shift')):
            for mode, name in enumerate(mx2_pad_layout.MODES):
                for pad, action in enumerate(layout[name][layer]):
                    key_path = mx2_pad_layout.key_path(action, deck)
                    if key_path is None:
                        continue
                    row = {'keyPath': key_path, 'midiChannel': channel, 'midiData': pad,
                           'midiMessageType': 1, 'condition': f'{modifier} == {mode}'}
                    if mode == EFFECTS_MODE:  # Not a djay mode: the bridge plays its pads on bank 1.
                        row['midiData'] += 16
                        del row['condition']
                    if layer == 'normal':  # The bridge ignores SHIFT-layer feedback.
                        row['output'] = pad_output(action, mode)
                    controls.append(row)
    # djay's FX bar tab, on every deck like its own MANUAL / INSTANT buttons. djay has no MIDI command for it: this
    # path goes through the deck model (read in djay 6.0.3); a djay without it only logs the unknown path.
    controls += [{'keyPath': f'turntable{deck}.turntable.view.state.tool3.type', 'midiChannel': 15,
                  'midiData': FX_TAB, 'midiMessageType': 3} for deck in range(1, 5)]
    for row in controls:
        if row['midiChannel'] in (2, 3) and row['midiMessageType'] == 1 and row['midiData'] == 32:
            # SHIFT + LOOP SIZE push: djay starts the loop (size set by turning) at the next section.
            row['keyPath'] = f'turntable{row["midiChannel"] - 1}.autoLoopOnOffScheduled'
            row.pop('output', None)
    mapping['controls'] = controls
    mapping['customClassName'] = 'ReloopBuddy'
    mapping['padConfiguration'] = [{
        'layeringMechanism': 'software', 'padLayoutHeight': 2, 'padLayoutWidth': 4,
        'turntables': [{'pads': {'midiChannel': 6 + deck, 'midiData': 0, 'midiMessageType': 1,
                                 'repeatCount': 8, 'repeatMidiDataOffset': 1}} for deck in range(2)]}]
    mapping['uuid'] = str(uuid.uuid5(uuid.NAMESPACE_URL, 'mx2-for-djay/djay-pads/v1')).upper()
    return mapping


def build_windows(base, layout=mx2_pad_layout.DEFAULT):
    mapping = build(base, layout)
    # The FX bar path is only checked in djay for Mac.
    mapping['controls'] = [row for row in mapping['controls'] if not row['keyPath'].endswith('.tool3.type')]
    for row in mapping['controls']:
        if row['midiChannel'] in (6, 7) and 'output' in row:  # Pad feedback goes to the loopback channel.
            status, data = encode_feedback(0x90 | row['midiChannel'], [row['midiData'], 0])
            row['output'].update(midiChannel=status & 15, midiData=data[0], midiMessageType=1)
    mapping['uuid'] = str(uuid.uuid5(uuid.NAMESPACE_URL, 'mx2-for-djay/windows-djay-pads/v1')).upper()
    return mapping


if __name__ == '__main__':
    from mx2_desktop import DJAY_PADS_MAPPING, HOTCUE_MAPPING, WINDOWS_DJAY_PADS_MAPPING, WINDOWS_HOTCUE_MAPPING
    for source, name, builder in ((HOTCUE_MAPPING, DJAY_PADS_MAPPING, build),
                                  (WINDOWS_HOTCUE_MAPPING, WINDOWS_DJAY_PADS_MAPPING, build_windows)):
        base = plistlib.loads((MAPPINGS / (source + '.djayMidiMapping')).read_bytes())
        (MAPPINGS / (name + '.djayMidiMapping')).write_bytes(plistlib.dumps(builder(base), sort_keys=False))
