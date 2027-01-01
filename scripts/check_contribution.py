"""Fail closed on private contribution metadata. Never print the offending content."""
import html
import json
import os
import sys
from pathlib import Path
import re
from urllib.parse import unquote

from site_privacy import scrub

PRIVATE = re.compile(
    r"(?i)(?:claude\.ai|chatgpt\.com|chat\.openai\.com|codex\.openai\.com|"
    r"gemini\.google\.com|chat\.deepseek\.com|grok\.com)/(?!$)|"
    r"(?:claude|codex)://|\b(?:session|thread|task|conversation|invite)[_-](?:id[=:])?[\w-]{12,}|"
    r"\b(?:session|thread|conversation|invite)[_-]?(?:id|token)\s*[:=]|"
    r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b|"
    r"file:/|/(?:users|home)/[\w.-]+/|[a-z]:[\\/]users[\\/]|"
    r"\b(?:gh[pousr]_|github_pat_|sk-|AKIA)[\w-]{16,}|-----BEGIN [A-Z ]*PRIVATE KEY|"
    r"(?<!\w)@[\w-]+|github_login|projects-attribution|requested by\s+\*\*|\bmodels and agents\b|"
    r"\b(?:claude(?!\.md\b)|codex|chatgpt|copilot)\b|"
    r"\b(?:co-authored-by|generated (?:by|with)|addressed by)\b"
)


def safe(text):
    decoded = html.unescape(unquote(text))
    return not PRIVATE.search(decoded) and scrub(decoded) == decoded


def main():
    if sys.argv[1:] == ['--stdin']:
        text = sys.stdin.read()
    else:
        event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
        pr = event['pull_request']
        text = pr['title'] + '\n' + (pr.get('body') or '')
    if not text.strip() or not safe(text):
        raise SystemExit('Remove private details or automated credit from the title or description.')


if __name__ == '__main__':
    main()
