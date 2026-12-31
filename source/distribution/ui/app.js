'use strict';

let lastState = null;
let polling = false;
let stopRequested = false;
let quitting = false;
let quitPollTimer = null;
const $ = id => document.getElementById(id);
const api = () => window.pywebview?.api;
const systemLight = matchMedia('(prefers-color-scheme: light)');
let appearance = 'system';

function applyAppearance(choice = appearance) {
  appearance = choice || 'system';
  const theme = appearance === 'system' ? (systemLight.matches ? 'light' : 'dark') : appearance;
  document.querySelectorAll('[data-appearance]').forEach(button =>
    button.setAttribute('aria-checked', String(button.dataset.appearance === appearance)));
  if (document.documentElement.dataset.theme === theme && applyAppearance.sent === theme) return;
  document.documentElement.dataset.theme = theme;
  applyAppearance.sent = theme;
  api()?.set_chrome?.(theme);  // Windows paints its title bar to match.
}
systemLight.addEventListener('change', () => applyAppearance());

function toast(message) {
  $('toast').textContent = message;
  $('toast').hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { $('toast').hidden = true; }, 6500);
}
// The toast lets clicks through; it fades while the pointer is over it so nothing under it is hidden.
document.addEventListener('pointermove', event => {
  const box = $('toast').getBoundingClientRect();
  $('toast').classList.toggle('is-peek', event.clientX >= box.left && event.clientX <= box.right && event.clientY >= box.top && event.clientY <= box.bottom);
});

/* Pages: one visible at a time, picked in the sidebar. Only confirmations and quitting use a dialog. */
let page = 'connection';
let previousPage = 'connection';
function show(name) {
  if (name === page) return;
  previousPage = page;
  page = name;
  document.querySelectorAll('.page').forEach(section => { section.hidden = section.id !== 'page-' + name; });
  document.querySelectorAll('.nav [data-nav]').forEach(button => {
    if (button.dataset.nav === name) button.setAttribute('aria-current', 'page'); else button.removeAttribute('aria-current');
  });
  if (lastState) renderStatus(lastState);
  if (name === 'show') buildPicker();
  PadMemory.setVisible(name === 'bonus');
  if (name === 'pads') loadPadEditor();
  if (name === 'controls') window.controlsPads?.();  // The pad engine or layout may have changed elsewhere.
  if (name === 'options') spyOptions();
  closeMenu();
}

/* Pads page: a mirror of one MX2 deck (design canvas "Pads page redesign", mockup A). Companion's banks are fixed;
   with Traktor or djay Pro, djay plays the pads and each pad's action can be changed. Pressing a pad on the MX2
   selects it here (get_pad_live, the bridge's pads_surface). */
const PAD_FACTS = {  // The facts bar: what each choice gives, in two lines.
  companion: ['4 fixed banks', 'Works in MIDI and Native. djay’s pad screen doesn’t follow.'],
  djay: ['9 modes in djay’s colors', 'djay’s pad screen follows the MX2. Needs Native mode.'],
};
const PAD_NAMES = {companion: 'Companion', djay: 'djay', traktor: 'djay with the Traktor layout'};
const PAD_SAVE_TITLES = {companion: 'Let Companion play the pads?', djay: 'Let djay play the pads?', traktor: 'Use the Traktor layout?'};
let padEditor = null, padLive = null, lastTouch = null;
let padPreview = null;  // A choice shown on Pads but not saved: it needs a new djay mapping, so Save asks first.
const padView = {deck: 0, mode: null, layer: 'normal', pad: 0, button: 0};

async function loadPadEditor() {
  if (!api()) return;
  padEditor = await api().get_pad_editor(padEngine());
  const modes = padEditor.modes.map(m => `<option value="${m.id}">${m.label}</option>`).join('');
  $('button-mode').innerHTML = modes;
  $('button-mode-shift').innerHTML = modes + `<option value="magic_cues">${MAGIC_CUES.label}</option>`;
  $('pad-action').innerHTML = padEditor.groups.map(g => `<optgroup label="${g.group}">`
    + g.actions.map(a => `<option value="${a.id}">${a.label}</option>`).join('') + '</optgroup>').join('');
  renderPads.key = null;  // The menus were just rebuilt on their first choice: set them again even if nothing else changed.
  renderPads();
}
const savedEngine = () => lastState?.options?.pad_engine || 'companion';
const padEngine = () => padPreview || savedEngine();
const modeInfo = id => id === 'magic_cues' ? MAGIC_CUES : padEditor?.modes.find(m => m.id === id) || {label: id, color: 'blue'};
const actionLabel = id => padEditor?.groups.flatMap(g => g.actions).find(a => a.id === id)?.label || id;
function buttonModes(index) {
  const [name] = PAD_BUTTONS[index];
  return [lastState?.options?.[`djay_${name}`], lastState?.options?.[`djay_${name}_shift`]];
}
function liveMode(deck) {  // The mode the deck is in on the controller: a bank index (Companion) or a djay mode id.
  if (!padLive || padPreview) return null;  // The controller plays the saved choice, not the preview.
  return padEngine() === 'companion' ? padLive.pad_mode[deck] : padEditor?.modes[padLive.djay_mode[deck]]?.id;
}
function renderPads() {
  const engine = padEngine(), companion = engine === 'companion';
  if (!companion && !padEditor) return;
  // Polled every 120 ms: rebuild only when something shown changed, so hover, press and focus survive.
  const key = JSON.stringify([engine, padPreview, padView, padLive, padEditor?.layout, PAD_BUTTONS.map((_, i) => buttonModes(i))]);
  if (key === renderPads.key) return;
  renderPads.key = key;
  const refocus = document.activeElement?.closest?.('#pads, #mode-buttons') ? document.activeElement.className : null;
  if (companion ? typeof padView.mode !== 'number' : typeof padView.mode !== 'string') padView.mode = companion ? 0 : buttonModes(0)[0];
  [$('pads-fact-title').textContent, $('pads-fact-note').textContent] = PAD_FACTS[companion ? 'companion' : 'djay'];
  $('pads-swatch').replaceChildren(...(companion ? COMPANION_BANKS : padEditor.modes).map(({color}) => {
    const chip = document.createElement('i');
    chip.style.background = `var(--led-${color})`;
    return chip;
  }));
  $('pads-traktor-row').hidden = companion;
  const live = liveMode(padView.deck), held = (padLive?.held || []).filter(([d]) => d === padView.deck).map(([, p]) => p);
  $('mode-buttons').replaceChildren(...PAD_BUTTONS.map(([name, label], i) => {
    const button = document.createElement('div');
    button.className = 'mode-button';
    const [main, alt] = companion ? [i, null] : buttonModes(i);
    const info = companion ? COMPANION_BANKS[i] : modeInfo(main);
    button.style.setProperty('--mode', `var(--led-${info.color})`);
    const pick = document.createElement('button');
    pick.type = 'button';
    pick.className = 'mode-main' + (padView.mode === main ? ' is-selected' : '') + (live === main ? ' is-live' : '');
    pick.innerHTML = `<span>${label}</span><b>${info.label}</b>`;
    pick.onclick = () => { Object.assign(padView, {mode: main, pad: 0, button: i}); renderPads(); };
    button.append(pick);
    if (!companion) {
      const second = document.createElement('button');
      second.type = 'button';
      second.className = 'mode-alt' + (padView.mode === alt ? ' is-selected' : '') + (live === alt ? ' is-live' : '');
      second.style.setProperty('--mode', `var(--led-${modeInfo(alt).color})`);
      second.textContent = `⇧ ${modeInfo(alt).label}`;
      second.setAttribute('aria-label', `SHIFT + ${label}: ${modeInfo(alt).label}`);
      second.onclick = () => { Object.assign(padView, {mode: alt === 'magic_cues' ? main : alt, pad: 0, button: i}); renderPads(); };
      button.append(second);
    }
    return button;
  }));
  const info = companion ? COMPANION_BANKS[padView.mode] : modeInfo(padView.mode);
  const actions = companion ? null : padEditor.layout[padView.mode][padView.layer];
  const labels = companion ? info[padView.layer] : actions.map((a, i) => stemHold(engine, i) && a === 'none'
    ? `Hold: ${STEM_HOLD[i - 4]} volume` : actionLabel(a));
  $('pads').style.setProperty('--mode', `var(--led-${info.color})`);
  $('pads').replaceChildren(...labels.map((label, i) => {
    const pad = document.createElement('button');
    pad.type = 'button';
    pad.className = 'pad' + (i === padView.pad ? ' is-selected' : '') + (held.includes(i) ? ' is-held' : '')
      + (actions && actions[i] === 'none' && !label.startsWith('Hold') ? ' is-empty' : '');
    pad.innerHTML = `<span>${i + 1}</span><b></b>`;
    pad.querySelector('b').textContent = label;
    pad.onclick = () => { padView.pad = i; renderPads(); };
    return pad;
  }));
  $('pads-shift').setAttribute('aria-pressed', String(padView.layer === 'shift'));
  document.querySelectorAll('input[name="pad-deck"]').forEach(r => { r.checked = Number(r.value) === padView.deck; });
  // Two buttons can open the same mode: keep the one that was clicked.
  const owner = companion ? padView.mode : buttonModes(padView.button).includes(padView.mode) ? padView.button
    : PAD_BUTTONS.findIndex((_, i) => buttonModes(i).includes(padView.mode));
  $('button-editor').hidden = companion || owner < 0;
  if (!companion && owner >= 0) {
    $('button-kicker').textContent = `${PAD_BUTTONS[owner][1]} BUTTON`;
    [$('button-mode').value, $('button-mode-shift').value] = buttonModes(owner);
    $('button-mode').dataset.option = `djay_${PAD_BUTTONS[owner][0]}`;
    $('button-mode-shift').dataset.option = `djay_${PAD_BUTTONS[owner][0]}_shift`;
  }
  const label = labels[padView.pad];
  $('pad-kicker').textContent = `${padView.deck ? 'RIGHT' : 'LEFT'} · ${padView.layer === 'shift' ? 'SHIFT + ' : ''}PAD ${padView.pad + 1} · ${info.label.toUpperCase()}`;
  $('pad-title').textContent = label;
  const shiftCue = label.startsWith('SHIFT Cue') ? 'With djay’s Shift + Hot Cue setting on (Settings → MIDI Devices → Phrase Triggers), a short press pre-triggers or pre-aligns the cue; hold SHIFT and the pad longer to delete it. ' : '';
  $('pad-body').textContent = shiftCue + (companion ? 'Companion’s banks are fixed. Choose djay to change what a pad does.'
    : label.startsWith('Hold') ? 'Hold this pad and turn LOOP MOVE: the stem’s volume follows. Traktor’s gesture.'
    : `What this pad does in ${info.label}. Changes reach djay when you install.`);
  $('pad-action-field').hidden = $('pad-editor-reset').hidden = companion;
  if (!companion) $('pad-action').value = actions[padView.pad];
  for (const id of ['pad-action', 'pad-editor-reset', 'button-mode', 'button-mode-shift']) $(id).disabled = Boolean(padPreview);
  $('pad-preview-note').hidden = !padPreview || companion;
  document.querySelector('#button-editor .inspector-note').hidden = Boolean(padPreview);
  if (refocus) document.querySelector(`#pads .is-selected, #mode-buttons .is-selected`)?.focus();
  $('pads-hint').textContent = padLive ? 'Press a pad on the MX2 to select it here.' : 'Start the connection to follow the MX2 here.';
}
const stemHold = (engine, pad) => engine === 'traktor' && padView.mode === 'neural_mix' && padView.layer === 'normal' && pad >= 4;

