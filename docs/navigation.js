'use strict';
// Shared by every page: the menu, and section folding on phones.
const siteMenu = document.querySelector('.site-menu');
if (siteMenu) {
  const toggle = siteMenu.querySelector('summary');
  const wide = matchMedia('(min-width: 1100px)');
  const inline = () => siteMenu.classList.contains('inline');
  const sync = () => { siteMenu.classList.toggle('inline', wide.matches); siteMenu.open = wide.matches; };
  sync();
  wide.addEventListener('change', sync);
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && siteMenu.open && !inline()) {
      siteMenu.open = false;
      toggle.focus();
    }
  });
  document.addEventListener('click', event => {
    if (!inline() && !siteMenu.contains(event.target)) siteMenu.open = false;
  });
  siteMenu.querySelectorAll('a').forEach(link => link.addEventListener('click', () => { if (!inline()) siteMenu.open = false; }));
}

// On phones, a page longer than three screens folds each section under its heading.
function foldSections(main) {
  const isEnd = node => node.matches && node.matches('.links, footer');
  const fold = (heading, rest, host) => {
    const details = document.createElement('details');
    details.className = 'auto';
    const summary = document.createElement('summary');
    host.insertBefore(details, heading);
    summary.append(heading);
    details.append(summary, ...rest);
    return details;
  };
  let count = 0;
  main.querySelectorAll(':scope > section').forEach(section => {
    const heading = section.querySelector(':scope > h3');
    if (heading && heading === section.firstElementChild) { fold(heading, [...section.children].slice(1), section); count++; }
  });
  [...main.querySelectorAll(':scope > h3')].forEach(heading => {
    const rest = [];
    for (let node = heading.nextElementSibling; node && node.tagName !== 'H3' && node.tagName !== 'SECTION' && !isEnd(node); node = node.nextElementSibling) rest.push(node);
    if (rest.length) { fold(heading, rest, main); count++; }
  });
  if (count) {
    const note = document.createElement('p');
    note.className = 'fold-note';
    note.textContent = `${count} section${count === 1 ? "" : "s"} below. Tap a heading to open it.`;
    main.querySelector('details.auto').before(note);
  }
  return count;
}
function openTarget() {
  if (location.hash.length < 2) return;
  let target;
  try { target = document.getElementById(decodeURIComponent(location.hash.slice(1))); } catch (error) { return; }
  if (!target) return;
  const inner = target.querySelector(':scope > details.auto');
  if (inner) inner.open = true;
  for (let d = target.closest('details'); d; d = d.parentElement && d.parentElement.closest('details')) d.open = true;
  target.scrollIntoView();
}
const caseMain = document.querySelector('main.case');
if (caseMain && matchMedia('(max-width: 700px)').matches && caseMain.scrollHeight > innerHeight * 3 && foldSections(caseMain)) {
  openTarget();
  addEventListener('hashchange', openTarget);
}
// Colour the category label by subject.
document.querySelectorAll('.case .category').forEach(label => {
  const text = label.textContent.toLowerCase();
  if (/spending/.test(text)) label.classList.add('spending');
  else if (/document/.test(text)) label.classList.add('documents');
});
