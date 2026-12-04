"""Idle light show for the native MX2 LEDs (idea by cslacks, GitHub issue 3).

Each mode maps (x, y, time, led) to None (off) or (color enum, bright), with x, y the LED's real place on the MX2.
"""
import math

MODES = ('Rainbow sweep', 'Shockwave', 'V comet', 'Color bounce', 'Solid color sweep', 'Galaxy vortex',
         'Matrix rain', 'Heartbeat', 'Pendulum scanner', 'Aurora', 'Fire and embers', 'Kaleidoscope',
         'Ocean tide', 'Strobe chase', 'Spectrum', 'Starfield', 'Plasma prism', 'Standby woosh', 'K2000',
         'Red scanner', 'Main stage', 'Jog ripple', 'Quantum collider')
SHUFFLE_SECONDS = 8
RAINBOW = (1, 3, 5, 7, 9, 11, 14, 15)
RED, ORANGE, YELLOW, GREEN, CYAN, BLUE, PURPLE, MAGENTA, WHITE = 1, 3, 5, 7, 9, 11, 14, 15, 18

# Where each LED sits, 0..1 across the controller body (left to right, back to front), measured on mx2.png
# (PHOTO in distribution/ui/light-show.js; test_light_show_port checks they agree). The decks are copies, not mirrors.
# Side lights 74-85 run along the left and right ends, back to front; meters 87-104 rise beside MAIN.
XY = {0: (0.053, 0.152), 1: (0.111, 0.152), 2: (0.169, 0.152), 3: (0.227, 0.152), 4: (0.313, 0.059),
      5: (0.344, 0.059), 6: (0.313, 0.203), 7: (0.344, 0.203), 8: (0.065, 0.271), 9: (0.04, 0.327),
      10: (0.332, 0.271), 11: (0.358, 0.328), 12: (0.053, 0.699), 13: (0.329, 0.699), 14: (0.36, 0.699),
      15: (0.198, 0.746), 16: (0.125, 0.812), 17: (0.174, 0.812), 18: (0.223, 0.812), 19: (0.272, 0.812),
      20: (0.124, 0.871), 21: (0.174, 0.871), 22: (0.222, 0.871), 23: (0.272, 0.871), 24: (0.124, 0.929),
      25: (0.174, 0.929), 26: (0.222, 0.929), 27: (0.272, 0.929), 28: (0.054, 0.808), 29: (0.054, 0.912),
      30: (0.657, 0.152), 31: (0.715, 0.152), 32: (0.773, 0.152), 33: (0.83, 0.152), 34: (0.917, 0.059),
      35: (0.948, 0.059), 36: (0.917, 0.203), 37: (0.948, 0.203), 38: (0.668, 0.271), 39: (0.644, 0.327),
      40: (0.936, 0.271), 41: (0.961, 0.328), 42: (0.657, 0.699), 43: (0.932, 0.699), 44: (0.963, 0.699),
      45: (0.802, 0.746), 46: (0.728, 0.812), 47: (0.778, 0.812), 48: (0.827, 0.812), 49: (0.876, 0.812),
      50: (0.728, 0.871), 51: (0.777, 0.871), 52: (0.826, 0.871), 53: (0.876, 0.871), 54: (0.728, 0.929),
      55: (0.777, 0.929), 56: (0.826, 0.929), 57: (0.876, 0.929), 58: (0.658, 0.808), 59: (0.658, 0.912),
      60: (0.419, 0.149), 61: (0.444, 0.149), 62: (0.431, 0.57), 63: (0.431, 0.645), 64: (0.559, 0.149),
      65: (0.584, 0.149), 66: (0.57, 0.57), 67: (0.57, 0.645), 68: (0.487, 0.492), 69: (0.514, 0.492),
      70: (0.487, 0.534), 71: (0.514, 0.534), 72: (0.501, 0.576), 73: (0.5, 0.644), 74: (0, 0.089), 75: (0, 0.251),
      76: (0, 0.414), 77: (0, 0.576), 78: (0, 0.739), 79: (0, 0.901), 80: (1, 0.089), 81: (1, 0.251),
      82: (1, 0.414), 83: (1, 0.576), 84: (1, 0.739), 85: (1, 0.901), 87: (0.477, 0.243), 88: (0.477, 0.229),
      89: (0.477, 0.216), 90: (0.477, 0.202), 91: (0.477, 0.189), 92: (0.477, 0.175), 93: (0.477, 0.162),
      94: (0.477, 0.148), 95: (0.477, 0.135), 96: (0.523, 0.243), 97: (0.523, 0.229), 98: (0.523, 0.216),
      99: (0.523, 0.202), 100: (0.523, 0.189), 101: (0.523, 0.175), 102: (0.523, 0.162), 103: (0.523, 0.148),
      104: (0.523, 0.135)}