async function pollPads() {
  if (page !== 'pads' || document.hidden || !api() || pollPads.busy) return;
  pollPads.busy = true;  // A slow answer must not stack calls every 120 ms.
  try {
    padLive = await api().get_pad_live();
    const touch = padLive?.touch;
    if (touch && lastTouch && touch[3] !== lastTouch[3]) {  // A new press on the controller: follow it.
      const [deck, pad, shift] = touch;
      Object.assign(padView, {deck, pad, layer: shift ? 'shift' : 'normal'});
      const mode = liveMode(deck);
      if (mode !== null && mode !== undefined) padView.mode = mode;
    }
    lastTouch = touch || lastTouch;
    renderPads();
  } catch {} finally { pollPads.busy = false; }  // The next tick retries, as poll() does.
}
setInterval(pollPads, 120);

$('pads-shift').onclick = () => { padView.layer = padView.layer === 'shift' ? 'normal' : 'shift'; renderPads(); };
document.querySelectorAll('input[name="pad-deck"]').forEach(radio => {
  radio.onchange = () => { padView.deck = Number(radio.value); renderPads(); };
});
['button-mode', 'button-mode-shift'].forEach(id => {
  $(id).onchange = async () => {
    const mode = $($(id).value === 'magic_cues' ? 'button-mode' : id).value;  // Read now: a refresh during the call resets the menus.
    await call('set_option', $(id).dataset.option, $(id).value);
    padView.mode = mode;  // Follow the button to its new mode, so its editor stays under the pointer.
    renderPads();
  };
});
$('pad-action').onchange = async () => {
  await call('set_pad_action', padView.mode, padView.layer, padView.pad, $('pad-action').value);
  await loadPadEditor();
};
$('pad-editor-reset').onclick = async () => { await call('reset_pads', padView.mode); await loadPadEditor(); };
$('pad-editor-install').onclick = () => call('import_mapping');
/* Choosing only previews (nothing changes on the MX2); Save asks whether to install the new djay mapping now. */
async function showPadChoice(choice) {
  padPreview = choice === savedEngine() ? null : choice;
  padView.mode = null;
  if (choice !== 'companion') await loadPadEditor(); else renderPads();  // Each preset has its own layout.
  if (lastState) render(lastState);
}
document.querySelectorAll('input[name="pad-preset"]').forEach(radio => {
  radio.onchange = () => showPadChoice(radio.value === 'companion' ? 'companion' : $('pads-traktor').checked ? 'traktor' : 'djay');
});
$('pads-traktor').onchange = async () => {
  await showPadChoice($('pads-traktor').checked ? 'traktor' : 'djay');
  Object.assign(padView, {mode: 'neural_mix', layer: 'normal'});  // Show the Stems pads: that is where the layouts differ most.
  renderPads();
};
$('pads-discard').onclick = () => showPadChoice(savedEngine());
$('pads-save').onclick = () => {
  $('pads-save-title').textContent = PAD_SAVE_TITLES[padPreview];
  openDialog('pads-save-dialog');
};
async function savePadChoice(install) {
  const choice = padPreview;
  closeDialog();
  const result = await call('set_option', 'pad_engine', choice);
  if (!result?.ok) return;
  lastState.options.pad_engine = choice;  // Until the next poll, so the page doesn't flick back.
  padPreview = null;
  renderPads.key = null;
  renderPads();
  render(lastState);
  if (install) await call('import_mapping');
}
$('pads-save-later').onclick = () => savePadChoice(false);
$('pads-save-now').onclick = () => savePadChoice(true);
$('options-install').onclick = () => call('import_mapping');

function openDialog(id) {
  $(id).hidden = false;
  openDialog.opener = document.activeElement;
  ($(id).querySelector('[data-close]') || $(id)).focus();
}
function closeDialog() {
  const open = document.querySelector('#confirm-remove:not([hidden]), #confirm-reset:not([hidden]), #update-dialog:not([hidden]), #pads-save-dialog:not([hidden]), #access-dialog:not([hidden])');
  if (!open) return false;
  open.hidden = true;
  openDialog.opener?.focus?.();
  return true;
}

/* djay's effect names: macOS refuses them without asking, so Companion says it, once each time it opens. */
function checkAccess(state) {
  if (!state.djay_blocked) {
    if (checkAccess.said) {  // Allowed since: say it, and stop waiting.
      if (!$('access-dialog').hidden) closeDialog();
      toast('Allowed. The overlay shows djay’s effect names.');
      checkAccess.said = false;
    }
  } else if (!checkAccess.said && !quitting && !document.querySelector('.dialog-wrap:not([hidden])')) {
    checkAccess.said = true;
    accessWaits(false);
    openDialog('access-dialog');
  }
}
function accessWaits(on) {  // System Settings is open: the dialog closes by itself once the switch is on.
  $('access-open').setAttribute('aria-busy', String(on));
  $('access-open').textContent = on ? 'Waiting for the switch…' : 'Open System Settings';
}
$('access-open').onclick = async () => {
  accessWaits(true);
  if (!(await call('open_privacy'))?.ok) accessWaits(false);
};

/* Updates: looked for once when Companion opens (if Automatic updates is on), or with the button. */
let presentedUpdate = null;
let updateLoading = false;
async function showUpdateDetails(version) {
  if (!api() || quitting || updateLoading || !$('confirm-remove').hidden) return;
  updateLoading = true;
  try {
    const details = await api().get_update_details();
    if (!details?.ok || details.version !== version) return;
    presentedUpdate = version;
    $('update-versions').textContent = 'You have ' + lastState.version + '. Version ' + version + ' is available.';
    // Release notes are remote text: shown as text, never as HTML. Details opens every note, minor changes included.
    const major = details.major?.length ? details.major : ['See Details for what changed.'];
    $('update-major').replaceChildren(...major.map(text => Object.assign(document.createElement('li'), {textContent: text})));
    openDialog('update-dialog');
  } catch (error) {
    presentedUpdate = version;
    toast('Could not open the update. Try again.');
  } finally {
    updateLoading = false;
  }
}

function renderUpdate(state) {
  const update = state.update || {};
  const installer = state.installer || {};
  const available = update.status === 'available';
  const checking = update.status === 'checking' || Boolean(installer.busy);
  const running = Boolean(state.bridge?.running);
  const phase = available ? installer.phase : null;
  $('update-version').textContent = 'Version ' + state.version;
  $('check-update').disabled = checking;
  $('check-update').textContent = checking ? 'Checking…' : available ? 'See what’s new' : 'Check for updates';
  $('update-message').textContent = available ? 'Version ' + update.version + (phase === 'downloading' ? ' is downloading…'
      : phase === 'ready' ? ' is ready. It installs when you quit Companion.' : ' is available.')
    : update.status === 'current' ? 'You have the latest version.'
    : update.status === 'unavailable' ? 'Couldn’t check for updates. Try again later.'
    : checking ? 'Checking…' : 'Companion checks when it opens.';
  $('auto-update-note').textContent = installer.available
    ? 'When Companion opens, download a new version and install it when you quit.'
    : 'Look for a new version when Companion opens.';
  $('sidebar-update').hidden = !available;
  $('sidebar-update').textContent = !available ? '' : phase === 'downloading' ? 'Downloading ' + update.version + '…'
    : phase === 'ready' ? update.version + ' ready to install' : 'Update to ' + update.version;
  $('install-update').hidden = !installer.available;
  $('install-update').disabled = running;
  $('install-update').setAttribute('aria-busy', String(Boolean(installer.busy)));
  $('install-update').textContent = installer.waiting ? 'Installing next…' : installer.busy ? 'Opening…'
    : phase === 'ready' ? 'Install and reopen' : 'Install update';
  // Always say what the update is doing, and why the button is off.
  const said = !installer.available ? '' : running ? 'Stop the connection to install this update.'
    : installer.waiting ? 'Downloading. The install window opens when it is done.'
    : phase === 'downloading' ? 'Downloading ' + update.version + '…'
    : phase === 'ready' ? 'Downloaded. Install it now, or it installs when you quit Companion.'
    : phase === 'failed' ? 'The download stopped. Check your internet connection, then try again.' : '';
  if ($('update-state-text').textContent !== said) $('update-state-text').textContent = said;
  $('update-state').hidden = !said;
  $('update-state').dataset.phase = running ? '' : phase || '';
  $('update-bar').hidden = phase !== 'downloading' && !installer.waiting;
  if (renderUpdate.waiting && !installer.waiting && installer.busy && !$('update-dialog').hidden) closeDialog();  // The install window is open.
  renderUpdate.waiting = Boolean(installer.waiting);
  // Pop the notes once: at launch only while idle; always after a manual check.
  if (available && update.version !== presentedUpdate && (!state.bridge?.running || update.manual)) showUpdateDetails(update.version);
}

