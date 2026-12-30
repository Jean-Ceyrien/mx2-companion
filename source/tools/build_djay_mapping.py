#!/usr/bin/env python3
"""Build the MX2 virtual-endpoint mapping; no installed user files are changed."""
from collections import defaultdict
from pathlib import Path
import json
import plistlib
import re
import uuid
from mx2_pickup import DEFAULTS as PICKUP_ADDRESSES, FEEDBACK_CHANNELS

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / 'mappings/Traktor MX2 - Visual Complete.djayMidiMapping'
CAPABILITIES = ROOT / 'evidence/djay-capabilities.json'
FACTORY = Path('/Applications/djay Pro.app/Contents/Resources/MIDI Mappings')
# Deliberate three-slot macros: one input drives all three slots. Only slot1 feeds
# back to the single physical button, avoiding conflicting slot LED writers.
MACRO_ADDRESSES = {(typ, ch, number) for ch in (0, 1) for typ, number in ((1, 0), (3, 32))}
MACRO_ADDRESSES |= {(3, ch, 32) for ch in (2, 3)}
# djay enables a Settings > MIDI option only when the mapping cites its global switch.
SHIFT_PLAY = 'GlobalReplaceShiftPlayWithSchedulePlayback'
PAD_STEMS = 'GlobalPadModeToReplaceWithNeuralMix'
# Bridge echoes HOTCUES/STEMS/PATTERN/FLUX LOOP as deck notes 16-19. djay's "Pad mode for Stems"
# values (factory mappings): 13 = Sampler, 8 = Bounce Loop, the banks it may hand to stems.
PAD_MODES = {16: ('padModeHotCue', None), 17: ('padModeUnmixer', None),
             18: ('padModeSampler', 13), 19: ('padModeBounceLoop', 8)}
STEMS_REPLACES = {2: 13, 3: 8}  # Bridge pad bank -> option value.
# Bridge also sends notes 56-59 so djay's on-screen deck tool follows the bank (declared in
# MidiModelMetadata.plist, unused by factory mappings). PATTERN shows stems only when it plays them.
TOOLS = {56: [('selectTool1CuePointsSection', None)], 57: [('selectTool1UnmixerSection', None)],
         58: [('selectTool1UnmixerSection', '== 13')],
         59: [('selectTool1LoopingSection', '!= 8'), ('selectTool1UnmixerSection', '== 8')]}
GLOBAL_CONDITION = re.compile(r'^Global(ReplaceShiftPlayWithSchedulePlayback|PadModeToReplaceWithNeuralMix) [=!]= \d+$')


def canonical(path):
    return re.sub(r'^(sampler\.)?turntable[1-4]\.', r'\1turntable.', path)


def target_inventory():
    capabilities = json.loads(CAPABILITIES.read_text())
    valid = set(capabilities['metadata']) | set(capabilities['labels'])
    try:  # Installed djay's own model list (6.x dropped some targets from factory mappings).
        valid |= set(plistlib.loads((FACTORY.parent / 'MidiModelMetadata.plist').read_bytes()))
    except (OSError, plistlib.InvalidFileException):
        pass
    for file in FACTORY.glob('*.djayMidiMapping'):
        try:
            data = plistlib.loads(file.read_bytes())
        except (ValueError, plistlib.InvalidFileException):
            continue
        for row in data.get('controls', []) + data.get('outputs', []):
            if row.get('keyPath'):
                valid.add(canonical(row['keyPath']))
    return valid


