"""Controller options shared by Companion (writer) and the bridges (readers).

Defaults keep the validated behavior; every option is opt-in.
"""
import json
import os
import threading

import mx2_light_show
from mx2_pad_layout import MODES as PAD_MODES

CHOICES = {
    # Native mode only (MIDI LEDs are on/off). Lit level 1 low, 2 normal; level 3 looks
    # identical to 2 on the hardware (checked 2026-12-02), so it is not offered.
    'led_brightness': (2, 1),
    # Native mode only. Colorful: per-pad hot cue colors and colored buttons (idea by cslacks, issue 3).
    'led_colors': ('classic', 'colorful', 'traktor'),
    'hotcue_sync': ('off', 'on'),
    # Native mode and Windows. companion: the bridge's pad banks. traktor / djay: djay's own pad modes
    # (ReloopBuddy class mapping, includes Hot Cue colors) with the Traktor or djay Pro pad layout (mx2_pad_layout).
    'pad_engine': ('companion', 'traktor', 'djay'),
    # djay pad modes: which djay mode each mode button opens, without and with SHIFT (Pads page).
    # SHIFT can turn djay's Magic Cues on/off instead (Companion's banks always do, on SHIFT + HOTCUES).
    **{f'djay_{button}{layer}': (default,) + tuple(m for m in PAD_MODES if m != default)
       + (('magic_cues',) if layer else ())
       for button, modes in (('hotcue', ('hotcue', 'auto_loop')), ('stems', ('neural_mix', 'instant_fx')),
                             ('pattern', ('sampler', 'looper')), ('flux_loop', ('bounce_loop', 'slicer')))
       for layer, default in zip(('', '_shift'), modes)},
    # Native mode only. Meter: middle jog-ring LEDs show the deck level, corners keep loop/end
    # warnings (idea by cslacks, issue 3).
    'jog_ring': ('status', 'meter'),
    'jog_ring_revision': (0, 1),  # Distinguishes an explicit app selection from unrelated changes.
    'jog_show_reset': ('both', 'change', 'idle', 'off'),
    # Native mode only. Jog trail color per deck in the interactive show; cycle follows the jog and palette
    # (idea by cslacks, issue 18).
    'jog_color_left': ('cycle', 'red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'purple', 'magenta'),
    'jog_color_right': ('cycle', 'red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'purple', 'magenta'),
    'show_live_indicator': ('on', 'off'),
    # Native mode only. LOOP SIZE during the interactive show: one deck sets the palette, the other the
    # brightness (brightness: idea by cslacks, issue 18). palette_left: left deck palette, right deck brightness.
    'show_loop_size': ('palette_left', 'palette_right'),
    # Mac. Stems: deck FX buttons/knobs drive stems; FX move to SHIFT (idea by cslacks, issue 3).
    'layout': ('standard', 'stems'),
    'stems_eq': ('off', 'on'),
    'shift_knobs': ('parameters', 'wetdry'),
    'library_buttons': ('standard', 'swapped'),
    'browse_direction': ('standard', 'inverted'),
    'preview_speed': (1, 0, *range(2, 11)),  # SHIFT + BROWSE click: 0 = next song part, else n x 20 s.
    'idle_show': ('off', 'on'),
    'interactive_show': ('off', 'on'),
    'undercarriage_controls': ('off', 'on'),
    'peak_led': ('off', 'on'),
    # Companion only, not the bridges. On: look for an update once when Companion opens and,
    # in Sparkle builds, install it on quit. Off: only the manual check. On keeps the 0.8.x behavior.
    'auto_update': ('on', 'off'),
    # Companion only. System follows the macOS or Windows appearance.
    'appearance': ('system', 'dark', 'light'),
    'run_in_background': ('off', 'on'),
    'pickup': ('off', 'on'),
    'crossfader_pickup': ('off', 'on'),
    'mixer_eq': ('follow', 'fixed'),  # fixed: HIGH/MID/LOW stay on the EQ when djay's mixer shows Neural Mix.
    # Native mode only. Minutes without a press or knob move before the idle light show starts.
    'idle_minutes': (10, 1, 2, 5, 15, 30, 60),
    'show_mode': tuple(range(len(mx2_light_show.MODES) + 1)),  # 0 = shuffle, then mx2_light_show.MODES
}
DEFAULTS = {name: values[0] for name, values in CHOICES.items()}
# Native mode only. Which show each slot opens: Deck A pads 1-8, Deck B pads 1-8, FILTER, then the rest
# (reached with CUE ◀ ▶ only). A permutation of the show numbers; set by dragging tiles on the Light show page.
SHOW_ORDER = list(range(1, len(mx2_light_show.MODES) + 1))
DEFAULTS['show_order'] = SHOW_ORDER


def load(path):
    """Return valid options; unknown keys or values fall back to defaults."""
    try:
        stored = json.loads(path.read_text())
    except (OSError, ValueError):
        stored = {}
    if not isinstance(stored, dict):
        stored = {}
    return {name: stored.get(name) if valid(name, stored.get(name)) else DEFAULTS[name]
            for name in DEFAULTS}


def valid(name, value):
    if name == 'show_order':
        return (isinstance(value, list) and all(type(v) is int for v in value)
                and sorted(value) == SHOW_ORDER)
    values = CHOICES.get(name, ())
    # Exact type match: JSON true would otherwise equal 1.
    return any(type(value) is type(v) and value == v for v in values)


def save(path, name, value):
    if not valid(name, value):
        raise ValueError('Unknown option value.')
    options = dict(load(path), **{name: value})
    if name == 'jog_ring':
        options['jog_ring_revision'] = 1 - options['jog_ring_revision']
    path.parent.mkdir(parents=True, exist_ok=True)
    # Companion and the bridge both save here: each writer gets its own temporary file.
    temporary = path.with_name(f'{path.name}.{os.getpid()}.{threading.get_ident()}.tmp')
    temporary.write_text(json.dumps(options, indent=2) + '\n')
    temporary.replace(path)
    return options