/* Light show page (v2, canvas L4 and L6): shows sit where the MX2 control that picks them sits. While a show plays with
   Interactive on, the page turns into a map of what each control does. */
const photo = new Image();
photo.src = 'mx2.png';
const showMode = () => Number(lastState?.options?.show_mode ?? 0);
let lastPattern = 1;  // Where Shuffle off lands.
let hoverMode = null;

async function selectMode(mode) {
  if (mode) lastPattern = mode;
  if (lastState?.options) lastState.options.show_mode = mode;
  renderPicker();
  const result = await call('set_option', 'show_mode', mode);
  if (!result?.ok && lastState) render(lastState);
}

/* Draws one frame cropped to the controller body (934 x 604 of the 1280 x 720 photo frame). */
const fullFrame = document.createElement('canvas');
function drawCropped(canvas, mode, t) {
  const k = canvas.width / 934;
  fullFrame.width = Math.round(1280 * k);
  fullFrame.height = Math.round(720 * k);
  LightShow.draw(fullFrame, mode, t, photo);
  const ctx = canvas.getContext('2d');
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(fullFrame, 172 * k, 58 * k, canvas.width, canvas.height, 0, 0, canvas.width, canvas.height);
}

/* Colour family of a show, measured from its own frames (canvas L5): Warm, Cool or Full spectrum. */
const families = {};
function family(mode) {
  if (!mode) return 'every show';
  if (families[mode]) return families[mode];
  const hues = new Set();
  for (let t = 0; t < 6; t += .25) {
    for (const value of Object.values(LightShow.frame(mode, t))) {
      if (!value || !value[1]) continue;
      const [r, g, b] = LightShow.RGB[value[0]].slice(1).match(/../g).map(c => parseInt(c, 16) / 255);
      const max = Math.max(r, g, b), min = Math.min(r, g, b);
      if (max === 0 || (max - min) / max <= .2) continue;
      const h = max === r ? (g - b) / (max - min) : max === g ? 2 + (b - r) / (max - min) : 4 + (r - g) / (max - min);
      hues.add(Math.round((h * 60 + 360) % 360));
    }
  }
  const all = [...hues];
  return families[mode] = all.every(h => h < 65 || h > 330) ? 'Warm' : all.every(h => h > 90 && h < 335) ? 'Cool' : 'Full spectrum';
}

/* Show order: slot n (Deck A pads 1-8, Deck B pads 1-8, FILTER, then CUE ◀ ▶ only) opens show_order[n - 1].
   Dragging a tile onto another swaps the two shows, and the bridge picks the new order up live. */
const defaultOrder = () => LightShow.MODES.map((_, i) => i + 1);
const showOrder = () => {
  const order = lastState?.options?.show_order;
  return Array.isArray(order) && order.length === LightShow.MODES.length ? order : defaultOrder();
};
const tiles = [];
let dragEnded = 0;
const boardSlots = () => [...$('board-a').children, ...$('board-b').children,
  ...[...$('board-more').querySelectorAll('.board-pad')].filter(pad => pad.dataset.mode !== '0')];
function layoutBoard() {
  const order = showOrder(), byMode = mode => tiles[mode];
  if (boardSlots().map(pad => Number(pad.dataset.mode)).join() === order.join()) return;
  $('board-a').replaceChildren(...order.slice(0, 8).map(byMode));
  $('board-b').replaceChildren(...order.slice(8, 16).map(byMode));
  $('board-more').querySelectorAll('.board-pad').forEach(pad => pad.remove());
  $('board-more').append(tiles[0], ...order.slice(16).map(byMode));
  renumberBoard();
}
function renumberBoard() {
  boardSlots().forEach((pad, i) => { pad.querySelector('small').textContent = i < 16 ? i % 8 + 1 : ''; });
  $('show-order-reset').hidden = showOrder().join() === defaultOrder().join();
  if (lastState) renderCaption();
}
async function saveOrder() {
  const order = boardSlots().map(pad => Number(pad.dataset.mode));
  if (lastState?.options) lastState.options.show_order = order;
  renumberBoard();
  const result = await call('set_option', 'show_order', order);
  if (!result?.ok) { toast(result?.message || 'Could not save the show order.'); poll(); }
}
function swapTiles(a, b) {
  const from = new Map([a, b].map(pad => [pad, pad.getBoundingClientRect()]));
  a.style.transform = '';
  const mark = document.createComment('');
  a.replaceWith(mark); b.replaceWith(a); mark.replaceWith(b);
  for (const [pad, rect] of from) {  // FLIP: both tiles glide from where they were to their new slot.
    const to = pad.getBoundingClientRect();
    pad.animate([{transform: `translate(${rect.left - to.left}px, ${rect.top - to.top}px)`}, {transform: 'none'}],
      {duration: 260, easing: 'cubic-bezier(.23, 1, .32, 1)'});
  }
  saveOrder();
}
function dragTiles() {
  const board = $('show-board');
  let drag = null;
  const end = event => {
    if (!drag || event.pointerId !== drag.id) return;
    const {pad, moved, over} = drag;
    drag = null;
    board.classList.remove('is-sorting');
    pad.classList.remove('is-dragging');
    over?.classList.remove('is-target');
    if (!moved) return;
    dragEnded = performance.now();
    if (over && event.type === 'pointerup') return swapTiles(pad, over);
    const from = pad.style.transform;  // No target: back to its slot, from where it was let go.
    pad.style.transform = '';
    pad.animate([{transform: from}, {transform: 'none'}], {duration: 220, easing: 'cubic-bezier(.23, 1, .32, 1)'});
  };
  board.addEventListener('pointerdown', event => {
    const pad = event.target.closest('.board-pad');
    if (drag || !pad || pad.dataset.mode === '0' || event.button !== 0) return;
    drag = {pad, id: event.pointerId, x: event.clientX, y: event.clientY, moved: false, over: null};
  });
  board.addEventListener('pointermove', event => {
    if (!drag || event.pointerId !== drag.id) return;
    const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
    if (!drag.moved) {
      if (Math.hypot(dx, dy) < 6) return;  // A plain click still picks the show.
      drag.moved = true;
      drag.pad.setPointerCapture(drag.id);
      drag.pad.classList.add('is-dragging');
      board.classList.add('is-sorting');
      hoverMode = null;
    }
    drag.pad.style.transform = `translate(${dx}px, ${dy}px) scale(1.04)`;
    const over = document.elementsFromPoint(event.clientX, event.clientY)
      .map(el => el.closest?.('.board-pad')).find(el => el && el !== drag.pad && el.dataset.mode !== '0') || null;
    if (over !== drag.over) {
      drag.over?.classList.remove('is-target');
      over?.classList.add('is-target');
      drag.over = over;
    }
  });
  board.addEventListener('pointerup', end);
  board.addEventListener('pointercancel', end);
  $('show-order-reset').onclick = async () => {
    if (lastState?.options) lastState.options.show_order = defaultOrder();
    layoutBoard();
    renumberBoard();
    await call('set_option', 'show_order', defaultOrder());
  };
}

function buildPicker() {
  const count = LightShow.MODES.length;
  if (!$('board-a').childElementCount) {
    const range = (from, to) => Array.from({length: to - from + 1}, (_, i) => from + i);
    const tile = mode => {
      const pad = document.createElement('button');
      pad.type = 'button';
      pad.className = 'board-pad';
      pad.dataset.mode = mode;
      pad.innerHTML = '<span class="pad-thumb"><canvas width="150" height="97" aria-hidden="true"></canvas><small></small><em></em></span><span class="pad-name"></span>';
      pad.querySelector('small').textContent = mode || '';
      pad.querySelector('.pad-name').textContent = LightShow.name(mode);
      pad.title = `${LightShow.name(mode)}: ${LightShow.BLURBS[mode] || ''}`;
      pad.onclick = () => { if (performance.now() - dragEnded > 250) selectMode(mode); };
      pad.onkeydown = event => {  // Alt + arrows: swap with the next or previous slot, for keyboards.
        const step = {ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1}[event.key];
        const slots = boardSlots(), at = slots.indexOf(pad);
        if (!event.altKey || !step || at < 0 || !slots[at + step]) return;
        event.preventDefault();
        swapTiles(pad, slots[at + step]);
        pad.focus();
      };
      pad.onpointerenter = () => { hoverMode = mode || null; renderCaption(); };
      pad.onpointerleave = () => { hoverMode = null; renderCaption(); };
      return pad;
    };
    tiles.push(...range(0, count).map(tile));
    layoutBoard();
    dragTiles();
    $('show-shuffle').onchange = () => selectMode($('show-shuffle').checked ? 0 : lastPattern);
    $('show-play').onclick = () => call('play_show', !lastState?.live_show_mode);
    const marks = [['19.8', '90.2', 'Pick a show'], ['5.2', '80.7', 'Previous', 1], ['65.6', '80.7', 'Next', 1],
      ['13.6', '74.7', 'Speed', 1], ['28.2', '74.7', 'Colors', 0, 'size-a'],
      ['72.8', '74.7', 'Speed', 1], ['87.4', '74.7', 'Brightness', 0, 'size-b'],
      ['33', '12.9', 'Jog trail color'], ['80', '45.6', 'Ripple', 1]];
    $('show-map').append(...marks.map(([x, y, label, left, id]) => {
      const mark = document.createElement('span');
      mark.className = 'map-mark' + (left ? ' is-left' : '');
      mark.style.left = x + '%';
      mark.style.top = y + '%';
      if (id) mark.id = id;
      mark.innerHTML = '<b></b>';
      mark.firstChild.textContent = label;
      return mark;
    }));
  }
  stillTiles();
  renderPicker();
}
function stillTiles() {
  if (!photo.complete || !photo.naturalWidth || stillTiles.done) return;
  stillTiles.done = true;
  document.querySelectorAll('.board-pad').forEach(pad => {
    const mode = Number(pad.dataset.mode);
    if (mode) drawCropped(pad.querySelector('canvas'), mode, 2.4);
    else pad.querySelector('.pad-thumb').classList.add('is-shuffle');
  });
}
photo.addEventListener('load', () => { if (page === 'show') { stillTiles(); renderCaption(); } });

