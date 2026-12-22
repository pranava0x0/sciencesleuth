"""Point links whose pages have gone away at a working page, in everything the site serves (docs/).

Evidence files under data/ keep the address that was searched or read on the day; only the links
readers click are redirected. site_privacy.py applies this after every page or data build.
Add an entry only after opening the replacement and checking it covers the same thing.
Standard library only."""
REDIRECTS = {
    # Checked 22 Dec 2026 (link check: 404). Replacement opened and read the same day.
    'https://ocp.dc.gov/page/dc-supply-schedule': 'https://ocp.dc.gov/page/district-columbia-supply-schedule-dcss',
    'https://cab.dc.gov/search/site/': 'https://cab.dc.gov/page/search-pending-and-closed-cases',
    'https://cab.dc.gov/search/node': 'https://cab.dc.gov/page/search-pending-and-closed-cases',
    'https://projects.propublica.org/nonprofits/api/v2/search.json?q=EdConnective': 'https://projects.propublica.org/nonprofits/search?q=EdConnective',
    # Unofficial mirror host no longer resolves; the DC personnel manual publishes the same chapter (section 1905).
    'https://d1tvxue8o4w0fl.cloudfront.net/regulation/district-of-columbia-administrative-code/title-6-personnel/subtitle-6-b-government-personnel/chapter-6-b19-incentive-awards/rule-6-b1905-non-monetary-awards': 'https://edpm.dc.gov/chapter/19/',
}


def redirect(text):
    """Rewrite href attributes only, so quoted search records in text stay as written."""
    for old, new in REDIRECTS.items():
        for q in ('"', "'"):
            text = text.replace(f'href={q}{old}{q}', f'href={q}{new}{q}')
            text = text.replace(f'href={q}{old.replace("&", "&amp;")}{q}', f'href={q}{new.replace("&", "&amp;")}{q}')
    return text
