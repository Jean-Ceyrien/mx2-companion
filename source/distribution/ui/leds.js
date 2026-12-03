'use strict';

(function initLedCustomizer() {
  // Names and RGB of Native Instruments' LED palette (see light-show.js); the colors the bridge accepts.
  const LED_PALETTE = [[1, 'Red'], [2, 'Dark orange'], [3, 'Light orange'], [4, 'Warm yellow'], [5, 'Yellow'], [7, 'Green'],
    [9, 'Cyan'], [11, 'Blue'], [13, 'Violet'], [14, 'Purple'], [15, 'Magenta'], [18, 'White']]
    .map(([n, name]) => ({ enum: n, name, hex: LightShow.RGB[n] }));
  // Classic colors of each LED when lit (mx2_native.py, hot cue pads): blue, except STEMS purple, PATTERN and CUE
  // orange, FLUX LOOP and PLAY green. The peak LED (86) is left out: its color has not been checked on the MX2.
  const DEFAULT_COLOR = Array.from({ length: 86 }, (_, led) =>
    ({ 17: 14, 18: 3, 19: 7, 28: 3, 29: 7 })[led < 60 ? led % 30 : -1] || 11);

  const PALETTE_BY_ENUM = Object.fromEntries(LED_PALETTE.map(p => [p.enum, p]));

  const NAME_TO_LED_ID = {
    'left.fx.buttons.1': 0, 'left.fx.buttons.2': 1, 'left.fx.buttons.3': 2, 'left.fx.buttons.4': 3,
    'left.browse.favorite': 4, 'left.browse.add_to_list': 5, 'left.browse.preview': 6, 'left.browse.view': 7,
    'left.flux': 8, 'left.reverse': 9, 'left.mode.turntable': 10, 'left.mode.jogwheel': 11,
    'left.shift': 12, 'left.sync': 13, 'left.master': 14, 'left.key_lock': 15,
    'left.hotcues': 16, 'left.stems': 17, 'left.pattern': 18, 'left.flux_loop': 19,
    'left.pads.1': 20, 'left.pads.2': 21, 'left.pads.3': 22, 'left.pads.4': 23,
    'left.pads.5': 24, 'left.pads.6': 25, 'left.pads.7': 26, 'left.pads.8': 27,
    'left.cue': 28, 'left.play': 29,
    'right.fx.buttons.1': 30, 'right.fx.buttons.2': 31, 'right.fx.buttons.3': 32, 'right.fx.buttons.4': 33,
    'right.browse.favorite': 34, 'right.browse.add_to_list': 35, 'right.browse.preview': 36, 'right.browse.view': 37,
    'right.flux': 38, 'right.reverse': 39, 'right.mode.turntable': 40, 'right.mode.jogwheel': 41,
    'right.shift': 42, 'right.sync': 43, 'right.master': 44, 'right.key_lock': 45,
    'right.hotcues': 46, 'right.stems': 47, 'right.pattern': 48, 'right.flux_loop': 49,
    'right.pads.1': 50, 'right.pads.2': 51, 'right.pads.3': 52, 'right.pads.4': 53,
    'right.pads.5': 54, 'right.pads.6': 55, 'right.pads.7': 56, 'right.pads.8': 57,
    'right.cue': 58, 'right.play': 59,
    'mixer.channels.1.deck_fx_assign.1': 60, 'mixer.channels.1.deck_fx_assign.2': 61,
    'mixer.channels.1.channel_fx.on': 62, 'mixer.channels.1.cue': 63,
    'mixer.channels.2.deck_fx_assign.1': 64, 'mixer.channels.2.deck_fx_assign.2': 65,
    'mixer.channels.2.channel_fx.on': 66, 'mixer.channels.2.cue': 67,
    'mixer.channel_fx.fx1': 68, 'mixer.channel_fx.fx2': 69, 'mixer.channel_fx.fx3': 70,
    'mixer.channel_fx.fx4': 71, 'mixer.channel_fx.filter': 72, 'mixer.mic': 73,
  };

  const EXTRA_LEDS = [
    ...Array.from({ length: 6 }, (_, i) => ({
      ledId: 74 + i,
      id: `left.undercarriage.${i + 1}`,
      label: `Left side light ${i + 1}`,
      deck: 'A',
    })),
    ...Array.from({ length: 6 }, (_, i) => ({
      ledId: 80 + i,
      id: `right.undercarriage.${i + 1}`,
      label: `Right side light ${i + 1}`,
      deck: 'B',
    })),
  ];

  const BUILTIN_THEMES = {
    '__default__': { label: 'Default MX2 colors', overrides: {} },
    '__cyberpunk__': {
      label: 'Cyberpunk (Cyan / Magenta)',
      overrides: (() => {
        const o = {};
        for (let i = 0; i < 30; i++) o[String(i)] = { color: 9, mode: 'auto' };
        for (let i = 30; i < 60; i++) o[String(i)] = { color: 15, mode: 'auto' };
        for (let i = 60; i < 74; i++) o[String(i)] = { color: 14, mode: 'auto' };
        for (let i = 74; i < 80; i++) o[String(i)] = { color: 9, mode: 'auto' };
        for (let i = 80; i < 86; i++) o[String(i)] = { color: 15, mode: 'auto' };
        return o;
      })(),
    },
    '__stealth_red__': {
      label: 'Stealth Red',
      overrides: (() => {
        const o = {};
        for (let i = 0; i < 86; i++) o[String(i)] = { color: 1, mode: 'auto' };
        return o;
      })(),
    },
    '__ice_white__': {
      label: 'Ice White',
      overrides: (() => {
        const o = {};
        for (let i = 0; i < 86; i++) o[String(i)] = { color: 18, mode: 'auto' };
        return o;
      })(),
    },
    '__emerald_club__': {
      label: 'Emerald & Gold',
      overrides: (() => {
        const o = {};
        for (let i = 0; i < 60; i++) o[String(i)] = { color: 7, mode: 'auto' };
        for (let i = 60; i < 74; i++) o[String(i)] = { color: 4, mode: 'auto' };
        for (let i = 74; i < 86; i++) o[String(i)] = { color: 7, mode: 'auto' };
        return o;
      })(),
    },
  };

  let ledItems = [];
  let ledById = {};
  let overrides = {};
  let presets = Object.create(null);
  let selectedIds = new Set();
  let saveTimer = null;

  const boardEl = document.getElementById('leds-board');
  const swatchesEl = document.getElementById('leds-swatches');
  const clearEl = document.getElementById('leds-clear');
  const colorNameEl = document.getElementById('leds-color-name');
  const modeNoteEl = document.getElementById('leds-mode-note');
  const inspectorEl = document.querySelector('.leds-inspector');
  const selTitleEl = document.getElementById('leds-sel-title');
  const selSubEl = document.getElementById('leds-sel-sub');
  const countNoteEl = document.getElementById('leds-count-note');
  const themeSelectEl = document.getElementById('leds-theme-select');
  const presetNameEl = document.getElementById('leds-preset-name');
  const btnMirror = document.getElementById('leds-mirror');
  const btnResetOne = document.getElementById('leds-reset-one');
  const btnResetAll = document.getElementById('leds-reset-all');
  const btnSavePreset = document.getElementById('leds-save-preset');

  if (!boardEl || !swatchesEl) return;

  function pyApi() {
    return window.pywebview && window.pywebview.api;
  }

  function showMsg(msg) {
    const t = document.getElementById('toast');
    if (!t) return;
    t.textContent = msg;
    t.hidden = false;
    clearTimeout(t._ledTimer);
    t._ledTimer = setTimeout(() => { t.hidden = true; }, 4000);
  }

  function mirrorIdFor(ledId) {
    if (ledId >= 0 && ledId <= 29) return ledId + 30;
    if (ledId >= 30 && ledId <= 59) return ledId - 30;
    if (ledId >= 60 && ledId <= 63) return ledId + 4;
    if (ledId >= 64 && ledId <= 67) return ledId - 4;
    if (ledId >= 74 && ledId <= 79) return ledId + 6;
    if (ledId >= 80 && ledId <= 85) return ledId - 6;
    return null;
  }

  function persistConfig() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(async () => {
      try {
        if (pyApi() && pyApi().save_led_colors) {
          const result = await pyApi().save_led_colors({ overrides, presets });
          if (!result?.ok) showMsg(result?.message || 'Could not save LED colors.');
        } else {
          localStorage.setItem('mx2_led_colors', JSON.stringify({ overrides, presets }));
        }
      } catch (err) {
        showMsg('Could not save LED colors.');
      }
    }, 40);
  }

  async function loadConfig() {
    try {
      if (pyApi() && pyApi().get_led_colors) {
        const res = await pyApi().get_led_colors();
        if (res && res.ok) {
          overrides = res.overrides || {};
          presets = Object.assign(Object.create(null), res.presets);
        }
      } else {
        const raw = localStorage.getItem('mx2_led_colors');
        if (raw) {
          const parsed = JSON.parse(raw);
          overrides = parsed.overrides || {};
          presets = Object.assign(Object.create(null), parsed.presets);
        }
      }
    } catch (err) {
      // keep defaults
    }
    rebuildThemeDropdown();
    refreshAllSpots();
    refreshInspector();
  }

  function rebuildThemeDropdown() {
    const prev = themeSelectEl.value;
    themeSelectEl.innerHTML = '<option value="">Apply a theme…</option>';
    const g1 = document.createElement('optgroup');
    g1.label = 'Built-in Themes';
    for (const [key, item] of Object.entries(BUILTIN_THEMES)) {
      const opt = document.createElement('option');
      opt.value = key;
      opt.textContent = item.label;
      g1.appendChild(opt);
    }
    themeSelectEl.appendChild(g1);
    const presetNames = Object.keys(presets).sort();
    if (presetNames.length) {
      const g2 = document.createElement('optgroup');
      g2.label = 'Saved Presets';
      for (const name of presetNames) {
        const opt = document.createElement('option');
        opt.value = 'preset:' + name;
        opt.textContent = name;
        g2.appendChild(opt);
      }
      themeSelectEl.appendChild(g2);
    }
    if (prev) themeSelectEl.value = '';
  }

  function refreshSpot(ledId) {
    const spot = boardEl.querySelector(`.led-spot[data-led-id="${ledId}"]`);
    if (spot) spot.setAttribute('aria-pressed', String(selectedIds.has(ledId)));
  }

  // The board as the MX2 shows it, painted by the light show engine: every LED lit in its saved or classic color.
  // A selection keeps its real look with a white outline; the other LEDs fade back.
  const canvasEl = boardEl.querySelector('canvas');
  const photoEl = boardEl.querySelector('img');
  const marqueeEl = boardEl.querySelector('.leds-marquee');
  const hintEl = document.getElementById('leds-hint');
  const HINT = hintEl.textContent;
  let hoverId = null;

  function rectOf(led) {  // Hit and outline box of an LED in the 1280x720 frame.
    const [x, y, w, h] = LightShow.PHOTO[led];
    const bw = led >= 74 ? 24 : Math.max(w + 8, 18), bh = Math.max(h + 8, 18);
    return [x - bw / 2, y - bh / 2, bw, bh];
  }
  function ledAt(px, py) {
    for (const item of ledItems) {
      const [x, y, w, h] = rectOf(item.ledId);
      if (px >= x && px <= x + w && py >= y && py <= y + h) return item.ledId;
    }
    return null;
  }

  function paintBoard() {
    const w = Math.round(boardEl.clientWidth * devicePixelRatio), h = Math.round(w * 720 / 1280);
    if (!w) return;
    if (canvasEl.width !== w) Object.assign(canvasEl, { width: w, height: h });
    const focus = selectedIds.size > 0, lit = {};
    for (let led = 0; led < 86; led++) {
      const cfg = overrides[String(led)];
      lit[led] = cfg?.mode === 'off' ? null
        : [cfg?.color ?? DEFAULT_COLOR[led], cfg?.mode !== 'dim', focus && !selectedIds.has(led) ? 0.25 : 1];
    }
    LightShow.paint(canvasEl, lit, photoEl);
    const ctx = canvasEl.getContext('2d'), k = w / 1280;
    ctx.save();
    Object.assign(ctx, { globalCompositeOperation: 'source-over', globalAlpha: 1, shadowBlur: 0 });
    const hover = hoverId !== null && !selectedIds.has(hoverId) ? [hoverId] : [];
    for (const [ids, color, width] of [[selectedIds, '#fff', 1.6], [hover, 'rgba(255,255,255,.5)', 1.2]]) {
      ctx.strokeStyle = color;
      ctx.lineWidth = width * devicePixelRatio;
      for (const led of ids) {
        const [x, y, bw, bh] = rectOf(led);
        ctx.beginPath();
        ctx.roundRect(x * k, y * k, bw * k, bh * k, Math.min(bw, bh) * k / 2.5);
        ctx.stroke();
      }
    }
    ctx.restore();
  }
  new ResizeObserver(paintBoard).observe(boardEl);
  photoEl.addEventListener('load', paintBoard);
  LightShow.GLOW?.addEventListener('load', paintBoard);

  function refreshAllSpots() {
    for (const item of ledItems) refreshSpot(item.ledId);
    paintBoard();
    const n = Object.keys(overrides).filter(id => id !== '86').length;
    countNoteEl.textContent = n === 0
      ? 'Using the classic MX2 colors.'
      : `${n} custom LED${n === 1 ? '' : 's'} saved.`;
  }
  function refreshSelection() {
    refreshAllSpots();
    refreshInspector();
  }

  // Click selects one LED, click it again to deselect. Shift, Cmd or Ctrl adds or removes. Drag draws a box
  // that selects every LED inside it (with Shift, adds them). Click on an empty spot or press Escape to clear.
  const framePoint = ev => {
    const r = boardEl.getBoundingClientRect();
    return [(ev.clientX - r.left) / r.width * 1280, (ev.clientY - r.top) / r.height * 720];
  };
  const deckName = item => item.deck === 'Mixer' ? 'mixer' : 'deck ' + item.deck;
  let drag = null;
  boardEl.addEventListener('pointerdown', ev => {
    if (ev.button !== 0) return;
    const additive = ev.shiftKey || ev.metaKey || ev.ctrlKey;
    drag = { start: framePoint(ev), base: additive ? new Set(selectedIds) : new Set(), additive, moved: false };
    boardEl.setPointerCapture(ev.pointerId);
  });
  boardEl.addEventListener('pointermove', ev => {
    const [px, py] = framePoint(ev);
    if (!drag) {
      const hit = ledAt(px, py);
      if (hit !== hoverId) {
        hoverId = hit;
        boardEl.style.cursor = hit === null ? 'crosshair' : 'pointer';
        hintEl.textContent = hit === null ? HINT : `${ledById[hit].label}, ${deckName(ledById[hit])}`;
        paintBoard();
      }
      return;
    }
    const [sx, sy] = drag.start;
    if (!drag.moved && Math.hypot(px - sx, py - sy) < 6) return;
    drag.moved = true;
    const [x0, x1, y0, y1] = [Math.min(sx, px), Math.max(sx, px), Math.min(sy, py), Math.max(sy, py)];
    Object.assign(marqueeEl.style, { display: 'block', left: x0 / 12.8 + '%', top: y0 / 7.2 + '%',
      width: (x1 - x0) / 12.8 + '%', height: (y1 - y0) / 7.2 + '%' });
    selectedIds = new Set(drag.base);
    for (const item of ledItems) {
      const [x, y] = LightShow.PHOTO[item.ledId];
      if (x >= x0 && x <= x1 && y >= y0 && y <= y1) selectedIds.add(item.ledId);
    }
    refreshSelection();
  });
  const endDrag = ev => {
    if (!drag) return;
    const { moved, additive } = drag;
    drag = null;
    marqueeEl.style.display = 'none';
    if (moved || ev.type === 'pointercancel') return;
    const hit = ledAt(...framePoint(ev));
    if (hit === null) {
      if (!additive) selectedIds = new Set();
    } else if (additive) {
      if (selectedIds.has(hit)) selectedIds.delete(hit);
      else selectedIds.add(hit);
    } else {
      selectedIds = selectedIds.size === 1 && selectedIds.has(hit) ? new Set() : new Set([hit]);
    }
    refreshSelection();
  };
  boardEl.addEventListener('pointerup', endDrag);
  boardEl.addEventListener('pointercancel', endDrag);
  boardEl.addEventListener('pointerleave', () => {
    if (drag || hoverId === null) return;
    hoverId = null;
    hintEl.textContent = HINT;
    paintBoard();
  });
  document.addEventListener('keydown', ev => {
    if (ev.key !== 'Escape' || !selectedIds.size || document.getElementById('page-leds').hidden) return;
    selectedIds = new Set();
    refreshSelection();
  });
  clearEl.addEventListener('click', () => {
    selectedIds = new Set();
    refreshSelection();
  });

  const MODE_NOTES = {
    auto: 'Lights when djay lights it, in this color.',
    bright: 'Always on at full brightness.',
    dim: 'Always on, at the low level.',
    off: 'Never lights.',
  };
  function refreshInspector() {
    const ids = Array.from(selectedIds);
    const hasSel = ids.length > 0;
    inspectorEl.classList.toggle('is-empty', !hasSel);
    clearEl.hidden = !hasSel;
    btnResetOne.disabled = !hasSel || !ids.some(id => overrides[String(id)]);
    btnMirror.disabled = !hasSel || !ids.some(id => mirrorIdFor(id) !== null);

    const specs = ids.map(id => overrides[String(id)] || { color: DEFAULT_COLOR[id], mode: 'auto' });
    const same = key => specs.length && specs.every(s => s[key] === specs[0][key]) ? specs[0][key] : null;
    const activeColor = same('color'), activeMode = same('mode');

    if (!hasSel) {
      selTitleEl.textContent = 'Nothing selected';
      selSubEl.textContent = 'Click an LED, or drag across the controller to select several.';
    } else if (ids.length === 1) {
      const item = ledById[ids[0]];
      selTitleEl.textContent = item.label;
      selSubEl.textContent = `${deckName(item)[0].toUpperCase() + deckName(item).slice(1)}, ${overrides[String(ids[0])] ? 'custom color' : 'classic color'}`;
    } else {
      selTitleEl.textContent = `${ids.length} LEDs`;
      selSubEl.textContent = 'A color or behavior applies to all of them.';
    }
    colorNameEl.textContent = hasSel ? (activeColor === null ? 'Mixed' : PALETTE_BY_ENUM[activeColor]?.name || '') : '';
    modeNoteEl.textContent = hasSel && activeMode ? MODE_NOTES[activeMode] : '';

    swatchesEl.querySelectorAll('.led-swatch').forEach(btn => {
      btn.setAttribute('aria-pressed', String(hasSel && Number(btn.dataset.color) === activeColor));
    });
    document.querySelectorAll('.led-mode-btn').forEach(btn => {
      btn.setAttribute('aria-pressed', String(hasSel && btn.dataset.mode === activeMode));
    });
  }

  function applyColorToSelection(colorEnum) {
    if (selectedIds.size === 0) return;
    for (const id of selectedIds) {
      const prev = overrides[String(id)];
      const mode = (prev && prev.mode && prev.mode !== 'off') ? prev.mode : 'auto';
      overrides[String(id)] = { color: colorEnum, mode };
    }
    refreshSelection();
    persistConfig();
  }

  function applyModeToSelection(mode) {
    if (selectedIds.size === 0) return;
    for (const id of selectedIds) {
      const prev = overrides[String(id)];
      overrides[String(id)] = { color: prev?.color ?? DEFAULT_COLOR[id], mode };
    }
    refreshSelection();
    persistConfig();
  }

  function buildSwatches() {
    swatchesEl.innerHTML = '';
    for (const c of LED_PALETTE) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'led-swatch';
      btn.dataset.color = String(c.enum);
      btn.title = c.name;
      btn.setAttribute('aria-label', c.name);
      btn.style.setProperty('--swatch', c.hex);
      btn.addEventListener('click', () => applyColorToSelection(c.enum));
      btn.addEventListener('pointerenter', () => { if (selectedIds.size) colorNameEl.textContent = c.name; });
      btn.addEventListener('pointerleave', refreshInspector);
      swatchesEl.appendChild(btn);
    }
  }

  // One focusable button per LED for the keyboard (Tab, then Enter or Space); the mouse uses the board.
  function renderBoard(items) {
    ledItems = items;
    ledById = Object.fromEntries(items.map(it => [it.ledId, it]));
    boardEl.querySelectorAll('.led-spot').forEach(el => el.remove());
    for (const item of items) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'led-spot';
      btn.dataset.ledId = String(item.ledId);
      btn.setAttribute('aria-label', `${item.label}, ${deckName(item)}`);
      const [x, y, w, h] = rectOf(item.ledId);
      Object.assign(btn.style, { left: x / 12.8 + '%', top: y / 7.2 + '%', width: w / 12.8 + '%', height: h / 7.2 + '%' });
      btn.addEventListener('click', ev => {
        if (selectedIds.has(item.ledId)) selectedIds.delete(item.ledId);
        else if (ev.shiftKey) selectedIds.add(item.ledId);
        else selectedIds = new Set([item.ledId]);
        refreshSelection();
      });
      boardEl.appendChild(btn);
    }
  }

  async function initBoard() {
    buildSwatches();
    const items = [];
    try {
      const resp = await fetch('controls.json');
      const data = await resp.json();
      for (const ctrl of data.controls || []) {
        const ledId = NAME_TO_LED_ID[ctrl.id];
        if (ledId === undefined) continue;
        items.push({
          ledId,
          id: ctrl.id,
          label: ctrl.label || ctrl.id,
          deck: ctrl.deck || 'Mixer',
        });
      }
    } catch (err) {
      showMsg('Could not load the LED names.');
    }
    for (const extra of EXTRA_LEDS) items.push(extra);
    items.sort((a, b) => a.ledId - b.ledId);
    renderBoard(items);
    refreshInspector();
    await loadConfig();
  }

  document.querySelectorAll('.led-mode-btn').forEach(btn => {
    btn.addEventListener('click', () => applyModeToSelection(btn.dataset.mode));
  });

  const GROUPS = {
    all: id => true, deckA: id => id < 30, deckB: id => id >= 30 && id < 60, padsA: id => id >= 20 && id < 28,
    padsB: id => id >= 50 && id < 58, mixer: id => id >= 60 && id < 74, under: id => id >= 74,
  };
  document.querySelectorAll('.leds-chip').forEach(chip => {
    chip.addEventListener('click', () => {
      selectedIds = new Set(ledItems.map(item => item.ledId).filter(GROUPS[chip.dataset.group]));
      refreshSelection();
    });
  });

  btnMirror.addEventListener('click', () => {
    let mirrored = 0;
    const original = {...overrides};
    for (const id of selectedIds) {
      const target = mirrorIdFor(id);
      if (target === null) continue;
      if (original[String(id)]) overrides[String(target)] = { ...original[String(id)] };
      else delete overrides[String(target)];
      mirrored++;
    }
    if (mirrored > 0) {
      refreshAllSpots();
      refreshInspector();
      persistConfig();
      showMsg(`Mirrored ${mirrored} LED${mirrored === 1 ? '' : 's'} to the opposite deck.`);
    }
  });

  btnResetOne.addEventListener('click', () => {
    for (const id of selectedIds) delete overrides[String(id)];
    refreshAllSpots();
    refreshInspector();
    persistConfig();
  });

  btnResetAll.addEventListener('click', () => {
    overrides = {};
    refreshAllSpots();
    refreshInspector();
    persistConfig();
    showMsg('Reset all LEDs to default MX2 colors.');
  });

  themeSelectEl.addEventListener('change', () => {
    const val = themeSelectEl.value;
    if (!val) return;
    if (BUILTIN_THEMES[val]) {
      overrides = JSON.parse(JSON.stringify(BUILTIN_THEMES[val].overrides));
      showMsg(`Applied theme: ${BUILTIN_THEMES[val].label}`);
    } else if (val.startsWith('preset:')) {
      const name = val.slice(7);
      if (presets[name]) {
        overrides = JSON.parse(JSON.stringify(presets[name]));
        showMsg(`Loaded preset: ${name}`);
      }
    }
    themeSelectEl.value = '';
    refreshAllSpots();
    refreshInspector();
    persistConfig();
  });

  btnSavePreset.addEventListener('click', () => {
    const name = (presetNameEl.value || '').trim();
    if (!name || name.length > 32) {
      showMsg('Enter a preset name first.');
      return;
    }
    if (!(name in presets) && Object.keys(presets).length >= 64) {
      showMsg('You can save up to 64 LED presets.');
      return;
    }
    presets[name] = JSON.parse(JSON.stringify(overrides));
    presetNameEl.value = '';
    rebuildThemeDropdown();
    persistConfig();
    showMsg(`Saved preset "${name}".`);
  });

  window.addEventListener('pywebviewready', loadConfig);
  initBoard();
})();
