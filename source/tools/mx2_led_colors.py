"""Saved native LED colors, shared by the desktop and bridge."""

import json
import tempfile
from pathlib import Path

FILENAME = 'led_colors.json'
COLORS = (1, 2, 3, 4, 5, 7, 9, 11, 13, 14, 15, 18)
MODES = ('auto', 'bright', 'dim', 'off')
LED_IDS = {str(index): index for index in range(87)}
MAX_PRESETS = 64
PAD_IDS = frozenset(range(20, 28)) | frozenset(range(50, 58))


def valid_key(key):
    if not isinstance(key, str):
        return False
    index, _, scope = key.partition(':')
    if index not in LED_IDS:
        return False
    if key == index or scope == 'shift':
        return True
    return LED_IDS[index] in PAD_IDS and scope.removeprefix('shift:') in ('0', '1', '2', '3')


def active_overrides(overrides, shifts, pad_modes):
    selected = {}
    for key, spec in overrides.items():
        index, _, scope = key.partition(':')
        led = LED_IDS[index]
        # The center buttons follow either deck. Channel strips and side lights
        # follow the corresponding deck, as do the pads.
        if led < 60:
            deck = led // 30
        elif led < 68:
            deck = (led - 60) // 4
        elif 74 <= led < 86:
            deck = (led - 74) // 6
        else:
            deck = None
        shift = any(shifts) if deck is None else shifts[deck]
        bank = str(pad_modes[deck]) if led in PAD_IDS else ''
        if not scope:
            priority = 0
        elif scope == bank:
            priority = 1
        elif scope == 'shift' and shift:
            priority = 2
        elif shift and bank and scope == f'shift:{bank}':
            priority = 3
        else:
            continue
        if led not in selected or priority > selected[led][0]:
            selected[led] = (priority, spec)
    return {led: spec for led, (_, spec) in selected.items()}


def valid_overrides(value):
    if not isinstance(value, dict):
        return {}
    return {
        key: {'color': spec['color'], 'mode': spec['mode']}
        for key, spec in value.items()
        if valid_key(key) and isinstance(spec, dict)
        and type(spec.get('color')) is int and spec['color'] in COLORS
        and spec.get('mode') in MODES
    }


def sanitize(value):
    if not isinstance(value, dict):
        value = {}
    presets = value.get('presets')
    if not isinstance(presets, dict):
        presets = {}
    return {
        'overrides': valid_overrides(value.get('overrides')),
        'presets': {
            name: valid_overrides(preset) for name, preset in tuple(presets.items())[:MAX_PRESETS]
            if isinstance(name, str) and 0 < len(name) <= 32 and isinstance(preset, dict)
        },
    }


def load(path):
    try:
        return sanitize(json.loads(path.read_text(encoding='utf-8')))
    except (OSError, ValueError):
        return sanitize({})


def save(path, value):
    cleaned = sanitize(value)
    if cleaned != value:
        raise ValueError('Invalid LED colors or too many presets.')
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as file:
        temporary = Path(file.name)
        try:
            json.dump(cleaned, file)
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