/* Caption: where the show sits on the MX2, its colour family and its blurb. */
function renderCaption() {
  const mode = hoverMode ?? showMode();
  $('studio-where').textContent = mode ? `${showWhere(mode)} · ${family(mode)}` : `All ${LightShow.MODES.length} shows in turn`;
  $('studio-name').textContent = LightShow.name(mode);
  $('studio-blurb').textContent = LightShow.BLURBS[mode];
}

function renderPicker() {
  if (tiles.length) layoutBoard();
  const mode = showMode(), live = lastState?.live_show_mode;
  const steer = Boolean(live) && lastState?.options?.interactive_show === 'on';
  if (mode) lastPattern = mode;
  $('show-browse').hidden = steer;
  $('show-steer').hidden = !steer;
  $('show-sentence').textContent = steer ? 'Playing now. Interactive is on: the controls below steer the show.'
    : live ? 'Playing now. Any control on the MX2 ends it.'
    : 'Plays on the MX2 when it sits idle, or now with SHIFT + MIC. Any control ends it.';
  // Play now / Stop: same rule as SHIFT + MIC, so it needs a running Native connection and "Play when idle".
  const running = lastState?.connection_mode === 'native' && lastState?.bridge?.running && lastState?.bridge?.ready;
  const why = !running ? 'Start a Native connection to play the show on the MX2.'
    : lastState?.options?.idle_show !== 'on' ? 'Turn on “Play when idle” to play the show.' : '';
  $('show-play').disabled = Boolean(why) && !live;
  $('show-play').title = live ? '' : why;
  $('show-play').lastChild.textContent = live ? 'Stop' : 'Play now';
  $('show-play-icon').setAttribute('d', live ? 'M2.5 2.5h7v7h-7z' : 'M3 1.8v8.4L10 6z');
  const rightColors = lastState?.options?.show_loop_size === 'palette_right';
  if ($('size-a')) {
    $('size-a').firstChild.textContent = rightColors ? 'Brightness' : 'Colors';
    $('size-b').firstChild.textContent = rightColors ? 'Colors' : 'Brightness';
  }
  $('show-shuffle').checked = !mode;
  for (const pad of document.querySelectorAll('#show-board .board-pad')) {
    const value = Number(pad.dataset.mode);
    const on = live ? value === live : value === mode;
    pad.setAttribute('aria-pressed', String(value === mode));
    pad.classList.toggle('is-on', on);
    pad.querySelector('em').textContent = on ? (live ? 'Live' : 'Idle') : '';
    pad.classList.toggle('is-live', Boolean(live) && on);
  }
  renderCaption();
  animate();
}

const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
function animate() {
  if (page !== 'show' || document.hidden || animate.running) return;
  let lastFrame = -Infinity;
  const tick = now => {
    animate.running = false;
    if (page !== 'show' || document.hidden) return;
    if (now - lastFrame >= 1000 / 30 - 1 && photo.naturalWidth) {
      const canvas = $('show-steer').hidden ? $('show-big') : $('show-live-canvas');
      const width = Math.min(960, Math.round(canvas.clientWidth * Math.min(devicePixelRatio, 1.5)));
      if (width && canvas.width !== width) {
        canvas.width = width;
        canvas.height = Math.round(width * 604 / 934);
      }
      // What plays on the MX2 wins, then the hovered tile, then the selection.
      drawCropped(canvas, lastState?.live_show_mode || hoverMode || showMode(), reducedMotion.matches ? 1 : now / 1000);
      lastFrame = now;
    }
    if (!reducedMotion.matches) {
      animate.running = true;
      requestAnimationFrame(tick);
    }
  };
  animate.running = true;
  requestAnimationFrame(tick);
}
document.addEventListener('visibilitychange', animate);
reducedMotion.addEventListener('change', animate);
photo.addEventListener('load', animate);
LightShow.GLOW?.addEventListener('load', () => { stillTiles.done = false; if (page === 'show') { stillTiles(); renderCaption(); } animate(); });

function closeMenu() {
  $('mapping-menu').hidden = true;
  $('mapping-menu-button').setAttribute('aria-expanded', 'false');
}

async function call(name, ...args) {
  if (!api()) {
    toast('Open MX2 Companion to use connection controls. This is a visual preview.');
    return null;
  }
  try {
    const result = await api()[name](...args);
    if (result?.message) toast(result.message);
    if (name === 'set_option' && result?.ok !== false) {  // Options save on change: say so for 2 s.
      renderStatus.saved = performance.now();
      setTimeout(() => lastState && renderStatus(lastState), 2100);
    }
    await poll();
    return result;
  } catch (error) {
    toast('The app could not complete this action. Try again.');
    return null;
  }
}

/* One headline: the next thing the user has to do. */
function status(state) {
  const hardware = state.hardware || {};
  const bridge = state.bridge || {};
  const selected = state.connection_mode === 'midi' ? 'midi' : 'native';
  const label = selected === 'midi' ? 'MIDI' : 'Native';
  if (!hardware.connected) {
    return hardware.error
      ? ['Device monitor needs attention', hardware.error]
      : ['Connect your MX2', 'Plug it in by USB and turn it on.'];
  }
  if (hardware.mode !== selected && hardware.mode !== 'unknown' && !hardware.stale) {
    return ['Switch the MX2 to ' + label, 'Press both SHIFT buttons together once.'];
  }
  if (hardware.mode === 'unknown' || hardware.stale) {
    const last = hardware.last_observed_mode;
    return ['Move any control', last
      ? 'Last seen in ' + (last === 'native' ? 'Native' : 'MIDI') + ' mode. Touching a knob confirms the current mode.'
      : 'Touching a knob confirms the controller mode. Companion never changes it.'];
  }
  if (!bridge.running) return state.error ? ['Connection stopped', state.error]
    : ['Ready to start', label + ' mode confirmed. Start the connection to djay.'];
  if (stopRequested) return ['Stopping…', 'Closing the connection to djay.'];
  if (!bridge.ready) return ['Starting…', 'Opening the MX2 for djay port.'];
  if (!state.mapping?.installed) {
    return ['Install the djay mapping', state.mapping_opened
      ? 'Finish the import in djay, then quit and reopen djay once.'
      : 'Click Install below, then quit and reopen djay once.'];
  }
  return ['Live in djay', 'In djay, select ' + state.mapping.name + ' for MX2 for djay.'];
}

