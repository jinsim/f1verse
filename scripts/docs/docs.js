// Keep every example and guide available without JavaScript.
const choices = document.querySelector('.switch');
if (choices) {
  const buttons = [...choices.querySelectorAll('button')];
  function showExample(current) {
    for (const button of buttons) {
      button.setAttribute('aria-pressed', String(button === current));
      document.getElementById(button.getAttribute('aria-controls')).hidden = button !== current;
    }
  }
  for (const button of buttons) {
    button.addEventListener('click', () => showExample(button));
  }
  const replayExample = choices.querySelector('[aria-controls="export"]');
  document.querySelector('.under a[href="#start"]').addEventListener('click', () => {
    showExample(replayExample);
  });
  showExample(replayExample);
  choices.hidden = false;
}

const search = document.querySelector('#guides input');
if (search) {
  const groups = document.querySelectorAll('.group');
  function filterGuides() {
    const words = search.value.trim().toLowerCase().split(/\s+/);
    let count = 0;
    for (const group of groups) {
      const title = group.querySelector('h3').textContent;
      for (const item of group.querySelectorAll('li')) {
        const content = (title + ' ' + item.textContent).toLowerCase();
        item.hidden = !words.every(word => content.includes(word));
        if (!item.hidden) count++;
      }
      group.hidden = !group.querySelector('li:not([hidden])');
    }
    document.querySelector('#empty').hidden = count > 0;
    document.querySelector('#guides [role=status]').textContent =
      count === 1 ? '1 guide' : count + ' guides';
  }
  search.closest('label').hidden = false;
  search.addEventListener('input', filterGuides);
  filterGuides();
}

if (navigator.clipboard) {
  for (const code of document.querySelectorAll('.install code, .examples pre code, .guide pre code')) {
    // A REPL transcript contains output as well as commands.
    if (code.textContent.includes('>>>')) continue;
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.className = 'copy';
    copy.textContent = 'Copy';
    copy.setAttribute('aria-live', 'polite');
    let reset;
    copy.addEventListener('click', async () => {
      clearTimeout(reset);
      try {
        await navigator.clipboard.writeText(code.textContent);
        copy.textContent = 'Copied';
      } catch {
        const range = document.createRange();
        range.selectNodeContents(code);
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        copy.textContent = 'Selected';
      }
      reset = setTimeout(() => { copy.textContent = 'Copy'; }, 2200);
    });
    code.parentElement.prepend(copy);
  }
}

// Derive shortcuts from the viewer itself. The bundled offline file keeps
// its native event selector, which is also the narrow-screen fallback.
const viewer = document.querySelector('#replay');
if (viewer) {
  const menu = viewer.querySelector('#fv-events');
  const range = viewer.querySelector('#fv-range');
  const rail = document.createElement('div');
  rail.className = 'moments';
  rail.setAttribute('role', 'group');
  rail.setAttribute('aria-label', 'Race events');
  for (const option of menu.options) {
    if (!option.value) continue;
    const button = document.createElement('button');
    button.type = 'button';
    button.value = option.value;
    const label = document.createElement('strong');
    label.textContent = 'Lap ' + option.value;
    button.append(label, option.text.replace(/^Lap \d+ · /, ''));
    button.onclick = () => {
      range.value = button.value;
      range.dispatchEvent(new Event('input'));
    };
    rail.append(button);
  }
  if (rail.childElementCount) {
    menu.after(rail);
    function highlightMoment() {
      for (const item of rail.children) {
        item.setAttribute('aria-current', item.value === range.value ? 'step' : 'false');
      }
    }
    new MutationObserver(highlightMoment).observe(range, {
      attributes: true, attributeFilter: ['aria-valuetext']
    });
    highlightMoment();
  }
}
