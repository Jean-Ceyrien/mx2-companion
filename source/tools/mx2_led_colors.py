"""Saved native LED colors, shared by the desktop and bridge."""

import json
import tempfile
from pathlib import Path

FILENAME = 'led_colors.json'
COLORS = (1, 2, 3, 4, 5, 7, 9, 11, 13, 14, 15, 18)
MODES = ('auto', 'bright', 'dim', 'off')
LED_IDS = {str(index): index for index in range(86)}
MAX_PRESETS = 64


def valid_overrides(value):
    if not isinstance(value, dict):
        return {}
    return {
        key: {'color': spec['color'], 'mode': spec['mode']}
        for key, spec in value.items()
        if key in LED_IDS and isinstance(spec, dict)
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
