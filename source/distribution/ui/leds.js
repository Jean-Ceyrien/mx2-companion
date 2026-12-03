'use strict';

(function initLedCustomizer() {
  const LED_PALETTE = [
    { enum: 1,  name: 'Red',     hex: '#ff2b2b' },
    { enum: 2,  name: 'Coral',   hex: '#ff5238' },
    { enum: 3,  name: 'Orange',  hex: '#ff8800' },
    { enum: 4,  name: 'Amber',   hex: '#ffb800' },
    { enum: 5,  name: 'Yellow',  hex: '#ffe600' },
    { enum: 7,  name: 'Green',   hex: '#19e64c' },
    { enum: 9,  name: 'Cyan',    hex: '#00e5ff' },
    { enum: 11, name: 'Blue',    hex: '#2962ff' },
    { enum: 13, name: 'Indigo',  hex: '#6a4dff' },
    { enum: 14, name: 'Purple',  hex: '#a239ff' },
    { enum: 15, name: 'Magenta', hex: '#ff2bd6' },
    { enum: 18, name: 'White',   hex: '#f5f7ff' },
  ];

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
      label: `UNDERCARRIAGE L${i + 1}`,
      deck: 'A',
      x: 222 + i * 54,
      y: 676,
      shape: 'strip',
      w: 40,
      h: 14,
    })),
    ...Array.from({ length: 6 }, (_, i) => ({
      ledId: 80 + i,
      id: `right.undercarriage.${i + 1}`,
      label: `UNDERCARRIAGE R${i + 1}`,
      deck: 'B',
      x: 786 + i * 54,
      y: 676,
      shape: 'strip',
      w: 40,
      h: 14,
    })),
    { ledId: 86, id: 'mixer.main.peak', label: 'Peak indicator',
      deck: 'Mixer', x: 639, y: 148, shape: 'circle', w: 16, h: 16 },
  ];

  const BUILTIN_THEMES = {
    '__default__': { label: 'Default MX2 Colors', overrides: {} },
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
  const selMetaEl = document.getElementById('leds-sel-meta');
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
    themeSelectEl.innerHTML = '<option value="">Apply theme / preset…</option>';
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
    if (!spot) return;
    const cfg = overrides[String(ledId)];
    spot.classList.toggle('selected', selectedIds.has(ledId));
    spot.classList.toggle('customized', Boolean(cfg));
    spot.classList.toggle('is-off', Boolean(cfg && cfg.mode === 'off'));
    if (cfg && cfg.mode !== 'off' && PALETTE_BY_ENUM[cfg.color]) {
      const hex = PALETTE_BY_ENUM[cfg.color].hex;
      const alpha = cfg.mode === 'dim' ? '88' : 'dd';
      spot.style.background = hex + alpha;
      spot.style.boxShadow = selectedIds.has(ledId)
        ? `0 0 0 3px #4f6bff, 0 0 14px ${hex}`
        : `0 0 12px ${hex}aa`;
    } else {
      spot.style.background = '';
      spot.style.boxShadow = '';
    }
  }

  function refreshAllSpots() {
    for (const item of ledItems) refreshSpot(item.ledId);
    const n = Object.keys(overrides).length;
    countNoteEl.textContent = n === 0
      ? 'Using default MX2 colors'
      : `${n} custom LED${n === 1 ? '' : 's'} saved`;
  }

  function refreshInspector() {
    const ids = Array.from(selectedIds);
    const hasSel = ids.length > 0;
    btnResetOne.disabled = !hasSel;
    btnMirror.disabled = !hasSel || !ids.some(id => mirrorIdFor(id) !== null);

    let activeColor = null;
    let activeMode = 'auto';

    if (ids.length === 0) {
      selMetaEl.textContent = 'SELECT AN LED';
      selTitleEl.textContent = 'Click any button or strip';
      selSubEl.textContent = 'Hold Shift to multi-select several LEDs at once.';
    } else if (ids.length === 1) {
      const item = ledById[ids[0]];
      const cfg = overrides[String(ids[0])];
      selMetaEl.textContent = `DECK ${item.deck} · LED #${item.ledId}`;
      selTitleEl.textContent = item.label;
      selSubEl.textContent = cfg
        ? `Custom: ${cfg.mode === 'off' ? 'Off' : (PALETTE_BY_ENUM[cfg.color]?.name || 'Color ' + cfg.color)} (${cfg.mode})`
        : 'Default behavior — pick a color below to override.';
      if (cfg) {
        activeColor = cfg.color;
        activeMode = cfg.mode || 'auto';
      }
    } else {
      selMetaEl.textContent = `${ids.length} LEDS SELECTED`;
      selTitleEl.textContent = 'Batch Edit';
      selSubEl.textContent = 'Picking a color or mode updates all selected LEDs together.';
      const first = overrides[String(ids[0])];
      if (first) {
        activeColor = first.color;
        activeMode = first.mode || 'auto';
      }
    }

    swatchesEl.querySelectorAll('.led-swatch').forEach(btn => {
      btn.classList.toggle('active', hasSel && Number(btn.dataset.color) === activeColor && activeMode !== 'off');
    });
    document.querySelectorAll('.led-mode-btn').forEach(btn => {
      btn.classList.toggle('active', hasSel && btn.dataset.mode === activeMode);
    });
  }

  function applyColorToSelection(colorEnum) {
    if (selectedIds.size === 0) {
      showMsg('Click an LED on the controller first.');
      return;
    }
    for (const id of selectedIds) {
      const prev = overrides[String(id)];
      const mode = (prev && prev.mode && prev.mode !== 'off') ? prev.mode : 'auto';
      overrides[String(id)] = { color: colorEnum, mode };
    }
    refreshAllSpots();
    refreshInspector();
    persistConfig();
  }

  function applyModeToSelection(mode) {
    if (selectedIds.size === 0) {
      showMsg('Click an LED on the controller first.');
      return;
    }
    for (const id of selectedIds) {
      const prev = overrides[String(id)];
      const color = (prev && prev.color) ? prev.color : 18;
      overrides[String(id)] = { color, mode };
    }
    refreshAllSpots();
    refreshInspector();
    persistConfig();
  }

  function buildSwatches() {
    swatchesEl.innerHTML = '';
    for (const c of LED_PALETTE) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'led-swatch';
      btn.dataset.color = String(c.enum);
      btn.innerHTML = `<span class="led-swatch-dot" style="background:${c.hex}"></span><span>${c.name}</span>`;
      btn.addEventListener('click', () => applyColorToSelection(c.enum));
      swatchesEl.appendChild(btn);
    }
  }

  function renderBoard(items) {
    ledItems = items;
    ledById = Object.fromEntries(items.map(it => [it.ledId, it]));
    boardEl.querySelectorAll('.led-spot').forEach(el => el.remove());
    for (const item of items) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = `led-spot shape-${item.shape}`;
      btn.dataset.ledId = String(item.ledId);
      btn.title = `${item.label} (LED #${item.ledId})`;
      btn.style.left = (item.x / 1280 * 100).toFixed(3) + '%';
      btn.style.top = (item.y / 720 * 100).toFixed(3) + '%';
      btn.style.width = (item.w / 1280 * 100).toFixed(3) + '%';
      btn.style.height = (item.h / 720 * 100).toFixed(3) + '%';
      btn.addEventListener('click', ev => {
        if (ev.shiftKey || ev.metaKey || ev.ctrlKey) {
          if (selectedIds.has(item.ledId)) selectedIds.delete(item.ledId);
          else selectedIds.add(item.ledId);
        } else {
          selectedIds = new Set([item.ledId]);
        }
        refreshAllSpots();
        refreshInspector();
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
        const pos = ctrl.position || {};
        let w = 22, h = 22;
        if (Array.isArray(pos.size)) {
          w = pos.size[0];
          h = pos.size[1];
        } else if (typeof pos.size === 'number') {
          w = pos.size;
          h = pos.size;
        }
        items.push({
          ledId,
          id: ctrl.id,
          label: ctrl.label || ctrl.id,
          deck: ctrl.deck || 'Mixer',
          x: pos.x || 0,
          y: pos.y || 0,
          shape: pos.shape === 'circle' ? 'circle' : 'rect',
          w: Math.max(16, w),
          h: Math.max(16, h),
        });
      }
    } catch (err) {
      showMsg('Could not load controller coordinates.');
    }
    for (const extra of EXTRA_LEDS) items.push(extra);
    items.sort((a, b) => a.ledId - b.ledId);
    renderBoard(items);
    await loadConfig();
  }

  document.querySelectorAll('.led-mode-btn').forEach(btn => {
    btn.addEventListener('click', () => applyModeToSelection(btn.dataset.mode));
  });

  document.querySelectorAll('.leds-chip').forEach(chip => {
    chip.addEventListener('click', () => {
      const group = chip.dataset.group;
      const next = new Set();
      for (const item of ledItems) {
        if (group === 'padsA' && item.ledId >= 20 && item.ledId <= 27) next.add(item.ledId);
        else if (group === 'padsB' && item.ledId >= 50 && item.ledId <= 57) next.add(item.ledId);
        else if (group === 'under' && item.ledId >= 74 && item.ledId <= 85) next.add(item.ledId);
        else if (group === 'mixer' && ((item.ledId >= 60 && item.ledId <= 73) || item.ledId === 86)) next.add(item.ledId);
        else if (group === 'deckA' && item.ledId >= 0 && item.ledId <= 29) next.add(item.ledId);
        else if (group === 'deckB' && item.ledId >= 30 && item.ledId <= 59) next.add(item.ledId);
      }
      selectedIds = next;
      refreshAllSpots();
      refreshInspector();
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
