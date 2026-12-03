'use strict';

let lastState = null;
let polling = false;
let stopRequested = false;
let quitting = false;
let quitPollTimer = null;
let opener = null;
const $ = id => document.getElementById(id);
const api = () => window.pywebview?.api;

function toast(message) {
  $('toast').textContent = message;
  $('toast').hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { $('toast').hidden = true; }, 6500);
}

/* Layers: one open at a time (options sheet, help, confirm, controls); the light show picker opens over Options. */
const LAYERS = '#options:not([hidden]), #help:not([hidden]), #confirm-remove:not([hidden]), #controls:not([hidden]), #update-dialog:not([hidden])';
const openers = [];
function openLayer(id) {
  if (id !== 'show-picker' && id !== 'leds') closeLayer(true);
  openers.push(document.activeElement);
  const layer = $(id);
  layer.hidden = false;
  if (id === 'options') $('scrim').hidden = false;
  if (id === 'leds') $('options').inert = true;
  if (id === 'controls' && !$('cheat-frame').src) $('cheat-frame').src = $('cheat-frame').dataset.src;
  if (id === 'show-picker') { buildPicker(); buildPicker.openedAt = performance.now(); }
  (layer.querySelector('[aria-checked="true"]') || layer.querySelector('[data-close]') || layer).focus({preventScroll: true});
  animate();
}

function closeLayer(all = false) {
  const open = !$('leds').hidden ? $('leds')
    : !$('show-picker').hidden ? $('show-picker') : document.querySelector(LAYERS);
  if (!open) return false;
  open.hidden = true;
  if (open.id === 'options') $('scrim').hidden = true;
  if (open.id === 'leds') $('options').inert = false;
  openers.pop()?.focus?.();
  if (all && ['show-picker', 'leds'].includes(open.id)) return closeLayer(true);
  return true;
}

/* Light show previews: drawn only while the Options sheet or the picker is open. */
const photo = new Image();
photo.src = 'mx2.png';
let previewMode = null;
const showMode = () => Number(lastState?.options?.show_mode ?? 0);

function buildPicker() {
  if ($('mode-grid').children.length) return renderPicker();
  for (let mode = 0; mode <= LightShow.MODES.length; mode++) {
    const card = document.createElement('button');
    card.type = 'button';
    card.className = 'mode';
    card.dataset.mode = mode;
    card.setAttribute('role', 'radio');
    card.innerHTML = `<canvas width="264" height="148" aria-hidden="true"></canvas><span><small>${mode || '∞'}</small>${LightShow.name(mode)}</span>`;
    card.onmouseenter = card.onfocus = () => { previewMode = mode; renderPicker(); };
    card.onclick = async () => {
      if (performance.now() - buildPicker.openedAt < 400) return;  // The click that opened the picker.
      previewMode = null;
      if (lastState?.options) lastState.options.show_mode = mode;
      renderPicker();
      const result = await call('set_option', 'show_mode', mode);
      if (!result?.ok && lastState) render(lastState);
    };
    $('mode-grid').append(card);
  }
  $('mode-grid').onmouseleave = () => { previewMode = null; renderPicker(); };
  renderPicker();
}

function renderPicker() {
  const shown = previewMode ?? showMode();
  document.querySelectorAll('.mode').forEach(card => card.setAttribute('aria-checked', String(Number(card.dataset.mode) === showMode())));
  $('studio-eyebrow').textContent = shown === showMode() ? 'Selected' : 'Preview · click to select';
  $('studio-name').textContent = LightShow.name(shown);
  $('studio-blurb').textContent = LightShow.BLURBS[shown];
}

