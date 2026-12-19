'use strict';
const categoryButtons = [...document.querySelectorAll('.category-filters button')];
const caseCards = [...document.querySelectorAll('#cases > article')];
function chooseCategory(category, updateAddress = false) {
  if (!categoryButtons.some(button => button.dataset.category === category)) category = 'all';
  categoryButtons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.category === category)));
  caseCards.forEach(card => { card.hidden = category !== 'all' && card.dataset.category !== category; });
  document.querySelector('.earlier').hidden = category !== 'all';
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
