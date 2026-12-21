'use strict';
// menu:start
const subjectNavigation = "<nav aria-label=\"Main menu\"><a href=\"./\" data-category=\"all\">All investigations</a><details class=\"subject-menu\" data-subject=\"spending\"><summary>Spending</summary><div class=\"submenu\"><a href=\"./?category=spending\" data-category=\"spending\">Spending highlights</a><section><h3>DC spending</h3><ul><li><a href=\"dc-review.html\">DC spending, 2022–2025</a></li><li><a href=\"dc-archive.html\">DC records</a></li><li><a href=\"dc-contracts.html\">$2.84m was paid before officials sought retroactive approval</a></li><li><a href=\"dc-employee-vendor.html\">A parks employee approved his own company’s work</a></li><li><a href=\"dc-library.html\">A suspended vendor’s library contract was renewed</a></li><li><a href=\"dc-streetcar.html\">Did DC recover the streetcar payments the Inspector General challenged?</a></li><li><a href=\"dc-school-contracts.html\">Did later school contracts fix the insurance problem?</a></li><li><a href=\"dc-vendors.html\">How much did DC spend with four vendors from these checks?</a></li><li><a href=\"dc-oah.html\">Officials had undisclosed ties to a moving contractor</a></li><li><a href=\"dc-school-laptops.html\">One bidder for $13.5m of school laptops</a></li><li><a href=\"dc-snow.html\">The city skipped competing quotes after an earlier warning</a></li><li><a href=\"dc-overlapping-jobs.html\">Was the $165,000 ethics fine collected?</a></li><li><a href=\"dc-stay.html\">Were $315,572 in mistaken rent payments refunded?</a></li><li><a href=\"dc-vendor-profiles.html\">What did DC buy from these vendors, and who are they?</a></li><li><a href=\"dc-case-studies.html\">What do public records say about the patterns the checks flag?</a></li><li><a href=\"dc-detectors.html\">What does each automated check flag in DC&#x27;s spending data?</a></li><li><a href=\"dc-year-end.html\">Which DC agencies place the most purchase orders in the last two weeks of the fiscal year?</a></li><li><a href=\"dc-card-outliers.html\">Which DC card charges stand out for reasons other than the limit?</a></li><li><a href=\"dc-fraud-methods.html\">Which published fraud-detection methods can be run on DC&#x27;s contract and order data?</a></li><li><a href=\"dc-million-line.html\">Why do 215 purchase orders stop just under $1 million?</a></li><li><a href=\"dc-100k-line.html\">Why do 948 purchase orders stop at or just under $100,000?</a></li><li><a href=\"dc-caps.html\">Why do DC&#x27;s spending caps exist, and does passing them matter?</a></li><li><a href=\"dc-card-limits.html\">Why do so many school card charges stop just under $5,000?</a></li><li><a href=\"dc-veic.html\">Why does one company hold most of Energy and Environment&#x27;s purchase orders?</a></li><li><a href=\"dc-card-charges.html\">Why one electrical job produced four card charges</a></li><li><a href=\"dc.html\">Why were ten school orders each just under $10,000?</a></li></ul></section><section><h3>State and federal spending</h3><ul><li><a href=\"federal.html\">55 lab-service orders went to one supplier without competition</a></li><li><a href=\"md-board-line.html\">Do Maryland state payments pile up just under $200,000, the Board of Public Works approval line?</a></li><li><a href=\"va-purchase-limits.html\">Do Virginia state purchase orders pile up just under the $10,000 limit?</a></li><li><a href=\"ppp.html\">Was CareCar given the same pandemic loan twice?</a></li><li><a href=\"wa-sole-source.html\">Why do 1,107 Washington state contracts cost exactly $30,000?</a></li></ul></section></div></details><details class=\"subject-menu\" data-subject=\"science\"><summary>Science</summary><div class=\"submenu\"><a href=\"./?category=science\" data-category=\"science\">Science highlights</a><section><h3>Space</h3><ul><li><a href=\"stellar.html\">Did V630 Cassiopeiae erupt in 1982?</a></li><li><a href=\"vanished-stars.html\">Do the vanished stars on 1950s Palomar plates show up on other plates?</a></li><li><a href=\"roman-kepler.html\">Does a Roman telescope image show a second star next to K07833.01?</a></li><li><a href=\"gaia-dr4.html\">Does Gaia DR4 show a hidden companion to three Kepler candidates, or an outburst of V630 Cas?</a></li><li><a href=\"kepler-two-more.html\">Does the dimming of K02770.01 and K03508.01 come from the star Kepler was watching?</a></li><li><a href=\"kepler.html\">K07833.01</a></li></ul></section><section><h3>Environment</h3><ul><li><a href=\"cherry-bloom.html\">Can late-winter temperature alone predict when Washington&#x27;s cherry blossoms peak?</a></li><li><a href=\"river-tunnels.html\">Did low-oxygen days in the Anacostia River fall after DC Water’s sewer tunnels opened?</a></li><li><a href=\"dc-tide-floods.html\">Have high-tide flood days in Washington, DC multiplied?</a></li><li><a href=\"river-oxygen.html\">Noon checks missed low river oxygen</a></li></ul></section></div></details><details class=\"subject-menu\" data-subject=\"documents\"><summary>Documents</summary><div class=\"submenu\"><a href=\"./?category=documents\" data-category=\"documents\">Documents highlights</a><section><h3>Documents</h3><ul><li><a href=\"shredded.html\">Rejoining ancient papyrus fragments</a></li></ul></section></div></details><a href=\"ideas.html\">Investigation selection</a></nav>";
// menu:end
// One shared menu; generators with an older fallback get the current menu too.
const siteMenu = document.querySelector('.site-menu');
if (siteMenu) {
  const toggle = siteMenu.querySelector(':scope > summary');
  const oldNav = siteMenu.querySelector('nav');
  if (oldNav) oldNav.outerHTML = subjectNavigation;
  const wide = matchMedia('(min-width: 1000px)');
  const subjects = [...siteMenu.querySelectorAll('.subject-menu')];
  const closeSubjects = () => subjects.forEach(subject => {subject.open = false;});
  const sync = () => {closeSubjects();siteMenu.classList.toggle('inline', wide.matches);siteMenu.open = wide.matches;};
  sync();wide.addEventListener('change', sync);
  subjects.forEach(subject => subject.addEventListener('toggle', () => {
    if (subject.open) subjects.filter(other => other !== subject).forEach(other => {other.open = false;});
  }));
  document.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    const open = subjects.find(subject => subject.open);
    if (open) {open.open = false;open.querySelector('summary').focus();}
    else if (!wide.matches && siteMenu.open) {siteMenu.open = false;toggle.focus();}
  });
  document.addEventListener('click', event => {
    if (!siteMenu.contains(event.target)) {closeSubjects();if (!wide.matches) siteMenu.open = false;}
  });
  siteMenu.querySelectorAll('a').forEach(link => link.addEventListener('click', () => {
    closeSubjects();if (!wide.matches) siteMenu.open = false;
  }));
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
    note.textContent = `${count} sections below. Tap a heading to open it.`;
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
