/* The MX2's mode buttons and Companion's own pad banks, shared by the Pads page and the pads overlay. */
const PAD_BUTTONS = [['hotcue', 'HOTCUE'], ['stems', 'STEMS'], ['pattern', 'PATTERN'], ['flux_loop', 'FLUX LOOP']];
const n8 = f => [1, 2, 3, 4, 5, 6, 7, 8].map(f);
const COMPANION_BANKS = [  // CONTROL-GUIDE.md, Pad banks.
  {label: 'Hot Cues', color: 'blue', normal: n8(n => `Hot Cue ${n}`), shift: n8(n => `SHIFT Cue ${n} (hold: delete)`)},
  {label: 'Stems', color: 'purple', normal: ['Drums', 'Bass', 'Other', 'Vocals'].map(s => `Mute ${s}`).concat(['Drums', 'Bass', 'Other', 'Vocals'].map(s => `Solo ${s}`)),
   shift: ['Drums', 'Bass', 'Other', 'Vocals'].map(s => `Solo ${s}`).concat(['Drums', 'Bass', 'Other', 'Vocals'].map(s => `Mute ${s}`))},
  {label: 'Sampler', color: 'orange', normal: n8(n => `Sample ${n}`), shift: n8(n => `Stop sample ${n}`)},
  {label: 'Flux loop', color: 'green', normal: ['1/32', '1/16', '1/8', '1/4', '1/2', '1', '2', '4'].map(b => `Bounce ${b}`),
   shift: ['1/32', '1/16', '1/8', '1/4', '1/2', '1', '2', '4'].map(b => `Loop ${b}`)},
];
const STEM_HOLD = ['Drums', 'Bass', 'Other', 'Vocals'];  // Traktor: holding Stems pads 5-8 (mx2_pad_layout.STEM_HOLD).
const MAGIC_CUES = {label: 'Magic Cues', color: 'blue'};  // A SHIFT + mode button choice that opens no mode.
/* djay names and colors each Magic Cue after the section it is in, but sends only the color (an MX2 LED color).
   Intro and Outro share blue: a blue cue is one of them only at that end of the row. Groove and
   Instrumental share cyan: the rest of the row tells a club track from a song, or both names show.
   Pre-Chorus seems to share Buildup's orange: beside a Verse or Chorus and without a Drop, both show. null: show its number. */
const SECTIONS = {1: 'Chorus', 4: 'Break', 8: 'Verse', 12: 'Drop', 15: 'Post-Chorus'}, BLUE = 11, CYAN = 9, BUILDUP = 3;
function sectionNames(colors) {
  const other = colors.map(color => Boolean(color) && color !== BLUE);
  const has = (...sections) => colors.some(color => sections.includes(color));
  const song = has(1, 8), club = has(3, 12);  // Chorus or Verse; Buildup or Drop.
  return colors.map((color, pad) => {
    if (color === CYAN) return song === club ? 'Groove / Instr.' : club ? 'Groove' : 'Instrumental';
    if (color === BUILDUP) return song && !has(12) ? 'Buildup / Pre' : 'Buildup';
    if (color !== BLUE) return SECTIONS[color] || null;
    const before = other.slice(0, pad).some(Boolean), after = other.slice(pad + 1).some(Boolean);
    const first = colors.slice(0, pad).every(blue => blue === BLUE);  // djay may put two cues in one Intro.
    return before && !after ? 'Outro' : first && after ? 'Intro' : null;
  });
}
/* The colors to name, kept for a second after a light goes off: a pad that blinks keeps its name. */
function keepColors(kept, colors, now) {
  return colors.map((color, pad) => {
    if (color) kept[pad] = {color, until: now + 1000};
    return color || (kept[pad]?.until > now ? kept[pad].color : null);
  });
}
if (typeof module !== 'undefined') module.exports = {sectionNames, keepColors};
