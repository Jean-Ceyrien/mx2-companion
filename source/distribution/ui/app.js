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
  sendTheme();
}
// The control reference lives in an iframe: it follows the window's theme, not only the system one.
function sendTheme() {
  document.getElementById('cheat-frame')?.contentWindow?.postMessage({type: 'mx2-theme', theme: document.documentElement.dataset.theme}, '*');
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
  if (name === 'controls' && !$('cheat-frame').src) $('cheat-frame').src = $('cheat-frame').dataset.src;
  if (name === 'show') buildPicker(); else if (!$('show-board').hidden) closeBoard(false);
  PadMemory.setVisible(name === 'bonus');
  if (name === 'pads') loadPadEditor();
  closeMenu();
}

/* Pads page: djay pad modes editor. The catalog and layout come from Companion; each change is saved at once. */
let padEditor = null;
async function loadPadEditor() {
  if (!api()) return;
  padEditor = await api().get_pad_editor();
  const modes = padEditor.modes.map(m => `<option value="${m.id}">${m.label}</option>`).join('');
  document.querySelectorAll('.pad-mode-select').forEach(select => { if (!select.options.length) select.innerHTML = modes; });
  if (!$('pad-editor-mode').options.length) $('pad-editor-mode').innerHTML = modes;
  renderPadGrid();
  if (lastState) render(lastState);
}
function renderPadGrid() {
  const mode = $('pad-editor-mode').value;
  const actions = padEditor.groups.map(g => `<optgroup label="${g.group}">`
    + g.actions.map(a => `<option value="${a.id}">${a.label}</option>`).join('') + '</optgroup>').join('');
  for (const layer of ['normal', 'shift']) {
    const grid = $('pad-grid-' + layer);
    grid.replaceChildren();
    padEditor.layout[mode][layer].forEach((action, pad) => {
      const select = document.createElement('select');
      select.innerHTML = actions;
      select.value = action;
      select.setAttribute('aria-label', (layer === 'shift' ? 'SHIFT + pad ' : 'Pad ') + (pad + 1));
      select.onchange = async () => { await call('set_pad_action', mode, layer, pad, select.value); await loadPadEditor(); };
      grid.append(select);
    });
  }
}
$('pad-editor-mode').onchange = renderPadGrid;
$('pad-editor-reset').onclick = async () => { await call('reset_pads', $('pad-editor-mode').value); await loadPadEditor(); };
$('pad-editor-install').onclick = () => call('import_mapping');
document.querySelectorAll('input[name="pad-preset"]').forEach(radio => {
  radio.onchange = async () => {
    const result = await call('set_option', 'pad_engine', radio.value);
    if (!result?.ok && lastState) render(lastState);
    else if (radio.value !== 'companion') await loadPadEditor();  // Each preset has its own pad layout.
  };
});

function openDialog(id) {
  $(id).hidden = false;
  openDialog.opener = document.activeElement;
  ($(id).querySelector('[data-close]') || $(id)).focus();
}
function closeDialog() {
  const open = document.querySelector('#confirm-remove:not([hidden]), #update-dialog:not([hidden])');
  if (!open) return false;
  open.hidden = true;
  openDialog.opener?.focus?.();
  return true;
}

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
    // Release notes are remote text: shown as text, never as HTML.
    $('update-notes').textContent = details.notes.trim() || 'This release has no notes.';
    openDialog('update-dialog');
    $('update-notes').scrollTop = 0;
  } catch (error) {
    presentedUpdate = version;
    toast('Could not open the release notes. Try again.');
  } finally {
    updateLoading = false;
  }
}

