'use strict';

(() => {
  const $ = id => document.getElementById(id);
  const page = $('page-leds');
  const toolbar = page.querySelector('.leds-toolbar');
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

  page.querySelector('.page-head p').hidden = true;
  // Shortcuts and wording written for the Mac.
  document.querySelectorAll('kbd').forEach(key => { key.textContent = key.textContent.replace('⌘', 'Ctrl+'); });
  document.querySelectorAll('small').forEach(note => { if (note.textContent === 'This Mac') note.textContent = 'This PC'; });

  document.querySelectorAll('.nav button').forEach(button => {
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
