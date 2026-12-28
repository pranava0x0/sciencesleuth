'use strict';
const categoryLinks = [...document.querySelectorAll('.site-menu a[data-category]')];
const highlightCards = [...document.querySelectorAll('#cases > article')];
const otherCards = [...document.querySelectorAll('#other-investigations article')];
const other = document.getElementById('other-investigations');
const recent = document.getElementById('recent-evidence');
const recentCards = [...recent.querySelectorAll('article')];
function chooseCategory(category, updateAddress = false) {
  if (!categoryLinks.some(link => link.dataset.category === category)) category = 'all';
  categoryLinks.forEach(link => {
    if (link.dataset.category === category) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
  document.querySelectorAll('.subject-menu').forEach(menu => {
    if (menu.dataset.subject === category) menu.setAttribute('aria-current', 'true');
    else menu.removeAttribute('aria-current');
  });
  [...recentCards, ...highlightCards, ...otherCards].forEach(card => {card.hidden = category !== 'all' && card.dataset.category !== category;});
  const recentCount = recentCards.filter(card => !card.hidden).length;
  recent.hidden = recentCount === 0;
  const count = highlightCards.filter(card => !card.hidden).length;
  const otherCount = otherCards.filter(card => !card.hidden).length;
  document.getElementById('empty-highlights').hidden = count !== 0;
  document.getElementById('highlights-title').hidden = count === 0;
  other.hidden = otherCount === 0;
  other.open = count === 0 && otherCount > 0;
  other.querySelector('summary').textContent = 'Other investigations (' + otherCount + ')';
  document.querySelector('.earlier').hidden = category !== 'all';
  document.getElementById('filter-count').textContent = recentCount + ' latest investigations, ' + count + ' highlights, ' + otherCount + ' other investigations';
  if (updateAddress) {
    const url = new URL(location.href);
    category === 'all' ? url.searchParams.delete('category') : url.searchParams.set('category', category);
    history.replaceState(null, '', url);
  }
}
categoryLinks.forEach(link => link.addEventListener('click', event => {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();chooseCategory(link.dataset.category, true);
}));
chooseCategory(new URLSearchParams(location.search).get('category') || 'all');
addEventListener('popstate', () => chooseCategory(new URLSearchParams(location.search).get('category') || 'all'));
