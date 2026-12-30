'use strict';
/* What each MX2 control does in djay, shared by the Controls page and the separate control reference window. */
const ControlActions = (() => {
  const where = control => control.id.startsWith('mixer.') ? (control.deck === 'Mixer' ? 'Center mixer' : `Mixer · channel ${control.deck}`) : `Deck ${control.deck}`;
  function padAction(control, shift, bank) {
    const pad = Number(control.id.split('.').pop());
    const part = 4 - ((pad - 1) % 4);
    const length = ['1/32','1/16','1/8','1/4','1/2','1','2','4'][pad - 1];
    if (bank === 'hotcues') return shift ? `Delete hotcue ${pad}` : `Set hotcue ${pad} if empty; otherwise jump to hotcue ${pad}`;
    if (bank === 'stems') {
      const solo = (pad >= 5) !== shift;
      return `Toggle ${solo ? 'solo' : 'mute'} for Neural Mix part ${part}. Press again to restore.`;
    }
    if (bank === 'pattern') return `${shift ? 'Stop' : 'Trigger'} sample ${pad} in deck ${control.deck}’s sampler bank`;
    return shift ? `Toggle a persistent ${length}-beat autoloop` : `Hold for a ${length}-beat bounce loop; release to exit`;
  }
  /* Companion options change some assignments; the app sends them with postMessage (none when opened on its own). */
  const STEMS = ['Drums', 'Bass', 'Melody', 'Vocals'];
  function optionAction(control, shift, options = {}) {
    const id = control.id, n = Number(id.split('.').pop()), stems = options.layout === 'stems';
    if (stems && /\.fx\.buttons\.\d$/.test(id)) return shift ? (n === 1 ? null : `Toggle FX${n - 1}`) : `Toggle the ${STEMS[n - 1]} stem on or off`;
    const stemEQ = stems && options.stems_eq === 'on';
    if (stems && /\.fx\.knobs\.\d$/.test(id) && !shift) return `Set the ${STEMS[n - 1]} stem ${stemEQ ? 'EQ' : 'volume'}`;
    if (stemEQ && id.endsWith('.channel_fx.amount')) return `FILTER: filter. FX1–3: selected effect ${shift ? 'parameter' : 'Wet/Dry'}. FX4: ${shift ? 'parameter' : 'Wet/Dry'} of all three.`;
    if (stemEQ && id.endsWith('.channel_fx.on')) return `FILTER: filter. FX1–3: ${shift ? 'previous effect in the selected slot' : 'toggle the selected effect'}. FX4: turn the active effects off, or the last ones back on.`;
    if (options.shift_knobs === 'wetdry' && /\.fx\.knobs\.[234]$/.test(id) && shift) return `Set FX${n - 1} wet/dry`;
    if (stems && id.endsWith('.channel_fx.amount') && shift) return 'Hold a deck SHIFT. FX1–3: move the selected effect’s parameter slider. FILTER and FX4: same as without SHIFT';
    if (options.library_buttons === 'swapped') {
      if (id.endsWith('.browse.encoder') && shift) return 'Move through the track being previewed';
      if (id.endsWith('.browse.encoder.push')) return shift ? 'Go back in the library' : 'Switch between library sources and tracks';
      if (id.endsWith('.browse.preview')) return shift ? 'Load selected track without instant double' : 'Load selected track onto this deck';
      if (id.endsWith('.browse.view')) return shift ? 'Show / hide the library' : 'Toggle library preview';
    }
    if (id === 'mixer.mic' && shift) return options.idle_show === 'on'
      ? 'Hold either deck SHIFT: start the light show. The mic stays as it is'
      : 'Nothing. With the Idle light show option on, it starts the light show';
    return null;
  }
  return {where, padAction, optionAction};
})();
