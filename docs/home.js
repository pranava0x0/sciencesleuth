'use strict';
const categoryButtons = [...document.querySelectorAll('.category-filters button')];
const caseCards = [...document.querySelectorAll('#cases > article')];
function chooseCategory(category, updateAddress = false) {
  if (!categoryButtons.some(button => button.dataset.category === category)) category = 'all';
  categoryButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.category === category)));
  caseCards.forEach(card => { card.hidden = category !== 'all' && card.dataset.category !== category; });
  document.querySelector('.earlier').hidden = category !== 'all';
  document.querySelectorAll('#directory section').forEach(group => { group.hidden = category !== 'all' && group.dataset.category !== category; });
  document.getElementById('filter-count').textContent = `${caseCards.filter(card => !card.hidden).length} investigations`;
  if (updateAddress) {
    const url = new URL(location.href);
    category === 'all' ? url.searchParams.delete('category') : url.searchParams.set('category', category);
    history.replaceState(null, '', url);
  }
}
categoryButtons.forEach(button => button.addEventListener('click', () => chooseCategory(button.dataset.category, true)));
chooseCategory(new URLSearchParams(location.search).get('category') || 'all');
window.addEventListener('popstate', () => chooseCategory(new URLSearchParams(location.search).get('category') || 'all'));

// On wide screens the directory of every page stays open beside the cards.
const directory = document.getElementById('directory');
if (directory) {
  const wideHome = matchMedia('(min-width: 1200px)');
  const syncDirectory = () => { directory.open = wideHome.matches; directory.classList.toggle('wide', wideHome.matches); };
  syncDirectory();
  wideHome.addEventListener('change', syncDirectory);
}
