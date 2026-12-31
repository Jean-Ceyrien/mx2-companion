"""djay pad modes: djay's eight modes plus Effects, the pad action catalog and the user's pad layout.

Shared by the mapping builder (Companion generates the mapping from the layout) and the bridge (mode names).
"""
import json

# djay's modes in ReloopBuddy modifier order, with the pad color of each mode (None: djay's cue colors).
# The last one, Effects, is the bridge's own: ReloopBuddy has no ninth mode, so its pads use their own notes.
MODES = ('hotcue', 'auto_loop', 'instant_fx', 'sampler', 'slicer', 'bounce_loop', 'neural_mix', 'looper', 'effects')
MODE_LABELS = ('Hot Cues', 'Auto Loop', 'Instant FX', 'Sampler', 'Slicer', 'Bounce Loop', 'Neural Mix', 'Looper', 'Effects')
MODE_COLORS = (None, 'blue', 'magenta', 'orange', 'cyan', 'green', 'purple', 'yellow', 'red')

BEATS = {'003125': '1/32', '00625': '1/16', '0083': '1/12', '0125': '1/8', '0166': '1/6', '025': '1/4',
         '033': '1/3', '05': '1/2', '066': '2/3', '075': '3/4', '1': '1', '2': '2', '4': '4', '8': '8',
         '16': '16', '32': '32'}
LOOP_SIZES = ('003125', '00625', '0125', '025', '033', '05', '075', '1', '2', '4', '8', '16', '32')
ROLL_SIZES = ('003125', '00625', '0083', '0125', '0166', '025', '033', '05', '066', '075', '1', '2', '4', '8', '16', '32')
STEM_ROLL_SIZES = ('003125', '00625', '0125', '025', '05', '1', '2')
STEMS = ('Vocals', 'Harmonic', 'Bass', 'Drums')  # djay's Neural Mix channels 1-4.


def _catalog():
    """action id -> (group, label, keyPath template). {t} is turntableN, {deck} the deck index."""
    actions = {'none': ('Nothing', 'Nothing', None)}
    for n in range(1, 9):
        actions[f'cue{n}'] = ('Hot Cues', f'Hot Cue {n}', f'{{t}}.cueOrJumpIfAlreadySet{n}')
        # djay decides: with its Shift + Hot Cue setting on, a short press pre-triggers and a long one deletes.
        actions[f'cue_delete{n}'] = ('Hot Cues', f'SHIFT Cue {n} (hold: delete)', f'{{t}}.clearCuePoint{n}')
    for size in LOOP_SIZES:
        actions[f'loop_{size}'] = ('Loops', f'Loop {BEATS[size]}', f'{{t}}.autoLoop{size}BeatInterval')
        actions[f'loop_next_{size}'] = ('Loops', f'Loop {BEATS[size]} at next section',
                                        f'{{t}}.autoLoop{size}BeatIntervalScheduled')
    for size in ROLL_SIZES:
        actions[f'roll_{size}'] = ('Loop rolls', f'Roll {BEATS[size]}', f'{{t}}.bounceLoop{size}BeatInterval')
    for stem in ('Drums', 'Vocals'):
        for size in STEM_ROLL_SIZES:
            actions[f'roll_{stem.lower()}_{size}'] = ('Loop rolls', f'{stem} roll {BEATS[size]}',
                                                      f'{{t}}.bounceLoop{stem}{size}BeatInterval')
    for n in range(1, 9):
        actions[f'fx{n}'] = ('Effects', f'Instant FX {n}', f'{{t}}.instantFx{n}')
        actions[f'sample{n}'] = ('Sampler', f'Sample {n}', f'sampler.{{t}}.player{n}.playingConsideringHoldSetting')
        actions[f'sample_stop{n}'] = ('Sampler', f'Stop sample {n}', f'sampler.{{t}}.player{n}.paused')
        actions[f'slice{n}'] = ('Slicer', f'Slice {n}', f'{{t}}.slicer8Slice{n}')
        track, sample = (n - 1) % 4 + 1, (n - 1) // 4 + 1
        actions[f'looper{n}'] = ('Looper', f'Looper track {track}, sample {sample}',
                                 f'looper.track{{lt{track}}}.sample{sample}.trigger')
    for key, label, target in (('echo_out', 'Echo Out', 'echoTransitionEffect'), ('brake', 'Brake', 'brakeTransitionEffect'),
                               ('backspin', 'Backspin', 'backspin'), ('fx_latch', 'Instant FX stay on', 'instantFxToggleMode')):
        actions[key] = ('Effects', label, f'{{t}}.{target}')
    for n, stem in enumerate(STEMS, 1):
        for key, label, target in (('mute', 'on/off', 'Active'), ('solo', 'solo', 'SoloExclusive'),
                                   ('mute_next', 'on/off at next section', 'ScheduleActive'),
                                   ('solo_next', 'solo at next section', 'ScheduleSoloExclusive')):
            actions[f'stem_{key}{n}'] = ('Stems', f'{stem} {label}', f'{{t}}.unmixerGenericChannel{n}{target}')
    return actions