function renderUpdate(state) {
  const update = state.update || {};
  const installer = state.installer || {};
  const available = update.status === 'available';
  const checking = update.status === 'checking' || Boolean(installer.busy);
  $('update-version').textContent = 'Version ' + state.version;
  $('check-update').disabled = checking;
  $('check-update').textContent = checking ? 'Checking…' : available ? 'See what’s new' : 'Check for updates';
  $('update-message').textContent = available ? 'Version ' + update.version + ' is available.'
    : update.status === 'current' ? 'You have the latest version.'
    : update.status === 'unavailable' ? 'Could not reach GitHub. Try again later.'
    : checking ? 'Looking on GitHub…' : 'Updates are only looked for when Companion opens.';
  $('auto-update-note').textContent = installer.available
    ? 'When Companion opens, download a new version and install it when you quit.'
    : 'Look for a new version when Companion opens.';
  $('sidebar-update').hidden = !available;
  $('sidebar-update').textContent = available ? 'Update to ' + update.version : '';
  $('install-update').hidden = !installer.available;
  $('install-update').disabled = Boolean(state.bridge?.running || installer.busy);
  $('install-update').title = state.bridge?.running ? 'Stop the connection before installing.' : '';
  // Pop the notes once: at launch only while idle; always after a manual check.
  if (available && update.version !== presentedUpdate && (!state.bridge?.running || update.manual)) showUpdateDetails(update.version);
}

/* Light show page: live preview of the selected (or hovered) mode on the MX2 photo. */
const photo = new Image();
photo.src = 'mx2.png';
const showMode = () => Number(lastState?.options?.show_mode ?? 0);

let lastPattern = 1;  // Where Shuffle off, or a step from Shuffle, lands.

async function selectMode(mode) {
  if (mode) lastPattern = mode;
  if (lastState?.options) lastState.options.show_mode = mode;
  renderPicker();
  const result = await call('set_option', 'show_mode', mode);
  if (!result?.ok && lastState) render(lastState);
}

function buildPicker() {
  const grid = $('show-board-grid'), count = LightShow.MODES.length;
  if (!grid.childElementCount) {
    const group = (label, modes) => {
      const title = document.createElement('div');
      title.className = 'board-label';
      title.textContent = label;
      grid.append(title);
      for (const mode of modes) {
        const pad = document.createElement('button');
        pad.type = 'button';
        pad.className = 'board-pad';
        pad.dataset.mode = mode;
        pad.innerHTML = `<small>${mode || '∞'}</small><span></span>`;
        pad.lastChild.textContent = LightShow.name(mode);
        pad.title = LightShow.name(mode);
        pad.onclick = () => { selectMode(mode); closeBoard(); };
        grid.append(pad);
      }
    };
    const range = (from, to) => Array.from({length: to - from + 1}, (_, i) => from + i);
    group('Deck A pads', range(1, 8));
    group('Deck B pads', range(9, 16));
    group(`Shuffle, then 17 on FILTER and 18–${count} with CUE (left back, right forward)`, [0, ...range(17, count)]);
    $('show-choose').onclick = () => $('show-board').hidden ? openBoard() : closeBoard();
    const step = delta => selectMode(showMode() ? (showMode() - 1 + delta + count) % count + 1 : delta > 0 ? 1 : count);
    $('show-prev').onclick = () => step(-1);
    $('show-next').onclick = () => step(1);
    $('show-shuffle').onclick = () => selectMode(showMode() ? 0 : lastPattern);
    document.addEventListener('pointerdown', event => {
      if (!$('show-board').hidden && !event.target.closest('#show-board, #show-choose')) closeBoard(false);
    });
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape' && !$('show-board').hidden) closeBoard();
    });
  }
  renderPicker();
}

function openBoard() {
  $('show-board').hidden = false;
  $('show-choose').setAttribute('aria-expanded', 'true');
  ($('show-board').querySelector('[aria-pressed="true"]') || $('show-board').querySelector('.board-pad')).focus();
}

function closeBoard(refocus = true) {
  $('show-board').hidden = true;
  $('show-choose').setAttribute('aria-expanded', 'false');
  if (refocus) $('show-choose').focus();
}

