/* Browser port of tools/mx2_light_show.py, used for the live preview in Options.
   Keep it in step with the Python file: tools/test_light_show_port.py compares both frame by frame. */
'use strict';
const LightShow = (() => {
  const MODES = ['Rainbow sweep', 'Shockwave', 'V comet', 'Color bounce', 'Solid color sweep', 'Galaxy vortex',
    'Matrix rain', 'Heartbeat', 'Pendulum scanner', 'Aurora', 'Fire and embers', 'Kaleidoscope',
    'Ocean tide', 'Strobe chase', 'Spectrum', 'Starfield', 'Plasma prism', 'Standby woosh', 'K2000',
    'Red scanner', 'Main stage', 'Jog ripple', 'Quantum collider'];
  const BLURBS = ['A new mode every 8 seconds, all 23 in turn.',
    'The full rainbow rolls from left to right.',
    'A ring bursts out of the mixer, white at its front, a new color each time.',
    'A comet dives in a V from both sides into the center.',
    'A color band bounces back and forth, a new color each bounce, with white sparkles.',
    'One color wipes across, turning direction every 4 seconds.',
    'Spiral arms turn around each jog wheel, cyan on deck A and magenta on deck B.',
    'Green code rains down in columns, with white heads.',
    'A red lub-dub rings out from both jogs, a strong beat then a softer one.',
    'A white beam swings across, wrapped in a colored halo.',
    'Northern-light curtains hang from the back: a green fringe, cyan and purple above.',
    'Flames rise from the pads while embers flicker above.',
    'Four mirrored quarters fold colors toward the center.',
    'The tide rises and falls over the decks, with white foam on the waves.',
    'A club strobe hops from deck A to the mixer to deck B.',
    'Bouncing EQ bars, green at the bottom to red on top.',
    'White stars twinkle, with a supernova every 6 seconds.',
    'Drifting plasma, a white comet and spinning side lights.',
    'Calm dim colors, and a slow wave gliding along both ends.',
    'A K2000 red scanner runs down the side lights and back up, the pads following, its trail fading.',
    'A red laser line sweeps the whole deck with a white-hot core, each end flaring as it hits.',
    'A 124 BPM club groove in blue and white: pumping side lights, bouncing meters, a build and a drop every 8 bars.',
    'A cyan disc swells from the left jog and a magenta one from the right, twinkling where they meet. With interactive lights, turning a jog grows its disc.',
    'A cyan beam and a magenta beam race in from both ends and collide at the mixer in a white shockwave.'];
  const SHUFFLE_SECONDS = 8;
  const RAINBOW = [1, 3, 5, 7, 9, 11, 14, 15];
  const [RED, ORANGE, YELLOW, GREEN, CYAN, BLUE, PURPLE, MAGENTA, WHITE] = [1, 3, 5, 7, 9, 11, 14, 15, 18];
  // The MX2 color numbers are Native Instruments' LED palette: Red, Dark orange, Light orange, Warm yellow, Yellow,
  // Lime, Green, Mint, Cyan, Turquoise, Blue, Plum, Violet, Purple, Magenta, Fuchsia, then 18 White. RGB from
  // NI's own palette in Traktor Pro 4 (qml/Screens/Defines/Colors.qml, "palette1"); on the MX2, 2 shows orange
  // and 3 a lighter, yellower orange (checked 2026-12-02).
  const RGB = {1: '#ff130f', 2: '#ff3c14', 3: '#ff7800', 4: '#ffb900', 5: '#ffff00', 6: '#92ff00', 7: '#26ff26', 8: '#00d181',
    9: '#00b4e9', 10: '#0078ff', 11: '#0048ff', 12: '#8200ff', 13: '#a200c8', 14: '#f500c8', 15: '#ff0078', 16: '#f7073e', 18: '#ffffff'};

  // Lit area of each LED on mx2.png (1280x720 frame), measured on the photo: [x, y, w, h, shape].
  // Shapes: r = ring (FX, FLX, REV, TT, JOG, MIC), o = pad outline, c = round button, none = backlit button.
  const PHOTO = [[221.6,149.8,20,20,"r"],[275.6,150,20,20,"r"],[330,150,20,20,"r"],[383.6,150,20,20,"r"],[464.4,93.7,23,19.5],[493.3,93.7,23,19.5],[464.4,180.7,23,19.5],[493.3,180.7,23,19.5],[232.5,221.9,18,18,"r"],[209.3,255.5,18,18,"r"],[482.1,221.9,18,18,"r"],[505.9,256,18,18,"r"],[221.8,480,42,18.5],[478.7,480.3,22.7,19.4],[507.7,480.3,22.7,19.4],[357.3,508.3,40,19],[288.4,548,40.8,18.7],[334.4,548,40.8,18.7],[380.3,548,40.8,18.7],[426.3,548,40.8,18.7],[287.6,583.6,25.6,14.4,"o"],[334,583.6,25.6,14.4,"o"],[379.6,583.6,25.6,14.4,"o"],[426,583.6,25.6,14.4,"o"],[287.6,618.8,25.6,14.4,"o"],[334,618.8,25.6,14.4,"o"],[379.6,618.8,25.6,14.4,"o"],[426,618.8,25.6,14.4,"o"],[222.4,545.6,46,46,"c"],[222.4,608.7,46,46,"c"],[785.2,149.8,20,20,"r"],[839.2,150,20,20,"r"],[893.6,150,20,20,"r"],[947.2,150,20,20,"r"],[1028.0,93.7,23,19.5],[1056.9,93.7,23,19.5],[1028.0,180.7,23,19.5],[1056.9,180.7,23,19.5],[796.1,221.9,18,18,"r"],[772.9,255.5,18,18,"r"],[1045.7,221.9,18,18,"r"],[1069.5,256,18,18,"r"],[785.4,480,42,18.5],[1042.3,480.3,22.7,19.4],[1071.3,480.3,22.7,19.4],[920.9,508.3,40,19],[852.0,548,40.8,18.7],[898.0,548,40.8,18.7],[943.9,548,40.8,18.7],[989.9,548,40.8,18.7],[851.2,583.6,25.6,14.4,"o"],[897.6,583.6,25.6,14.4,"o"],[943.2,583.6,25.6,14.4,"o"],[989.6,583.6,25.6,14.4,"o"],[851.2,618.8,25.6,14.4,"o"],[897.6,618.8,25.6,14.4,"o"],[943.2,618.8,25.6,14.4,"o"],[989.6,618.8,25.6,14.4,"o"],[786.0,545.6,46,46,"c"],[786.0,608.7,46,46,"c"],[563.6,148,23,19.5],[586.4,148,23,19.5],[574,402.4,20,20,"r"],[574,447.4,44,19],[694,148,23,19.5],[716.8,148,23,19.5],[704,402.4,20,20,"r"],[704.4,447.4,44,19],[626.8,355.4,19,19],[652.2,355.4,19,19],[626.8,380.4,19,19],[652.2,380.4,19,19],[639.4,405.6,44,19],[638.8,446.8,18.4,18.4,"r"]];
  for (let deck = 0; deck < 2; deck++) {
    for (let i = 0; i < 6; i++) {  // Side lights (74-85): strips along the left and right edges, back to front.
      PHOTO[74 + deck * 6 + i] = [deck ? 1104 : 174, 112 + 98 * i, 7, 80];
    }
    // Channel meters, bottom up: 9 round LEDs each beside MAIN, centers measured on mx2.png.
    for (let s = 0; s < 9; s++) PHOTO[87 + deck * 9 + s] = [deck ? 660 : 617.7, 204.8 - 8.12 * s, 6.5, 6.5];
  }

  const mod = (a, b) => ((a % b) + b) % b;  // Python's %.
  const int = Math.trunc;                    // Python's int().

  // Where each LED sits, 0..1 across the controller body (x 172-1105.6, y 58.4-661.6 of the 1280x720 photo frame).
  // Side lights sit on the left and right ends. Must equal XY in mx2_light_show.py (test_light_show_port).
  const SPOTS = {};
  const r3 = v => Math.round(v * 1000) / 1000;
  PHOTO.forEach(([x, y], led) => { SPOTS[led] = [r3((x - 172) / 933.6), r3((y - 58.4) / 603.2)]; });
  for (let deck = 0; deck < 2; deck++) for (let i = 0; i < 6; i++) SPOTS[74 + deck * 6 + i][0] = deck;
  const JOGS = [[0.198, 0.459], [0.802, 0.459]];  // Jog wheel centers.
  const ASPECT = 1.55;  // The body is 1.55 times wider than deep: scales x so rings come out round.

  function noise(...values) {
    let h = 2166136261;
    for (const value of values) h = Math.imul(h ^ (value | 0), 16777619) >>> 0;
    return h % 100;
  }

  function pixel(mode, x, y, t, led) {
    const hue = v => RAINBOW[mod(int(v), 8)];
    const hypot = Math.hypot, sin = Math.sin, cos = Math.cos, abs = Math.abs;
    if (mode === 1) {
      const band = x * 2.5 - t * 1.2;
      return [hue(band), mod(band, 1) > 0.3];
    }
    if (mode === 2) {
      const behind = mod(t, 1.6) * 0.75 - hypot((x - 0.5) * ASPECT, y - 0.5);
      if (!(behind >= 0 && behind < 0.35)) return null;
      return behind < 0.06 ? [WHITE, true] : [hue(int(t / 1.6) * 3), behind < 0.18];
    }
    if (mode === 3) {
      const behind = abs(x - 0.5) * 2 + y * 0.3 - (1.35 - mod(t, 1.8) * 0.9);
      if (!(behind >= 0 && behind < 0.4)) return null;
      return behind < 0.06 ? [WHITE, true] : [hue(int(t / 1.8) * 3 + 2), behind < 0.2];
    }
    if (mode === 4) {
      if (noise(led, int(t * 10)) < 3) return [WHITE, true];
      const d = abs(y - abs(sin(t * 1.8)));
      return d < 0.16 ? [hue(int(t * 1.8 / Math.PI) * 3), d < 0.07] : null;
    }
    if (mode === 5) {
      const axis = [x, y, 1 - x, 1 - y][mod(int(t / 4), 4)];
      const phase = mod(t * 0.5 - axis * 0.5, 1);
      return phase < 0.33 ? null : [hue(t / 4), phase > 0.66];
    }
    if (mode === 6) {
      const right = x >= 0.5 ? 1 : 0;
      const dx = (x - JOGS[right][0]) * ASPECT, dy = y - JOGS[right][1];
      const arm = mod(Math.atan2(dy, dx) / Math.PI * 2 + hypot(dx, dy) * 5 - t * 2, 2);
      if (arm >= 0.7) return null;
      return [(right ? [MAGENTA, PURPLE] : [CYAN, BLUE])[arm >= 0.25 ? 1 : 0], arm < 0.25];
    }
    if (mode === 7) {
      const column = int(x * 20);
      const gap = mod(t * (0.4 + noise(column) / 200) + noise(column, 7) / 100, 1.3) - y;
      return gap >= 0 && gap < 0.35 ? [gap > 0.06 ? GREEN : WHITE, gap < 0.15] : null;
    }
    if (mode === 8) {
      const beat = mod(t, 1.2);
      let size, strong;
      if (beat < 0.3) [size, strong] = [beat * 2.2, true];
      else if (beat >= 0.35 && beat < 0.65) [size, strong] = [(beat - 0.35) * 1.8, false];
      else return null;
      const d = Math.min(...JOGS.map(([cx, cy]) => hypot((x - cx) * ASPECT, y - cy)));
      return abs(d - size) < 0.07 ? [RED, strong] : strong && d < size ? [RED, false] : null;
    }
    if (mode === 9) {
      const d = abs(x - (0.5 + 0.5 * sin(t * 1.5)));
      return d < 0.05 ? [WHITE, true] : d < 0.18 ? [hue(t / 3), d < 0.1] : null;
    }
    if (mode === 10) {
      const depth = 0.45 + 0.2 * sin(x * 5 + t * 0.8) + 0.08 * sin(x * 11 - t * 1.3) - y;
      if (depth < 0) return null;
      if (depth < 0.1) return [GREEN, sin(x * 17 - t * 2.5) > -0.5];
      return depth < 0.25 ? [CYAN, false] : [PURPLE, false];
    }
    if (mode === 11) {
      const heat = y + noise(led, int(t * 8)) / 250 - 0.35;
      if (heat < 0) return noise(led, int(t * 5), 3) < 4 ? [ORANGE, false] : null;
      return [heat > 0.5 ? YELLOW : heat > 0.25 ? ORANGE : RED, heat > 0.15];
    }
    if (mode === 12) {
      const u = abs(x - 0.5) * ASPECT, v = abs(y - 0.5);
      const band = (u + v) * 3 + sin(u * 6 - v * 5 + t) * 0.8 + t * 0.8;
      return mod(band, 1) < 0.85 ? [hue(band), mod(band, 1) < 0.6] : null;
    }
    if (mode === 13) {
      const d = y - (0.5 + 0.18 * sin(t * 0.45) + 0.09 * sin(x * 7 - t * 1.8));
      if (abs(d) < 0.05) return [WHITE, true];
      return d > 0 ? (d < 0.15 ? [CYAN, true] : [BLUE, d < 0.35]) : null;
    }
    if (mode === 14) {
      const step = int(t * 6);
      const zone = x < 0.4 ? 0 : x < 0.6 ? 1 : 2;
      return mod(step, 3) === zone && mod(int(t * 12), 2) === 0 ? [hue(Math.floor(step / 3) * 3), true] : null;
    }
    if (mode === 15) {
      const band = int(x * 12);
      const rise = 1 - y;
      const height = 0.25 + 0.7 * abs(sin(t * (1.3 + mod(band, 4) * 0.4) + band));
      return rise < height ? [rise < 0.4 ? GREEN : rise < 0.7 ? YELLOW : RED, true] : null;
    }
    if (mode === 16) {
      const cx = noise(int(t / 6)) / 100, cy = noise(int(t / 6), 1) / 100;
      const behind = mod(t, 6) * 0.5 - hypot((x - cx) * ASPECT, y - cy);
      if (behind >= 0 && behind < 0.3) return behind < 0.06 ? [WHITE, true] : [hue(int(t / 6) * 3 + 1), behind < 0.18];
      const twinkle = noise(led, int(t * 3));
      return twinkle < 12 ? [WHITE, twinkle < 4] : null;
    }
    if (mode === 17) {
      if (led >= 74 && led < 86) {
        const deck = Math.floor((led - 74) / 6), i = (led - 74) % 6;
        const spin = int(t * 10) * (deck ? 1 : -1);
        return mod(i + spin, 3) < 2 ? [hue(t * 2 + i + deck * 4), mod(i + spin, 3) === 0] : null;
      }
      const cx = x - 0.5 - 0.35 * sin(t / 5), cy = y - 0.5 - 0.35 * cos(t / 3);
      const v = sin(x * 9 + t) + sin((y * 9 + t) / 2) + sin((x * 6 + y * 6 + t) / 2) + sin(hypot(cx, cy) * 11 - t * 1.4);
      const hx = 0.5 + 0.47 * sin(t * 1.3), hy = 0.5 + 0.42 * sin(t * 1.9 + 1);
      const d = hypot(x - hx, (y - hy) * 0.7);
      if (d < 0.06) return [WHITE, true];
      if (d < 0.14) return [hue(v * 2 + t * 1.5 + 4), true];
      const shimmer = sin(v * 3 - t * 4);
      return shimmer > -0.6 ? [hue(v * 2 + t * 1.5), shimmer > 0] : null;
    }
    if (mode === 18) {
      const calm = [BLUE, CYAN, PURPLE, MAGENTA];
      if (led >= 74 && led < 86) {
        const d = abs(mod(led - 74, 6) / 5 - (0.5 - 0.5 * cos(t * 0.9)));
        if (d < 0.12) return [d < 0.05 ? WHITE : calm[mod(int(t / 7), 4)], true];
        return [calm[mod(int(t / 7 + 1), 4)], d < 0.3];
      }
      if (led >= 87) return mod(led - 87, 9) < 2 + 1.5 * sin(t * 0.7) ? [WHITE, false] : null;
      return [calm[mod(int(x * 3 + t / 5), 4)], false];
    }
    if (mode === 19) {
      let slot;
      if (led >= 74 && led < 86) {
        const i = (led - 74) % 6;
        slot = led < 80 ? i : 11 - i;
      } else if ((led >= 20 && led < 30) || (led >= 50 && led < 60)) {
        const right = led >= 50 ? 1 : 0, k = led - 20 - 30 * right;
        const column = k < 8 ? k % 4 : -1;
        slot = right ? 11 - 1.75 * column : 1.75 * column;
      } else return null;
      const phase = mod(t / 1.8, 2);
      const head = 11 * (0.5 - 0.5 * cos(Math.PI * (phase < 1 ? phase : 2 - phase)));
      const behind = phase < 1 ? head - slot : slot - head;
      if (abs(slot - head) < 0.6) return [RED, true];
      return behind > 0 && behind < 3.5 ? [RED, false] : null;
    }
    if (mode === 20) {
      if (led >= 87) return null;
      const phase = mod(t / 2.4, 2);
      const head = 1.04 * (phase < 1 ? phase : 2 - phase) - 0.02;
      if (led >= 74 && led < 86) {
        const since = mod(t - (led >= 80 ? 2.4 : 0), 4.8);
        return since < 0.08 ? [WHITE, true] : since < 0.9 ? [RED, since < 0.35] : null;
      }
      if (abs(x - head) < 0.012) return [WHITE, true];
      const behind = phase < 1 ? head - x : x - head;
      return behind > -0.03 && behind < 0.3 ? [RED, behind < 0.07] : null;
    }
    if (mode === 21) {
      const b = t * 124 / 60, beat = int(b), f = mod(b, 1), step = mod(beat, 32);
      if (step >= 24) {
        const p = (step - 24 + f) / 8;
        if (led >= 87) return mod(led - 87, 9) < 2 + 7 * p ? [WHITE, true] : null;
        if (step >= 28 && mod(b * 4, 1) >= 0.5) return null;
        return abs(x - 0.5) * 2 >= 1 - p ? [CYAN, true] : null;
      }
      if (step === 0) return [WHITE, f < 0.5];
      if (led >= 87) return mod(led - 87, 9) < 9 * (1 - f) ** 2 * (0.75 + noise(beat, led >= 96 ? 1 : 0) / 400) ? [WHITE, true] : null;
      if (led >= 74 && led < 86) return [BLUE, f < 0.3];
      if ((led >= 20 && led < 30) || (led >= 50 && led < 60)) {
        const k = mod(led - 20, 30);
        if (k < 8) return k % 4 === mod(beat, 4) ? [WHITE, f < 0.6] : [BLUE, false];
        return k === 9 && mod(beat, 4) === 0 ? [GREEN, f < 0.5] : null;
      }
      if (led < 4 || (led >= 30 && led < 34)) return 0.5 <= f && f < 0.7 ? [CYAN, true] : null;
      return led >= 60 && led < 74 ? [BLUE, false] : null;
    }
    if (mode === 22) {
      const cycle = mod(t * 0.45, 2.2), reach = Math.min(cycle, 2.2 - cycle) * 1.82;
      const lit = [[0, CYAN], [1, MAGENTA]].map(([deck, color]) => {
        const inside = reach - hypot((x - JOGS[deck][0]) * ASPECT, y - JOGS[deck][1]) * 0.9;
        return inside > 0 ? [color, inside > 0.8] : null;
      }).filter(Boolean);
      if (lit.length === 2) return lit[sin(t * 9 + led * 1.7) < 0 ? 1 : 0];
      return lit[0] || null;
    }
    if (mode === 23) {
      const cycle = mod(t * 0.85, 2.0);
      if (cycle < 0.72) {
        const p = cycle / 0.72, gap = abs(abs(x - 0.5) - 0.48 * (1 - p * p));
        return gap < 0.16 ? [x < 0.5 ? CYAN : MAGENTA, gap < 0.06] : null;
      }
      const dx = (x - 0.5) * ASPECT, dy = y - 0.5, gap = abs(hypot(dx, dy) - (cycle - 0.72) / 1.28 * 1.18);
      if (gap < 0.10) return [WHITE, true];
      if (gap < 0.25) return [sin(Math.atan2(dy, dx) * 4 + t * 8) >= 0 ? CYAN : MAGENTA, gap < 0.17];
      return null;
    }
    return null;
  }

  function frame(mode, t) {
    if (mode === 0) mode = 1 + mod(int(t / SHUFFLE_SECONDS), MODES.length);
    const out = {};
    for (const led in SPOTS) out[led] = pixel(mode, SPOTS[led][0], SPOTS[led][1], t, Number(led));
    return out;
  }

  /* Paints one frame. With a photo: glows on the real buttons of mx2.png; without: a dot map of the layout. */
  // mx2-glow.png: the printed label, ring or pad rim of every button as alpha (built by make_glow_mask.py).
  // A lit LED tints its own glyph, so PLAY lights the word PLAY and a pad lights its rim, as on the MX2.
  const GLOW = typeof Image === 'undefined' ? null : Object.assign(new Image(), {src: 'mx2-glow.png'});
  const glyphs = {};
  function glyph(led, color) {
    const key = led + color;
    if (!glyphs[key]) {
      const [x, y, w, h, shape] = PHOTO[led], m = shape ? 3 : 1, k = GLOW.naturalWidth / 1280;
      const c = document.createElement('canvas');
      c.width = Math.ceil((w + 2 * m) * k);
      c.height = Math.ceil((h + 2 * m) * k);
      const g = c.getContext('2d');
      g.drawImage(GLOW, (x - w / 2 - m) * k, (y - h / 2 - m) * k, c.width, c.height, 0, 0, c.width, c.height);
      g.globalCompositeOperation = 'source-in';
      g.fillStyle = color;
      g.fillRect(0, 0, c.width, c.height);
      glyphs[key] = {c, m};
    }
    return glyphs[key];
  }

  // The photo, darkened once per size: only the controller is dimmed, around it stays clear for the underglow.
  let dimmed = null;
  let photoShade;
  function dim(photo, w, h, shade) {
    if (!dimmed || dimmed.width !== w || dimmed.height !== h || photoShade !== shade) {
      photoShade = shade;
      dimmed = Object.assign(document.createElement('canvas'), {width: w, height: h});
      const g = dimmed.getContext('2d');
      g.drawImage(photo, 0, 0, w, h);
      g.globalCompositeOperation = 'source-atop';
      g.fillStyle = `rgba(4,5,9,${shade})`;
      g.fillRect(0, 0, w, h);
    }
    return dimmed;
  }

  // Side lights (74-85): 6 LEDs per end under the translucent plastic base. The plastic mixes them into one wash
  // that spills onto the table past the ends and, fainter, along the front and back edges.
  // Painted at 1/8 size and scaled up (which diffuses it more, like the plastic), before the photo: the opaque body hides the rest.
  const [L, T, R, B] = [172, 58.4, 1105.6, 661.6];  // Controller body on mx2.png (its alpha), 1280x720 frame.
  const tint = (px, a) => px ? (RGB[px[0]] || '#ffffff') + Math.round(255 * a * (px[1] ? 1 : 0.4) * (px[2] ?? 1)).toString(16).padStart(2, '0') : '#00000000';
  let base = null;
  function fade(g, horizontal, lo, hi, reachLo, reachHi = reachLo) {  // Keeps the glow inside [lo, hi], dying off past it.
    const size = horizontal ? 1280 : 720, m = horizontal ? g.createLinearGradient(0, 0, size, 0) : g.createLinearGradient(0, 0, 0, size);
    const curve = [[1, 0], [0.7, 0.06], [0.45, 0.2], [0.22, 0.48], [0, 0.9]];
    for (const [d, a] of curve) m.addColorStop(Math.max(0, lo - d * reachLo) / size, `rgba(0,0,0,${a})`);
    for (const [d, a] of curve.reverse()) m.addColorStop(Math.min(size, hi + d * reachHi) / size, `rgba(0,0,0,${a})`);
    g.fillStyle = m;
    g.fillRect(0, 0, 1280, 720);
  }
  function underglow(ctx, lit, w, h) {
    base ??= Object.assign(document.createElement('canvas'), {width: 160, height: 90});
    const g = base.getContext('2d');
    g.setTransform(0.125, 0, 0, 0.125, 0, 0);
    g.globalCompositeOperation = 'source-over';
    g.clearRect(0, 0, 1280, 720);
    g.globalCompositeOperation = 'lighter';
    for (const [first, x0, x1] of [[74, 0, L + 20], [80, R - 20, 1280]]) {
      const v = g.createLinearGradient(0, T, 0, B);  // The six colours blended back to front, as the plastic does.
      for (let i = 0; i < 6; i++) v.addColorStop((PHOTO[first + i][1] - T) / (B - T), tint(lit[first + i], 0.7));
      g.fillStyle = v;
      g.fillRect(x0, 0, x1 - x0, 720);
    }
    for (const [i, y0, y1, a] of [[0, 0, T + 10, 0.08], [5, B - 10, 720, 0.3]]) {  // Back (faint) and front: corner LEDs carry along.
      const hz = g.createLinearGradient(L, 0, R, 0);
      hz.addColorStop(0, tint(lit[74 + i], a));
      hz.addColorStop(0.3, tint(lit[74 + i], a / 5));
      hz.addColorStop(0.7, tint(lit[80 + i], a / 5));
      hz.addColorStop(1, tint(lit[80 + i], a));
      g.fillStyle = hz;
      g.fillRect(L, y0, R - L, y1 - y0);
    }
    g.globalCompositeOperation = 'destination-in';
    // Reach measured on a top-down video of the MX2 in the dark: a narrow band past each end (~5-7% of the width),
    // a little light round the front corners, almost none past the back.
    fade(g, true, L, R, 75);
    fade(g, false, T, B, 25, 45);
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(base, 0, 0, w, h);
  }

  const PEAK = [639.5, 140.3, 5.5, 5.5];  // Peak LED (86): the dot under MAIN between the meters, measured on mx2.png. LED colors page only.
  function draw(canvas, mode, t, photo) {
    paint(canvas, frame(mode, t), photo);
  }

  /* Paints a {led: [color, bright, fade?] or null} map, the light show's or the LED colors page's. */
  function paint(canvas, lit, photo, shade = 0.62) {
    const ctx = canvas.getContext('2d');
    const w = canvas.width, h = canvas.height;
    ctx.globalCompositeOperation = 'source-over';
    ctx.globalAlpha = 1;
    ctx.shadowBlur = 0;
    ctx.clearRect(0, 0, w, h);
    const sx = w / 1280, sy = h / 720;
    if (photo?.complete && photo.naturalWidth) {
      ctx.globalCompositeOperation = 'lighter';
      underglow(ctx, lit, w, h);
      ctx.globalCompositeOperation = 'source-over';
      ctx.drawImage(dim(photo, w, h, shade), 0, 0);
    }
    ctx.globalCompositeOperation = 'lighter';
    for (const led in lit) {
      const px = lit[led];
      if (!px) continue;
      // The channel meters have fixed colors on the MX2 (7 blue, top 2 orange): show them as the hardware does.
      const meter = led >= 87 ? (led - 87) % 9 : -1;
      const color = meter >= 7 ? RGB[3] : meter >= 0 ? RGB[11] : RGB[px[0]] || '#fff', bright = px[1];
      ctx.shadowColor = color;
      ctx.fillStyle = color;
      ctx.globalAlpha = (bright ? 0.95 : 0.38) * (px[2] ?? 1);  // px[2]: optional fade (LED colors page).
      if (photo) {
        if (led >= 74 && led < 86) continue;  // Side lights: drawn as underglow.
        const [x, y, bw, bh] = PHOTO[led] || PEAK;
        ctx.shadowBlur = (meter >= 0 || led == 86 ? (bright ? 9 : 4) : bright ? 22 : 8) * sx;
        let drawn = false;
        if (led < 74 && GLOW?.complete && GLOW.naturalWidth) {
          try {
            const {c, m} = glyph(led, color);
            ctx.shadowBlur = (bright ? 18 : 6) * sx;
            ctx.drawImage(c, (x - bw / 2 - m) * sx, (y - bh / 2 - m) * sy, (bw + 2 * m) * sx, (bh + 2 * m) * sy);
            if (bright) ctx.drawImage(c, (x - bw / 2 - m) * sx, (y - bh / 2 - m) * sy, (bw + 2 * m) * sx, (bh + 2 * m) * sy);
            drawn = true;
          } catch (error) {
            GLOW.src = '';  // The web view refused the mask: fall back to lit blocks for good.
          }
        }
        if (!drawn) {
          ctx.beginPath();
          ctx.roundRect((x - bw / 2) * sx, (y - bh / 2) * sy, bw * sx, bh * sy, Math.min(bw, bh) * sx / (meter >= 0 || led == 86 ? 2 : 4));
          ctx.fill();
        }
      } else {
        const side = led >= 74 && led < 86;  // Side lights drawn down the left and right edges.
        const [x, y] = side ? [led < 80 ? -0.03 : 1.03, 0.08 + 0.17 * ((led - 74) % 6)] : SPOTS[led];
        const r = Math.max(1.6, w / 95);
        ctx.shadowBlur = bright ? r * 3 : r;
        ctx.beginPath();
        ctx.arc((0.04 + x * 0.92) * w, (0.06 + y * 0.88) * h, r, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.globalAlpha = 1;
  }

  return {MODES, BLURBS, SPOTS, RGB, PHOTO, PEAK, GLOW, frame, draw, paint, name: mode => mode ? MODES[mode - 1] : 'Shuffle'};
})();
if (typeof module !== 'undefined') module.exports = LightShow;
