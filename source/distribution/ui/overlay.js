/* The pads overlay. It shows what the bridge publishes (pads_surface: lights as djay sends them, so a pad blinks
   and goes off exactly when it does on the MX2) and plays clicks through the bridge, like the controller's own pads. */
'use strict';
const $ = id => document.getElementById(id);
const api = () => window.pywebview?.api;
const pause = ms => new Promise(done => setTimeout(done, ms));
const LEDS = {red: 1, orange: 3, yellow: 5, green: 7, cyan: 9, blue: 11, purple: 14, magenta: 15};  // mx2_native.PALETTE
const SHIFT = 12, MODE = 16, PAD = 20;  // Deck notes, as on the MX2.
let live = null, info = null, closing = false, answered = false;

const ink = hex => {
  const [red, green, blue] = hex.slice(1).match(/../g).map(channel => parseInt(channel, 16));
  return red * .299 + green * .587 + blue * .114 > 110 ? '#0b0d12' : '#fff';
};
const bankInks = new Map();  // Read once per color: asking the page for a style while drawing it is slow.
const bankInk = name => bankInks.get(name) || bankInks.set(name, ink(
  getComputedStyle(document.documentElement).getPropertyValue(`--led-${name}`).trim() || '#000000')).get(name);

/* What went wrong, for four seconds. What works shows by itself, so it is never announced. */
function say(message) {
  text($('say'), message);
  $('say').hidden = false;
  clearTimeout(say.timer);
  say.timer = setTimeout(() => { $('say').hidden = true; }, 4000);
}
async function ask(name, ...args) {
  try {
    const result = await api()[name](...args);
    if (result?.ok) return true;
    say(result?.message || 'That did not work. Try again.');
  } catch { if (!closing) say('Companion did not answer. Try again.'); }
  return false;
}

/* Clicks. One queue, so a press never overtakes its release; whatever is down is renewed or the bridge lets go. */
const down = new Set();
let queue = Promise.resolve(), unsent = false;  // unsent: a click failed, perhaps a release.
function send(deck, number, pressed) {
  const key = `${deck}:${number}`;
  if (pressed === down.has(key)) return;
  pressed ? down.add(key) : down.delete(key);
  if (!closing) queue = queue.then(async () => { if (!await ask('overlay_press', deck, number, pressed)) unsent = true; });
}
setInterval(() => {
  if ((down.size || unsent) && !closing) queue = queue.then(async () => { if ((await api().renew_overlay_presses()).ok) unsent = false; }).catch(() => {});
}, 400);

/* SHIFT. A click serves the next pad or mode button; pushed up, it is locked until a click, a push down,
   or SHIFT on the MX2 lets it go. */
const latched = [false, false], confirmed = [false, false];  // confirmed: the bridge has shown our SHIFT as down.
function setShift(deck, on, lock = false) {
  latched[deck] = on && lock;
  if (!on || !down.has(`${deck}:${SHIFT}`)) confirmed[deck] = false;
  send(deck, SHIFT, on);
  showShift(deck);
}
function showShift(deck) {
  const {shift} = decks[deck], lock = latched[deck];
  if (down.has(`${deck}:${SHIFT}`) && live?.shift) {
    if (live.shift[deck]) confirmed[deck] = true;
    else if (confirmed[deck]) return setShift(deck, false);  // SHIFT on the MX2 was pressed and let go.
  }
  shift.setAttribute('aria-pressed', String(down.has(`${deck}:${SHIFT}`) || Boolean(live?.shift[deck])));
  shift.setAttribute('aria-label', lock ? 'SHIFT, locked' : 'SHIFT');
  shift.title = lock ? 'Click or push down to unlock' : 'Click for the next pad. Push up to lock';
  shift.classList.toggle('is-latched', lock);
  if (!shift.classList.contains('is-dragging')) shift.style.setProperty('--rise', lock ? 1 : 0);
}
const PUSH = 14, CLICK = 4;  // Pixels: a full push, and the most a click may move.
function shiftKey(button, deck) {
  let from = null, rise = 0, moved = false;
  button.addEventListener('pointerdown', event => {
    if (event.button || !live) return;
    button.setPointerCapture(event.pointerId);
    [from, rise, moved] = [event.clientY, latched[deck] ? 1 : 0, false];
  });
  button.addEventListener('pointermove', event => {
    if (from === null) return;
    const push = from - event.clientY;
    if (!moved && Math.abs(push) <= CLICK) return;
    moved = true;
    button.classList.add('is-dragging');  // The key follows the pointer, without easing.
    rise = Math.min(1, Math.max(0, (latched[deck] ? 1 : 0) + push / PUSH));
    button.style.setProperty('--rise', rise);
  });
  const end = cancelled => {
    if (from === null) return;
    from = null;
    button.classList.remove('is-dragging');
    const lock = rise > .5;
    if (cancelled || !live || (moved && lock === latched[deck])) showShift(deck);  // Back where it was.
    else if (moved) setShift(deck, lock, lock);
    else setShift(deck, !down.has(`${deck}:${SHIFT}`));
  };
  button.addEventListener('pointerup', () => end(false));
  for (const type of ['pointercancel', 'lostpointercapture']) button.addEventListener(type, () => end(true));
  button.addEventListener('keydown', event => {
    if (!live) return;
    if (event.key === 'ArrowUp') setShift(deck, true, true);
    else if (event.key === 'ArrowDown') setShift(deck, false);
  });
  button.addEventListener('click', event => {  // The keyboard and VoiceOver: a click without a pointer.
    if (live && !event.detail) setShift(deck, !down.has(`${deck}:${SHIFT}`));
  });
}

