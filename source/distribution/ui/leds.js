'use strict';

(function initLedCustomizer() {
  // Names and RGB of Native Instruments' LED palette (see light-show.js); the colors the bridge accepts.
  const LED_PALETTE = [[1, 'Red'], [2, 'Dark orange'], [3, 'Light orange'], [4, 'Warm yellow'], [5, 'Yellow'], [7, 'Green'],
    [9, 'Cyan'], [11, 'Blue'], [13, 'Violet'], [14, 'Purple'], [15, 'Magenta'], [18, 'White']]
    .map(([n, name]) => ({ enum: n, name, hex: LightShow.RGB[n] }));
  // Classic colors of each LED when lit (mx2_native.py, hot cue pads): blue, except STEMS purple, PATTERN and CUE
  // orange, FLUX LOOP and PLAY green. The peak LED (86) is left out: its color has not been checked on the MX2.
  // SHIFT (12, 42) is lit white by the MX2 itself and ignores the host (checked on hardware on 2026-12-03).
  const FIXED_WHITE = new Set([12, 42]);
  const DEFAULT_COLOR = Array.from({ length: 86 }, (_, led) =>
    FIXED_WHITE.has(led) ? 18 : ({ 17: 14, 18: 3, 19: 7, 28: 3, 29: 7 })[led < 60 ? led % 30 : -1] || 11);

  let layer = '';  // '' or 'shift': the layer being edited.
  const bankSelect = document.getElementById('leds-bank');
  function layerKey(led, shift = layer, bank = bankSelect.value) {
    const isPad = (led >= 20 && led < 28) || (led >= 50 && led < 58);
    return [String(led), shift, isPad ? bank : ''].filter(Boolean).join(':');
  }
  function effectiveOverride(led) {
    return overrides[layerKey(led)] ?? overrides[layerKey(led, layer, '')]
      ?? overrides[layerKey(led, '')] ?? overrides[String(led)];
  }
  function defaultColor(led) {
    const pad = (led >= 20 && led < 28) || (led >= 50 && led < 58);
    if (!pad || !bankSelect.value) return DEFAULT_COLOR[led];
    return [11, [14, 9, 7, 1][(led - 20) % 30 % 4], 3, 7][Number(bankSelect.value)];
  }

  const PALETTE_BY_ENUM = Object.fromEntries(LED_PALETTE.map(p => [p.enum, p]));

  const NAME_TO_LED_ID = {
    'left.fx.buttons.1': 0, 'left.fx.buttons.2': 1, 'left.fx.buttons.3': 2, 'left.fx.buttons.4': 3,
    'left.browse.favorite': 4, 'left.browse.add_to_list': 5, 'left.browse.preview': 6, 'left.browse.view': 7,
    'left.flux': 8, 'left.reverse': 9, 'left.mode.turntable': 10, 'left.mode.jogwheel': 11,
    'left.sync': 13, 'left.master': 14, 'left.key_lock': 15,
    'left.hotcues': 16, 'left.stems': 17, 'left.pattern': 18, 'left.flux_loop': 19,
    'left.pads.1': 20, 'left.pads.2': 21, 'left.pads.3': 22, 'left.pads.4': 23,
    'left.pads.5': 24, 'left.pads.6': 25, 'left.pads.7': 26, 'left.pads.8': 27,
    'left.cue': 28, 'left.play': 29,
    'right.fx.buttons.1': 30, 'right.fx.buttons.2': 31, 'right.fx.buttons.3': 32, 'right.fx.buttons.4': 33,
    'right.browse.favorite': 34, 'right.browse.add_to_list': 35, 'right.browse.preview': 36, 'right.browse.view': 37,
    'right.flux': 38, 'right.reverse': 39, 'right.mode.turntable': 40, 'right.mode.jogwheel': 41,
    'right.sync': 43, 'right.master': 44, 'right.key_lock': 45,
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
    '__default__': { label: 'Classic MX2', overrides: {} },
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
  let selectedColorName = '';

  const boardEl = document.getElementById('leds-board');
  const swatchesEl = document.getElementById('leds-swatches');
  const clearEl = document.getElementById('leds-clear');
  const colorNameEl = document.getElementById('leds-color-name');
  const modeNoteEl = document.getElementById('leds-mode-note');
  const inspectorEl = document.querySelector('.leds-inspector');
  const selTitleEl = document.getElementById('leds-sel-title');
  const selSubEl = document.getElementById('leds-sel-sub');
  const countNoteEl = document.getElementById('leds-count-note');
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
    renderThemeList();
    refreshAllSpots();
    refreshInspector();
  }

  /* Themes as rows (canvas L1): a strip of their colors, Apply, or In use for the one that matches now.
     Saved presets follow, each with Rename and Delete (Delete asks once more on the same button). */
  function themeEntries() {
    return [...Object.entries(BUILTIN_THEMES).map(([key, item]) => ({ key, label: item.label.replace(/ \(.*\)$/, ''), overrides: item.overrides })),
      ...Object.keys(presets).sort().map(name => ({ key: 'preset:' + name, label: name, overrides: presets[name], preset: name }))];
  }
  function applyTheme(entry) {
    overrides = JSON.parse(JSON.stringify(entry.overrides || {}));
    showMsg(entry.preset ? `Loaded preset: ${entry.label}` : `Applied theme: ${entry.label}`);
    refreshAllSpots();
    refreshInspector();
    persistConfig();
  }
  function iconButton(icon, label) {
    const button = Object.assign(document.createElement('button'), { type: 'button', className: 'icon-button' });
    button.setAttribute('aria-label', label);
    button.title = label;
    button.innerHTML = `<svg><use href="#${icon}"/></svg>`;
    return button;
  }
  function renamePreset(name, nameEl) {
    const input = Object.assign(document.createElement('input'), { type: 'text', value: name, maxLength: 32, className: 'leds-rename' });
    input.setAttribute('aria-label', 'Preset name');
    nameEl.replaceWith(input);
    input.focus();
    input.select();
    let done = false;
    const finish = save => {
      if (done) return;
      done = true;
      const next = input.value.trim();
      if (save && next && next !== name) {
        if (next in presets) { showMsg(`A preset named "${next}" already exists.`); return renderThemeList(); }
        presets[next] = presets[name];
        delete presets[name];
        persistConfig();
        showMsg(`Renamed to "${next}".`);
      }
      renderThemeList();
    };
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter') finish(true);
      if (event.key === 'Escape') { event.stopPropagation(); finish(false); }
    });
    input.addEventListener('blur', () => finish(true));
  }
  // The same LEDs set in another order are the same theme.
  const sameKey = colors => JSON.stringify(Object.keys(colors).sort().map(id => [id, colors[id]]));
  function renderThemeList() {
    const list = document.getElementById('leds-theme-list');
    if (list.contains(document.activeElement) && document.activeElement.matches('.leds-rename')) return;  // Mid-rename.
    const now = sameKey(overrides);
    list.replaceChildren(...themeEntries().map(entry => {
      const theme = entry.overrides || {};
      const colors = [...new Set(Object.values(theme).map(spec => spec?.color).filter(Boolean))].slice(0, 4);
      if (!colors.length) colors.push(11, 3, 7);
      const row = document.createElement('button');
      row.type = 'button';
      row.className = 'leds-theme';
      const inUse = sameKey(theme) === now;
      row.classList.toggle('is-on', inUse);
      row.innerHTML = '<span class="leds-strip"></span><b></b><i></i>';
      row.firstChild.append(...colors.map(c => Object.assign(document.createElement('span'), {style: `background:${LightShow.RGB[c]}`})));
      row.querySelector('b').textContent = entry.label;
      row.querySelector('i').textContent = inUse ? 'In use' : 'Apply';
      row.onclick = () => applyTheme(entry);
      if (!entry.preset) return row;
      const item = document.createElement('div');
      item.className = 'leds-preset-item';
      const rename = iconButton('i-edit', `Rename ${entry.label}`);
      rename.onclick = () => renamePreset(entry.preset, row);  // The field takes the row's place: no input inside a button.
      const remove = iconButton('i-trash', `Delete ${entry.label}`);
      let armed = null;
      remove.onclick = () => {
        if (!armed) {  // First click arms it for 3 seconds; a second click deletes.
          remove.classList.add('is-armed');
          remove.title = 'Click again to delete';
          armed = setTimeout(() => { armed = null; remove.classList.remove('is-armed'); remove.title = `Delete ${entry.label}`; }, 3000);
          return;
        }
        clearTimeout(armed);
        delete presets[entry.preset];
        persistConfig();
        renderThemeList();
        showMsg(`Deleted preset "${entry.label}".`);
      };
      item.append(row, rename, remove);
      return item;
    }));
  }
  window.ledSummary = () => Object.keys(overrides).length;
  const layerButtons = document.querySelectorAll('[data-layer]');
  function syncLayer() {
    layerButtons.forEach(b => b.setAttribute('aria-checked', String(b.dataset.layer === layer)));
  }
  layerButtons.forEach(b => b.addEventListener('click', () => {
    layer = b.dataset.layer;
    refreshSelection();
  }));

  function refreshSpot(ledId) {
    const spot = spots.get(ledId);
    if (spot) spot.setAttribute('aria-pressed', String(selectedIds.has(ledId)));
  }

  // The board as the MX2 shows it, painted by the light show engine: every LED lit in its saved or classic color.
  // A selection keeps its real look with a white outline; the other LEDs fade back.
  const canvasEl = boardEl.querySelector('canvas');
  const windowsWorkspace = document.documentElement.dataset.edition === 'windows';
  const photoEl = boardEl.querySelector('img');
  const hoverEl = boardEl.querySelector('.leds-hover');
  const marqueeEl = boardEl.querySelector('.leds-marquee');
  let hoverId = null;
  let paintFrame = null;
  const spots = new Map();
  const hitRects = LightShow.PHOTO.slice(0, 86).map(([x, y, w, h], led) => {
    const width = led >= 74 ? 24 : Math.max(w + 8, 18);
    const height = Math.max(h + 8, 18);
    return [x - width / 2, y - height / 2, width, height];
  });

  function positionBox(element, [x, y, width, height]) {
    Object.assign(element.style, {
      left: x / 12.8 + '%', top: y / 7.2 + '%', width: width / 12.8 + '%', height: height / 7.2 + '%',
    });
  }

  function ledAt(px, py) {
    for (const item of ledItems) {
      const [x, y, w, h] = hitRects[item.ledId];
      if (px >= x && px <= x + w && py >= y && py <= y + h) return item.ledId;
    }
    return null;
  }

  function paintBoard() {
    paintFrame = null;
    const ratio = Math.min(devicePixelRatio, 1.5);
    const w = Math.min(1280, Math.round(boardEl.clientWidth * ratio));
    const h = Math.round(w * 720 / 1280);
    if (!w) return;
    if (canvasEl.width !== w) Object.assign(canvasEl, { width: w, height: h });
    const focus = selectedIds.size > 0, lit = {};
    for (let led = 0; led < 86; led++) {
      const cfg = FIXED_WHITE.has(led) ? undefined : effectiveOverride(led);
      lit[led] = cfg?.mode === 'off' ? null
        : [cfg?.color ?? defaultColor(led), cfg?.mode !== 'dim', focus && !selectedIds.has(led) ? 0.25 : 1];
    }
    LightShow.paint(canvasEl, lit, photoEl, windowsWorkspace ? 0.32 : 0.62);
    const ctx = canvasEl.getContext('2d'), k = w / 1280;
    ctx.save();
    Object.assign(ctx, { globalCompositeOperation: 'source-over', globalAlpha: 1, shadowBlur: 0 });
    ctx.strokeStyle = '#fff';
    ctx.lineWidth = 1.6 * ratio;
    ctx.beginPath();
    for (const led of selectedIds) {
      const [x, y, bw, bh] = hitRects[led];
      ctx.roundRect(x * k, y * k, bw * k, bh * k, Math.min(bw, bh) * k / 2.5);
    }
    ctx.stroke();
    ctx.restore();
  }

  function schedulePaint() {
    if (paintFrame === null) paintFrame = requestAnimationFrame(paintBoard);
  }
  new ResizeObserver(schedulePaint).observe(boardEl);
  photoEl.addEventListener('load', schedulePaint);
  LightShow.GLOW?.addEventListener('load', schedulePaint);

  function updateHover(hit) {
    hoverId = hit;
    boardEl.style.cursor = hit === null ? '' : 'pointer';
    hoverEl.hidden = hit === null || selectedIds.has(hit);
    if (!hoverEl.hidden) positionBox(hoverEl, hitRects[hit]);
  }

  function refreshAllSpots() {
    for (const item of ledItems) refreshSpot(item.ledId);
    schedulePaint();
    const n = Object.keys(overrides).filter(id => id !== '86').length;
    countNoteEl.textContent = n === 0
      ? 'Using the classic MX2 colors.'
      : `${n} custom LED${n === 1 ? '' : 's'} saved.`;
  }
  function refreshSelection() {
    refreshAllSpots();
    refreshInspector();
    hoverEl.hidden = hoverId === null || selectedIds.has(hoverId);
  }

  // Click selects one LED, click it again to deselect. Shift, Cmd or Ctrl adds or removes. Drag draws a box
  // that selects every LED inside it (with Shift, adds them). Click on an empty spot or press Escape to clear.
  const framePoint = ev => {
    const r = boardEl.getBoundingClientRect();
    return [(ev.clientX - r.left) / r.width * 1280, (ev.clientY - r.top) / r.height * 720];
  };
  const deckName = item => item.deck === 'Mixer' ? 'mixer' : 'deck ' + item.deck;
  const selectionBox = ([sx, sy], [x, y]) =>
    [Math.min(sx, x), Math.min(sy, y), Math.abs(x - sx), Math.abs(y - sy)];
  let drag = null;
  boardEl.addEventListener('pointerdown', ev => {
    if (ev.button !== 0) return;
    const additive = ev.shiftKey || ev.metaKey || ev.ctrlKey;
    drag = { start: framePoint(ev), base: additive ? new Set(selectedIds) : new Set(), additive, moved: false };
    updateHover(null);
    boardEl.setPointerCapture(ev.pointerId);
  });
  boardEl.addEventListener('pointermove', ev => {
    const [px, py] = framePoint(ev);
    if (!drag) {
      const hit = ledAt(px, py);
      if (hit !== hoverId) updateHover(hit);
      return;
    }
    const [sx, sy] = drag.start;
    if (!drag.moved && Math.hypot(px - sx, py - sy) < 6) return;
    drag.moved = true;
    marqueeEl.style.display = 'block';
    positionBox(marqueeEl, selectionBox(drag.start, [px, py]));
  });
  const endDrag = ev => {
    if (!drag) return;
    const { start, base, moved, additive } = drag;
    drag = null;
    marqueeEl.style.display = 'none';
    if (ev.type !== 'pointerup') return;
    const point = framePoint(ev);
    const hit = ledAt(...point);
    if (moved) {
      const [left, top, width, height] = selectionBox(start, point);
      for (const item of ledItems) {
        const [x, y] = LightShow.PHOTO[item.ledId];
        if (x >= left && x <= left + width && y >= top && y <= top + height) base.add(item.ledId);
      }
      selectedIds = base;
      refreshSelection();
      return;
    }
    if (hit === null) {
      if (!additive) selectedIds = new Set();
    } else if (additive) {
      if (selectedIds.has(hit)) selectedIds.delete(hit);
      else selectedIds.add(hit);
    } else {
      selectedIds = selectedIds.size === 1 && selectedIds.has(hit) ? new Set() : new Set([hit]);
    }
    updateHover(hit);
    refreshSelection();
  };
  boardEl.addEventListener('pointerup', endDrag);
  boardEl.addEventListener('pointercancel', endDrag);
  boardEl.addEventListener('lostpointercapture', endDrag);
  boardEl.addEventListener('pointerleave', () => {
    if (drag || hoverId === null) return;
    updateHover(null);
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
  const GROUP_NAMES = {all: 'All LEDs', deckA: 'Deck A', deckB: 'Deck B', padsA: 'Pads A', padsB: 'Pads B', mixer: 'Mixer', under: 'Side lights'};
  const kickerEl = document.getElementById('leds-kicker');
  const emptyHintEl = document.getElementById('leds-empty-hint');
  function selectionName(ids) {
    if (ids.length === 1) return ledById[ids[0]]?.label || '1 LED';
    const all = ledItems.map(item => item.ledId);
    const group = Object.keys(GROUPS).find(key => {
      const members = all.filter(GROUPS[key]);
      return members.length === ids.length && members.every(id => selectedIds.has(id));
    });
    return group ? GROUP_NAMES[group] : `${ids.length} LEDs`;
  }
  function refreshInspector() {
    syncLayer();
    renderThemeList();
    const ids = Array.from(selectedIds);
    const hasSel = ids.length > 0;
    const view = paintMode ? 'paint' : hasSel ? 'sel' : 'empty';
    inspectorEl.dataset.view = view;
    emptyHintEl.hidden = view !== 'empty';
    clearEl.hidden = !hasSel;
    btnResetOne.disabled = !hasSel || !ids.some(id => overrides[layerKey(id)]);
    btnMirror.disabled = !hasSel || !ids.some(id => mirrorIdFor(id) !== null);
    const shift = layer === 'shift';

    const specs = ids.map(id => effectiveOverride(id) || { color: defaultColor(id), mode: 'auto' });
    const same = key => specs.length && specs.every(s => s[key] === specs[0][key]) ? specs[0][key] : null;
    const activeColor = same('color'), activeMode = same('mode');

    if (view === 'paint') {
      kickerEl.textContent = 'Paint on the MX2';
      selTitleEl.textContent = paintColor === null ? 'Pick a color' : `Painting ${PALETTE_BY_ENUM[paintColor]?.name.toLowerCase()}`;
      selSubEl.textContent = paintColor === null ? 'Then press buttons on the MX2.' : '';
    } else if (view === 'empty') {
      kickerEl.textContent = shift ? 'Nothing selected · SHIFT layer' : 'Nothing selected';
      selTitleEl.textContent = 'Pick LEDs to color';
      selSubEl.textContent = shift ? 'What they show while SHIFT is held. Or start from a group:' : 'Or start from a group:';
    } else {
      kickerEl.textContent = `${ids.length} LED${ids.length === 1 ? '' : 's'} selected${shift ? ' · SHIFT' : ''}`;
      selTitleEl.textContent = selectionName(ids);
      selSubEl.textContent = ids.length === 1
        ? `${deckName(ledById[ids[0]])[0].toUpperCase() + deckName(ledById[ids[0]]).slice(1)} · ${effectiveOverride(ids[0]) ? 'custom color' : 'classic color'}` : '';
    }
    selectedColorName = view === 'sel' ? (activeColor === null ? 'Mixed colors' : PALETTE_BY_ENUM[activeColor]?.name || '') : '';
    colorNameEl.textContent = selectedColorName;
    modeNoteEl.textContent = hasSel && activeMode ? MODE_NOTES[activeMode] : '';

    swatchesEl.querySelectorAll('.led-swatch').forEach(btn => {
      btn.disabled = view === 'empty';
      const on = view === 'paint' ? Number(btn.dataset.color) === paintColor : Number(btn.dataset.color) === activeColor;
      btn.setAttribute('aria-pressed', String(view !== 'empty' && on));
    });
    document.querySelectorAll('.led-mode-btn').forEach(btn => {
      btn.disabled = !hasSel;
      btn.setAttribute('aria-pressed', String(hasSel && btn.dataset.mode === activeMode));
    });
  }
  window.ledThemeName = () => {
    const now = sameKey(overrides);
    return themeEntries().find(entry => sameKey(entry.overrides || {}) === now)?.label ?? null;
  };

  function applyColorToSelection(colorEnum) {
    if (selectedIds.size === 0) return;
    for (const id of selectedIds) {
      const prev = effectiveOverride(id);
      const mode = (prev && prev.mode && prev.mode !== 'off') ? prev.mode : 'auto';
      overrides[layerKey(id)] = { color: colorEnum, mode };
    }
    refreshSelection();
    persistConfig();
  }

  function applyModeToSelection(mode) {
    if (selectedIds.size === 0) return;
    for (const id of selectedIds) {
      const prev = effectiveOverride(id);
      overrides[layerKey(id)] = { color: prev?.color ?? defaultColor(id), mode };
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
      const [red, green, blue] = c.hex.slice(1).match(/../g).map(channel => parseInt(channel, 16));
      btn.style.setProperty('--check-ink', red * .299 + green * .587 + blue * .114 > 140 ? '#101317' : '#fff');
      btn.addEventListener('click', () => {
        paintColor = c.enum;
        if (paintMode) { if (!painting) startPaint(); refreshPaint(); refreshInspector(); return; }
        applyColorToSelection(c.enum);
      });
      btn.addEventListener('pointerenter', () => { if (selectedIds.size) colorNameEl.textContent = c.name; });
      btn.addEventListener('pointerleave', () => { colorNameEl.textContent = selectedColorName; });
      swatchesEl.appendChild(btn);
    }
  }

  // One focusable button per LED for the keyboard (Tab, then Enter or Space); the mouse uses the board.
  function renderBoard(items) {
    ledItems = items;
    ledById = Object.fromEntries(items.map(it => [it.ledId, it]));
    boardEl.querySelectorAll('.led-spot').forEach(el => el.remove());
    spots.clear();
    for (const item of items) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'led-spot';
      btn.dataset.ledId = String(item.ledId);
      btn.setAttribute('aria-label', `${item.label}, ${deckName(item)}`);
      positionBox(btn, hitRects[item.ledId]);
      btn.addEventListener('click', ev => {
        if (selectedIds.has(item.ledId)) selectedIds.delete(item.ledId);
        else if (ev.shiftKey) selectedIds.add(item.ledId);
        else selectedIds = new Set([item.ledId]);
        refreshSelection();
      });
      boardEl.appendChild(btn);
      spots.set(item.ledId, btn);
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

  bankSelect.addEventListener('change', refreshSelection);

  btnMirror.addEventListener('click', () => {
    let mirrored = 0;
    const original = {...overrides};
    for (const id of selectedIds) {
      const target = mirrorIdFor(id);
      if (target === null) continue;
      const spec = original[layerKey(id)];
      if (spec) overrides[layerKey(target)] = { ...spec };
      else delete overrides[layerKey(target)];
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
    for (const id of selectedIds) delete overrides[layerKey(id)];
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
    document.getElementById('leds-preset-row').hidden = true;
    renderThemeList();
    persistConfig();
    showMsg(`Saved preset "${name}".`);
  });

  /* Paint on the MX2: pick a color, then each button pressed on the controller takes it. While painting, the bridge
     keeps those presses out of djay (set_led_learn renews a short window, so a closed page lets go by itself). */
  let paintColor = null, painting = false, paintMode = false, lastPress = null, paintTimer = null, learnAt = 0;
  const paintBtn = document.getElementById('leds-paint');
  const paintNote = document.getElementById('leds-paint-note');
  const ledsApi = () => window.pywebview?.api;
  function refreshPaint() {
    paintBtn.setAttribute('aria-pressed', String(painting));
    paintBtn.style.setProperty('--paint', paintColor === null ? 'var(--red)' : LightShow.RGB[paintColor]);
    document.getElementById('leds-paint-label').textContent = paintMode ? 'Done' : 'Paint on the MX2';
    paintNote.textContent = !paintMode ? ''
      : painting ? 'Press buttons on the MX2 to paint them. Hold SHIFT for the SHIFT layer. Presses don’t reach djay meanwhile.'
      : 'Pick a color, then press buttons on the MX2 to paint them.';
  }
  async function stopPaint() {
    painting = false;
    paintMode = false;
    clearInterval(paintTimer);
    refreshPaint();
    refreshInspector();
    await ledsApi()?.set_led_learn(0);
  }
  function startPaint() {
    painting = true; lastPress = null; learnAt = 0;
    clearInterval(paintTimer);
    paintTimer = setInterval(paintTick, 150);
  }
  async function paintTick() {
    if (document.getElementById('page-leds').hidden || document.hidden) return stopPaint();
    const api = ledsApi();
    if (!api) return;
    if (Date.now() - learnAt > 1000) {
      learnAt = Date.now();
      const result = await api.set_led_learn(3);
      if (!result?.ok) { showMsg(result?.message || 'Start the connection in Native mode to paint.'); return stopPaint(); }
    }
    const press = (await api.get_pad_live())?.press;
    if (!press || !painting) return;
    if (lastPress === null) { lastPress = press[2]; return; }  // Ignore what was pressed before painting started.
    if (press[2] === lastPress) return;
    lastPress = press[2];
    const id = NAME_TO_LED_ID[press[0]];
    if (id === undefined || FIXED_WHITE.has(id)) { showMsg('That control has no LED to paint.'); return; }
    layer = press[1] ? 'shift' : '';
    selectedIds = new Set([id]);
    applyColorToSelection(paintColor);
  }
  paintBtn.addEventListener('click', () => {
    if (paintMode) return stopPaint();
    paintMode = true;
    selectedIds = new Set();
    if (paintColor !== null) startPaint();
    refreshPaint();
    refreshSelection();
  });
  document.getElementById('leds-preset-open').addEventListener('click', () => {
    const row = document.getElementById('leds-preset-row');
    row.hidden = !row.hidden;
    if (!row.hidden) presetNameEl.focus();
  });
  refreshPaint();

  window.addEventListener('pywebviewready', loadConfig);
  initBoard();
})();
