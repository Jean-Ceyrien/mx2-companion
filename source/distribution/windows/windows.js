'use strict';

(() => {
  const $ = id => document.getElementById(id);
  const page = $('page-leds');
  const workspace = page.querySelector('.leds-workspace');
  const toolbar = page.querySelector('.leds-toolbar');
  const inspector = page.querySelector('.leds-inspector');
  const groups = inspector.querySelector('.leds-groups');
  const editor = inspector.querySelector('.leds-editor');
  const behavior = inspector.querySelector('.leds-behavior');
  const actions = inspector.querySelector('.leds-actions');
  const presetForm = inspector.querySelector('.leds-foot');
  const board = $('leds-board');
  const frame = document.createElement('div');
  frame.className = 'windows-board-frame';
  board.before(frame);
  frame.append(board);

  const views = {
    full: [96, 36, 1088, 648],
    upper: [144, 64, 992, 250],
    pads: [144, 459, 992, 212],
    mixer: [537, 107, 206, 520],
  };
  const view = document.createElement('select');
  view.setAttribute('aria-label', 'Controller view');
  for (const [value, label] of [['full', 'Full controller'], ['upper', 'Upper controls'],
    ['pads', 'Pads & transport'], ['mixer', 'Mixer']]) {
    view.add(new Option(label, value));
  }
  toolbar.prepend(view);
  function showView() {
    const [left, top, width, height] = views[view.value];
    for (const [name, value] of Object.entries({left, top, width, height})) {
      frame.style.setProperty('--frame-' + name, value);
    }
    board.querySelectorAll('.led-spot').forEach(button => {
      const [x, y] = LightShow.PHOTO[Number(button.dataset.ledId)];
      button.hidden = x < left || x > left + width || y < top || y > top + height;
    });
  }
  view.addEventListener('change', showView);
  const spotsReady = new MutationObserver(() => {
    showView();
    spotsReady.disconnect();
  });
  spotsReady.observe(board, {childList: true});
  showView();

  const dock = document.createElement('div');
  dock.className = 'windows-led-dock';
  const behaviorPane = document.createElement('div');
  behaviorPane.className = 'windows-led-behavior';
  behaviorPane.append(behavior, actions);
  dock.append(groups, editor, behaviorPane);
  inspector.replaceChildren(dock);
  $('leds-sel-title').setAttribute('aria-live', 'polite');
  $('leds-sel-sub').hidden = true;
  workspace.classList.add('windows-workspace');
  page.querySelector('.page-head p').hidden = true;
  page.querySelector('.leds-hint').textContent = 'Click or drag to select LEDs. Hold Shift to add more.';

  const presets = document.createElement('dialog');
  presets.className = 'windows-preset-dialog';
  presets.setAttribute('aria-labelledby', 'windows-presets-title');
  presets.innerHTML = `<header><h2 id="windows-presets-title">LED presets</h2>
    <form method="dialog"><button class="secondary" type="submit">Done</button></form></header>`;
  const reset = $('leds-reset-all');
  presets.append(presetForm, reset);
  page.append(presets);
  const openPresets = document.createElement('button');
  openPresets.type = 'button';
  openPresets.className = 'secondary';
  openPresets.textContent = 'Presets…';
  openPresets.setAttribute('aria-haspopup', 'dialog');
  toolbar.append(openPresets);

  const toast = $('toast');
  openPresets.addEventListener('click', () => {
    presets.append(toast);
    presets.showModal();
    $('leds-preset-name').focus();
  });
  presets.addEventListener('keydown', event => {
    if (event.key === 'Escape') event.stopPropagation();
  });
  presets.addEventListener('close', () => {
    document.body.append(toast);
    openPresets.focus();
  });

  document.querySelectorAll('.nav button').forEach(button => {
    const shortcut = button.querySelector('kbd');
    if (shortcut) shortcut.textContent = shortcut.textContent.replace('⌘', 'Ctrl+');
    const name = [...button.childNodes].filter(node => node.nodeType === Node.TEXT_NODE)
      .map(node => node.textContent.trim()).join(' ');
    button.title = name;
    button.setAttribute('aria-label', name);
  });

  board.addEventListener('click', event => {
    if (event.detail !== 0 || !event.target.matches('.led-spot')) return;
    const palette = $('leds-swatches');
    (palette.querySelector('[aria-pressed="true"]') || palette.querySelector('button:not(:disabled)'))?.focus();
  });
})();
