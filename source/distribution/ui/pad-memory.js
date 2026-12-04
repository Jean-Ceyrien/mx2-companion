'use strict';

const PadMemory = (() => {
  const el = id => document.getElementById(id);
  const api = () => window.pywebview?.api;
  const mode = el('pad-mode'), difficulty = el('pad-difficulty'), player = el('pad-player'), sound = el('pad-sound');
  const start = el('pad-game'), arm = el('pad-game-arm'), countdown = el('pad-game-countdown');
  const canvas = el('pad-game-board'), table = el('pad-scores'), message = el('pad-scores-message');
  const photo = new Image();
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const difficultyOrder = ['easy', 'medium', 'hard', 'expert', 'ultra'];
  let visible = false, available = false, polling = false, busy = false, audio, lastSound = 0, lastBridge;
  let state = {phase: 'idle'}, scores = [], scoreRequest = 0, confirmingClear = false, renderedState;

  const setup = [mode, difficulty, player];
  const formatLabel = value => value ? value[0].toUpperCase() + value.slice(1) : '';
  const playing = () => state.phase !== 'idle';
  const retry = () => ['missed', 'timeout'].includes(state.phase);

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

  function render() {
    start.disabled = !available || busy;
    arm.hidden = playing();
    arm.disabled = !available || busy;
    setup.forEach(field => { field.disabled = playing(); });
    start.textContent = retry() ? 'Play again' : playing() ? 'End game' : 'Start game';
    const phrases = {standby:'Press PLAY on the MX2', countdown:'Get ready', sequence:'Watch the sequence',
      repeat:'Your turn', correct:'Sequence matched', missed:'Sequence missed', timeout:'Time expired'};
    const text = phrases[state.phase] || (available ? 'Ready to play' : 'Start a Native connection to play');
    if (el('pad-game-status').textContent !== text) el('pad-game-status').textContent = text;
    el('pad-game-level').textContent = state.level || 1;
    el('pad-game-score').textContent = state.score || 0;
    el('pad-game-timer').hidden = state.phase !== 'repeat';
    el('pad-game-timer').textContent = `${state.remaining || 0} s left`;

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

  function drawScores(error = '') {
    const key = el('pad-score-sort').value;
    const sorted = [...scores].sort((a,b) => {
      if (key === 'player') return a.player.localeCompare(b.player);
      if (key === 'played') return b.played.localeCompare(a.played);
      const difference = key === 'difficulty' ? difficultyOrder.indexOf(b.difficulty)-difficultyOrder.indexOf(a.difficulty) : b[key]-a[key];
      return difference || b.score-a.score || b.id-a.id;
    });
    table.replaceChildren();
    message.textContent = error || (sorted.length ? '' : 'No scores yet for this mode.');
    el('pad-clear-scores').hidden = !sorted.length;
    el('pad-cancel-clear').hidden = !confirmingClear;
    el('pad-clear-scores').textContent = confirmingClear ? 'Confirm clear' : 'Clear mode';
    for (const entry of sorted) {
      const row = table.insertRow();
      const playerCell = row.insertCell();
      playerCell.textContent = entry.player;
      for (const value of [entry.score, entry.level, formatLabel(entry.difficulty), new Date(entry.played).toLocaleDateString()]) row.insertCell().textContent = value;
      const actions = row.insertCell();
      const button = (label, action) => {
        const node = document.createElement('button');
        node.type = 'button'; node.textContent = label;
        node.onclick = action; actions.append(node);
      };
      button('Rename', () => {
        const input = document.createElement('input');
        input.value = entry.player; input.maxLength = 24;
        input.setAttribute('aria-label', 'New player name');
        playerCell.replaceChildren(input); actions.replaceChildren();
        const commit = () => { if (input.value.trim()) editScore(entry, input.value.trim()); };
        button('Save', commit);
        button('Cancel', () => drawScores());
        input.addEventListener('keydown', event => {
          if (event.key === 'Enter') commit();
          if (event.key === 'Escape') drawScores();
        });
        input.focus();
      });
      button('Remove', () => {
        actions.replaceChildren();
        button('Remove score', () => editScore(entry, null));
        button('Cancel', () => drawScores());
      });
    }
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

  start.onclick = () => request(!playing() || retry());
  arm.onclick = () => request(true, true);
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
  el('pad-score-sort').addEventListener('change', () => drawScores());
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
      if (visible) { render(); poll(true); loadScores(); }
    },
  };
})();