function pressable(button, deck, number) {
  let withShift = false;
  button.addEventListener('pointerdown', event => {
    if (event.button || !live) return;
    button.setPointerCapture(event.pointerId);  // Released outside the pad: still a release.
    withShift = event.shiftKey && !down.has(`${deck}:${SHIFT}`);
    if (withShift) send(deck, SHIFT, true);
    send(deck, number, true);
    button.classList.add('is-held');
  });
  const release = () => {
    if (!down.has(`${deck}:${number}`)) return;
    send(deck, number, false);
    // A mouse holds one thing at a time: SHIFT, clicked on, serves the next click, then goes off, unless it is locked.
    if (withShift || (down.has(`${deck}:${SHIFT}`) && !latched[deck])) setShift(deck, false);
    withShift = false;
    button.classList.remove('is-held');
  };
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) button.addEventListener(type, release);
}

const make = (tag, className, parent) => {
  const element = document.createElement(tag);
  if (tag === 'button') element.type = 'button';
  if (className) element.className = className;
  parent?.append(element);
  return element;
};
const text = (element, value) => { if (element.textContent !== value) element.textContent = value; };

function buildDeck(deck) {
  const root = make('section', 'deck', $('decks'));
  root.setAttribute('aria-label', deck ? 'Right deck' : 'Left deck');
  const inside = make('div', 'deck-in', root), top = make('div', 'deck-top', inside);
  const arrow = path => `<svg viewBox="0 0 6 8" aria-hidden="true"><path d="${path}"/></svg>`;
  make('span', 'side', top).innerHTML = deck ? 'RIGHT' + arrow('M0 0l6 4-6 4z') : arrow('M6 0 0 4l6 4z') + 'LEFT';
  const bank = make('span', 'bank', top), latch = make('span', 'tag', top), loop = make('span', 'tag loop', top);
  latch.innerHTML = 'STAYS<span> ON</span>';
  latch.title = 'djay keeps an Instant FX on until its pad is pressed again';
  loop.textContent = 'LOOP';
  latch.hidden = loop.hidden = true;
  const shift = make('button', 'shift', top);
  shift.innerHTML = '<span><svg class="up" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 10.5 8 6l4.5 4.5"/></svg>'
    + '<svg class="lock" viewBox="0 0 16 16" aria-hidden="true"><path d="M5 7.5V5a3 3 0 0 1 6 0v2.5"/><rect x="3" y="7.5" width="10" height="7" rx="1.5" fill="currentColor"/></svg>SHIFT</span>';
  shiftKey(shift, deck);
  const modes = make('div', 'modes', inside), grid = make('div', 'grid', inside);
  return {root, inside, bank, latch, loop, shift,
    modes: PAD_BUTTONS.map(([, name], index) => {
      const button = make('button', 'mode', modes);
      make('span', '', button).textContent = name;
      const label = make('span', '', button);
      pressable(button, deck, MODE + index);
      return {button, label};
    }),
    pads: n8(n => {
      const button = make('button', 'pad-key', grid);
      make('i', '', button).textContent = n;
      const pad = {button, beats: make('em', '', button), name: make('b', '', button), part: make('small', '', button)};
      pressable(button, deck, PAD + n - 1);
      return pad;
    })};
}
const left = buildDeck(0), divide = make('i', 'divide', $('decks'));
divide.setAttribute('aria-hidden', 'true');
const decks = [left, buildDeck(1)];

