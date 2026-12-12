// Every <select> opens this list instead of the system menu: same look as the app, hover on each choice.
// The <select> stays the source of truth: picking a choice sets its value and fires 'change' as before.
(() => {
  let menu = null, owner = null;

  function close(refocus) {
    if (!menu) return;
    menu.remove();
    owner.removeAttribute('aria-expanded');
    if (refocus) owner.focus();
    menu = owner = null;
  }

  function pick(select, option, refocus) {
    if (select.value !== option.value) {
      select.value = option.value;
      select.dispatchEvent(new Event('input', {bubbles: true}));
      select.dispatchEvent(new Event('change', {bubbles: true}));
    }
    close(refocus);
  }

  function open(select) {
    close(false);
    owner = select;
    menu = document.createElement('div');
    menu.className = 'select-menu';
    menu.setAttribute('role', 'listbox');
    menu.setAttribute('aria-label', select.getAttribute('aria-label') || select.name || 'Choices');
    for (const child of select.children) {
      const options = child.tagName === 'OPTGROUP' ? child.children : [child];
      if (child.tagName === 'OPTGROUP') {
        menu.append(Object.assign(document.createElement('div'), {className: 'select-menu-group', textContent: child.label}));
      }
      for (const option of options) {
        const item = Object.assign(document.createElement('button'), {type: 'button', textContent: option.textContent, tabIndex: -1});
        item.setAttribute('role', 'option');
        item.setAttribute('aria-selected', option.selected);
        item.disabled = option.disabled;
        // A click from Enter or Space has no detail: only then does focus go back to the select (no ring after a mouse choice).
        item.onclick = event => pick(select, option, event.detail === 0);
        menu.append(item);
      }
    }
    // One highlight at a time, as in a Mac menu: the pointer moves the keyboard focus.
    menu.onmousemove = event => {
      const item = event.target.closest('button');
      if (item && !item.disabled && item !== document.activeElement) item.focus({preventScroll: true});
    };
    document.body.append(menu);
    select.setAttribute('aria-expanded', 'true');
    // Below the select, or above it when the window has no room; as wide as the select at least.
    const box = select.getBoundingClientRect();
    const below = innerHeight - box.bottom - 8, above = box.top - 8;
    const up = below < Math.min(menu.scrollHeight, 240) && above > below;
    menu.style.minWidth = box.width + 'px';
    menu.style.maxHeight = Math.max(120, up ? above : below) - 4 + 'px';
    menu.style.left = Math.max(8, Math.min(box.left, innerWidth - menu.offsetWidth - 8)) + 'px';
    menu.style.top = (up ? box.top - menu.offsetHeight - 4 : box.bottom + 4) + 'px';
    menu.style.transformOrigin = up ? 'bottom left' : 'top left';
    const current = menu.querySelector('[aria-selected="true"]') || menu.querySelector('button:not(:disabled)');
    current?.focus();
    current?.scrollIntoView({block: 'nearest'});
  }

  const items = () => [...menu.querySelectorAll('button:not(:disabled)')];
  function move(step) {
    const list = items(), at = list.indexOf(document.activeElement);
    const next = list[Math.max(0, Math.min(list.length - 1, at + step))];
    next?.focus();
    next?.scrollIntoView({block: 'nearest'});
  }

  document.addEventListener('mousedown', event => {
    const select = event.target.closest?.('select');
    if (select && !select.disabled && !select.multiple) {
      event.preventDefault();  // no system menu
      if (owner === select) close(false); else open(select);
    } else if (menu && !menu.contains(event.target)) close(false);
  }, true);

  document.addEventListener('keydown', event => {
    const select = event.target.closest?.('select');
    if (select && !menu && !select.disabled && [' ', 'Enter', 'ArrowDown', 'ArrowUp'].includes(event.key)) {
      event.preventDefault();
      open(select);
      return;
    }
    if (!menu) return;
    if (event.key === 'ArrowDown') move(1);
    else if (event.key === 'ArrowUp') move(-1);
    else if (event.key === 'Home') move(-Infinity);
    else if (event.key === 'End') move(Infinity);
    else if (event.key === 'Escape') close(true);
    else if (event.key === 'Tab') { close(true); return; }
    else if (event.key.length === 1 && event.key !== ' ') {
      // Type a letter to jump to the next choice that starts with it.
      const list = items(), at = list.indexOf(document.activeElement);
      const found = [...list.slice(at + 1), ...list.slice(0, at + 1)]
        .find(item => item.textContent.trim().toLowerCase().startsWith(event.key.toLowerCase()));
      found?.focus();
      found?.scrollIntoView({block: 'nearest'});
    } else return;
    event.preventDefault();
    event.stopPropagation();
  }, true);

  // The list belongs to where the select was: anything that moves the page closes it.
  addEventListener('resize', () => close(false));
  addEventListener('blur', () => close(false));
  document.addEventListener('scroll', event => { if (menu && !menu.contains(event.target)) close(false); }, true);
})();