def build():
    controls = []
    def add(channel, number, target, cc=False, rotary=False, feedback=True, hold=False, **extra):
        row = dict(keyPath=target, midiChannel=channel, midiData=number, midiMessageType=3 if cc else 1)
        if rotary:
            row.update(controlType='rotary-64')
        if hold:
            row['buttonMode'] = 'hold'
        if feedback and not cc:
            row['output'] = dict(midiMinValue=0.0, midiMaxValue=127.0)
        elif cc and (channel, number) in PICKUP_ADDRESSES:
            row['output'] = dict(controlType='control', midiMessageType=3, midiChannel=FEEDBACK_CHANNELS[channel],
                                 midiData=number, midiMinValue=0.0, midiMaxValue=127.0)
        row.update(extra)
        controls.append(row)
    for side in range(2):
        deck = f'turntable{side + 1}'
        normal, shifted, strip = side, side + 2, side + 4
        for channel, shift in [(normal, False), (shifted, True)]:
            actions = {29: 'gotoBeginningAndPause' if shift else 'playPause',
                       28: 'gotoZero' if shift else 'cuePositionOrJumpConsideringPlayState1',
                       13: 'toggleQuantize' if shift else 'bpmSync',
                       14: 'resetSpeed' if shift else 'turntableIsSyncMaster',
                       15: 'matchKey' if shift else 'key', 8: 'deckSlipToggle',
                       9: 'reverse' if shift else 'censor', 31: 'loopInOut', 32: 'autoLoopOnOff'}
            for note, action in actions.items():
                if shift and note == 29:  # djay's "Shift + Play" option picks one row (as Mixtrack Pro).
                    add(channel, note, deck+'.'+action, condition=SHIFT_PLAY+' == 0')
                    add(channel, note, deck+'.playPauseScheduled', feedback=False, condition=SHIFT_PLAY+' == 1')
                    continue
                add(channel, note, deck+'.'+action, hold=action=='censor')
            add(channel, 4, 'musicLibrary.focusSources' if shift else 'musicLibrary.focusQueue', feedback=False)
            add(channel, 5, 'musicLibrary.unmarkSelectedSongs' if shift else 'musicLibrary.markSelectedSongs', feedback=False)
            add(channel, 6, 'musicLibrary.togglePreview', feedback=False)
            add(channel, 7, 'musicLibrary.toggleLibraryVisible', feedback=False)
            add(channel, 30, f'musicLibrary.load{side + 1}NoInstantDouble' if shift else f'musicLibrary.load{side + 1}', feedback=False)
            # Swapped library buttons option (idea by cslacks, issue 3): the bridge sends these here.
            add(channel, 52, 'musicLibrary.libraryBack' if shift else 'musicLibrary.toggleLibrarySource', feedback=False)
            add(channel, 53, f'musicLibrary.load{side + 1}NoInstantDouble' if shift else f'musicLibrary.load{side + 1}', feedback=False)
            add(channel, 54, 'musicLibrary.toggleLibraryVisible' if shift else 'musicLibrary.togglePreview', feedback=False)
            add(channel, 16, 'musicLibrary.sourceRotary' if shift else 'musicLibrary.libraryRotary', cc=True, rotary=True)
            if shift:
                add(channel, 22, 'musicLibrary.skipPreviewRotary', cc=True, rotary=True)
                add(channel, 23, 'musicLibrary.segmentRotary', cc=True, rotary=True)
            add(channel, 17, deck+('.autoLoopMoveRotary' if shift else '.skipRotary'), cc=True, rotary=True)
            add(channel, 18, deck+('.skipDurationRotary' if shift else '.autoLoopDurationRotary'), cc=True, rotary=True)
            add(channel, 19, deck+('.jogSeekMove' if shift else '.scratchingMove'), cc=True, rotary=True,
                rotarySensitivity=25.0, rotaryAcceleration=0)
            if not shift:  # Bridge sends untouched jog turns here (nudge, no scratch freeze).
                add(channel, 20, deck+'.pitchBendMove', cc=True, rotary=True,
                    rotarySensitivity=25.0, rotaryAcceleration=0)
                # Jog in loop-adjust mode. djay moves the loop end by 10 ms x sensitivity per tick, so one jog
                # turn (960 ticks) is 1.8 s, like a record at 33 rpm (measured in djay 6.0.3; tune on hardware).
                add(channel, 21, deck+'.loopOutPointMoveRotary', cc=True, rotary=True,
                    rotarySensitivity=0.1875, rotaryAcceleration=0)
            add(channel, 40, deck+'.speed', cc=True)
            for slot in range(1, 4):
                add(channel, slot, deck+f'.fx{slot}SelectNext' if shift else deck+f'.fx{slot}Enabled', feedback=not shift)
                if shift:  # SHIFT + channel FX ON: back to the previous effect.
                    add(channel, 48 + slot, deck+f'.fx{slot}SelectPrev', feedback=False)
                add(channel, 32 + slot, deck+f'.fx{slot}ParameterValue', cc=True)
                add(channel, 32, deck+f'.fx{slot}WetDryValue', cc=True)
                if not shift:
                    add(channel, 0, deck+f'.fx{slot}Enabled', feedback=slot==1)
                else:  # Option: the bridge sends SHIFT + knobs 2-4 here for each FX's own wet/dry.
                    add(channel, 48 + slot, deck+f'.fx{slot}WetDryValue', cc=True)
            if shift:
                add(channel, 0, deck+'.fxActive')
        # Touch is always normal-channel; shift seek never acquires scratchingMode.
        add(normal, 33, deck+'.scratchingMode', feedback=False, hold=True)
        add(normal, 34, deck+'.jogPitchBendMode', feedback=False, hold=True)
        add(normal, 35, deck+'.jogSeekMode', feedback=False, hold=True)
        for cc, target in [(32, deck+'.gain'), (33, deck+'.highEQ'), (34, deck+'.midEQ'),
                           (35, deck+'.lowEQ'), (40, f'mixer.lineVolume{side + 1}'), (36, deck+'.filter')]:
            add(strip, cc, target, cc=True)
        # Option "Mixer EQ stays EQ": djay's highEQ/midEQ/lowEQ follow the mixer's EQ/N selector, while
        # equalizerEQ* address the deck's EQ itself. The bridge sends HIGH/MID/LOW here when it is on.
        for cc, band in ((52, 'High'), (53, 'Mid'), (54, 'Low')):
            add(strip, cc, deck+f'.equalizerEQ{band}', cc=True)
        add(strip, 0, deck+'.fx1Enabled')
        add(strip, 1, deck+'.fx2Enabled')
        add(strip, 3, f'mixer.monitorActive{side + 1}')
        add(strip, 40, deck+'.filterKill')
        for slot in range(1, 4):
            add(strip, 40 + slot, deck+f'.fx{slot}Enabled')
            add(strip, 36 + slot, deck+f'.fx{slot}WetDryValue', cc=True)
            add(strip, 48 + slot, deck+f'.fx{slot}ParameterValue', cc=True)  # Stems: SHIFT + AMOUNT.
        add(strip, 44, deck+'.instantFx4', hold=True)
        # Stems layout (idea by cslacks, issue 3): the bridge sends FX buttons/knobs 1-4 here instead.
        # Left to right = djay's on-screen order (drums, bass, melody, vocals = channels 4..1).
        for stem in range(4):
            add(normal, 48 + stem, deck+f'.unmixerFourTrackChannel{4 - stem}Active')
            add(normal, 48 + stem, deck+f'.unmixerFourTrackChannel{4 - stem}Volume', cc=True)
            add(normal, 56 + stem, deck+f'.unmixerFourTrackChannel{4 - stem}VolumeEQ', cc=True)
        add(normal, 60, deck+'.toggleMagicCuePoints')  # The bridge sends SHIFT + HOTCUES here.
        # Pad mode buttons: djay follows the bridge's bank, and may swap PATTERN/FLUX LOOP for stems.
        for note, (target, value) in PAD_MODES.items():
            if value is None:
                add(normal, note, deck+'.'+target, feedback=False)
                continue
            add(normal, note, deck+'.'+target, feedback=False, condition=f'{PAD_STEMS} != {value}')
            add(normal, note, deck+'.padModeUnmixer', feedback=False, condition=f'{PAD_STEMS} == {value}')
        for note, rows in TOOLS.items():
            for target, test in rows:
                add(normal, note, deck+'.'+target, feedback=False,
                    **({'condition': f'{PAD_STEMS} {test}'} if test else {}))
        for shifted_pad in (False, True):
            pad_channel = side + (8 if shifted_pad else 6)
            for pad in range(8):
                add(pad_channel, pad, deck+(f'.clearCuePoint{pad + 1}' if shifted_pad else f'.cueOrJumpIfAlreadySet{pad + 1}'))
                stem = 4 - (pad % 4)
                # Normal upper pads mute, lower pads toggle solo; shifted inverses.
                solo = (pad >= 4) != shifted_pad
                stem_target = deck+f'.unmixerFourTrackChannel{stem}'+('Solo' if solo else 'Muted')
                add(pad_channel, 16 + pad, stem_target)
                sample = f'sampler.turntable{side + 1}.player{pad + 1}'
                size = ['003125', '00625', '0125', '025', '05', '1', '2', '4'][pad]
                action = f'autoLoop{size}BeatInterval' if shifted_pad else f'bounceLoop{size}BeatInterval'
                banks = {2: (sample+('.paused' if shifted_pad else '.playingConsideringHoldSetting'), False),
                         3: (deck+'.'+action, not shifted_pad)}
                for bank, (target, hold) in banks.items():
                    value = STEMS_REPLACES[bank]
                    add(pad_channel, 16 * bank + pad, target, hold=hold, condition=f'{PAD_STEMS} != {value}')
                    # ponytail: pad LED keeps the bank's own feedback (one writer per address).
                    add(pad_channel, 16 * bank + pad, stem_target, feedback=False, condition=f'{PAD_STEMS} == {value}')
    for cc, target in [(32, 'mixer.masterLevel'), (33, 'mixer.monitorMix'), (34, 'mixer.monitorLevel'), (40, 'mixer.crossfade')]:
        add(15, cc, target, cc=True)
    add(15, 5, 'microphone.active')
    return dict(endpointName='MX2 for djay', schemeVersion=1, version=1,
                uuid=str(uuid.uuid5(uuid.NAMESPACE_URL, 'mx2-for-djay/visual-complete/v1')).upper(),
                editor='MX2 calibrated virtual endpoint builder', controls=controls)