const modeOf = id => id === 'magic_cues' ? MAGIC_CUES : info?.modes.find(mode => mode.id === id);
/* A SHIFT + Hot Cue pad's label (mx2_pad_layout, pad-banks.js) on two lines. */
const named = label => {
  const cue = /^(SHIFT Cue \d) \(hold: delete\)$/.exec(label);
  return cue ? {name: cue[1], part: 'pre-trigger, hold:\u00a0delete'} : {name: label};
};
/* What a pad does now: {name, beats, part}, with the effect chosen in djay for an Instant FX pad. */
function padText(bank, layer, pad, sections) {
  if (sections && layer === 'normal') return {name: sections[pad] || `Magic Cue ${pad + 1}`};
  const action = live.djay ? info.layout[bank.id][layer][pad] : null;
  const label = live.djay ? info.labels[action] : bank[layer][pad];
  if (sections) return {name: sections[pad] || `Magic Cue ${pad + 1}`, part: action === 'none' ? '' : named(label).part || label};
  if (!live.djay) return named(label);
  const effect = /^fx([1-8])$/.exec(action);
  if (effect && info.fx) return info.fx.names[effect[1] - 1];
  if (action === 'none') {
    const holds = info.engine === 'traktor' && bank.id === 'neural_mix' && layer === 'normal' && pad >= 4;
    return holds ? {name: `${STEM_HOLD[pad - 4]} volume`, part: 'LOOP MOVE'} : {name: '', empty: true};
  }
  return named(label);
}

/* A name too long for the large size: a word it would break, over two lines, or two lines above a second text. */
const isLong = (name, part) => /[^\s-]{8}|.{14}/.test(name) || Boolean(part) && name.length > 8;

$('allow').onclick = $('fx-allow').onclick = () => ask('open_privacy');

const cueColors = [[], []];  // Per deck, the last color of each Magic Cue.
function render() {
  const ready = Boolean(live?.lights && info);
  $('notice').hidden = ready || !answered;  // Not before the first answer, or it would flash while opening.
  document.body.classList.toggle('is-off', answered && !ready);
  if (!info) return;
  $('allow').hidden = !info.fx_blocked;
  document.body.classList.toggle('is-compact', info.settings.compact);
  divide.hidden = info.settings.decks !== 'both';
  decks.forEach((view, deck) => {
    view.root.hidden = info.settings.decks === (deck ? 'left' : 'right');
    if (!ready || view.root.hidden) return;
    const layer = live.shift[deck] ? 'shift' : 'normal';
    const bank = live.djay ? info.modes[live.djay_mode[deck]] : COMPANION_BANKS[live.pad_mode[deck]];
    const magic = Boolean(live.magic?.[deck]) && (live.djay ? live.djay_mode[deck] : live.pad_mode[deck]) === 0;  // Hot Cues pads.
    if (!magic) cueColors[deck] = [];
    const sections = magic && sectionNames(keepColors(cueColors[deck], live.cue_colors?.[deck] || [], performance.now()));
    text(view.bank, magic ? MAGIC_CUES.label : bank.label);
    view.inside.style.setProperty('--mode', `var(--led-${bank.color})`);
    view.inside.classList.toggle('is-ending', live.ending[deck] && !live.looping[deck]);
    view.latch.hidden = !(info.fx?.latch && live.djay && bank.id === 'instant_fx');
    view.loop.hidden = !live.looping[deck];
    showShift(deck);
    view.modes.forEach(({button, label}, index) => {
      const lit = live.mode_lights[deck][index];  // A lit button names the mode it is in, even its SHIFT one.
      const opens = !live.djay ? COMPANION_BANKS[index] : lit && layer === 'normal' ? bank
        : modeOf(info.buttons[index][layer === 'shift' ? 1 : 0]);
      text(label, (lit && layer === 'normal' && magic ? MAGIC_CUES : opens)?.label || '');
      button.style.setProperty('--mode', `var(--led-${opens?.color || 'blue'})`);
      button.style.setProperty('--mode-ink', bankInk(opens?.color || 'blue'));
      button.classList.toggle('is-lit', lit);
    });
    view.pads.forEach((pad, index) => {
      const [color, lit] = live.lights[deck][index];
      const {name, beats = '', part = '', empty} = padText(bank, layer, index, sections);
      const hex = LightShow.RGB[color ?? LEDS[bank.color]] || '#ffffff';
      pad.button.style.setProperty('--pad', hex);
      pad.button.style.setProperty('--pad-ink', ink(hex));
      pad.button.classList.toggle('is-lit', lit);
      pad.button.classList.toggle('is-long', isLong(name, part));
      pad.button.classList.toggle('is-empty', Boolean(empty));
      pad.button.classList.toggle('is-held', down.has(`${deck}:${PAD + index}`) || live.held.some(([d, p]) => d === deck && p === index));
      pad.button.setAttribute('aria-label', `Pad ${index + 1}: ${[name || 'nothing', beats, part].filter(Boolean).join(', ')}`);
      text(pad.name, name.replace('Instrumental', 'Instru\u00admental'));  // Where a narrow pad may cut it.
      text(pad.beats, beats);
      text(pad.part, part);
    });
  });
}

