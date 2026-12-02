"""Idle light show for the native MX2 LEDs (16 modes, idea by cslacks, GitHub issue 3).

Each mode maps (x, y, time, led) to None (off) or (color enum, bright). Positions are a rough
layout of the controller, 0..1 left to right and top to bottom; they only need to look right.
"""
import math

MODES = ('Rainbow sweep', 'Shockwave', 'V comet', 'Color bounce', 'Solid color sweep', 'Galaxy vortex',
         'Matrix rain', 'Heartbeat', 'Pendulum scanner', 'Aurora', 'Fire and embers', 'Kaleidoscope',
         'Ocean tide', 'Strobe chase', 'Spectrum', 'Starfield', 'Plasma prism', 'Standby woosh', 'Red scanner')
SHUFFLE_SECONDS = 8
RAINBOW = (1, 3, 5, 7, 9, 11, 14, 15)
RED, ORANGE, YELLOW, GREEN, CYAN, BLUE, PURPLE, MAGENTA, WHITE = 1, 3, 5, 7, 9, 11, 14, 15, 18

DECK = {'browse.favorite': (0.08, 0.15), 'browse.add_to_list': (0.14, 0.15),
        'browse.preview': (0.20, 0.15), 'browse.view': (0.26, 0.15), 'flux': (0.05, 0.30),
        'reverse': (0.05, 0.36), 'mode.turntable': (0.05, 0.45), 'mode.jogwheel': (0.05, 0.50),
        'sync': (0.36, 0.25), 'master': (0.36, 0.31), 'key_lock': (0.36, 0.37), 'shift': (0.05, 0.72),
        'hotcues': (0.10, 0.74), 'stems': (0.17, 0.74), 'pattern': (0.24, 0.74), 'flux_loop': (0.31, 0.74),
        'cue': (0.03, 0.85), 'play': (0.03, 0.93)}
MIXER = {'deck_fx_assign.1': 0.10, 'deck_fx_assign.2': 0.15, 'channel_fx.on': 0.55, 'cue': 0.70}