function render(state) {
  lastState = state;
  const hardware = state.hardware || {};
  const bridge = state.bridge || {};
  const selected = state.connection_mode === 'midi' ? 'midi' : 'native';
  const connected = Boolean(hardware.connected);
  const [title, detail] = status(state);
  const kind = connected ? (hardware.mode === 'native' || hardware.mode === 'midi' ? hardware.mode : 'unknown') : 'offline';
  const modeText = hardware.mode === 'native' ? 'Native mode' : hardware.mode === 'midi' ? 'MIDI mode' : 'Mode not confirmed';
  const modeOk = connected && hardware.mode === selected && !hardware.stale;
  if (!bridge.running) stopRequested = false;
  document.documentElement.dataset.platform = state.platform || '';

  $('status-title').textContent = title;
  $('status-detail').textContent = detail;
  document.querySelector('.stage').dataset.kind = kind;
  $('device-dot').className = 'status-dot ' + kind;
  $('device-state').textContent = connected ? modeText : 'Waiting for USB';

  $('controller-dot').className = 'status-dot ' + (modeOk ? 'ok' : connected ? 'warn' : '');
  $('controller-value').textContent = !connected ? 'Not connected' : modeOk ? 'Connected' : modeText;
  document.querySelectorAll('input[name="connection-mode"]').forEach(input => {
    input.checked = input.value === selected;
    input.disabled = bridge.running || (input.value === 'midi' && !state.midi_available);
  });
  $('mode-hint').textContent = bridge.running ? 'Stop the connection to change mode.'
    : state.platform === 'win32' ? 'Windows uses Native mode with a virtual MIDI port.' : 'Same mode on the MX2: both SHIFT buttons once.';

  const live = bridge.running && bridge.ready;
  $('bridge-dot').className = 'status-dot ' + (live ? 'ok' : bridge.running ? 'warn' : '');
  $('bridge-value').textContent = !bridge.running ? 'Stopped' : stopRequested ? 'Stopping' : bridge.ready ? 'Running' : 'Starting';
  $('footer-status').textContent = bridge.running
    ? (bridge.fresh ? 'Sending to djay Pro.' : 'Waiting for the connection status.')
    : state.platform === 'win32' ? 'The bridge needs the “MX2 for djay” virtual MIDI port.' : 'Start it once the controller is ready.';

  const power = $('power');
  power.classList.toggle('running', bridge.running);
  power.classList.toggle('busy', bridge.running && (!bridge.ready || stopRequested));
  $('power-label').textContent = bridge.running ? (stopRequested ? 'Stopping…' : bridge.ready ? 'Stop connection' : 'Starting…') : 'Start connection';
  power.disabled = stopRequested || Boolean(state.installer?.busy);

  const installed = Boolean(state.mapping?.installed);
  $('mapping-dot').className = 'status-dot ' + (installed ? 'ok' : 'warn');
  const outdated = !installed && Boolean(state.mapping?.outdated);  // An older Companion mapping is in djay: settings changed since.
  $('mapping-chip').textContent = installed ? 'Installed' : outdated ? 'Update needed' : state.mapping_opened ? 'Opened in djay' : 'Not installed';
  $('import').textContent = installed ? 'Reinstall' : outdated ? 'Install update' : 'Install';
  const name = state.mapping?.name || 'Traktor MX2 - Native RGB';
  $('mapping-hint').textContent = installed
    ? name + ' on MX2 for djay. Keep the direct Traktor MX2 device off.'
    : outdated ? 'Settings changed since djay got its mapping. Install ' + name + ', then quit and reopen djay.'
    : name + '. Install once, then quit and reopen djay.';
  renderSteps(state, connected, modeOk, installed, live);
  renderHelp(state);
  $('version').textContent = 'Version ' + state.version;
  renderUpdate(state);
  const native = selected === 'native';
  for (const id of ['nav-leds', 'nav-bonus']) {  // Native only: greyed out with the reason, so the sidebar never jumps.
    $(id).disabled = !native;
    $(id).title = native ? '' : 'Needs Native mode: press both SHIFT buttons on the MX2, then switch on Connection.';
  }
  if (!native && ['leds', 'bonus'].includes(page)) show('connection');

  PadMemory.setConnection(native && bridge.ready && hardware.connected, state.pad_game);
  document.querySelectorAll('input[data-option]').forEach(input => {
    const value = input.name === 'jog_ring' && typeof state.side_meter === 'boolean'
      ? (state.side_meter ? 'meter' : 'status') : state.options?.[input.name];
    if (input.type === 'range') {
      if (value !== undefined && !input.matches(':active') && value !== rangeValue(input)) { input.value = value || input.min; input.oninput(); }
    } else if (value !== undefined) input.checked = String(value) === input.dataset.on;
    if (input.name === 'pad_engine') input.disabled = !state.hotcue_sync_available;
  });
  renderBlocked(state, native);
  $('hotcue-sync-note').textContent = !state.hotcue_sync_available ? 'Available in Native mode.'
    : state.options?.pad_engine !== 'companion' ? 'Included with djay pad modes.'
    : 'Uses the Hot Cue Sync mapping. The selected LED color scheme still applies to the other buttons.';
  applyAppearance(state.options?.appearance);
  if (state.options?.led_colors) $('led-scheme').value = state.options.led_colors;
  document.querySelectorAll('[data-scheme]').forEach(button =>
    button.setAttribute('aria-checked', String(button.dataset.scheme === $('led-scheme').value)));
  const engine = padEngine();
  document.querySelectorAll('input[name="pad-preset"]').forEach(radio => {
    radio.checked = (radio.value === 'companion') === (engine === 'companion');
    radio.disabled = !state.hotcue_sync_available;
  });
  $('pads-traktor').checked = engine === 'traktor';
  $('pads-traktor').disabled = !state.hotcue_sync_available;
  const mapping = state.mapping || {}, padsInstalled = Boolean(mapping.installed);
  const [padDot, padTitle, padNote] = padPreview ? ['var(--accent)', 'Not saved', `Preview of ${PAD_NAMES[padPreview]}. Save to use it.`]
    : padsInstalled ? ['var(--green)', 'Installed in djay', 'Mode buttons apply right away. A changed pad needs a new install.']
    : mapping.outdated ? ['var(--amber)', 'djay has an older mapping', 'Install the new one, then quit and reopen djay.']
    : state.mapping_opened ? ['var(--amber)', 'Opened in djay', 'Finish the import in djay, then quit and reopen djay once.']
    : ['var(--amber)', 'Not in djay yet', 'Install, then quit and reopen djay once.'];
  $('pads-dot').style.setProperty('--dot', padDot);
  $('pad-editor-status').textContent = padTitle;
  $('pads-status-note').textContent = !state.hotcue_sync_available && !padPreview ? 'djay’s pad modes need Native mode.' : padNote;
  document.querySelector('.pads-status').classList.toggle('is-preview', Boolean(padPreview));
  $('pad-editor-install').hidden = padsInstalled || Boolean(padPreview);  // A pad change makes the installed copy differ: Install comes back.
  $('pads-discard').hidden = $('pads-save').hidden = !padPreview;
  $('options-mapping').hidden = padsInstalled || !mapping.outdated;
  if (page === 'pads') renderPads();
  document.querySelectorAll('select[data-option]').forEach(select => {
    const value = state.options?.[select.name];
    if (value !== undefined) select.value = String(value);
  });
  renderBlocked(state, native);
  renderChanged(state);
  renderStatus(state);
  $('show-summary').textContent = LightShow.name(showMode()) + (state.options?.idle_show === 'on' ? '' : ', off');
  if (page === 'show') renderPicker();
  if (state.error && state.error !== render.lastError) toast(state.error);
  render.lastError = state.error;
}

/* Connection set-up: each step is done, active (the next thing to do), warn, or locked until the one before is done. */
function renderSteps(state, connected, modeOk, installed, live) {
  const hardware = state.hardware || {};
  const mismatch = connected && !modeOk && hardware.mode !== 'unknown' && !hardware.stale;
  const one = modeOk ? 'done' : mismatch ? 'warn' : 'active';
  // Without the MX2 the mapping can still go in, so djay is ready the day it arrives.
  const two = installed ? 'done' : modeOk ? 'active' : connected ? 'locked' : '';
  const three = live ? 'done' : modeOk ? 'active' : 'locked';
  const states = {'check-device': one, 'check-mapping': two, 'check-bridge': three};
  for (const [id, stepState] of Object.entries(states)) $(id).className = 'step ' + stepState;
  const done = Object.values(states).filter(v => v === 'done').length;
  $('steps-count').textContent = done + ' of 3';
  $('steps-fill').style.setProperty('--p', done / 3);
  document.querySelector('.steps').classList.toggle('is-done', done === 3);
  $('stage-caption').textContent = !connected ? 'Plug in the MX2. Nothing to install on it.'
    : live ? 'Connected. The buttons on your MX2 now light up as djay plays.'
    : 'Start the connection and the buttons on your MX2 light up as djay plays.';
}