function animate() {
  if (animate.running) return;
  animate.running = true;
  const tick = now => {
    const t = now / 1000;
    const picker = !$('show-picker').hidden;
    if (!picker && $('options').hidden) { animate.running = false; return; }
    if (picker) {
      LightShow.draw($('show-big'), previewMode ?? showMode(), t, photo);
      document.querySelectorAll('.mode canvas').forEach(canvas => LightShow.draw(canvas, Number(canvas.parentNode.dataset.mode), t));
    } else {
      LightShow.draw($('show-thumb'), showMode(), t, photo);
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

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

let updateLoading = false;
let presentedUpdate = null;
let selectedUpdate = null;

function canShowUpdate() {
  return !quitting && !document.querySelector(LAYERS) && $('show-picker').hidden;
}

async function showUpdateDetails(version) {
  if (!api() || !canShowUpdate() || updateLoading) return;
  updateLoading = true;
  try {
    const details = await api().get_update_details();
    if (!details?.ok || details.version !== version || !canShowUpdate()) return;
    selectedUpdate = version;
    presentedUpdate = version;
    $('update-versions').textContent = 'Installed: ' + lastState.version + ' · Available: ' + version;
    const notes = $('update-notes');
    // Release notes are remote text. Keep every line without interpreting HTML.
    notes.textContent = details.notes.trim() || 'This release has no notes.';
    openLayer('update-dialog');
    notes.scrollTop = 0;
  } catch (error) {
    presentedUpdate = version;
    toast('Could not open the release notes. Try again.');
  } finally {
    updateLoading = false;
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
      ? ['action', 'Device monitor needs attention', hardware.error]
      : ['offline', 'Connect your MX2', 'Plug it in by USB and turn it on.'];
  }
  if (hardware.mode !== selected && hardware.mode !== 'unknown' && !hardware.stale) {
    return ['action', 'Switch the MX2 to ' + label, 'Press both SHIFT buttons together once.'];
  }
  if (hardware.mode === 'unknown' || hardware.stale) {
    const last = hardware.last_observed_mode;
    return ['action', 'Move any control', last
      ? 'Last seen in ' + (last === 'native' ? 'Native' : 'MIDI') + ' mode. Touching a knob confirms the current mode.'
      : 'Touching a knob confirms the controller mode. Companion never changes it.'];
  }
  if (!bridge.running) return ['ready', 'Ready to start', label + ' mode confirmed. Start the connection to djay.'];
  if (stopRequested) return ['ready', 'Stopping…', 'Closing the connection to djay.'];
  if (!bridge.ready) return ['ready', 'Starting…', 'Opening the MX2 for djay port.'];
  if (!state.mapping?.installed) {
    return ['action', 'Install the djay mapping', state.mapping_opened
      ? 'Finish the import in djay, then quit and reopen djay once.'
      : 'One click below. Then quit and reopen djay once.'];
  }
  return ['live', 'Live in djay', 'In djay, select ' + state.mapping.name + ' for MX2 for djay.'];
}

function render(state) {
  lastState = state;
  $('open-led-colors').hidden = state.connection_mode !== 'native';
  const hardware = state.hardware || {};
  const bridge = state.bridge || {};
  const selected = state.connection_mode === 'midi' ? 'midi' : 'native';
  const connected = Boolean(hardware.connected);
  const [kind, title, detail] = status(state);
  const dot = connected ? (hardware.mode === 'native' || hardware.mode === 'midi' ? hardware.mode : 'unknown') : 'offline';
  const modeText = hardware.mode === 'native' ? 'Native mode' : hardware.mode === 'midi' ? 'MIDI mode' : 'Mode not confirmed';
  if (!bridge.running) stopRequested = false;

  $('status-card').dataset.kind = kind;
  $('status-title').textContent = title;
  $('status-detail').textContent = detail;
  document.querySelector('.stage').dataset.kind = dot;
  $('photo-dot').className = 'status-dot ' + dot;
  $('photo-state').textContent = connected ? 'MX2 · ' + modeText : 'Waiting for USB';

  document.querySelectorAll('input[name="connection-mode"]').forEach(input => {
    input.checked = input.value === selected;
    input.disabled = bridge.running || (input.value === 'midi' && !state.midi_available);
  });
  $('mode-hint').textContent = bridge.running ? 'Stop the connection to change mode.'
    : state.platform === 'win32' ? 'Windows uses Native mode with loopMIDI.' : 'Same mode on the MX2: both SHIFT buttons once.';

  const power = $('power');
  power.classList.toggle('running', bridge.running);
  power.classList.toggle('busy', bridge.running && (!bridge.ready || stopRequested));
  $('power-label').textContent = bridge.running ? (stopRequested ? 'Stopping…' : bridge.ready ? 'Stop connection' : 'Starting…') : 'Start connection';
  power.disabled = stopRequested || Boolean(state.installer?.busy);

  const installed = Boolean(state.mapping?.installed);
  const chip = $('mapping-chip');
  chip.textContent = installed ? 'Installed' : state.mapping_opened ? 'Opened' : 'Not installed';
  chip.className = 'chip ' + (installed ? 'ok' : 'warn');
  $('import').textContent = installed ? 'Reinstall' : 'Install';
  const name = state.mapping?.name || 'Traktor MX2 - Native RGB';
  $('mapping-hint').textContent = installed
    ? name + ' on MX2 for djay. Keep the direct Traktor MX2 device off.'
    : name + '. Install once, then quit and reopen djay.';

  $('check-device').classList.toggle('done', connected && hardware.mode === selected && !hardware.stale);
  $('check-bridge').classList.toggle('done', bridge.running && bridge.ready);
  $('check-mapping').classList.toggle('done', installed);
  $('footer-status').textContent = bridge.running
    ? (bridge.fresh ? 'Connected to djay' : 'Waiting for bridge status')
    : state.platform === 'win32' ? 'Create the loopMIDI port “MX2 for djay” before starting' : 'Watching for your MX2';
  $('version').textContent = 'Version ' + state.version;
  const update = state.update || {};
  const installer = state.installer || {};
  const updateButton = $('check-update');
  updateButton.disabled = update.status === 'checking' || Boolean(installer.busy);
  $('install-update').hidden = !installer.available;
  $('install-update').disabled = Boolean(bridge.running || installer.busy);
  $('install-update').title = bridge.running ? 'Stop the bridge before installing an update.' : '';
  $('automatic-update-option').hidden = !installer.available;
  $('automatic-update').checked = Boolean(installer.automatic);
  $('automatic-update').disabled = Boolean(installer.busy);
  updateButton.textContent = update.status === 'available' ? 'Update ' + update.version + ' available'
    : updateButton.disabled ? 'Checking for updates…' : 'Check for updates';
  const message = update.manual && update.status === 'current' ? 'Up to date.'
    : update.manual && update.status === 'unavailable' ? 'Could not check. Try again.' : '';
  if ($('update-message').textContent !== message) {
    $('update-message').textContent = message;
  }
  if (update.status === 'available' && update.version !== presentedUpdate && (!bridge.running || update.manual)) {
    showUpdateDetails(update.version);
  }

  document.querySelectorAll('input[data-option]').forEach(input => {
    const value = state.options?.[input.name];
    if (value !== undefined) input.checked = String(value) === input.dataset.on;
    if (input.name === 'hotcue_sync') input.disabled = !state.hotcue_sync_available;
    if (['interactive_show', 'undercarriage_controls', 'peak_led'].includes(input.name)) {
      input.disabled = state.connection_mode !== 'native';
    }
  });
  $('hotcue-sync-note').textContent = state.hotcue_sync_available
    ? 'Uses the Hot Cue Sync mapping. Colorful LEDs still applies to the other buttons.'
    : 'Available in Native mode on macOS.';
  $('show-name').textContent = LightShow.name(showMode());
  $('show-blurb').textContent = LightShow.BLURBS[showMode()];
  if (!$('show-picker').hidden) renderPicker();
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
$('cheat-frame').addEventListener('load', () => sendOptions(true));

async function poll() {
  if (quitting || polling || !api()) return;
  polling = true;
  try { render(await api().get_state()); }
  catch (error) { $('footer-status').textContent = 'Waiting for the companion service'; }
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
    toast('Open MX2 Companion to stop the bridge and quit.');
    return;
  }
  closeLayer();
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

$('open-controls').onclick = () => openLayer('controls');
$('open-options').onclick = () => openLayer('options');
$('open-help').onclick = () => openLayer('help');
$('open-show-picker').onclick = () => openLayer('show-picker');
document.querySelectorAll('[data-open]').forEach(el => { el.onclick = () => openLayer(el.dataset.open); });
document.querySelectorAll('[data-close]').forEach(el => { el.onclick = () => closeLayer(); });
$('scrim').onclick = () => closeLayer();
document.querySelectorAll('.dialog-wrap').forEach(wrap => {
  wrap.addEventListener('click', event => { if (event.target === wrap && wrap.id !== 'quit-overlay') closeLayer(); });
});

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
$('remove-mappings').onclick = () => { closeMenu(); openLayer('confirm-remove'); };
$('confirm-remove-button').onclick = () => { closeLayer(); call('remove_mappings'); };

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
  ? showUpdateDetails(lastState.update.version)
  : lastState?.installer?.available && !lastState.bridge?.running ? call('install_update') : call('check_for_updates', true);
$('open-release').onclick = () => call('open_update_release', selectedUpdate);
$('install-update').onclick = async () => {
  const result = await call('install_update');
  if (result?.ok && !$('update-dialog').hidden) closeLayer();
};
$('automatic-update').onchange = event => call('set_automatic_install', event.target.checked);
$('update-dialog').onkeydown = event => {
  if (event.key !== 'Tab') return;
  const first = $('update-notes');
  const install = $('install-update');
  const last = install.hidden || install.disabled ? $('open-release') : install;
  if ((event.shiftKey && document.activeElement === first) || (!event.shiftKey && document.activeElement === last)) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
};

document.addEventListener('keydown', event => {
  const mod = event.metaKey || event.ctrlKey;
  if (event.key === 'Tab' && !$('leds').hidden) {
    const focusable = $('leds').querySelectorAll('button:not(:disabled), select, input');
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  } else if (event.key === 'Escape') {
    if (!$('mapping-menu').hidden) { closeMenu(); $('mapping-menu-button').focus(); }
    else if (!quitting) closeLayer();
  } else if (mod && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    if ($('controls').hidden) openLayer('controls'); else closeLayer();
  } else if (mod && event.key === ',') {
    event.preventDefault();
    openLayer('options');
  }
});

$('show-blurb').textContent = LightShow.BLURBS[0];
window.addEventListener('pywebviewready', () => call('check_for_updates'), {once: true});
setInterval(() => {
  if (api() && !quitting && $('update-dialog').hidden) call('check_for_updates');
}, 6 * 60 * 60 * 1000);
setInterval(poll, 650);
poll();
setTimeout(() => {
  if (!api()) {
    $('status-eyebrow').textContent = 'Visual preview';
    $('status-detail').textContent = 'Live detection runs inside the app. Controls and options can be browsed here.';
  }
}, 1500);