ACTIONS = _catalog()


def _pads(prefix, items):
    return [f'{prefix}{item}' for item in items]


AUTO_LOOP = ('00625', '0125', '025', '05', '1', '2', '4', '8')
BOUNCE = ('1', '05', '025', '0125', '075', '066', '033', '0083')
EFFECTS = ['echo_out', 'brake', 'backspin', 'fx_latch']  # What the MX2's own buttons don't have.
STEM_PADS = _pads('stem_mute', range(1, 5)) + _pads('stem_solo', range(1, 5))
# The validated layout: one list of 8 pads per mode, normal then SHIFT.
DEFAULT = {
    'hotcue': {'normal': _pads('cue', range(1, 9)), 'shift': _pads('cue_delete', range(1, 9))},
    'auto_loop': {'normal': _pads('loop_', AUTO_LOOP), 'shift': _pads('loop_next_', AUTO_LOOP)},
    'instant_fx': {'normal': _pads('fx', range(1, 9)), 'shift': _pads('fx', range(1, 9))},
    'sampler': {'normal': _pads('sample', range(1, 9)), 'shift': _pads('sample_stop', range(1, 9))},
    'slicer': {'normal': _pads('slice', range(1, 9)), 'shift': _pads('slice', range(1, 9))},
    'bounce_loop': {'normal': _pads('roll_', BOUNCE), 'shift': _pads('roll_', BOUNCE)},
    'neural_mix': {'normal': STEM_PADS, 'shift': _pads('stem_mute_next', range(1, 5)) + _pads('stem_solo_next', range(1, 5))},
    'looper': {'normal': _pads('looper', range(1, 9)), 'shift': _pads('looper', range(1, 9))},
    'effects': {'normal': EFFECTS + ['roll_vocals_05', 'roll_vocals_025', 'roll_drums_05', 'roll_drums_025'],
                'shift': EFFECTS + ['roll_vocals_0125', 'roll_vocals_00625', 'roll_drums_0125', 'roll_drums_00625']},
}
# Traktor's MX2 pads (Traktor's MX2Deck.qml / MX2Stems.qml) on djay's modes. Stems: pads 1-4 mute Drums, Bass,
# Other, Vocals (djay channels 4-1); holding pads 5-8 selects that stem and LOOP MOVE sets its volume (bridge,
# STEM_HOLD). Flux Loop: stutter loops 1/32 to 4 beats. Hot cues and the sampler (Pattern) match djay Pro.
TRAKTOR_STEMS = (4, 3, 2, 1)
TRAKTOR_ROLLS = ('003125', '00625', '0125', '025', '05', '1', '2', '4')
TRAKTOR = dict(DEFAULT,
               neural_mix={'normal': _pads('stem_mute', TRAKTOR_STEMS) + ['none'] * 4,
                           'shift': _pads('stem_mute_next', TRAKTOR_STEMS) + ['none'] * 4},
               bounce_loop={'normal': _pads('roll_', TRAKTOR_ROLLS), 'shift': _pads('roll_', TRAKTOR_ROLLS)})
PRESETS = {'traktor': TRAKTOR, 'djay': DEFAULT}  # mx2_options pad_engine values that use djay's modes.
STEM_HOLD = {4 + i: stem for i, stem in enumerate(TRAKTOR_STEMS)}  # Traktor preset: held Stems pad -> djay channel.


def key_path(action, deck):
    template = ACTIONS[action][2]
    # Each deck has its own four looper tracks (1-4, 5-8), as in djay's factory mappings.
    return template and template.format(t=f'turntable{deck + 1}', **{f'lt{n}': deck * 4 + n for n in range(1, 5)})


def valid(layout):
    return (isinstance(layout, dict) and set(layout) <= set(MODES)
            and all(isinstance(layers, dict) and set(layers) <= {'normal', 'shift'}
                    and all(isinstance(pads, list) and len(pads) == 8 and all(p in ACTIONS for p in pads)
                            for pads in layers.values())
                    for layers in layout.values()))


def _stored(path):
    """{preset: changes}. A file from before presets holds djay Pro changes only."""
    try:
        stored = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if isinstance(stored, dict) and stored and set(stored) <= set(MODES):
        return {'djay': stored}
    return stored if isinstance(stored, dict) else {}


def load(path, preset='djay'):
    """The preset's layout with the user's valid changes on top."""
    layout = json.loads(json.dumps(PRESETS[preset]))
    changes = _stored(path).get(preset, {})
    if valid(changes):
        for mode, layers in changes.items():
            layout[mode].update(layers)
    return layout


def save(path, layout, preset='djay'):
    if not valid(layout):
        raise ValueError('Unknown pad action.')
    base = PRESETS[preset]
    changes = {mode: {layer: pads for layer, pads in layers.items() if pads != base[mode][layer]}
               for mode, layers in layout.items()}
    stored = _stored(path)
    stored[preset] = {mode: layers for mode, layers in changes.items() if layers}
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps({p: c for p, c in stored.items() if c}, indent=2) + '\n')
    temporary.replace(path)
    return load(path, preset)