/* Help: a live check-up (canvas H1, H2). Each check is ok, bad or wait; a bad one carries its fix. */
function helpChecks(state) {
  const hardware = state.hardware || {}, bridge = state.bridge || {};
  const selected = state.connection_mode === 'midi' ? 'MIDI' : 'Native';
  const seen = hardware.mode === 'native' ? 'Native' : hardware.mode === 'midi' ? 'MIDI' : null;
  const connected = Boolean(hardware.connected), name = state.mapping?.name || 'Traktor MX2 mapping';
  const start = ['Start connection', () => $('power').click()];
  return [
    connected ? {state: 'ok', label: 'Controller connected', detail: 'Traktor MX2 · USB'}
      : {state: 'bad', title: 'The MX2 isn’t connected', label: 'Controller not found', detail: 'Plug the MX2 in by USB and turn it on. Nothing to install on it.'},
    !connected ? {state: 'wait', label: 'Modes', detail: 'Waiting for the controller.'}
      : seen === selected && !hardware.stale ? {state: 'ok', label: `Modes match: ${selected}`}
      : seen && !hardware.stale ? {state: 'bad', title: 'The modes don’t match', label: 'Modes differ', detail: `MX2 in ${seen} · Companion in ${selected}.`,
        steps: ['Press both SHIFT buttons on the MX2 together once.', 'Move a control: this line turns green.'], action: ['Open Connection', () => show('connection')]}
      : {state: 'wait', label: 'Modes', detail: 'Move a control on the MX2 so Companion sees its mode.'},
    state.mapping?.installed ? {state: 'ok', label: 'djay mapping installed', detail: name}
      : state.mapping?.outdated ? {state: 'bad', title: 'djay has an older mapping', label: 'djay mapping out of date', detail: `Settings changed since it was installed. Install ${name}, then quit and reopen djay.`,
        action: ['Install in djay', () => call('import_mapping')]}
      : {state: 'bad', title: 'djay doesn’t have the mapping', label: 'djay mapping not installed', detail: `${name}. Install once, then quit and reopen djay.`,
        action: ['Install in djay', () => call('import_mapping')]},
    bridge.running && bridge.ready ? {state: 'ok', label: 'djay receives the MX2', detail: `${selected} connection running`}
      : bridge.running ? {state: 'wait', label: 'Connecting to djay', detail: 'The connection is starting.'}
      : !connected ? {state: 'wait', label: 'djay connection', detail: 'Waiting for the controller.'}
      : {state: 'bad', title: 'djay doesn’t hear the MX2', label: 'djay receives nothing', detail: 'The connection is stopped, or djay’s own MX2 device took the controller.',
        steps: ['Start the connection.', 'In djay, turn the Traktor MX2 device off (Preferences → MIDI).', 'Move a jog: this line turns green.'], action: start},
    state.error ? {state: 'bad', title: 'The connection stopped', label: 'The connection reported a problem', detail: state.error, action: start}
      : !connected ? {state: 'wait', label: 'Other apps', detail: 'Checked once the controller is plugged in.'}
      : {state: 'ok', label: 'No other app holds the MX2'},
    ...state.djay_blocked ? [{state: 'bad', title: 'macOS hides djay’s effect names', label: 'Effect names blocked', detail: 'In Files & Folders, open MX2 Companion and turn djay Pro on.',
      steps: ['Click the info button of MX2 Companion.', 'Turn djay Pro on.', 'Turns itself off? Select djay Pro, click −, then turn it on again.'],
      action: ['Open System Settings', () => call('open_privacy')]}] : [],
  ];
}
function renderHelp(state) {
  const checks = helpChecks(state);
  const bad = checks.filter(c => c.state === 'bad'), ok = checks.filter(c => c.state === 'ok').length;
  const key = JSON.stringify(checks.map(c => [c.state, c.label, c.detail]));
  if (key !== renderHelp.last) {
    renderHelp.last = key;
    $('checkup-list').replaceChildren(...checks.map(check => {
      const row = document.createElement('div');
      row.className = 'check';
      row.innerHTML = '<span class="status-dot"></span><span><b></b></span>';
      row.firstChild.classList.add({ok: 'ok', bad: 'bad', wait: 'idle'}[check.state]);
      const body = row.lastChild;
      body.firstChild.textContent = check.label;
      if (check.detail) body.append(Object.assign(document.createElement('small'), {textContent: check.detail}));
      if (check.state === 'bad' && check.steps) {
        const list = document.createElement('ol');
        list.append(...check.steps.map(step => Object.assign(document.createElement('li'), {textContent: step})));
        body.append(list);
      }
      if (check.state === 'bad' && check.action) {
        const actions = document.createElement('span');
        actions.className = 'check-actions';
        const fix = Object.assign(document.createElement('button'), {type: 'button', className: 'primary', textContent: check.action[0]});
        fix.onclick = check.action[1];
        const copy = Object.assign(document.createElement('button'), {type: 'button', className: 'text-button', textContent: 'Copy diagnostics'});
        copy.onclick = copyDiagnostics;
        actions.append(fix, copy);
        body.append(actions);
      }
      return row;
    }));
  }
  const waiting = !bad.length && ok < checks.length;
  $('checkup-score').textContent = `${ok} / ${checks.length}`;
  $('checkup-score').className = 'checkup-score' + (bad.length ? ' is-bad' : waiting ? ' is-wait' : '');
  $('checkup-title').textContent = bad[0]?.title || (waiting ? 'Waiting for the MX2' : 'Everything checks out');
  $('help-sentence').textContent = !bad.length ? 'What Companion checks right now, and how to route sound in djay.'
    : bad.length === 1 ? 'One check fails. The fix is right under it.' : `${bad.length} checks fail. The fixes are right under them.`;
  helpChecks.bad = bad;
  renderTiming(state);
  // H2: while a check fails, its fix is the only help shown; an unplugged controller alone still shows the FAQ.
  $('help-stuck').hidden = bad.some(check => check.label !== 'Controller not found');
}
/* Response time (Help): measured by the Native bridge. MX2 → djay is Companion's own delay, from the USB report to
   the MIDI message for djay; "djay answers" is a button press until djay's light comes back. The test compares
   10 seconds of play: delays, USB report rate and decode errors. */
const ms = value => value == null ? '–' : value < 10 ? `${value.toFixed(1)} ms` : `${Math.round(value)} ms`;
function timingVerdict(timing) {
  const slow = Math.max(timing?.input?.slow ?? 0, (timing?.djay?.slow ?? 0) / 4);
  return !timing?.input ? null : slow < 5 ? ['Fast', ''] : slow < 15 ? ['Good', ''] : ['Slow', 'is-bad'];
}
function renderTiming(state) {
  const bridge = state.bridge || {}, timing = bridge.timing, live = bridge.running && bridge.ready;
  const native = state.connection_mode !== 'midi';
  const now = performance.now(), frames = bridge.hid_frames || 0;
  const last = renderTiming.last;
  if (!last || now - last.at > 900) {
    if (last && frames >= last.frames) renderTiming.rate = Math.round((frames - last.frames) / ((now - last.at) / 1000));
    renderTiming.last = {at: now, frames};
  }
  $('timing-input').textContent = live && native ? ms(timing?.input?.typical) : '–';
  $('timing-input-note').textContent = timing?.input ? `typical · 95% under ${ms(timing.input.slow)}` : 'Companion’s own delay';
  $('timing-djay').textContent = live && native ? ms(timing?.djay?.typical) : '–';
  $('timing-djay-note').textContent = timing?.djay ? `typical · ${timing.djay.samples} presses` : 'Press to light, in djay';
  $('timing-rate').textContent = live && native && renderTiming.rate != null ? `${renderTiming.rate}/s` : '–';
  $('timing-rate-note').textContent = `USB reports · ${bridge.decode_errors || 0} unreadable`;
  const verdict = live && native ? timingVerdict(timing) : null;
  $('timing-verdict').textContent = verdict?.[0] || '';
  $('timing-verdict').className = 'checkup-score' + (verdict ? (verdict[1] ? ' ' + verdict[1] : '') : ' is-wait');
  const test = renderTiming.test;
  $('timing-test').disabled = !live || !native || Boolean(test);
  if (test) {
    const left = Math.ceil((test.until - now) / 1000);
    if (left > 0) $('timing-note').textContent = `Testing… press buttons and move both jogs. ${left} s left.`;
    else {
      renderTiming.test = null;
      const errors = (bridge.decode_errors || 0) - test.errors, reports = frames - test.frames;
      const v = timingVerdict(timing);
      $('timing-note').textContent = !timing?.input ? 'No input reached djay during the test. Press buttons on the MX2 while it runs.'
        : `${v?.[0] || 'Done'}: Companion adds ${ms(timing.input.typical)} (95% under ${ms(timing.input.slow)}, worst ${ms(timing.input.worst)})`
          + (timing.djay ? `, djay answers in ${ms(timing.djay.typical)}` : '') + `. ${Math.round(reports / 10)} USB reports a second, `
          + (errors ? `${errors} unreadable.` : 'none lost.');
      renderTiming.result = $('timing-note').textContent;
    }
  } else if (!live || !native) $('timing-note').textContent = native ? 'Start the connection to measure response time.' : 'Response time is measured in Native mode.';
  else if (!renderTiming.result) $('timing-note').textContent = 'Play for a moment: press buttons and move a jog, and the numbers fill in.';
}
$('timing-test').onclick = () => {
  const bridge = lastState?.bridge || {};
  renderTiming.result = null;
  renderTiming.test = {until: performance.now() + 10000, frames: bridge.hid_frames || 0, errors: bridge.decode_errors || 0};
  renderTiming(lastState || {});
};

function diagnostics() {
  const state = lastState || {}, hardware = state.hardware || {}, bridge = state.bridge || {};
  const options = state.options || {}, defaults = state.option_defaults || {};
  const changed = Object.keys(defaults).filter(name => String(options[name]) !== String(defaults[name]))
    .map(name => `${name}=${Array.isArray(options[name]) ? 'custom' : options[name]}`);
  return [`MX2 Companion ${state.version || '?'} · ${state.platform || '?'}`,
    `Controller: ${hardware.connected ? 'connected' : 'not found'} · MX2 mode ${hardware.mode || 'unknown'} · Companion ${state.connection_mode || '?'}`,
    `Connection: ${bridge.running ? (bridge.ready ? 'running' : 'starting') : 'stopped'} · feedback ${bridge.feedback_messages ?? 0} · decode errors ${bridge.decode_errors ?? 0}`,
    `Mapping: ${state.mapping?.name || '?'} · ${state.mapping?.installed ? 'installed' : 'not installed'}`,
    `Error: ${state.error || 'none'}`,
    `Response: MX2→djay ${JSON.stringify(bridge.timing?.input || null)} · djay ${JSON.stringify(bridge.timing?.djay || null)}` + (renderTiming.result ? ` · last test: ${renderTiming.result}` : ''),
    `Changed options: ${changed.join(', ') || 'none'}`,
    'Check-up:', ...helpChecks(state).map(c => `  ${c.state.toUpperCase()} ${c.label}${c.detail ? ' · ' + c.detail : ''}`)]
    .join('\n').replace(/\/Users\/[^/\s]+/g, '~');  // Shared diagnostics never carry the user's account name.
}
async function copyDiagnostics() {
  const text = diagnostics();
  try { await navigator.clipboard.writeText(text); }
  catch {
    const area = Object.assign(document.createElement('textarea'), {value: text});
    document.body.append(area); area.select(); document.execCommand('copy'); area.remove();
  }
  toast('Diagnostics copied. Paste them in your message or GitHub issue.');
}
$('copy-diagnostics').onclick = copyDiagnostics;