def position(name):
    side, _, rest = name.partition('.')
    if side in ('left', 'right'):
        if rest.startswith('pads.'):
            pad = int(rest[5:]) - 1
            x, y = 0.10 + 0.07 * (pad % 4), 0.82 + 0.08 * (pad // 4)
        elif rest.startswith('fx.buttons.'):
            x, y = 0.08 + 0.06 * (int(rest[11:]) - 1), 0.05
        else:
            x, y = DECK.get(rest, (0.2, 0.5))
        return (x, y) if side == 'left' else (1 - x, y)
    if rest.startswith('channels.'):
        channel, _, control = rest[9:].partition('.')
        return (0.43 if channel == '1' else 0.57), MIXER.get(control, 0.5)
    if rest.startswith('channel_fx.'):
        order = ('fx1', 'fx2', 'fx3', 'fx4', 'filter')
        return 0.42 + 0.04 * order.index(rest[11:]), 0.45
    return 0.5, 0.05  # mic


def layout(buttons):
    """led id -> (x, y): buttons, side light strips (74-85, along the left and right edges) and deck meters (87-104)."""
    spots = {led_id: position(name) for led_id, _, _, name in buttons}
    for deck in (0, 1):
        for i in range(6):
            x = 0.10 + 0.04 * i
            spots[74 + deck * 6 + i] = (x if deck == 0 else 1 - x, 0.62)
        for segment in range(9):
            spots[87 + deck * 9 + segment] = (0.47 if deck == 0 else 0.53, 0.80 - 0.06 * segment)
    return spots


def noise(*values):
    """Deterministic 0..99 per LED and time slot, so frames are repeatable."""
    h = 2166136261
    for value in values:
        h = ((h ^ (value & 0xffffffff)) * 16777619) & 0xffffffff
    return h % 100


def pixel(mode, x, y, t, led):
    hue = lambda v: RAINBOW[int(v) % 8]
    if mode == 1:  # Horizontal rainbow sweep.
        return hue(x * 8 - t * 3), True
    if mode == 2:  # Center-outward radial shockwave.
        wave = math.hypot(x - 0.5, y - 0.5) * 6 - t * 2
        return (hue(wave), wave % 1 < 0.35) if wave % 1 < 0.6 else None
    if mode == 3:  # Symmetric V-sweep comet.
        gap = (t * 0.7) % 1.2 - (abs(x - 0.5) * 2 + y * 0.3)
        return (hue(t / 2), gap < 0.08) if 0 <= gap < 0.3 else None
    if mode == 4:  # Vertical color bounce with sparkle.
        if noise(led, int(t * 10)) < 3:
            return WHITE, True
        return (hue(t), True) if abs(y - abs(math.sin(t * 1.8))) < 0.15 else None
    if mode == 5:  # Solid color sweep: off, dim, full; direction rotates every 4 seconds.
        axis = (x, y, 1 - x, 1 - y)[int(t / 4) % 4]
        phase = (t * 0.5 - axis * 0.5) % 1
        return None if phase < 0.33 else (hue(t / 4), phase > 0.66)
    if mode == 6:  # Dual-arm galaxy vortex around each jog.
        cx = 0.2 if x < 0.5 else 0.8
        angle = math.atan2(y - 0.5, x - cx) / math.pi * 2 + math.hypot(x - cx, y - 0.5) * 6 - t * 2
        return (hue(angle * 2), True) if angle % 2 < 0.8 else None
    if mode == 7:  # Matrix rain: columns falling at their own speed.
        column = int(x * 20)
        gap = (t * (0.4 + noise(column) / 200) + noise(column, 7) / 100) % 1.3 - y
        return (GREEN if gap > 0.06 else WHITE, gap < 0.15) if 0 <= gap < 0.35 else None
    if mode == 8:  # Heartbeat: double-beat rings from both jogs.
        beat = t % 1.2
        if beat >= 0.6:
            return None
        size = (beat % 0.3) * 2
        d = min(math.hypot(x - 0.2, y - 0.5), math.hypot(x - 0.8, y - 0.5))
        return (RED, True) if abs(d - size) < 0.08 else (RED, False) if d < size else None
    if mode == 9:  # Pendulum scanner: white beam with colored halo.
        d = abs(x - (0.5 + 0.5 * math.sin(t * 1.5)))
        return (WHITE, True) if d < 0.05 else (hue(t / 3), d < 0.1) if d < 0.18 else None
    if mode == 10:  # Aurora curtains.
        edge = 0.35 + 0.25 * math.sin(x * 7 + t) + 0.1 * math.sin(x * 13 - t * 1.7)
        return ((GREEN, CYAN, PURPLE, MAGENTA)[int(x * 4 + t / 3) % 4], y < edge - 0.15) if y < edge else None
    if mode == 11:  # Fire and embers rising from the bottom.
        heat = y + noise(led, int(t * 8)) / 250 - 0.35
        if heat < 0:
            return (ORANGE, False) if noise(led, int(t * 5), 3) < 4 else None
        return (YELLOW if heat > 0.5 else ORANGE if heat > 0.25 else RED), heat > 0.15
    if mode == 12:  # Kaleidoscope: four mirrored quadrants.
        u, v = abs(x - 0.5), abs(y - 0.5)
        band = (u + v) * 8 + math.sin(u * 9 - v * 7 + t) * 2 - t
        return (hue(band), band % 2 < 1) if band % 2 < 1.5 else None
    if mode == 13:  # Ocean tide with foam crests.
        crest = 0.55 + 0.18 * math.sin(x * 8 - t * 1.6)
        if abs(y - crest) < 0.05:
            return WHITE, True
        return ((BLUE if y > crest + 0.2 else CYAN), y > crest + 0.1) if y > crest else None
    if mode == 14:  # Club strobe chase: left, mixer, right in turn.
        step = int(t * 6)
        zone = 0 if x < 0.4 else 1 if x < 0.6 else 2
        return (hue(step // 3 * 3), True) if step % 3 == zone and int(t * 12) % 2 == 0 else None
    if mode == 15:  # Spectrum: bouncing EQ bars.
        band = int(x * 12)
        rise = 1 - y
        height = 0.25 + 0.7 * abs(math.sin(t * (1.3 + band % 4 * 0.4) + band))
        return (GREEN if rise < 0.4 else YELLOW if rise < 0.7 else RED, True) if rise < height else None
    if mode == 16:  # Starfield twinkle with a supernova every 6 seconds.
        cx, cy = noise(int(t / 6)) / 100, noise(int(t / 6), 1) / 100
        if abs(math.hypot(x - cx, y - cy) - (t % 6) * 0.4) < 0.05:
            return hue(t / 2), True
        twinkle = noise(led, int(t * 3))
        return (WHITE, twinkle < 4) if twinkle < 12 else None
    if mode == 17:  # Plasma prism: drifting four-wave plasma, shimmer, Lissajous comet, counter-spinning jogs.
        if 74 <= led < 86:
            deck, i = divmod(led - 74, 6)
            spin = int(t * 10) * (1 if deck else -1)
            return (hue(t * 2 + i + deck * 4), (i + spin) % 3 == 0) if (i + spin) % 3 < 2 else None
        cx, cy = x - 0.5 - 0.35 * math.sin(t / 5), y - 0.5 - 0.35 * math.cos(t / 3)
        v = (math.sin(x * 9 + t) + math.sin((y * 9 + t) / 2) + math.sin((x * 6 + y * 6 + t) / 2)
             + math.sin(math.hypot(cx, cy) * 11 - t * 1.4))
        hx, hy = 0.5 + 0.47 * math.sin(t * 1.3), 0.5 + 0.42 * math.sin(t * 1.9 + 1)
        d = math.hypot(x - hx, (y - hy) * 0.7)
        if d < 0.06:
            return WHITE, True
        if d < 0.14:
            return hue(v * 2 + t * 1.5 + 4), True  # Halo in the opposite hue.
        shimmer = math.sin(v * 3 - t * 4)
        return (hue(v * 2 + t * 1.5), shimmer > 0) if shimmer > -0.6 else None
    if mode == 18:  # Standby woosh: calm dim buttons, slow eased wave across both jog strips.
        calm = (BLUE, CYAN, PURPLE, MAGENTA)
        if 74 <= led < 86:
            head = 0.5 - 0.5 * math.cos(t * 0.9)  # Eased ping-pong, 0..1 and back, about 7 s per round trip.
            d = abs(x - (0.08 + head * 0.84))
            if d < 0.05:
                return WHITE if d < 0.02 else calm[int(t / 7) % 4], True
            return calm[int(t / 7 + 1) % 4], d < 0.1  # Trail bright near the head, dim glow elsewhere.
        if led >= 87:  # Meters breathe slowly.
            return (WHITE, False) if (led - 87) % 9 < 2 + 1.5 * math.sin(t * 0.7) else None
        return calm[int(x * 3 + t / 5) % 4], False
    if mode == 19:  # Red scanner: a red bar sweeps back and forth with a fading trail behind it.
        if not (74 <= led < 86 or y > 0.8):  # Jog strips and pads only; the rest stays dark.
            return None
        slot = (x - 0.10) / 0.04 if x < 0.5 else 6 + (x - 0.70) / 0.04  # 12 jog LEDs as one strip, gap closed.
        phase = t / 1.8 % 2  # 1.8 s per sweep.
        head = 11 * (0.5 - 0.5 * math.cos(math.pi * (phase if phase < 1 else 2 - phase)))
        behind = (head - slot) if phase < 1 else (slot - head)  # Distance behind the head, in its wake.
        if abs(slot - head) < 0.6:
            return RED, True
        return (RED, False) if 0 < behind < 3.5 else None
    return None


def frame(mode, t, spots):
    """led id -> (color enum, bright) or None. Mode 0 = shuffle every 8 seconds."""
    if mode == 0:
        mode = 1 + int(t / SHUFFLE_SECONDS) % len(MODES)
    return {led: pixel(mode, x, y, t, led) for led, (x, y) in spots.items()}