/* Settings: saved by Companion, which also moves the window. */
function renderSettings() {
  const {opacity, decks: choice, compact, auto_open: autoOpen} = info.settings;
  if (!sliding) $('opacity').value = opacity;
  $('opacity-value').textContent = `${$('opacity').value}%`;
  $('compact').checked = compact;
  $('auto_open').checked = autoOpen;
  $('fx-access').hidden = $('fx-allow').hidden = !info.fx_blocked;
  for (const button of $('deck-choice').children) button.setAttribute('aria-pressed', String(button.dataset.value === choice));
}
let changes = 0;  // Counted, so an answer asked before a change never puts the old setting back on screen.
async function set(name, value) {  // Shown at once; put back if Companion could not save it.
  const before = info.settings[name];
  const show = shown => { info.settings[name] = shown; render(); renderSettings(); };
  changes += 1;
  show(value);
  if (!await ask('set_overlay', name, value) && info.settings[name] === value) show(before);
  changes += 1;
}
let sliding = false;
$('opacity').oninput = () => {
  sliding = true;
  $('opacity-value').textContent = `${$('opacity').value}%`;
  $('opacity').saving ??= setTimeout(() => {  // At most 25 changes a second while it moves.
    $('opacity').saving = null;
    set('opacity', Number($('opacity').value));
  }, 40);
};
$('opacity').onchange = async () => {
  clearTimeout($('opacity').saving);
  $('opacity').saving = null;
  await set('opacity', Number($('opacity').value));
  sliding = false;
};
$('compact').onchange = event => set('compact', event.target.checked);
$('auto_open').onchange = event => set('auto_open', event.target.checked);
$('deck-choice').onclick = event => { if (event.target.dataset.value) set('decks', event.target.dataset.value); };
$('size-choice').onclick = event => { if (event.target.dataset.value) ask('resize_overlay', event.target.dataset.value); };
/* The preset the window has now, if any: dragging an edge leaves all three unmarked. */
const SIZES = {small: [420, 190], medium: [640, 270], large: [960, 400]};  // mx2_overlay.SIZES
function markSize() {
  for (const button of $('size-choice').children) {
    const [width, height] = SIZES[button.dataset.value];
    button.setAttribute('aria-pressed', String(Math.abs(innerWidth - width) < 3 && Math.abs(innerHeight - height) < 3));
  }
}
window.addEventListener('resize', markSize);
markSize();
function openSheet(open) {
  $('sheet').hidden = !open;
  $('settings').setAttribute('aria-expanded', String(open));
}
$('settings').onclick = () => openSheet($('sheet').hidden);
document.addEventListener('pointerdown', event => { if (!$('sheet').contains(event.target) && !$('settings').contains(event.target)) openSheet(false); });
document.addEventListener('keydown', event => { if (event.key === 'Escape') openSheet(false); });
$('tools').addEventListener('mousedown', event => event.stopPropagation());  // The bar moves the window, its buttons don't.
function showLock(locked) {
  if (info) info.locked = locked;
  document.body.classList.toggle('is-locked', locked);
  $('bar').classList.toggle('pywebview-drag-region', !locked);  // pywebview moves the window by this class.
  $('lock').setAttribute('aria-pressed', String(locked));
  $('lock').title = locked ? 'Unlock to move or resize' : 'Lock its place and size';
  $('shackle').setAttribute('d', 'M5.5 7V5a2.5 2.5 0 0 1 5 0' + (locked ? 'v2' : ''));
}
$('lock').onclick = async () => {
  const locked = !info?.locked;
  changes += 1;
  showLock(locked);
  if (!await ask('lock_overlay', locked)) showLock(!locked);
  changes += 1;
};
$('close').onclick = async () => {
  document.body.classList.add('is-closing');  // The window follows a quarter of a second later.
  if (!await ask('close_overlay_window')) document.body.classList.remove('is-closing');
};
document.addEventListener('contextmenu', event => event.preventDefault());

async function follow() {
  let stamp = null;
  while (!closing) {
    try {
      const answer = await api().wait_pad_live(stamp);
      if (answer.closing) { closing = true; break; }
      stamp = answer.stamp;
      live = answer.pads;
      answered = true;
      if (!live) latched.fill(false), confirmed.fill(false);
      if (!live) for (const key of [...down]) send(...key.split(':').map(Number), false);  // The connection stopped.
      render();
    } catch { await pause(500); }
  }
}
async function refresh() {  // An effect changed in djay, a pad or option changed in Companion.
  while (!closing) {
    let wait = 150;
    try {
      const asked = changes, answer = await api().get_overlay_info();
      if (info && asked !== changes) Object.assign(answer, {settings: info.settings, locked: info.locked});
      info = answer;
      showLock(info.locked);
      render();
      renderSettings();
    } catch { wait = 500; }
    await pause(wait);
  }
}
window.addEventListener('pywebviewready', () => { follow(); refresh(); }, {once: true});
