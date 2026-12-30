"""Keep site pages out of search results and AI answers. Applied by site_privacy.py.

A robots.txt or llms.txt under /sciencesleuth/ would do nothing: crawlers read robots.txt
only at the root of a host. The page tag is what works here, and crawlers must be able
to load the page to see it. Standard library only."""
import re

TAG = '<meta name="robots" content="noindex, nofollow, noarchive, nosnippet, noimageindex">'
# Tags whose only job is to describe or promote a page to search engines and link previews.
PROMOTION = re.compile(
    r'''<meta\b[^>]*\b(?:name|property)\s*=\s*["']?(?:robots|googlebot|description|keywords|og:[\w:]+|twitter:[\w:]+)["'\s](?:[^>"']|"[^"]*"|'[^']*')*>\n?'''
    r'''|<link\b[^>]*\brel\s*=\s*["']?(?:canonical|sitemap)\b[^>]*>\n?'''
    r'''|<script\b[^>]*application/ld\+json[^>]*>.*?</script>\n?''', re.I | re.S)
HEAD = re.compile(r'<head(?:\s[^>]*)?>', re.I)
# Files that exist to invite crawlers in; the site has none.
FILES = ('llms.txt', 'llms-full.txt', 'sitemap.xml', 'sitemap.txt', 'feed.xml', 'robots.txt')


def hide(text):
    m = HEAD.search(text)
    if not m:
        return text
    end = re.search(r'</head>', text, re.I)
    end = end.start() if end else len(text)
    rest = PROMOTION.sub('', text[m.end():end].replace(TAG, ''))
    return text[:m.end()] + TAG + rest + text[end:]
