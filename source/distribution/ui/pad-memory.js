'use strict';

const PadMemory = (() => {
  const el = id => document.getElementById(id);
  const api = () => window.pywebview?.api;
  const HERE = document.documentElement.dataset.edition === 'windows' ? 'this PC' : 'this Mac';
  const mode = el('pad-mode'), difficulty = el('pad-difficulty'), player = el('pad-player'), sound = el('pad-sound');
  const start = el('pad-game'), arm = el('pad-game-arm'), countdown = el('pad-game-countdown');
  const canvas = el('pad-game-board'), table = el('pad-scores'), message = el('pad-scores-message');
  const photo = new Image();
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const difficultyOrder = ['easy', 'medium', 'hard', 'expert', 'ultra'];
  let visible = false, available = false, polling = false, busy = false, audio, lastSound = 0, lastBridge;
  let state = {phase: 'idle'}, scores = [], scoreRequest = 0, confirmingClear = false, renderedState, bestBefore = 0;
  const MODE_LABEL = {pads_a: 'deck A', pads_ab: 'both decks', decks_plus: 'decks + transport', all_buttons: 'full board', endless: 'endless'};
  const best = () => scores.reduce((top, entry) => Math.max(top, entry.score), 0);
  const running = () => ['countdown', 'sequence', 'repeat', 'correct'].includes(state.phase);
  const over = () => ['missed', 'timeout'].includes(state.phase);
  const newBest = () => over() && state.score > 0 && state.score > bestBefore;

  const setup = [mode, difficulty, player];
  const formatLabel = value => value ? value[0].toUpperCase() + value.slice(1) : '';
  const playing = () => state.phase !== 'idle';

  try {
    const saved = JSON.parse(localStorage.getItem('mx2-pad-memory') || '{}');
    for (const field of [mode, difficulty, sound]) {
      if (Array.from(field.options).some(option => option.value === saved[field.id])) field.value = saved[field.id];
    }
    if (typeof saved[player.id] === 'string') player.value = saved[player.id].slice(0, 24);
  } catch {}

  function saveSettings() {
    try { localStorage.setItem('mx2-pad-memory', JSON.stringify(Object.fromEntries(
      [mode, difficulty, player, sound].map(field => [field.id, field.value])))); } catch {}
  }

  function unlockAudio() {
    if (sound.value === 'off') return;
    try {
      const Context = window.AudioContext || window.webkitAudioContext;
      if (!audio && Context) audio = new Context();
      if (audio?.state === 'suspended') audio.resume().catch(() => {});
    } catch {}
  }

  function playSound(type, led) {
    if (!audio || audio.state !== 'running' || sound.value === 'off') return;
    const schedules = {
      countdown: [[0, 330, .07]], missed: [[0, 180, .20], [.10, 124, .26]],
      correct: [[0, 440, .12], [.075, 554, .14], [.15, 659, .21]],
      note: [[0, 220 * 2 ** ((led % 12) / 12), .24]],
      hit: [[0, 330 * 2 ** ((led % 12) / 12), .12]],
    };
    const [wave, amp, release] = {soft: ['sine', .085, 1.15], chip: ['square', .045, .75],
      space: ['triangle', .06, 1.45], marimba: ['sine', .10, .65]}[sound.value];
    for (const [delay, hz, duration] of schedules[type] || []) {
      const time = audio.currentTime + delay, osc = audio.createOscillator(), gain = audio.createGain();
      const tail = time + duration * release;
      osc.type = wave;
      osc.frequency.value = hz;
      gain.gain.setValueAtTime(.0001, time);
      gain.gain.exponentialRampToValueAtTime(amp, time + .009);
      gain.gain.exponentialRampToValueAtTime(.0001, tail);
      osc.connect(gain); gain.connect(audio.destination);
      osc.start(time); osc.stop(tail);
    }
  }

  function paint() {
    if (!visible || !photo.complete || !photo.naturalWidth) return;
    const lights = Object.fromEntries(Object.entries(state.lit || {}).map(([led, color]) => [led, [color, true]]));
    LightShow.paint(canvas, lights, photo);
  }
  photo.onload = paint;
  photo.src = 'mx2.png';
  LightShow.GLOW?.addEventListener('load', paint);

  /* One place decides what each state shows (canvas P1 ready, P2 watching, P3 game over). */
  function view() {
    const length = state.length || 0;
    if (!available && !playing()) return {kicker: 'Not ready', title: 'Start a Native connection', note: 'The game plays on the MX2’s own pads.',
      sentence: 'Watch the pads light up, then play the same sequence on the MX2.', status: ['', 'Not ready', 'Start a Native connection to play']};
    switch (state.phase) {
      case 'standby': return {kicker: 'Ready', title: 'Press PLAY to start', note: 'Either PLAY button. SHIFT leaves the game.',
        sentence: 'Armed on the MX2.', status: ['ok', 'Armed', 'Press PLAY on the MX2 to start']};
      case 'countdown': return {sentence: 'Get ready…', status: ['ok', 'Get ready', 'The sequence starts in a moment']};
      case 'sequence': return {chip: `Watch ${Math.max(1, state.shown || 0)} / ${length}`, dots: 'shown',
        sentence: `Watch… the MX2 plays ${length} pads. Your turn comes next.`, status: ['ok', 'Watch the sequence', 'Pads stay locked until your turn']};
      case 'repeat': return {chip: `Your turn · ${state.remaining || 0} s`, turn: true, dots: 'index',
        sentence: `Your turn: play the ${length} pads in the same order.`, status: ['ok', 'Your turn', `${state.remaining || 0} s for the next pad`]};
      case 'correct': return {chip: 'Matched', turn: true, dots: 'all',
        sentence: 'Matched. The next round adds a pad.', status: ['ok', 'Sequence matched', 'The next round adds a pad']};
      case 'missed': case 'timeout': {
        const rank = scores.filter(entry => entry.score > state.score).length + 1;
        const record = newBest();
        return {result: true, best: record, kicker: record ? 'New best' : 'Game over', title: String(state.score || 0),
          note: `Level ${state.level || 1} · ${formatLabel(state.difficulty)}${scores.length ? ` · ${ordinal(rank)} of ${scores.length}` : ''}`,
          sentence: `Game over at level ${state.level || 1}${state.phase === 'timeout' ? ': time ran out.' : '.'}`,
          status: record ? ['ok', `New best: ${state.score}`, `Saved on ${HERE}`] : ['', `Game over · ${state.score || 0}`, state.score ? `Saved on ${HERE}` : 'No score this time']};
      }
      default: return {kicker: 'Ready', title: 'Ready when you are', note: 'Start game here, or Arm on MX2 and press PLAY there.',
        sentence: 'Watch the pads light up, then play the same sequence on the MX2.', status: ['ok', 'Ready to play', 'Native connection running']};
    }
  }
  const ordinal = n => n + (n % 100 >= 11 && n % 100 <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th');

  function render() {
    const v = view(), active = running(), armed = state.phase === 'standby';
    start.disabled = !available || busy;
    start.textContent = over() ? 'Play again' : active ? 'Stop' : 'Start game';
    arm.hidden = active;
    arm.disabled = (!available && !over() && !armed) || busy;
    arm.textContent = over() ? 'Change setup' : armed ? 'Cancel' : 'Arm on MX2';
    setup.forEach(field => { field.disabled = active || armed; });
    el('pad-game-setup').hidden = active || over();
    el('pad-game-round').hidden = !active;
    el('pad-game-round-title').textContent = `${state.length || 0} pads · ${MODE_LABEL[state.mode || mode.value]}`;
    el('pad-game-sentence').textContent = v.sentence;
    el('pad-game-stage').dataset.phase = state.phase;
    el('pad-game-stage').classList.toggle('is-best', Boolean(v.best));
    el('pad-game-level').textContent = active || over() ? state.level || 1 : '–';
    el('pad-game-score').textContent = state.score || 0;
    el('pad-game-best').textContent = Math.max(best(), state.score || 0) || '–';
    const chip = el('pad-game-chip');
    chip.hidden = !v.chip;
    chip.textContent = v.chip || '';
    chip.classList.toggle('is-turn', Boolean(v.turn));
    const card = el('pad-game-card');
    card.hidden = !v.title;
    card.classList.toggle('is-result', Boolean(v.result));
    card.classList.toggle('is-best', Boolean(v.best));
    card.classList.toggle('is-missed', Boolean(v.result && !v.best));
    el('pad-game-kicker').textContent = v.kicker || '';
    if (el('pad-game-status').textContent !== (v.title || '')) el('pad-game-status').textContent = v.title || '';
    el('pad-game-note').textContent = v.note || '';
    const done = v.dots === 'all' ? state.length : v.dots === 'index' ? state.index || 0 : v.dots === 'shown' ? Math.max(0, (state.shown || 0) - 1) : 0;
    const dots = el('pad-game-dots');
    const count = v.dots && state.length <= 24 ? state.length : 0;  // Long endless rounds would not fit as dots.
    if (dots.childElementCount !== count) dots.replaceChildren(...Array.from({length: count}, () => document.createElement('span')));
    [...dots.children].forEach((dot, i) => dot.className = i < done ? 'done' : i === done && v.dots !== 'all' ? 'now' : '');
    window.padMemoryStatus = () => v.status;
    if (visible && typeof lastState !== 'undefined' && lastState) renderStatus(lastState);

    const beat = state.phase === 'countdown' && state.remaining ? String(state.remaining) : '';
    countdown.hidden = !beat;
    if (beat !== countdown.textContent) {
      countdown.textContent = beat;
      countdown.getAnimations().forEach(animation => animation.cancel());
      if (beat && !reduced.matches) countdown.animate([
        {opacity:0,transform:'scale(.94)'},{opacity:1,transform:'scale(1)',offset:.22},
        {opacity:1,offset:.72},{opacity:0,transform:'scale(1.025)'},
      ], {duration:900,easing:'ease-out',fill:'both'});
    }
    paint();
  }

  async function loadScores() {
    const request = ++scoreRequest;
    if (!api()?.get_pad_scores) return;
    try {
      const result = await api().get_pad_scores(mode.value);
      if (request !== scoreRequest) return;
      scores = result.ok ? result.scores : [];
      drawScores(result.ok ? '' : result.message);
    } catch {
      if (request === scoreRequest) drawScores('The local scores could not be opened.');
    }
  }

  async function editScore(entry, name) {
    try {
      const result = await api().update_pad_score(entry.id, name);
      if (!result.ok) throw new Error(result.message || 'The score could not be updated.');
      await loadScores();
    } catch (error) {
      message.textContent = error.message || 'The score could not be updated.';
    }
  }

  function when(played) {
    const date = new Date(played), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(played).setHours(0, 0, 0, 0)) / 864e5);
    if (Date.now() - date < 90e3) return 'now';
    if (days === 0) return 'today';
    if (days === 1) return 'yesterday';
    return days < 7 ? date.toLocaleDateString(undefined, {weekday: 'long'}) : date.toLocaleDateString();
  }

  /* Leaderboard as rows (canvas P1-P3): rank, player, difficulty and when, score. The newest score glows after a game.
     Rename and Remove sit on each row; Remove asks once more on the same button. */
  function drawScores(error = '') {
    const sorted = [...scores].sort((a, b) => b.score - a.score || b.id - a.id);
    const newest = over() && state.score ? Math.max(0, ...scores.map(entry => entry.id)) : null;
    el('pad-scores-kicker').textContent = `Leaderboard · ${formatLabel(MODE_LABEL[mode.value])}`;
    message.textContent = error || (sorted.length ? '' : `No scores yet. Finish a game and it shows here, saved on ${HERE}.`);
    el('pad-clear-scores').hidden = !sorted.length;
    el('pad-cancel-clear').hidden = !confirmingClear;
    el('pad-clear-scores').textContent = confirmingClear ? 'Clear all scores?' : 'Clear scores';
    table.replaceChildren(...sorted.map((entry, i) => {
      const row = document.createElement('li');
      row.classList.toggle('is-new', entry.id === newest);
      row.innerHTML = '<i></i><span><b></b><small></small></span><em></em>';
      row.querySelector('i').textContent = i + 1;
      row.querySelector('b').textContent = entry.player;
      row.querySelector('small').textContent = `${formatLabel(entry.difficulty)} · ${when(entry.played)}`;
      row.querySelector('em').textContent = entry.score;
      const icon = (name, label, action) => {
        const button = Object.assign(document.createElement('button'), {type: 'button', className: 'icon-button memory-row-action'});
        button.setAttribute('aria-label', label); button.title = label;
        button.innerHTML = `<svg><use href="#${name}"/></svg>`;
        button.onclick = action;
        row.append(button);
        return button;
      };
      icon('i-edit', `Rename ${entry.player}`, () => {
        const input = Object.assign(document.createElement('input'), {value: entry.player, maxLength: 24, className: 'leds-rename'});
        input.setAttribute('aria-label', 'New player name');
        row.querySelector('span').replaceWith(input);
        row.querySelectorAll('button').forEach(button => button.remove());
        let done = false;
        const finish = save => { if (done) return; done = true; save && input.value.trim() && input.value.trim() !== entry.player ? editScore(entry, input.value.trim()) : drawScores(); };
        input.addEventListener('keydown', event => {
          if (event.key === 'Enter') finish(true);
          if (event.key === 'Escape') finish(false);
        });
        input.addEventListener('blur', () => finish(true));
        input.focus(); input.select();
      });
      const remove = icon('i-trash', `Remove this score`, () => {
        if (!remove.classList.contains('is-armed')) {
          remove.classList.add('is-armed'); remove.title = 'Click again to remove';
          setTimeout(() => { remove.classList.remove('is-armed'); remove.title = 'Remove this score'; }, 3000);
          return;
        }
        editScore(entry, null);
      });
      return row;
    }));
  }

  function apply(next, quiet = false) {
    const serialized = JSON.stringify(next);
    if (!quiet && serialized === renderedState) return;
    renderedState = serialized;
    const previous = state;
    state = next;
    if (next.bridge_pid !== lastBridge) { lastBridge = next.bridge_pid; lastSound = 0; quiet = true; }
    for (const [id,type,led] of next.events || []) {
      if (id > lastSound && !quiet) playSound(type, led);
      lastSound = Math.max(lastSound,id);
    }
    if (previous.phase !== next.phase && ['standby', 'countdown'].includes(next.phase) && !['standby', 'countdown'].includes(previous.phase)) bestBefore = best();
    if (previous.phase !== next.phase && ['missed','timeout','idle'].includes(next.phase)) loadScores();
    render();
  }

  async function poll(quiet = false) {
    if (!visible || document.hidden || polling || !api()?.get_pad_game) return;
    polling = true;
    try {
      const next = await api().get_pad_game();
      if (visible && !document.hidden) apply(next, quiet);
    } catch {} finally { polling = false; }
  }

  async function request(enabled, armed = false) {
    if (!api() || busy) return;
    if (enabled) unlockAudio();
    busy = true;
    render();
    try {
      const result = await api().set_pad_game(enabled, mode.value, difficulty.value, player.value, armed);
      if (!result.ok) throw new Error(result.message || 'The game state could not be changed.');
      await poll();
    } catch (error) {
      toast(error.message || 'The game state could not be changed.');
    } finally { busy = false; render(); }
  }

  start.onclick = () => request(!running());  // Start (also from armed), Stop, or Play again.
  arm.onclick = () => over() || state.phase === 'standby' ? request(false) : request(true, true);
  mode.addEventListener('change', () => { confirmingClear = false; loadScores(); });
  el('pad-cancel-clear').onclick = () => { confirmingClear = false; drawScores(); };
  el('pad-clear-scores').onclick = async () => {
    if (!confirmingClear) { confirmingClear = true; drawScores(); return; }
    confirmingClear = false;
    try {
      const result = await api().clear_pad_scores(mode.value);
      if (!result.ok) throw new Error(result.message || 'The local scores could not be cleared.');
      await loadScores();
    } catch (error) { drawScores(error.message); }
  };
  for (const field of [mode, difficulty, player, sound]) field.addEventListener('change', saveSettings);
  sound.addEventListener('change', unlockAudio);
  document.addEventListener('visibilitychange', () => poll(true));
  setInterval(() => poll(), 75);

  return {
    setConnection(ready, snapshot) {
      available = Boolean(ready);
      if (!api()?.get_pad_game && snapshot) apply(snapshot, true);
      else if (!available && playing()) apply({phase:'idle'}, true);
      else render();
    },
    setVisible(value) {
      visible = value;
      if (visible) { render(); drawScores(); poll(true); loadScores(); }
    },
  };
})();
