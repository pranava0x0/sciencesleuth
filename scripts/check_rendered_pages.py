"""Inspect the actual site artifact before it is uploaded."""
import re
import sys
from pathlib import Path

from site_privacy import TYPES, scrub


def check(root):
    if not (root / 'index.html').is_file():
        raise ValueError('Missing homepage')
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('Unexpected link in rendered output')
        if not path.is_file() or path.suffix.lower() not in TYPES:
            continue
        text = path.read_text(encoding='utf-8')
        if scrub(text) != text or re.search(
            r'(?i)(?:claude\.ai|chatgpt\.com|chat\.openai\.com|codex\.openai\.com)/'
            r'|\b(?:task_e_|session_)[\w-]{12,}|file:///|github_login', text
        ):
            raise ValueError('Check rendered output for private data')
        if path.suffix == '.html' and not re.search(
            r"""<meta\s+name=["']robots["']\s+content=["']noindex\b""", text, re.I
        ):
            raise ValueError('A rendered page lacks its search exclusion')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