JOGS = ((0.198, 0.459), (0.802, 0.459))  # Jog wheel centers.
ASPECT = 1.55  # The body is 1.55 times wider than deep: scales x so rings come out round.


def layout(buttons):
    """led id -> (x, y): the button LEDs in the map, side lights and deck meters."""
    ids = {led_id for led_id, _, _, _ in buttons}
    return {led: spot for led, spot in XY.items() if led in ids or led >= 74}


def noise(*values):
    """Deterministic 0..99 per LED and time slot, so frames are repeatable."""
    h = 2166136261
    for value in values:
        h = ((h ^ (value & 0xffffffff)) * 16777619) & 0xffffffff
    return h % 100


def pixel(mode, x, y, t, led, reach=None):
    hue = lambda v: RAINBOW[int(v) % 8]
    # Moving shapes follow Matrix rain: a white or bright head, a bright trail, then a dim one, in one color at a time.
    if mode == 1:  # Rainbow sweep: wide color bands roll left to right, the back of each band dimmed.
        band = x * 2.5 - t * 1.2
        return hue(band), band % 1 > 0.3
    if mode == 2:  # Shockwave: one ring per burst from the mixer, white front, its color changing each burst.
        behind = (t % 1.6) * 0.75 - math.hypot((x - 0.5) * ASPECT, y - 0.5)
        if not 0 <= behind < 0.35:
            return None
        return (WHITE, True) if behind < 0.06 else (hue(int(t / 1.6) * 3), behind < 0.18)
    if mode == 3:  # V comet: dives from both ends into the center along a V, white head, fading tail.
        behind = abs(x - 0.5) * 2 + y * 0.3 - (1.35 - (t % 1.8) * 0.9)
        if not 0 <= behind < 0.4:
            return None
        return (WHITE, True) if behind < 0.06 else (hue(int(t / 1.8) * 3 + 2), behind < 0.2)
    if mode == 4:  # Color bounce: a band bounces top to bottom, a new color each bounce, with white sparkles.
        if noise(led, int(t * 10)) < 3:
            return WHITE, True
        d = abs(y - abs(math.sin(t * 1.8)))
        return (hue(int(t * 1.8 / math.pi) * 3), d < 0.07) if d < 0.16 else None
    if mode == 5:  # Solid color sweep: off, dim, full; direction rotates every 4 seconds.
        axis = (x, y, 1 - x, 1 - y)[int(t / 4) % 4]
        phase = (t * 0.5 - axis * 0.5) % 1
        return None if phase < 0.33 else (hue(t / 4), phase > 0.66)
    if mode == 6:  # Galaxy vortex: two spiral arms turn around each jog, cyan on deck A, magenta on deck B.
        right = x >= 0.5
        dx, dy = (x - JOGS[right][0]) * ASPECT, y - JOGS[right][1]
        arm = (math.atan2(dy, dx) / math.pi * 2 + math.hypot(dx, dy) * 5 - t * 2) % 2
        if arm >= 0.7:
            return None
        return ((MAGENTA, PURPLE) if right else (CYAN, BLUE))[arm >= 0.25], arm < 0.25
    if mode == 7:  # Matrix rain: columns falling at their own speed.
        column = int(x * 20)
        gap = (t * (0.4 + noise(column) / 200) + noise(column, 7) / 100) % 1.3 - y
        return (GREEN if gap > 0.06 else WHITE, gap < 0.15) if 0 <= gap < 0.35 else None
    if mode == 8:  # Heartbeat: lub-dub rings from both jogs, a strong beat then a softer one, then rest.
        beat = t % 1.2
        if beat < 0.3:
            size, strong = beat * 2.2, True
        elif 0.35 <= beat < 0.65:
            size, strong = (beat - 0.35) * 1.8, False
        else:
            return None
        d = min(math.hypot((x - cx) * ASPECT, y - cy) for cx, cy in JOGS)
        return (RED, strong) if abs(d - size) < 0.07 else (RED, False) if strong and d < size else None
    if mode == 9:  # Pendulum scanner: white beam with colored halo.
        d = abs(x - (0.5 + 0.5 * math.sin(t * 1.5)))
        return (WHITE, True) if d < 0.05 else (hue(t / 3), d < 0.1) if d < 0.18 else None
    if mode == 10:  # Aurora: curtains hang from the back, a shimmering green fringe, cyan then purple above.
        depth = 0.45 + 0.2 * math.sin(x * 5 + t * 0.8) + 0.08 * math.sin(x * 11 - t * 1.3) - y
        if depth < 0:
            return None
        if depth < 0.1:
            return GREEN, math.sin(x * 17 - t * 2.5) > -0.5
        return (CYAN, False) if depth < 0.25 else (PURPLE, False)
    if mode == 11:  # Fire and embers rising from the bottom.
        heat = y + noise(led, int(t * 8)) / 250 - 0.35
        if heat < 0:
            return (ORANGE, False) if noise(led, int(t * 5), 3) < 4 else None
        return (YELLOW if heat > 0.5 else ORANGE if heat > 0.25 else RED), heat > 0.15
    if mode == 12:  # Kaleidoscope: four mirrored quarters, wide bands folding toward the center.
        u, v = abs(x - 0.5) * ASPECT, abs(y - 0.5)
        band = (u + v) * 3 + math.sin(u * 6 - v * 5 + t) * 0.8 + t * 0.8
        return (hue(band), band % 1 < 0.6) if band % 1 < 0.85 else None
    if mode == 13:  # Ocean tide: the water rises and falls over the deck, waves on top with white foam.
        d = y - (0.5 + 0.18 * math.sin(t * 0.45) + 0.09 * math.sin(x * 7 - t * 1.8))
        if abs(d) < 0.05:
            return WHITE, True
        return ((CYAN, True) if d < 0.15 else (BLUE, d < 0.35)) if d > 0 else None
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
        behind = (t % 6) * 0.5 - math.hypot((x - cx) * ASPECT, y - cy)
        if 0 <= behind < 0.3:
            return (WHITE, True) if behind < 0.06 else (hue(int(t / 6) * 3 + 1), behind < 0.18)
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
        if 74 <= led < 86:  # Both ends together, back to front and back: eased, about 7 s per round trip.
            d = abs((led - 74) % 6 / 5 - (0.5 - 0.5 * math.cos(t * 0.9)))
            if d < 0.12:
                return WHITE if d < 0.05 else calm[int(t / 7) % 4], True
            return calm[int(t / 7 + 1) % 4], d < 0.3  # Trail bright near the head, dim glow elsewhere.
        if led >= 87:  # Meters breathe slowly.
            return (WHITE, False) if (led - 87) % 9 < 2 + 1.5 * math.sin(t * 0.7) else None
        return calm[int(x * 3 + t / 5) % 4], False
    if mode == 19:  # K2000: a red scanner runs along the side lights and back, its trail fading behind.
        if 74 <= led < 86:  # The 12 side lights as one strip: down the left end, then up the right end.
            i = (led - 74) % 6
            slot = i if led < 80 else 11 - i
        elif 20 <= led < 30 or 50 <= led < 60:  # Pads, CUE and PLAY echo it, column by column.
            right, k = divmod(led - 20, 30)
            column = k % 4 if k < 8 else -1
            slot = 11 - 1.75 * column if right else 1.75 * column
        else:
            return None
        phase = t / 1.8 % 2  # 1.8 s per sweep.
        head = 11 * (0.5 - 0.5 * math.cos(math.pi * (phase if phase < 1 else 2 - phase)))
        behind = (head - slot) if phase < 1 else (slot - head)  # Distance behind the head, in its wake.
        if abs(slot - head) < 0.6:
            return RED, True
        return (RED, False) if 0 < behind < 3.5 else None
    if mode == 20:  # Red scanner: a laser line sweeps the whole deck, white-hot core, red trail, each end flaring.
        if led >= 87:  # Meters only show blue and orange: kept dark.
            return None
        phase = t / 2.4 % 2
        head = 1.04 * (phase if phase < 1 else 2 - phase) - 0.02  # Linear, turning just past each end: no stall.
        if 74 <= led < 86:  # An end flares white then red when the beam hits it, then cools down.
            since = (t - (2.4 if led >= 80 else 0)) % 4.8
            return (WHITE, True) if since < 0.08 else (RED, since < 0.35) if since < 0.9 else None
        if abs(x - head) < 0.012:
            return WHITE, True
        behind = (head - x) if phase < 1 else (x - head)
        return (RED, behind < 0.07) if -0.03 < behind < 0.3 else None
    if mode == 21:  # Main stage: a 124 BPM club groove in blue and white, 8-bar phrases ending in a build and a drop.
        b = t * 124 / 60
        beat, f = int(b), b % 1
        step = beat % 32  # 8 bars of 4 beats.
        if step >= 24:  # Build: light fills in from both ends, meters climb, 16th-note strobe on the last bar.
            p = (step - 24 + f) / 8
            if led >= 87:
                return (WHITE, True) if (led - 87) % 9 < 2 + 7 * p else None
            if step >= 28 and b * 4 % 1 >= 0.5:
                return None
            return (CYAN, True) if abs(x - 0.5) * 2 >= 1 - p else None
        if step == 0:  # Drop: everything white, fading over the beat.
            return WHITE, f < 0.5
        if led >= 87:  # Meters jump with the kick and fall back, a little differently per side.
            return (WHITE, True) if (led - 87) % 9 < 9 * (1 - f) ** 2 * (0.75 + noise(beat, int(led >= 96)) / 400) else None
        if 74 <= led < 86:  # Side lights pump on the kick.
            return BLUE, f < 0.3
        if 20 <= led < 30 or 50 <= led < 60:
            k = (led - 20) % 30
            if k < 8:  # Pads: a white chase steps through the four columns, one per beat.
                return (WHITE, f < 0.6) if k % 4 == beat % 4 else (BLUE, False)
            return (GREEN, f < 0.5) if k == 9 and beat % 4 == 0 else None  # PLAY marks the downbeat.
        if led < 4 or 30 <= led < 34:  # Top FX rings: hi-hats on the off-beats.
            return (CYAN, True) if 0.5 <= f < 0.7 else None
        return (BLUE, False) if 60 <= led < 74 else None  # Mixer: a calm blue base.
    if mode == 22:  # Jog ripple (cslacks, issue 18): a disc swells from each jog, cyan on A, magenta on B.
        if reach is None:  # Not driven by the jogs: both swell out and back by themselves.
            cycle = t * 0.45 % 2.2
            reach = (min(cycle, 2.2 - cycle) * 1.82,) * 2
        lit = []
        for deck, color in ((0, CYAN), (1, MAGENTA)):
            inside = reach[deck] - math.hypot((x - JOGS[deck][0]) * ASPECT, y - JOGS[deck][1]) * 0.9
            if inside > 0:
                lit.append((color, inside > 0.8))  # Bright core, dim rim.
        if len(lit) == 2:  # Where they overlap, each LED twinkles between the two.
            return lit[math.sin(t * 9 + led * 1.7) < 0]
        return lit[0] if lit else None
    if mode == 23:  # Quantum collider (cslacks, issue 18): cyan and magenta beams race to the mixer, then a white shockwave.
        cycle = t * 0.85 % 2.0
        if cycle < 0.72:  # Beams accelerate in from both ends.
            p = cycle / 0.72
            gap = abs(abs(x - 0.5) - 0.48 * (1 - p * p))
            return ((CYAN if x < 0.5 else MAGENTA), gap < 0.06) if gap < 0.16 else None
        dx, dy = (x - 0.5) * ASPECT, y - 0.5
        gap = abs(math.hypot(dx, dy) - (cycle - 0.72) / 1.28 * 1.18)
        if gap < 0.10:
            return WHITE, True
        if gap < 0.25:  # Behind the white front, the ring splits into cyan and magenta sectors.
            return (CYAN if math.sin(math.atan2(dy, dx) * 4 + t * 8) >= 0 else MAGENTA), gap < 0.17
        return None
    return None


def mode_at(mode, t):
    return mode or 1 + int(t / SHUFFLE_SECONDS) % len(MODES)


def frame(mode, t, spots, reach=None):
    """led id -> (color enum, bright) or None. Mode 0 = shuffle every 8 seconds.
    reach: how far each jog has pushed Jog ripple, None to let it swell by itself."""
    mode = mode_at(mode, t)
    return {led: pixel(mode, x, y, t, led, reach) for led, (x, y) in spots.items()}
