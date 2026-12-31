'use strict';
/* Controls page (canvas C1-C3). The photo shows one control at a time: the one under the pointer, the one picked, or
   the one just pressed on the MX2 (Follow the MX2). A search or a category numbers its matches on the photo. */
(() => {
  const $ = id => document.getElementById(id);
  const CATEGORIES = ['All', 'Transport', 'Jogs', 'Loops', 'Pads', 'Effects', 'Mixer', 'Library'];
  const BANKS = [['hotcues', 'Hot Cues'], ['stems', 'Stems'], ['pattern', 'Pattern'], ['loops', 'Flux Loop']];
  const view = {category: 'All', query: '', shift: false, bank: 'hotcues', selected: null, hover: null, active: 0, open: false};
  let groups = [], controlCount = 0;
  const follow = {on: false, seq: null, timer: 0, live: false};
  const search = $('controls-search'), results = $('controls-results'), photo = $('controls-photo');

  const options = () => (typeof lastState !== 'undefined' && lastState?.options) || {};
  const deckText = group => {
    const decks = [...new Set(group.controls.map(c => c.deck))];
    return decks.includes('Mixer') ? 'Mixer' : decks.map(d => `Deck ${d}`).join(' & ');
  };
  // With the Traktor or djay Pro pad layout, djay plays the pads: its eight modes and the layout set on the Pads page.
  let padEditor = null;
  const djayPads = () => Boolean(padEditor) && (options().pad_engine || 'companion') !== 'companion';
  const banks = () => djayPads() ? padEditor.modes.map(m => [m.id, m.label]) : BANKS;
  const bank = () => (banks().find(([value]) => value === view.bank) || banks()[0]);
  const STEMS_HELD = ['Drums', 'Bass', 'Other', 'Vocals'];  // Traktor: holding Stems pads 5-8 (mx2_pad_layout.STEM_HOLD).
  const MODE_BUTTONS = {hotcues: 'hotcue', stems: 'stems', pattern: 'pattern', flux_loop: 'flux_loop'};
  function djayAction(control, shift) {
    const [deck, kind, number] = control.id.split('.');
    if (kind === 'pads') {
      const pad = Number(number) - 1, mode = bank()[0];
      const id = padEditor.layout[mode][shift ? 'shift' : 'normal'][pad];
      if (options().pad_engine === 'traktor' && mode === 'neural_mix' && !shift && pad >= 4 && id === 'none') {
        return `Hold: ${STEMS_HELD[pad - 4]} volume`;
      }
      return padEditor.groups.flatMap(g => g.actions).find(a => a.id === id)?.label || id;
    }
    const button = MODE_BUTTONS[kind];
    if (!button || number !== undefined || !['left', 'right'].includes(deck)) return null;
    const mode = options()[`djay_${button}${shift ? '_shift' : ''}`];
    if (mode === 'magic_cues') return `Turn djay’s Magic Cues on or off on deck ${deck === 'left' ? 'A' : 'B'}`;
    return `Open ${padEditor.modes.find(m => m.id === mode)?.label || mode} on the pads`;
  }
  window.controlsPads = async () => {  // Asked again when Controls shows; only redrawn when something changed.
    const editor = await window.pywebview?.api?.get_pad_editor?.();
    if (!editor || JSON.stringify(editor) === JSON.stringify(padEditor)) return;
    padEditor = editor;
    renderAll();
  };
  window.addEventListener('pywebviewready', () => window.controlsPads());
  if (window.pywebview?.api) window.controlsPads();
  function action(control, shift) {
    return ControlActions.optionAction(control, shift, options())
      ?? (djayPads() ? djayAction(control, shift) : null)
      ?? (control.id.includes('.pads.') ? ControlActions.padAction(control, shift, bank()[0]) : control[shift ? 'shift' : 'normal']);
  }
  const text = group => group.controls.map(c => [c.id, c.label, c.deck, c.category, c.gesture, c.normal, c.shift, c.notes].join(' '))
    .join(' ').toLowerCase();
  const visible = () => groups.filter(g => (view.category === 'All' || g.category === view.category) && (!view.query || text(g).includes(view.query)));
  // Matches by name: LOOP SIZE on deck A and deck B share one number, as in the results list.
  function matches() {
    const byLabel = new Map();
    for (const group of visible()) {
      if (!byLabel.has(group.label)) byLabel.set(group.label, []);
      byLabel.get(group.label).push(group);
    }
    return [...byLabel.values()];
  }
  const filtering = () => view.category !== 'All' || Boolean(view.query);
  const pct = (value, total) => `${(value / total * 100).toFixed(2)}%`;

  const size = position => Array.isArray(position.size) ? position.size : [position.size * 2, position.size * 2];
  const glow = new Map();  // Group id → the colour its button shows in the photo; knobs and jogs have none.
  function sampleColors(img) {
    try {
      const canvas = Object.assign(document.createElement('canvas'), {width: 320, height: 180});
      const context = canvas.getContext('2d', {willReadFrequently: true});
      context.drawImage(img, 0, 0, 320, 180);
      const data = context.getImageData(0, 0, 320, 180).data;
      for (const group of groups) {
        const p = group.position, [w, h] = size(p);
        if (p.shape === 'rim' || p.shape === 'touch') continue;
        let best = 90, color = null;  // Chroma 90/255: below it the button is unlit grey.
        for (let y = Math.max(0, (p.y - h / 2) / 4 | 0); y <= Math.min(179, (p.y + h / 2) / 4); y++) {
          for (let x = Math.max(0, (p.x - w / 2) / 4 | 0); x <= Math.min(319, (p.x + w / 2) / 4); x++) {
            const i = (y * 320 + x) * 4, r = data[i], g = data[i + 1], b = data[i + 2];
            const chroma = Math.max(r, g, b) - Math.min(r, g, b);
            if (chroma > best) [best, color] = [chroma, `rgb(${r} ${g} ${b})`];
          }
        }
        if (color) glow.set(group.id, color);
      }
    } catch { /* The photo cannot be read here: every glow uses the accent. */ }
  }

  function ring(group, number) {
    const mark = document.createElement('span'), p = group.position;
    mark.style.left = pct(p.x, 1280);
    mark.style.top = pct(p.y, 720);
    if (number) {
      mark.className = 'ctl-ring is-numbered';
      mark.textContent = number;
      return mark;
    }
    const [w, h] = size(p);
    mark.className = 'ctl-glow' + (p.shape === 'rect' ? ' is-rect' : '') + (p.shape === 'rim' ? ' is-jog' : '');
    mark.style.width = pct(w, 1280);
    mark.style.height = pct(h, 720);
    if (glow.has(group.id)) mark.style.setProperty('--glow', glow.get(group.id));
    return mark;
  }
  function renderMarks() {
    const marks = [], shown = groups.find(g => g.id === (view.hover || view.selected));
    if (filtering()) matches().forEach((list, i) => list.forEach(group => group !== shown && marks.push(ring(group, i + 1))));
    if (shown) marks.push(ring(shown));
    $('controls-marks').replaceChildren(...marks);
    const tip = $('controls-tip');
    tip.hidden = !shown;
    if (!shown) return;
    tip.innerHTML = '<b></b><span></span>';
    tip.firstChild.textContent = shown.label;
    tip.lastChild.textContent = ' · ' + (action(shown.controls[0], view.shift) || '—');
    // At the control's edge as it shows on screen (zoom included): above it, or below when there is no room.
    const p = shown.position, [w, h] = size(p), {W, H, Vw} = dims();
    const sx = u => u / 1280 * W * zoom.s + zoom.x, sy = u => u / 720 * H * zoom.s + zoom.y;
    const below = sy(p.y - h / 2) < 70, right = sx(p.x) > Vw * 0.6;
    tip.classList.toggle('is-below', below);
    tip.style.left = right ? '' : Math.max(8, sx(p.x - w / 2)) + 'px';
    tip.style.right = right ? Math.max(8, Vw - sx(p.x + w / 2)) + 'px' : '';
    tip.style.top = (below ? sy(p.y + h / 2) + 10 : sy(p.y - h / 2) - 10) + 'px';
  }

  /* Zoom: a category frames its controls; a mouse wheel, pinch, double-click and + / − (buttons or keys) zoom; a drag or two fingers move; Fit or 0 goes back. */
  const zoom = {s: 1, x: 0, y: 0};  // Translate (px) and scale of the photo layer inside the frame.
  const layer = $('controls-zoom');
  // The photo has empty margins: the frame shows the controller itself, pixels 215-1382 × 73-827 of 1600 × 900.
  const EDGE = [215 / 1600, 1382 / 1600, 73 / 900, 827 / 900];
  const dims = () => ({W: layer.offsetWidth, H: layer.offsetHeight, Vw: photo.clientWidth, Vh: photo.clientHeight});
  function applyZoom(animate) {
    const {W, H, Vw, Vh} = dims();
    if (!Vw) return;  // The page is hidden: the size observer frames it once it shows.
    zoom.s = Math.min(4, Math.max(1, zoom.s));
    zoom.x = Math.min(-EDGE[0] * W * zoom.s, Math.max(Vw - EDGE[1] * W * zoom.s, zoom.x));
    zoom.y = Math.min(-EDGE[2] * H * zoom.s, Math.max(Vh - EDGE[3] * H * zoom.s, zoom.y));
    layer.classList.toggle('is-animated', Boolean(animate));
    layer.classList.toggle('is-quick', animate === 'quick');
    layer.style.transform = `translate(${zoom.x}px, ${zoom.y}px) scale(${zoom.s})`;
    layer.style.setProperty('--s', zoom.s);
    $('controls-fit').disabled = $('controls-zoom-out').disabled = zoom.s < 1.02;
    $('controls-zoom-in').disabled = zoom.s > 3.98;
    renderMarks();
  }
  function zoomAt(scale, px, py, animate) {
    const s = Math.min(4, Math.max(1, scale));
    zoom.x = px - (px - zoom.x) * s / zoom.s;
    zoom.y = py - (py - zoom.y) * s / zoom.s;
    zoom.s = s;
    applyZoom(animate);
  }
  function center(u, v, s) {  // Scale s with the point (u, v) of the 1280 × 720 map in the middle of the frame.
    const {W, H, Vw, Vh} = dims();
    Object.assign(zoom, {s, x: Vw / 2 - u / 1280 * W * s, y: Vh / 2 - v / 720 * H * s});
    applyZoom(true);
  }
  function frame(list) {
    if (!list.length) return;
    const box = list.reduce(([x0, y0, x1, y1], g) => {
      const [w, h] = size(g.position);
      return [Math.min(x0, g.position.x - w / 2), Math.min(y0, g.position.y - h / 2),
        Math.max(x1, g.position.x + w / 2), Math.max(y1, g.position.y + h / 2)];
    }, [Infinity, Infinity, -Infinity, -Infinity]);
    const span = [(EDGE[1] - EDGE[0]) * 1280, (EDGE[3] - EDGE[2]) * 720];  // The controller at scale 1.
    center((box[0] + box[2]) / 2, (box[1] + box[3]) / 2,
      Math.min(3, span[0] / (box[2] - box[0] + 80), span[1] / (box[3] - box[1] + 80)));
  }
  const focusOn = group => center(group.position.x, group.position.y, Math.max(zoom.s, 2.2));  // Steps zoom in, as the old reference did.
  const fit = (animate = true) => { const {W, H} = dims(); Object.assign(zoom, {s: 1, x: -EDGE[0] * W, y: -EDGE[2] * H}); applyZoom(animate); };
  // A mouse wheel zooms on the point under the cursor, as in a map; pinch zooms too; two fingers on a trackpad move.
  // Both arrive as wheel events. WebKit sends a mouse notch in exact steps of 4.000244 px (0.1 line × 40);
  // a trackpad sends any value, often under 4 or sideways (the same test Mapbox uses). One verdict per gesture.
  const NOTCH = 4.000244140625;
  let wheelKind = null, wheelLast = -Infinity;
  photo.addEventListener('wheel', event => {
    event.preventDefault();
    const box = photo.getBoundingClientRect(), px = event.clientX - box.left, py = event.clientY - box.top;
    if (event.ctrlKey) { zoomAt(zoom.s * Math.exp(Math.max(-0.4, Math.min(0.4, -event.deltaY * 0.01))), px, py, false); return; }
    const dy = event.deltaY * (event.deltaMode ? 40 : 1), dx = event.deltaX * (event.deltaMode ? 40 : 1);
    if (event.timeStamp - wheelLast > 400) wheelKind = null;  // A pause: a new gesture, maybe from the other device.
    wheelLast = event.timeStamp;
    if (event.deltaMode || (dy && !dx && dy % NOTCH === 0)) wheelKind = 'mouse';
    else if (dx || (dy && Math.abs(dy) < 4)) wheelKind = 'trackpad';
    else wheelKind ??= Math.abs(dy) >= 20 ? 'mouse' : 'trackpad';  // ponytail: guess on a first event that fits neither.
    if (wheelKind === 'trackpad') { zoom.x -= dx; zoom.y -= dy; applyZoom(false); return; }
    // Each notch is one clear step (≥ 1.16×, more when the wheel spins fast), eased over 0.28 s instead of jumping.
    zoomAt(zoom.s * Math.exp(-Math.sign(dy) * Math.min(0.4, Math.max(0.15, Math.abs(dy) * 0.004))), px, py, 'quick');
  }, {passive: false});
  photo.addEventListener('dblclick', event => {
    if (event.target.closest('.ctl-zoombar')) return;  // Clicking + twice is two steps, not a jump.
    const box = photo.getBoundingClientRect();
    if (zoom.s > 1.02) fit();
    else zoomAt(2.4, event.clientX - box.left, event.clientY - box.top, true);
  });
  $('controls-fit').onclick = () => fit();
  const zoomBy = (factor, animate) => { const {Vw, Vh} = dims(); zoomAt(zoom.s * factor, Vw / 2, Vh / 2, animate); };
  $('controls-zoom-in').onclick = () => zoomBy(1.5, 'quick');
  $('controls-zoom-out').onclick = () => zoomBy(1 / 1.5, 'quick');
  // Zoomed in, the mouse drags the photo; a press that does not move still picks the control under it.
  let drag = null, dragged = false;
  photo.addEventListener('pointerdown', event => {
    if (event.button || zoom.s < 1.02 || event.target.closest('.ctl-zoombar')) return;
    // Grabbed while it still glides or zooms: hold it where it is on screen, not where it was heading.
    const m = new DOMMatrix(getComputedStyle(layer).transform);
    Object.assign(zoom, {s: m.a, x: m.e, y: m.f});
    applyZoom(false);
    drag = {id: event.pointerId, x: event.clientX - zoom.x, y: event.clientY - zoom.y, sx: event.clientX, sy: event.clientY, vx: 0, vy: 0, t: event.timeStamp};
    dragged = false;
  });
  photo.addEventListener('pointermove', event => {
    if (!drag || event.pointerId !== drag.id) return;
    if (!dragged && Math.hypot(event.clientX - drag.sx, event.clientY - drag.sy) < 4) return;
    if (!dragged) { dragged = true; photo.setPointerCapture(drag.id); photo.classList.add('is-panning'); }
    const dt = Math.max(1, event.timeStamp - drag.t);  // Recent speed (px/ms), smoothed, for the glide on release.
    drag.vx = drag.vx * 0.5 + (event.clientX - drag.x - zoom.x) / dt * 0.5;
    drag.vy = drag.vy * 0.5 + (event.clientY - drag.y - zoom.y) / dt * 0.5;
    drag.t = event.timeStamp;
    zoom.x = event.clientX - drag.x;
    zoom.y = event.clientY - drag.y;
    applyZoom(false);
  });
  const endDrag = () => { drag = null; photo.classList.remove('is-panning'); };
  photo.addEventListener('pointerup', event => {
    // Let go while moving: it carries on a little and slows down (Apple's projection, deceleration 0.99).
    if (drag && dragged && event.timeStamp - drag.t < 80) {
      zoom.x += drag.vx * 1000 * 0.099;
      zoom.y += drag.vy * 1000 * 0.099;
      applyZoom('quick');
    }
    endDrag();
  });
  photo.addEventListener('pointercancel', endDrag);
  let framed = null;
  new ResizeObserver(() => {  // Shown for the first time: frame the whole controller. Window resized while zoomed: keep the same point in the middle.
    const now = dims();
    if (!now.Vw || (framed && now.W === framed.W && now.H === framed.H && now.Vw === framed.Vw && now.Vh === framed.Vh)) return;
    if (!framed || zoom.s < 1.02) fit(false);
    else {
      endDrag();
      const u = (framed.Vw / 2 - zoom.x) / (framed.W * zoom.s), v = (framed.Vh / 2 - zoom.y) / (framed.H * zoom.s);
      Object.assign(zoom, {x: now.Vw / 2 - u * now.W * zoom.s, y: now.Vh / 2 - v * now.H * zoom.s});
      applyZoom(false);
    }
    framed = now;
  }).observe(photo);

  function renderInspector() {
    const group = groups.find(g => g.id === view.selected);
    $('ctl-where').textContent = group ? `${deckText(group)} · ${group.category}` : filtering() ? 'No match' : 'Controls';
    $('ctl-title').textContent = group ? group.label : filtering() ? 'Try another word' : 'Pick a control';
    const rows = [];
    for (const control of group?.controls || []) {
      for (const shift of view.shift ? [true, false] : [false, true]) {
        const what = action(control, shift);
        if (!what) continue;
        const gesture = control.gesture.toLowerCase();
        rows.push([shift ? `SHIFT + ${gesture}` : gesture[0].toUpperCase() + gesture.slice(1), what]);
      }
    }
    $('ctl-actions').replaceChildren(...rows.map(([gesture, what]) => {
      const row = document.createElement('div');
      row.className = 'ctl-row';
      row.innerHTML = '<b></b><span></span>';
      row.firstChild.textContent = gesture;
      row.lastChild.textContent = what;
      return row;
    }));
    if (group?.controls.some(c => c.id.includes('.pads.'))) {
      const row = document.createElement('div');
      row.className = 'ctl-row';
      const name = djayPads() ? 'Pad mode' : 'Pad bank';
      row.innerHTML = `<b>${name}</b><select aria-label="${name}"></select>`;
      const select = row.querySelector('select');
      select.append(...banks().map(([value, label]) => new Option(label, value, false, value === bank()[0])));
      select.onchange = () => { view.bank = select.value; renderAll(); };
      $('ctl-actions').prepend(row);
    }
    $('ctl-note').textContent = group ? [...new Set(group.controls.map(c => c.notes).filter(Boolean))].join(' ')
      .replace(/pad bank/g, djayPads() ? 'pad mode' : 'pad bank')
      : filtering() ? '' : 'Point at a control on the photo, click it, or press it on the MX2 to see what it does in djay.';
    $('ctl-prev').disabled = $('ctl-next').disabled = !visible().length;
  }

  function renderResults() {
    const list = matches();
    const open = view.open && Boolean(view.query);
    results.hidden = !open;
    search.setAttribute('aria-expanded', String(open));
    if (!open) return;
    view.active = Math.min(view.active, Math.max(0, Math.min(8, list.length) - 1));
    results.replaceChildren(...list.slice(0, 8).map((same, i) => {
      const group = same[0], row = document.createElement('div');
      row.className = 'ctl-result' + (i === view.active ? ' is-active' : '');
      row.id = 'ctl-result-' + i;
      row.setAttribute('role', 'option');
      row.setAttribute('aria-selected', String(i === view.active));
      row.innerHTML = '<i></i><span><b></b><em></em><small></small></span>';
      row.querySelector('i').textContent = i + 1;
      row.querySelector('b').textContent = group.label;
      row.querySelector('em').textContent = ` · ${same.length > 1 ? 'Deck A & B' : deckText(group)} · ${group.controls[0].gesture.toLowerCase()}`;
      row.querySelector('small').textContent = action(group.controls[0], false) || '';
      row.onpointerdown = event => { event.preventDefault(); pick(i); };
      return row;
    }));
    if (!list.length) results.replaceChildren(Object.assign(document.createElement('p'), {className: 'ctl-empty', textContent: 'No control matches. Try another word.'}));
    if (list.length) search.setAttribute('aria-activedescendant', 'ctl-result-' + view.active);
    else search.removeAttribute('aria-activedescendant');
  }

  function renderHead() {
    const count = matches().length;
    $('controls-sentence').textContent = follow.on
      ? (follow.live ? 'Following the MX2: press any control to look it up.' : 'Following the MX2: start the connection to see your presses.')
      : view.query ? `${count} control${count === 1 ? '' : 's'} match “${search.value.trim()}”.${count ? ' Return opens the first.' : ''}`
      : 'Every control and what it does in djay. Hover, or press it on the MX2.';
    $('controls-caption').textContent = follow.on ? 'Live from the MX2. The last control you touched stays selected.'
      : filtering() ? 'Numbers match the results list.' : 'Controller photograph: Native Instruments. Assignments are a community adaptation for djay.';
    const cats = new Set(visible().map(g => g.category));
    const lit = view.category === 'All' && view.query && cats.size === 1 ? [...cats][0] : view.category;
    document.querySelectorAll('#controls-chips button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.category === lit)));
    document.querySelectorAll('[data-ctl-layer]').forEach(b => b.setAttribute('aria-checked', String((b.dataset.ctlLayer === 'shift') === view.shift)));
  }

  window.controlsRender = () => { renderAll(); window.controlsPads(); };  // The floating window calls it when the options change.
  function renderAll() {
    const list = visible();
    if (filtering() && list.length && !list.some(g => g.id === view.selected)) view.selected = list[0].id;
    renderHead();
    renderMarks();
    renderInspector();
    renderResults();
    if (typeof lastState !== 'undefined' && lastState && page === 'controls') renderStatus(lastState);
  }

  window.controlsStatus = () => {
    if (follow.on) return follow.live ? ['ok', 'Live', `${lastState?.connection_mode === 'midi' ? 'MIDI' : 'Native'} connection running`]
      : ['warn', 'Not live', 'Start the connection to follow the MX2'];
    if (view.query) return ['', `${matches().length} match${matches().length === 1 ? '' : 'es'}`, '↑ ↓ to move · Return to open · Esc to close'];
    return ['', `${controlCount} controls · ${groups.length} locations`, `${djayPads() ? 'Pad mode' : 'Pad bank'}: ${bank()[1]}`];
  };

  function select(group) {
    if (!group) return;
    view.selected = group.id;
    view.hover = null;
    renderAll();
  }
  function step(direction) {
    const list = visible();
    if (!list.length) return;
    const at = list.findIndex(g => g.id === view.selected);
    const group = at < 0 ? list[direction > 0 ? 0 : list.length - 1] : list[(at + direction + list.length) % list.length];
    select(group);
    focusOn(group);
  }
  function pick(i) {
    const same = matches()[i];
    if (!same) return;
    view.open = false;
    select(same[0]);
    focusOn(same[0]);
  }

  // The pointer finds the nearest control within its own size, so the photo needs no visible hotspots.
  function groupAt(event) {
    const box = photo.getBoundingClientRect();
    const {W, H} = dims();
    const x = (event.clientX - box.left - zoom.x) / zoom.s / W * 1280;
    const y = (event.clientY - box.top - zoom.y) / zoom.s / H * 720;
    let best = null, bestDistance = Infinity, bestArea = Infinity;
    for (const group of filtering() ? visible() : groups) {
      const p = group.position, [w, h] = size(p);
      // Knobs and jogs are round: a box would let the jog's corners swallow the buttons beside it.
      const distance = p.shape === 'rect'
        ? Math.hypot(Math.max(0, Math.abs(x - p.x) - w / 2), Math.max(0, Math.abs(y - p.y) - h / 2))
        : Math.max(0, Math.hypot(x - p.x, y - p.y) - w / 2);
      // Inside two controls at once (a button over the jog's rim): the smaller one is the one aimed at.
      if (distance < 14 && (distance < bestDistance || (distance === bestDistance && w * h < bestArea))) {
        [best, bestDistance, bestArea] = [group, distance, w * h];
      }
    }
    return best;
  }
  photo.addEventListener('pointermove', event => {
    if (drag || event.target.closest('.ctl-zoombar')) return;
    const id = groupAt(event)?.id || null;
    photo.style.cursor = id ? 'pointer' : zoom.s > 1.02 ? 'grab' : '';
    if (id !== view.hover) { view.hover = id; renderMarks(); }
  });
  photo.addEventListener('pointerleave', () => { view.hover = null; renderMarks(); });
  photo.addEventListener('click', event => {
    if (dragged) { dragged = false; return; }  // The end of a drag is not a pick.
    if (!event.target.closest('.ctl-zoombar')) select(groupAt(event));
  });

  search.addEventListener('input', () => {
    view.query = search.value.trim().toLowerCase();
    view.open = true;
    view.active = 0;
    renderAll();
  });
  search.addEventListener('focus', () => { view.open = true; renderResults(); });
  document.addEventListener('pointerdown', event => {  // Not on blur: switching apps keeps the list open.
    if (view.open && !event.target.closest('.head-tools')) { view.open = false; renderResults(); }
  });
  search.addEventListener('keydown', event => {
    const count = Math.min(8, matches().length);
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      view.open = true;
      view.active = count ? (view.active + (event.key === 'ArrowDown' ? 1 : -1) + count) % count : 0;
      renderResults();
    } else if (event.key === 'Enter') {
      event.preventDefault();
      pick(view.active);
    } else if (event.key === 'Escape') {
      event.stopPropagation();
      if (view.open && view.query) { view.open = false; renderResults(); }
      else { search.value = ''; view.query = ''; search.blur(); renderAll(); }
    }
  });
  document.addEventListener('keydown', event => {
    if (page !== 'controls' || ['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement?.tagName)) return;
    // Keyboard zoom is instant: it repeats, and a camera move on every press would lag behind.
    if (!event.metaKey && !event.ctrlKey && !event.altKey && ['+', '=', '-', '0'].includes(event.key)) {
      event.preventDefault();
      if (event.key === '0') fit(false); else zoomBy(event.key === '-' ? 1 / 1.5 : 1.5, false);
      return;
    }
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') { event.preventDefault(); step(event.key === 'ArrowRight' ? 1 : -1); }
  });
  $('ctl-prev').onclick = () => step(-1);
  $('ctl-next').onclick = () => step(1);
  document.querySelectorAll('[data-ctl-layer]').forEach(b => b.addEventListener('click', () => {
    view.shift = b.dataset.ctlLayer === 'shift';
    renderAll();
  }));
  $('controls-chips').append(...CATEGORIES.map(category => {
    const chip = Object.assign(document.createElement('button'), {type: 'button', className: 'ctl-chip', textContent: category});
    chip.dataset.category = category;
    chip.onclick = () => {
      view.category = category;
      renderAll();
      if (category === 'All') fit(); else frame(visible());
    };
    return chip;
  }));

  /* Follow the MX2: the bridge reports the last control pressed or moved (get_pad_live().touched). */
  async function followTick() {
    if (!follow.on || page !== 'controls' || document.hidden) return;
    const live = await window.pywebview?.api?.get_pad_live?.();
    const was = follow.live;
    follow.live = Boolean(live);
    const touched = live?.touched;
    if (follow.seq === null) follow.seq = touched?.[2] ?? 0;  // What was touched before Follow turned on is not news.
    else if (touched && touched[2] !== follow.seq) {
      follow.seq = touched[2];
      const group = groups.find(g => g.controls.some(c => c.id === touched[0]));
      if (group) {
        view.shift = Boolean(touched[1]);
        view.category = 'All';
        const gesture = group.controls.find(c => c.id === touched[0]).gesture;  // Knobs turn, faders move, jogs are touched.
        const verb = gesture === 'Rotate' ? 'turned' : gesture === 'Move' ? 'moved' : gesture.startsWith('Touch') ? 'touched' : 'pressed';
        $('controls-live-text').textContent = `You ${verb} ${group.label}${touched[1] ? ' with SHIFT' : ''}`;
        $('controls-live').hidden = false;
        select(group);
        return;
      }
    }
    if (was !== follow.live) renderAll();
  }
  function setFollow(on) {
    follow.on = on;
    follow.seq = null;
    if (on) { search.value = ''; view.query = ''; view.category = 'All'; fit(); }  // Following shows one control at a time.
    $('controls-follow').checked = $('sb-follow-input').checked = on;
    $('controls-live').hidden = true;
    clearInterval(follow.timer);
    if (on) follow.timer = setInterval(followTick, 150);
    renderAll();
  }
  $('controls-follow').onchange = () => setFollow($('controls-follow').checked);
  $('sb-follow-input').onchange = () => setFollow($('sb-follow-input').checked);

  fetch('controls.json').then(response => response.json()).then(data => {
    const byPlace = new Map();
    controlCount = data.controls.length;
    for (const control of data.controls) {
      const key = `${control.position.x},${control.position.y}`;
      if (!byPlace.has(key)) byPlace.set(key, {id: control.id, label: control.label, category: control.category, position: control.position, controls: []});
      byPlace.get(key).controls.push(control);
    }
    groups = [...byPlace.values()];
    for (const group of groups) {
      const wheel = group.controls.find(c => c.id.endsWith('.jogwheel'));
      if (wheel) Object.assign(group, {label: 'JOG WHEEL', position: wheel.position});
    }
    renderAll();
    fit(false);
    const img = photo.querySelector('img');
    img.decode().then(() => { sampleColors(img); renderMarks(); }).catch(() => {});
  }).catch(() => { $('ctl-title').textContent = 'Could not load the controls.'; });
})();
