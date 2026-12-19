'use strict';
const siteMenu = document.querySelector('.site-menu');
if (siteMenu) {
  const toggle = siteMenu.querySelector('summary');
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && siteMenu.open) {
      siteMenu.open = false;
      toggle.focus();
    }
  });
  document.addEventListener('click', event => {
    if (!siteMenu.contains(event.target)) siteMenu.open = false;
  });
  siteMenu.querySelectorAll('a').forEach(link => link.addEventListener('click', () => { siteMenu.open = false; }));
}
