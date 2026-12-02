/* Browser port of tools/mx2_light_show.py, used for the live preview in Options.
   Keep it in step with the Python file: tools/test_light_show_port.py compares both frame by frame. */
'use strict';
const LightShow = (() => {
  const MODES = ['Rainbow sweep', 'Shockwave', 'V comet', 'Color bounce', 'Solid color sweep', 'Galaxy vortex',
    'Matrix rain', 'Heartbeat', 'Pendulum scanner', 'Aurora', 'Fire and embers', 'Kaleidoscope',
    'Ocean tide', 'Strobe chase', 'Spectrum', 'Starfield', 'Plasma prism', 'Standby woosh', 'Red scanner'];
  const BLURBS = ['A new mode every 8 seconds, all 19 in turn.',
    'The full rainbow rolls from left to right.',
    'Colored rings burst out from the middle of the mixer.',
    'A comet dives in a V from both sides into the center.',
    'A color band bounces up and down, with white sparkles.',
    'One color wipes across, turning direction every 4 seconds.',
    'Two spiral arms spin around each jog wheel.',
    'Green code rains down in columns, with white heads.',
    'A red double pulse rings out from both jogs.',
    'A white beam swings across, wrapped in a colored halo.',
    'Northern-light curtains wave across the top.',
    'Flames rise from the pads while embers flicker above.',
    'Four mirrored quarters fold colors toward the center.',
    'Blue waves roll in with white foam on the crests.',
    'A club strobe hops from deck A to the mixer to deck B.',
    'Bouncing EQ bars, green at the bottom to red on top.',
    'White stars twinkle, with a supernova every 6 seconds.',
    'Drifting plasma, a white comet and spinning side lights.',
    'Calm dim colors, and a slow wave gliding along the side lights.',
    'A red bar sweeps the side lights and pads, its trail fading behind.'];
  const SHUFFLE_SECONDS = 8;
  const RAINBOW = [1, 3, 5, 7, 9, 11, 14, 15];
  const [RED, ORANGE, YELLOW, GREEN, CYAN, BLUE, PURPLE, MAGENTA, WHITE] = [1, 3, 5, 7, 9, 11, 14, 15, 18];
  const RGB = {1: '#ff2b3a', 3: '#ff8a1f', 5: '#ffe04a', 7: '#2dff74', 9: '#2fe6ff', 11: '#2f6bff', 14: '#a24dff', 15: '#ff3fd2', 18: '#ffffff'};

  // LED ids 0-73 (evidence/native-protocol-map.json) and their photo boxes [x, y, w, h] on mx2.png (controls.json).
  const LEDS = ['left.fx.buttons.1', 'left.fx.buttons.2', 'left.fx.buttons.3', 'left.fx.buttons.4', 'left.browse.favorite',
    'left.browse.add_to_list', 'left.browse.preview', 'left.browse.view', 'left.flux', 'left.reverse', 'left.mode.turntable',
    'left.mode.jogwheel', 'left.shift', 'left.sync', 'left.master', 'left.key_lock', 'left.hotcues', 'left.stems',
    'left.pattern', 'left.flux_loop', 'left.pads.1', 'left.pads.2', 'left.pads.3', 'left.pads.4', 'left.pads.5',
    'left.pads.6', 'left.pads.7', 'left.pads.8', 'left.cue', 'left.play', 'right.fx.buttons.1', 'right.fx.buttons.2',
    'right.fx.buttons.3', 'right.fx.buttons.4', 'right.browse.favorite', 'right.browse.add_to_list', 'right.browse.preview',
    'right.browse.view', 'right.flux', 'right.reverse', 'right.mode.turntable', 'right.mode.jogwheel', 'right.shift',
    'right.sync', 'right.master', 'right.key_lock', 'right.hotcues', 'right.stems', 'right.pattern', 'right.flux_loop',
    'right.pads.1', 'right.pads.2', 'right.pads.3', 'right.pads.4', 'right.pads.5', 'right.pads.6', 'right.pads.7',
    'right.pads.8', 'right.cue', 'right.play', 'mixer.channels.1.deck_fx_assign.1', 'mixer.channels.1.deck_fx_assign.2',
    'mixer.channels.1.channel_fx.on', 'mixer.channels.1.cue', 'mixer.channels.2.deck_fx_assign.1',
    'mixer.channels.2.deck_fx_assign.2', 'mixer.channels.2.channel_fx.on', 'mixer.channels.2.cue', 'mixer.channel_fx.fx1',
    'mixer.channel_fx.fx2', 'mixer.channel_fx.fx3', 'mixer.channel_fx.fx4', 'mixer.channel_fx.filter', 'mixer.mic'];
  const PHOTO = [[222,150,36,36],[276,150,36,36],[330,150,36,36],[384,150,36,36],[465,94,24,20],[494,94,24,20],[465,181,24,20],[494,181,24,20],[232,223,32,32],[210,256,32,32],[480,222,32,32],[507,256,32,32],[222,480,35,20],[478,480,35,20],[508,480,35,20],[356,509,35,20],[288,549,35,20],[334,549,35,20],[381,549,35,20],[428,549,35,20],[288,584,38,25],[334,584,38,25],[381,584,38,25],[428,584,38,25],[288,618,38,25],[334,618,38,25],[381,618,38,25],[428,618,38,25],[222,546,44,44],[222,608,44,44],[786,150,36,36],[840,150,36,36],[894,150,36,36],[948,150,36,36],[1029,94,24,20],[1058,94,24,20],[1029,181,24,20],[1058,181,24,20],[796,223,32,32],[774,256,32,32],[1044,222,32,32],[1071,256,32,32],[786,480,35,20],[1042,480,35,20],[1072,480,35,20],[920,509,35,20],[852,549,35,20],[898,549,35,20],[945,549,35,20],[992,549,35,20],[852,584,38,25],[898,584,38,25],[945,584,38,25],[992,584,38,25],[852,618,38,25],[898,618,38,25],[945,618,38,25],[992,618,38,25],[786,546,44,44],[786,608,44,44],[563,149,21,19],[587,149,21,19],[575,400,36,36],[575,448,36,20],[692,149,21,19],[716,149,21,19],[704,400,36,36],[704,448,36,20],[627,355,22,19],[652,355,22,19],[627,380,22,19],[652,380,22,19],[639,405,43,18],[639,448,34,34]];
  for (let deck = 0; deck < 2; deck++) {
    for (let i = 0; i < 6; i++) {  // Side lights (74-85): strips along the left and right edges, back to front.
      PHOTO[74 + deck * 6 + i] = [deck ? 1104 : 174, 112 + 98 * i, 7, 80];
    }
    for (let s = 0; s < 9; s++) PHOTO[87 + deck * 9 + s] = [deck ? 671 : 607, 300 - 20 * s, 9, 12];  // Meters, bottom up.
  }

  const DECK = {'browse.favorite': [0.08, 0.15], 'browse.add_to_list': [0.14, 0.15], 'browse.preview': [0.20, 0.15],
    'browse.view': [0.26, 0.15], 'flux': [0.05, 0.30], 'reverse': [0.05, 0.36], 'mode.turntable': [0.05, 0.45],
    'mode.jogwheel': [0.05, 0.50], 'sync': [0.36, 0.25], 'master': [0.36, 0.31], 'key_lock': [0.36, 0.37],
    'shift': [0.05, 0.72], 'hotcues': [0.10, 0.74], 'stems': [0.17, 0.74], 'pattern': [0.24, 0.74],
    'flux_loop': [0.31, 0.74], 'cue': [0.03, 0.85], 'play': [0.03, 0.93]};
  const MIXER = {'deck_fx_assign.1': 0.10, 'deck_fx_assign.2': 0.15, 'channel_fx.on': 0.55, 'cue': 0.70};
  const mod = (a, b) => ((a % b) + b) % b;  // Python's %.
  const int = Math.trunc;                    // Python's int().

  function position(name) {
    const [side, ...parts] = name.split('.');
    const rest = parts.join('.');
    if (side === 'left' || side === 'right') {
      let x, y;
      if (rest.startsWith('pads.')) {
        const pad = Number(rest.slice(5)) - 1;
        [x, y] = [0.10 + 0.07 * (pad % 4), 0.82 + 0.08 * Math.floor(pad / 4)];
      } else if (rest.startsWith('fx.buttons.')) {
        [x, y] = [0.08 + 0.06 * (Number(rest.slice(11)) - 1), 0.05];
      } else {
        [x, y] = DECK[rest] || [0.2, 0.5];
      }
      return side === 'left' ? [x, y] : [1 - x, y];
    }
    if (rest.startsWith('channels.')) {
      const [channel, ...control] = rest.slice(9).split('.');
      return [channel === '1' ? 0.43 : 0.57, MIXER[control.join('.')] ?? 0.5];
    }
    if (rest.startsWith('channel_fx.')) return [0.42 + 0.04 * ['fx1', 'fx2', 'fx3', 'fx4', 'filter'].indexOf(rest.slice(11)), 0.45];
    return [0.5, 0.05];  // mic
  }

  const SPOTS = {};
  LEDS.forEach((name, led) => { SPOTS[led] = position(name); });
  for (let deck = 0; deck < 2; deck++) {
    for (let i = 0; i < 6; i++) { const x = 0.10 + 0.04 * i; SPOTS[74 + deck * 6 + i] = [deck === 0 ? x : 1 - x, 0.62]; }
    for (let s = 0; s < 9; s++) SPOTS[87 + deck * 9 + s] = [deck === 0 ? 0.47 : 0.53, 0.80 - 0.06 * s];
  }

  function noise(...values) {
    let h = 2166136261;
    for (const value of values) h = Math.imul(h ^ (value | 0), 16777619) >>> 0;
    return h % 100;
  }

  function pixel(mode, x, y, t, led) {
    const hue = v => RAINBOW[mod(int(v), 8)];
    const hypot = Math.hypot, sin = Math.sin, cos = Math.cos, abs = Math.abs;
    if (mode === 1) return [hue(x * 8 - t * 3), true];
    if (mode === 2) {
      const wave = hypot(x - 0.5, y - 0.5) * 6 - t * 2;
      return mod(wave, 1) < 0.6 ? [hue(wave), mod(wave, 1) < 0.35] : null;
    }
    if (mode === 3) {
      const gap = mod(t * 0.7, 1.2) - (abs(x - 0.5) * 2 + y * 0.3);
      return gap >= 0 && gap < 0.3 ? [hue(t / 2), gap < 0.08] : null;
    }
    if (mode === 4) {
      if (noise(led, int(t * 10)) < 3) return [WHITE, true];
      return abs(y - abs(sin(t * 1.8))) < 0.15 ? [hue(t), true] : null;
    }
    if (mode === 5) {
      const axis = [x, y, 1 - x, 1 - y][mod(int(t / 4), 4)];
      const phase = mod(t * 0.5 - axis * 0.5, 1);
      return phase < 0.33 ? null : [hue(t / 4), phase > 0.66];
    }
    if (mode === 6) {
      const cx = x < 0.5 ? 0.2 : 0.8;
      const angle = Math.atan2(y - 0.5, x - cx) / Math.PI * 2 + hypot(x - cx, y - 0.5) * 6 - t * 2;
      return mod(angle, 2) < 0.8 ? [hue(angle * 2), true] : null;
    }
    if (mode === 7) {
      const column = int(x * 20);
      const gap = mod(t * (0.4 + noise(column) / 200) + noise(column, 7) / 100, 1.3) - y;
      return gap >= 0 && gap < 0.35 ? [gap > 0.06 ? GREEN : WHITE, gap < 0.15] : null;
    }
    if (mode === 8) {
      const beat = mod(t, 1.2);
      if (beat >= 0.6) return null;
      const size = mod(beat, 0.3) * 2;
      const d = Math.min(hypot(x - 0.2, y - 0.5), hypot(x - 0.8, y - 0.5));
      return abs(d - size) < 0.08 ? [RED, true] : d < size ? [RED, false] : null;
    }
    if (mode === 9) {
      const d = abs(x - (0.5 + 0.5 * sin(t * 1.5)));
      return d < 0.05 ? [WHITE, true] : d < 0.18 ? [hue(t / 3), d < 0.1] : null;
    }
    if (mode === 10) {
      const edge = 0.35 + 0.25 * sin(x * 7 + t) + 0.1 * sin(x * 13 - t * 1.7);
      return y < edge ? [[GREEN, CYAN, PURPLE, MAGENTA][mod(int(x * 4 + t / 3), 4)], y < edge - 0.15] : null;
    }
    if (mode === 11) {
      const heat = y + noise(led, int(t * 8)) / 250 - 0.35;
      if (heat < 0) return noise(led, int(t * 5), 3) < 4 ? [ORANGE, false] : null;
      return [heat > 0.5 ? YELLOW : heat > 0.25 ? ORANGE : RED, heat > 0.15];
    }
    if (mode === 12) {
      const u = abs(x - 0.5), v = abs(y - 0.5);
      const band = (u + v) * 8 + sin(u * 9 - v * 7 + t) * 2 - t;
      return mod(band, 2) < 1.5 ? [hue(band), mod(band, 2) < 1] : null;
    }
    if (mode === 13) {
      const crest = 0.55 + 0.18 * sin(x * 8 - t * 1.6);
      if (abs(y - crest) < 0.05) return [WHITE, true];
      return y > crest ? [y > crest + 0.2 ? BLUE : CYAN, y > crest + 0.1] : null;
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
      if (abs(hypot(x - cx, y - cy) - mod(t, 6) * 0.4) < 0.05) return [hue(t / 2), true];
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
        const head = 0.5 - 0.5 * cos(t * 0.9);
        const d = abs(x - (0.08 + head * 0.84));
        if (d < 0.05) return [d < 0.02 ? WHITE : calm[mod(int(t / 7), 4)], true];
        return [calm[mod(int(t / 7 + 1), 4)], d < 0.1];
      }
      if (led >= 87) return mod(led - 87, 9) < 2 + 1.5 * sin(t * 0.7) ? [WHITE, false] : null;
      return [calm[mod(int(x * 3 + t / 5), 4)], false];
    }
    if (mode === 19) {
      if (!((led >= 74 && led < 86) || y > 0.8)) return null;
      const slot = x < 0.5 ? (x - 0.10) / 0.04 : 6 + (x - 0.70) / 0.04;
      const phase = mod(t / 1.8, 2);
      const head = 11 * (0.5 - 0.5 * cos(Math.PI * (phase < 1 ? phase : 2 - phase)));
      const behind = phase < 1 ? head - slot : slot - head;
      if (abs(slot - head) < 0.6) return [RED, true];
      return behind > 0 && behind < 3.5 ? [RED, false] : null;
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
  function draw(canvas, mode, t, photo) {
    const ctx = canvas.getContext('2d');
    const w = canvas.width, h = canvas.height;
    ctx.globalCompositeOperation = 'source-over';
    ctx.globalAlpha = 1;
    ctx.shadowBlur = 0;
    ctx.clearRect(0, 0, w, h);
    const sx = w / 1280, sy = h / 720;
    if (photo?.complete && photo.naturalWidth) {
      ctx.drawImage(photo, 0, 0, w, h);
      ctx.fillStyle = 'rgba(4,5,9,.62)';
      ctx.fillRect(0, 0, w, h);
    }
    ctx.globalCompositeOperation = 'lighter';
    const lit = frame(mode, t);
    for (const led in lit) {
      const px = lit[led];
      if (!px) continue;
      const color = RGB[px[0]] || '#fff', bright = px[1];
      ctx.shadowColor = color;
      ctx.fillStyle = color;
      ctx.globalAlpha = bright ? 0.95 : 0.38;
      if (photo) {
        const [x, y, bw, bh] = PHOTO[led];
        const glow = led >= 74 && led < 86;
        ctx.shadowBlur = (glow ? (bright ? 46 : 24) : bright ? 22 : 8) * sx;
        ctx.beginPath();
        ctx.roundRect((x - bw / 2) * sx, (y - bh / 2) * sy, bw * sx, bh * sy, Math.min(bw, bh) * sx / 3);
        ctx.fill();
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

  return {MODES, BLURBS, SPOTS, frame, draw, name: mode => mode ? MODES[mode - 1] : 'Shuffle'};
})();
if (typeof module !== 'undefined') module.exports = LightShow;