def exclusive(conditions):
    """True when at most one condition can hold: one Global, and either a `!= v` / `== v`
    pair or `== v` rows with distinct values."""
    parsed = [c.split() for c in conditions]
    if len({name for name, _, _ in parsed}) != 1:
        return False
    ops = sorted((op, value) for _, op, value in parsed)
    if all(op == '==' for op, _ in ops):
        return len({value for _, value in ops}) == len(ops)
    return len(ops) == 2 and ops[0][0] == '!=' and ops[1][0] == '==' and ops[0][1] == ops[1][1]


def validate(mapping, valid=None):
    valid = target_inventory() if valid is None else valid
    addresses = defaultdict(list)
    for row in mapping['controls']:
        target = row['keyPath']
        if '.' not in target or canonical(target) not in valid:
            raise ValueError('Unproven target: '+target)
        if not (0 <= row['midiChannel'] <= 15 and 0 <= row['midiData'] <= 127):
            raise ValueError('Invalid MIDI address')
        if row.get('modifier') or ('condition' in row and not GLOBAL_CONDITION.match(row['condition'])):
            raise ValueError('Bridge handles modes; only djay Global option conditions allowed')
        addresses[(row['midiMessageType'], row['midiChannel'], row['midiData'])].append(row)
    for address, rows in addresses.items():
        conditions = [row.get('condition') for row in rows]
        if len(rows) > 1 and all(conditions):
            if not exclusive(conditions) or sum('output' in row for row in rows) > 1:
                raise ValueError(f'Option rows must be exclusive with one feedback writer {address}')
            continue
        if len(rows) > 1:
            if address not in MACRO_ADDRESSES or len(rows) != 3:
                raise ValueError(f'Unintended duplicate address {address}')
            suffix = 'Enabled' if address[0] == 1 else 'WetDryValue'
            expected = {f'turntable{address[1] % 2 + 1}.fx{i}{suffix}' for i in range(1, 4)}
            if {row['keyPath'] for row in rows} != expected:
                raise ValueError(f'Unexpected macro targets {address}')
            if sum('output' in row for row in rows) > 1:
                raise ValueError('Macro has competing feedback writers')
    return mapping


def main():
    mapping = validate(build())
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_bytes(plistlib.dumps(mapping, sort_keys=False))
    print(json.dumps(dict(output=str(OUTPUT), rows=len(mapping['controls']), endpoint=mapping['endpointName'])))


if __name__ == '__main__':
    main()