/* Status bar: one line under every page saying what Companion is doing now. */
function showWhere(mode) {
  if (!mode) return 'all shows in turn';
  const slot = showOrder().indexOf(mode) + 1;
  if (slot <= 16) return `Deck ${slot <= 8 ? 'A' : 'B'} · pad ${(slot - 1) % 8 + 1}`;
  return slot === 17 ? 'FILTER' : 'CUE ◀ ▶';
}
function renderStatus(state) {
  const hardware = state.hardware || {}, bridge = state.bridge || {}, options = state.options || {};
  const selected = state.connection_mode === 'midi' ? 'MIDI' : 'Native';
  const seen = hardware.mode === 'native' ? 'Native' : hardware.mode === 'midi' ? 'MIDI' : null;
  let dot = '', text, note;
  if (!hardware.connected) [text, note] = ['Waiting for the MX2', 'USB · no controller found yet'];
  else if (seen && seen !== selected && !hardware.stale) [dot, text, note] = ['warn', 'Modes differ', `MX2 in ${seen} · Companion in ${selected}`];
  else if (bridge.running && bridge.ready) [dot, text, note] = ['ok', 'Live in djay', `${selected} mode · ${state.mapping?.name || 'djay mapping'}`];
  else if (bridge.running) [dot, text, note] = ['warn', 'Starting…', 'Opening the MX2 for djay port'];
  else [dot, text, note] = ['ok', 'Controller ready', `${selected} mode · djay not connected yet`];
  if (page === 'show') {
    const live = state.live_show_mode, mode = showMode();
    if (live) [dot, text, note] = ['ok', 'Playing · ' + LightShow.name(live), options.interactive_show === 'on'
      ? 'Interactive · the MX2 steers the show' : 'Any control on the MX2 ends it'];
    else if (options.idle_show === 'on') [dot, text, note] = ['', `Starts after ${options.idle_minutes} minutes idle`, `${LightShow.name(mode)} · ${showWhere(mode)}`];
    else [dot, text, note] = ['', 'Idle show is off', 'Turn on “Play when idle” to use it'];
  } else if (page === 'options') {
    const changed = $('changed-list').childElementCount;
    const saved = performance.now() - (renderStatus.saved ?? -1e9) < 2000;
    [dot, text, note] = [changed ? 'changed' : 'ok', changed ? `${changed} changed from defaults` : 'All defaults',
      saved ? 'Saved · applied right away' : changed ? 'Applied right away' : 'The tested setup'];
  } else if (page === 'bonus' && window.padMemoryStatus) {
    [dot, text, note] = window.padMemoryStatus();
  } else if (page === 'controls' && window.controlsStatus) {
    [dot, text, note] = window.controlsStatus();
  } else if (page === 'help') {
    const bad = helpChecks(state).filter(c => c.state === 'bad');
    [dot, text, note] = bad.length ? ['bad', `${bad.length} check${bad.length === 1 ? ' fails' : 's fail'}`, bad[0].label]
      : ['ok', 'All checks pass', 'Checked live, every second'];
    const action = bad.find(c => c.action)?.action;
    $('sb-help-action').hidden = !action;
    if (action) { $('sb-help-action').textContent = action[0]; $('sb-help-action').onclick = action[1]; }
  } else if (page === 'leds' && window.ledSummary) {
    const count = window.ledSummary(), theme = window.ledThemeName?.();
    [dot, text, note] = !count ? ['', 'Classic MX2 colors', 'Native mode · nothing changed']
      : theme ? ['ok', `${theme} theme`, 'Applied live on the MX2']
      : ['warn', `${count} change${count === 1 ? '' : 's'}`, 'Applied live · not saved in a preset'];
  }
  $('statusbar').hidden = page === 'pads';  // Pads has its own install bar.
  $('sb-dot').className = 'status-dot ' + dot;
  $('sb-text').textContent = text;
  $('sb-note').textContent = note;
  $('sb-note').classList.toggle('is-saved', note.startsWith('Saved'));
  $('background-option').hidden = page !== 'connection' || !state.background_available;
  $('background-app-option').hidden = !state.background_available;
  $('sb-reset-leds').hidden = page !== 'leds' || !window.ledSummary?.();
  if (page !== 'help') $('sb-help-action').hidden = true;
  const unpinned = Boolean(state.controls_window);  // The floating Controls window is open.
  $('controls-unpin').setAttribute('aria-pressed', String(unpinned));
  $('controls-unpin').lastChild.textContent = unpinned ? 'Pin back' : 'Unpin';
  $('controls-unpin').title = unpinned ? 'Close the floating window' : 'Open Controls in a floating window beside djay';
  const overlay = state.overlay || {};  // The pads overlay above djay: open or close.
  $('pads-overlay').setAttribute('aria-pressed', String(Boolean(overlay.open)));
  if ($('pads-overlay').getAttribute('aria-busy') !== 'true') $('pads-overlay').lastChild.textContent = overlay.open ? 'Close overlay' : 'Overlay';
  $('pads-overlay').title = overlay.open ? 'Close the overlay' : 'Show the pads in a small window above djay';
  $('sb-follow').hidden = page !== 'controls' || !$('controls-follow').checked;
}
$('sb-reset-leds').onclick = () => $('leds-reset-all').click();

/* Options that need another option or mode are greyed, with the reason next to their name. */
const NATIVE_ONLY = ['led_brightness', 'led_colors', 'hotcue_sync', 'jog_ring', 'undercarriage_controls', 'peak_led',
  'interactive_show'];
function blockedBy(name, select, options, native) {
  if (NATIVE_ONLY.includes(name) && !native) return 'Needs Native mode';
  if (name === 'hotcue_sync' && options.pad_engine !== 'companion') return 'Included with djay pad modes';
  if (name === 'stems_eq' && options.layout !== 'stems') return 'Needs Stems layout';
  if (name === 'crossfader_pickup' && options.pickup !== 'on') return 'Needs knob and fader pickup';
  if (select?.closest('#page-show') && options.idle_show !== 'on') return 'Needs Play when idle';
  if (select && 'interactive' in select.dataset && options.interactive_show !== 'on') return 'Needs Interactive';
  return '';
}
function renderBlocked(state, native) {
  const options = state.options || {};
  document.querySelectorAll('#page-options [name], #page-show [data-option]').forEach(control => {
    if (control.type === 'radio' || control.name === 'run_in_background') return;
    const reason = blockedBy(control.name, control.tagName === 'SELECT' ? control : null, options, native);
    control.disabled = Boolean(reason);
    const row = control.closest('.option');
    if (!row) return;
    row.classList.toggle('is-blocked', [...row.querySelectorAll('[name]')].every(c => c.disabled));
    const title = row.querySelector('b');
    if (reason) title.dataset.why = reason; else delete title.dataset.why;
  });
}

/* Options page rail: what differs from the defaults, each with its own reset. */
// Preview jump: the two leftmost positions both mean "by part", so that end feels like a notch of its own.
const rangeValue = input => Math.max(0, Number(input.value));
const previewJump = value => value ? value * 20 + ' s' : 'By part';
function optionText(control, value) {
  if (control.type === 'checkbox') return String(value) === control.dataset.on ? 'On' : 'Off';
  if (control.type === 'range') return previewJump(value);
  return [...control.options].find(o => o.value === String(value))?.textContent || String(value);
}
function renderChanged(state) {
  const options = state.options || {}, defaults = state.option_defaults || {};
  const items = [];
  document.querySelectorAll('#page-options [name], #page-show [data-option]').forEach(control => {
    const name = control.name;
    if (!(name in defaults) || control.type === 'radio' || items.some(i => i.name === name)) return;
    const row = control.closest('.option');
    const changed = String(options[name]) !== String(defaults[name]);
    if (row && row.querySelectorAll('[name]').length === 1) {
      row.classList.toggle('is-changed', changed);
      row.firstElementChild.dataset.changed = changed ? 'Changed · default ' + optionText(control, defaults[name]) : '';
    }
    if (changed) items.push({name, group: control.closest('.group')?.id, label: row?.querySelector('b')?.firstChild?.textContent.trim() || name,
      now: optionText(control, options[name]), was: optionText(control, defaults[name]), value: defaults[name]});
  });
  if (String(options.show_order) !== String(defaults.show_order)) {
    items.push({name: 'show_order', label: 'Show order', now: 'Custom', was: 'numbered', value: defaults.show_order});
  }
  const key = JSON.stringify(items);
  if (key === renderChanged.last) return;
  renderChanged.last = key;
  $('changed-list').replaceChildren(...items.map(item => {
    const li = document.createElement('li');
    const text = document.createElement('span');
    text.innerHTML = '<b></b><small></small>';
    text.querySelector('b').textContent = item.label;
    text.querySelector('small').textContent = item.now + ' · default ' + item.was;
    const reset = document.createElement('button');
    reset.type = 'button'; reset.className = 'rail-reset'; reset.textContent = 'Reset';
    reset.onclick = async () => { await call('set_option', item.name, item.value); poll(); };
    li.append(text, reset);
    return li;
  }));
  $('changed-empty').hidden = items.length > 0;
  const reset = async list => { for (const item of list) await call('set_option', item.name, item.value); poll(); };
  document.querySelectorAll('#page-options .settings .group').forEach(group => {
    const mine = items.filter(item => item.group === group.id);
    const button = group.querySelector('.group-reset');
    if (button) { button.hidden = !mine.length; button.onclick = () => reset(mine); }
    document.querySelector(`.options-jump[data-section="${group.id}"]`)?.classList.toggle('has-changes', mine.length > 0);
  });
  $('reset-options').disabled = !items.length;
  $('confirm-reset-button').onclick = () => { closeDialog(); reset(items); };
}
$('reset-options').onclick = () => openDialog('confirm-reset');
$('options-remove-mappings').onclick = () => openDialog('confirm-remove');
/* Options: the left list jumps to a section and follows the scroll. */
const optionSections = [...document.querySelectorAll('#page-options .settings .group')];
function spyOptions() {
  if (performance.now() < (spyOptions.lockedUntil ?? 0)) {  // A click already chose: hold it until its scroll stops.
    spyOptions.lockedUntil = Math.max(spyOptions.lockedUntil, performance.now() + 150);
    return;
  }
  const view = $('page-options'), line = view.getBoundingClientRect().top + 160;
  const shown = optionSections.filter(group => !group.hidden);
  let current = shown[0];
  for (const group of shown) if (group.getBoundingClientRect().top <= line) current = group;
  if (view.scrollTop + view.clientHeight >= view.scrollHeight - 4) current = shown.at(-1);
  document.querySelectorAll('.options-jump').forEach(button =>
    button.setAttribute('aria-current', String(button.dataset.section === current?.id)));
}
$('page-options').addEventListener('scroll', spyOptions, {passive: true});
document.querySelectorAll('.options-jump').forEach(button => {
  button.onclick = () => {
    document.querySelectorAll('.options-jump').forEach(b => b.setAttribute('aria-current', String(b === button)));
    spyOptions.lockedUntil = performance.now() + 700;
    $(button.dataset.section).scrollIntoView({block: 'start'});  // Instant, like the Settings sidebar: a frequent jump.
  };
});