function renderPicker() {
  const mode = showMode(), count = LightShow.MODES.length;
  if (mode) lastPattern = mode;
  $('show-choose-name').textContent = mode ? `${mode}. ${LightShow.name(mode)}` : 'Shuffle';
  const live = lastState?.options?.show_live_indicator !== 'off' && lastState?.live_show_mode;
  for (const pad of $('show-board-grid').children) {
    if (!pad.dataset.mode) continue;
    pad.setAttribute('aria-pressed', String(Number(pad.dataset.mode) === mode));
    pad.classList.toggle('is-live', Number(pad.dataset.mode) === live);
  }
  $('show-shuffle').setAttribute('aria-pressed', String(!mode));
  $('show-count').textContent = mode ? `${mode} / ${count}` : `All ${count}`;
  $('show-prev').setAttribute('aria-label', `Previous pattern: ${LightShow.name(mode ? (mode + count - 2) % count + 1 : count)}`);
  $('show-next').setAttribute('aria-label', `Next pattern: ${LightShow.name(mode ? mode % count + 1 : 1)}`);
  $('studio-name').textContent = LightShow.name(mode);
  $('studio-blurb').textContent = LightShow.BLURBS[mode];
  animate();
}

const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
function animate() {
  if (page !== 'show' || document.hidden || animate.running) return;
  const canvas = $('show-big');
  let lastFrame = -Infinity;
  const tick = now => {
    animate.running = false;
    if (page !== 'show' || document.hidden) return;
    if (now - lastFrame >= 1000 / 30 - 1) {
      const width = Math.min(960, Math.round(canvas.clientWidth * Math.min(devicePixelRatio, 1.5)));
      if (width && canvas.width !== width) {
        canvas.width = width;
        canvas.height = Math.round(width * 9 / 16);
      }
      LightShow.draw(canvas, showMode(), reducedMotion.matches ? 1 : now / 1000, photo);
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
LightShow.GLOW?.addEventListener('load', animate);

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
  if (!bridge.running) return state.error ? ['Bridge stopped', state.error]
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
  $('mapping-chip').textContent = installed ? 'Installed' : state.mapping_opened ? 'Opened in djay' : 'Not installed';
  $('import').textContent = installed ? 'Reinstall' : 'Install';
  const name = state.mapping?.name || 'Traktor MX2 - Native RGB';
  $('mapping-hint').textContent = installed
    ? name + ' on MX2 for djay. Keep the direct Traktor MX2 device off.'
    : name + '. Install once, then quit and reopen djay.';
  $('version').textContent = 'Version ' + state.version;
  renderUpdate(state);
  const native = selected === 'native';
  $('nav-leds').hidden = $('nav-bonus').hidden = !native;
  if (!native && ['leds', 'bonus'].includes(page)) show('connection');

  $('background-option').hidden = !state.background_available;
  PadMemory.setConnection(native && bridge.ready && hardware.connected, state.pad_game);
  const livePattern = $('show-live');
  const pattern = state.options?.show_live_indicator !== 'off' && state.live_show_mode;
  if (pattern) {
    const label = `Live · ${LightShow.name(pattern)}`;
    if (livePattern.textContent !== label) livePattern.textContent = label;
  }
  livePattern.classList.toggle('is-live', Boolean(pattern));
  livePattern.setAttribute('aria-hidden', String(!pattern));
  document.querySelectorAll('input[data-option]').forEach(input => {
    const value = input.name === 'jog_ring' && typeof state.side_meter === 'boolean'
      ? (state.side_meter ? 'meter' : 'status') : state.options?.[input.name];
    if (value !== undefined) input.checked = String(value) === input.dataset.on;
    if (input.name === 'hotcue_sync') input.disabled = !state.hotcue_sync_available || state.options?.pad_engine !== 'companion';
    if (input.name === 'pad_engine') input.disabled = !state.hotcue_sync_available;
    if (input.name === 'stems_eq') input.disabled = state.options?.layout !== 'stems';
    if (['interactive_show', 'undercarriage_controls', 'peak_led'].includes(input.name)) input.disabled = !native;
  });
  $('hotcue-sync-note').textContent = !state.hotcue_sync_available ? 'Available in Native mode.'
    : state.options?.pad_engine !== 'companion' ? 'Included with djay pad modes.'
    : 'Uses the Hot Cue Sync mapping. The selected LED color scheme still applies to the other buttons.';
  applyAppearance(state.options?.appearance);
  if (state.options?.led_colors) $('led-scheme').value = state.options.led_colors;
  const engine = state.options?.pad_engine || 'companion';
  const djayPads = engine !== 'companion';
  document.querySelectorAll('input[name="pad-preset"]').forEach(radio => {
    radio.checked = radio.value === engine;
    radio.disabled = !state.hotcue_sync_available;
  });
  $('pads-djay').hidden = !djayPads;
  if (!state.hotcue_sync_available) $('pads-preset-note').textContent = 'Available in Native mode. MIDI mode uses the Companion preset.';
  $('pad-editor-status').textContent = state.mapping?.installed
    ? 'Installed in djay.' : 'Not in djay yet: Install, then quit and reopen djay once.';
  document.querySelectorAll('select[data-option]').forEach(select => {
    const value = state.options?.[select.name];
    if (value !== undefined) select.value = String(value);
    if (select.classList.contains('pad-mode-select')) return;
    select.disabled = state.options?.idle_show !== 'on'
      || ('interactive' in select.dataset && state.options?.interactive_show !== 'on');
  });
  $('show-summary').textContent = LightShow.name(showMode()) + (state.options?.idle_show === 'on' ? '' : ', off');
  if (page === 'show') renderPicker();
  sendOptions();
  if (state.error && state.error !== render.lastError) toast(state.error);
  render.lastError = state.error;
}

/* The control reference shows what each control does with the current options. */
function sendOptions(force = false) {
  const options = JSON.stringify(lastState?.options || {});
  if (!force && options === sendOptions.last) return;
  sendOptions.last = options;
  $('cheat-frame').contentWindow?.postMessage({type: 'mx2-options', options: JSON.parse(options)}, '*');
}
$('cheat-frame').addEventListener('load', () => { sendTheme(); sendOptions(true); });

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
['confirm-remove', 'update-dialog'].forEach(id => $(id).addEventListener('click', event => { if (event.target === $(id)) closeDialog(); }));

document.querySelectorAll('input[name="connection-mode"]').forEach(input => {
  input.onchange = async () => {
    if (!input.checked) return;
    const result = await call('set_connection_mode', input.value);
    if (!result?.ok && lastState) render(lastState);
  };
});
document.querySelectorAll('input[data-option]').forEach(input => {
  input.onchange = async () => {
    const raw = input.checked ? input.dataset.on : input.dataset.off;
    const result = await call('set_option', input.name, /^\d+$/.test(raw) ? Number(raw) : raw);
    if (!result?.ok && lastState) render(lastState);
  };
});

$('led-scheme').onchange = async () => {
  const result = await call('set_option', 'led_colors', $('led-scheme').value);
  if (!result?.ok && lastState) render(lastState);
};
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

$('open-reference-browser').onclick = () => call('open_cheat_sheet');
$('reference-fullscreen').onclick = async () => {
  const result = await call('toggle_controls_fullscreen');
  if (!result?.ok) return;
  const button = $('reference-fullscreen');
  button.setAttribute('aria-pressed', String(result.fullscreen));
  button.querySelector('span').textContent = result.fullscreen ? 'Exit full screen' : 'Full screen';
};
$('quit-app').onclick = quitApp;
$('check-update').onclick = () => lastState?.update?.status === 'available'
  ? showUpdateDetails(lastState.update.version) : call('check_for_updates', true);
$('sidebar-update').onclick = () => showUpdateDetails(lastState.update.version);
$('open-release').onclick = () => call('open_update_release', presentedUpdate);
$('install-update').onclick = async () => { if ((await call('install_update'))?.ok) closeDialog(); };

document.addEventListener('keydown', event => {
  const mod = event.metaKey || event.ctrlKey;
  if (event.key === 'Escape') {
    if (!$('mapping-menu').hidden) { closeMenu(); $('mapping-menu-button').focus(); }
    else if (!quitting && !closeDialog() && page === 'controls') show(previousPage);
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