async function poll() {
  if (quitting || polling || !api()) return;
  polling = true;
  try {
    const state = await api().get_state();
    const {hardware = {}, bridge = {}, ...displayed} = state;
    // Transport counters and event timestamps can change even when no displayed state changes.
    const key = JSON.stringify([displayed, status(state), hardware.connected, hardware.mode,
      hardware.stale, bridge.running, bridge.ready, bridge.fresh, stopRequested]);
    lastState = state;
    if (key !== poll.lastKey) {
      render(state);
      poll.lastKey = key;
    }
    checkAccess(state);
    if (page === 'help') renderTiming(state);  // Live numbers change without any displayed state changing.
  } catch (error) {
    poll.lastKey = null;
    $('footer-status').textContent = 'Waiting for the companion service.';
  }
  finally { polling = false; }
}

function renderQuitProgress(state) {
  const percent = Math.max(0, Math.min(100, Number(state.percent) || 0));
  $('quit-message').textContent = state.message || 'Shutting down…';
  $('quit-progress').setAttribute('aria-valuenow', String(percent));
  $('quit-progress-fill').style.width = percent + '%';
  const current = {bridge: 0, monitor: 1, final: 2, done: 3, error: 3}[state.stage] ?? 0;
  ['bridge', 'monitor', 'final'].forEach((stage, index) => {
    const item = $('quit-step-' + stage);
    item.classList.toggle('active', index === current);
    item.classList.toggle('done', index < current);
  });
  $('quit-dialog').classList.toggle('error', state.stage === 'error');
}

async function pollQuitProgress() {
  if (!quitting || !api()) return;
  try { renderQuitProgress(await api().get_quit_progress()); }
  catch (error) { $('quit-message').textContent = 'Waiting for the shutdown service…'; }
}

function resetQuit() {
  quitting = false;
  clearInterval(quitPollTimer);
  quitPollTimer = null;
  $('quit-overlay').hidden = true;
  $('quit-app').disabled = false;
}

async function quitApp() {
  if (quitting) return;
  if (!api()) {
    toast('Open MX2 Companion to stop the connection and quit.');
    return;
  }
  closeDialog();
  quitting = true;
  $('quit-overlay').hidden = false;
  $('quit-app').disabled = true;
  try {
    const result = await api().quit_app();
    if (result?.ok) {
      quitPollTimer = setInterval(pollQuitProgress, 180);
      await pollQuitProgress();
      return;
    }
    resetQuit();
    toast(result?.message || 'The app could not quit. Try again.');
  } catch (error) {
    resetQuit();
    toast('The app could not quit. Try again.');
  }
}

document.querySelectorAll('[data-nav]').forEach(button => { button.onclick = () => show(button.dataset.nav); });
document.querySelectorAll('[data-close]').forEach(button => { button.onclick = () => closeDialog(); });
['confirm-remove', 'confirm-reset', 'update-dialog', 'pads-save-dialog', 'access-dialog'].forEach(id => $(id).addEventListener('click', event => { if (event.target === $(id)) closeDialog(); }));

document.querySelectorAll('input[name="connection-mode"]').forEach(input => {
  input.onchange = async () => {
    if (!input.checked) return;
    const result = await call('set_connection_mode', input.value);
    if (!result?.ok && lastState) render(lastState);
  };
});
document.querySelectorAll('input[data-option]').forEach(input => {
  const range = input.type === 'range';
  if (range) input.oninput = () => {
    const text = previewJump(rangeValue(input));
    input.nextElementSibling.textContent = text;
    input.setAttribute('aria-valuetext', text);
  };
  input.onchange = async () => {
    const raw = range ? String(rangeValue(input)) : input.checked ? input.dataset.on : input.dataset.off;
    const result = await call('set_option', input.name, /^\d+$/.test(raw) ? Number(raw) : raw);
    if (!result?.ok && lastState) render(lastState);
  };
});

$('led-scheme').onchange = async () => {
  const result = await call('set_option', 'led_colors', $('led-scheme').value);
  if (!result?.ok && lastState) render(lastState);
};
document.querySelectorAll('[data-scheme]').forEach(button => {
  button.onclick = async () => {
    if ($('led-scheme').disabled) return;
    const result = await call('set_option', 'led_colors', button.dataset.scheme);
    if (!result?.ok && lastState) render(lastState);
  };
});
/* Find a setting: hides the rows (and empty groups) that don't match. */
$('option-search').oninput = () => {
  const query = $('option-search').value.trim().toLowerCase();
  document.querySelectorAll('#page-options .settings .group').forEach(group => {
    let shown = 0;
    group.querySelectorAll('.option').forEach(row => {
      const hit = !query || row.textContent.toLowerCase().includes(query);
      row.hidden = !hit;
      shown += hit;
    });
    group.hidden = !shown;
  });
  const none = optionSections.every(group => group.hidden);
  $('option-empty').hidden = !none;
  $('option-empty').textContent = none ? `No setting matches “${$('option-search').value.trim()}”.` : '';
  spyOptions();
};
$('option-search').onkeydown = event => {
  if (event.key === 'Escape' && $('option-search').value) { event.stopPropagation(); $('option-search').value = ''; $('option-search').oninput(); }
};
document.addEventListener('keydown', event => {
  if (['options', 'controls'].includes(page) && (event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'f') {
    event.preventDefault();
    $(page === 'options' ? 'option-search' : 'controls-search').focus();
  }
});
document.querySelectorAll('[data-appearance]').forEach(button => {
  button.onclick = async () => {
    applyAppearance(button.dataset.appearance);
    const result = await call('set_option', 'appearance', button.dataset.appearance);
    if (!result?.ok && lastState) render(lastState);
  };
});
document.querySelectorAll('select[data-option]').forEach(select => {
  select.onchange = async () => {
    const result = await call('set_option', select.name, select.hasAttribute('data-text') ? select.value : Number(select.value));
    if (!result?.ok && lastState) render(lastState);
  };
});

$('power').onclick = () => {
  if (lastState?.bridge?.running) { stopRequested = true; call('stop_bridge'); }
  else { stopRequested = false; call('start_bridge'); }
};
$('import').onclick = () => call('import_mapping');
$('mapping-menu-button').onclick = event => {
  event.stopPropagation();
  const open = $('mapping-menu').hidden;
  $('mapping-menu').hidden = !open;
  $('mapping-menu-button').setAttribute('aria-expanded', String(open));
  if (open) $('mapping-menu').querySelector('button').focus();
};
document.addEventListener('click', event => { if (!$('mapping-menu').contains(event.target)) closeMenu(); });
$('open-target').onclick = () => { closeMenu(); call('open_target'); };
$('remove-mappings').onclick = () => { closeMenu(); $('mapping-menu-button').focus(); openDialog('confirm-remove'); };
$('confirm-remove-button').onclick = () => { closeDialog(); call('remove_mappings'); };

$('controls-unpin').onclick = async () => {
  await call($('controls-unpin').getAttribute('aria-pressed') === 'true' ? 'close_controls_window' : 'open_controls_window');
  poll();
};
$('pads-overlay').onclick = async () => {
  const button = $('pads-overlay');
  if (button.getAttribute('aria-busy') === 'true') return;
  const opening = button.getAttribute('aria-pressed') !== 'true';
  if (opening) button.lastChild.textContent = 'Opening…';
  button.setAttribute('aria-busy', 'true');  // renderStatus names the button again once Companion answers.
  try { await call('toggle_overlay'); } finally { button.setAttribute('aria-busy', 'false'); }
  if (lastState) renderStatus(lastState);  // call() already refreshed while the button was busy: poll() alone sees nothing new.
  poll();
};
$('quit-app').onclick = quitApp;
$('check-update').onclick = () => lastState?.update?.status === 'available'
  ? showUpdateDetails(lastState.update.version) : call('check_for_updates', true);
$('sidebar-update').onclick = () => showUpdateDetails(lastState.update.version);
$('open-release').onclick = () => call('open_update_release', presentedUpdate);
$('install-update').onclick = async () => {
  if ($('install-update').getAttribute('aria-busy') === 'true') return;
  $('install-update').setAttribute('aria-busy', 'true');
  $('install-update').textContent = 'Opening…';
  const result = await call('install_update');
  // During the download the dialog stays, with its bar, until the install window opens.
  if (result?.ok && lastState?.installer?.phase !== 'downloading' && !lastState?.installer?.waiting) closeDialog();
  else if (!result?.ok && lastState) renderUpdate(lastState);
};

document.addEventListener('keydown', event => {
  const mod = event.metaKey || event.ctrlKey;
  if (event.key === 'Escape') {
    if (!$('mapping-menu').hidden) { closeMenu(); $('mapping-menu-button').focus(); }
    else if (!quitting) closeDialog();
  } else if (mod && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    show(page === 'controls' ? previousPage : 'controls');
  } else if (mod && event.key === ',') {
    event.preventDefault();
    show('options');
  }
});

const start = location.hash.slice(1);
if (document.getElementById('page-' + start)) show(start);
window.addEventListener('pywebviewready', () => { poll(); call('check_for_updates'); }, {once: true});
setInterval(poll, 650);
setInterval(() => { if (!document.hidden && page === 'show') poll(); }, 240);
poll();
setTimeout(() => {
  if (!api()) $('status-detail').textContent = 'Visual preview: live detection runs inside the app. Pages and options can be browsed here.';
}, 1500);
