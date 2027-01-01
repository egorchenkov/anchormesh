#!/usr/bin/env python3
"""Check local file links through the quick starts, offline.

    python3 tests/quick-start-links-test.py
    python3 -m doctest tests/quick-start-links-test.py
"""

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
GUIDES = {
    "README.md": None,  # Check the whole landing page.
    "README.en.md": "## Quick start",
    "README.ru.md": "## Быстрый старт",
}
# Opening and closing runs of backticks must have the same length.
CODE_SPAN = re.compile(r"(?<![\\`])(`+)(?!`).*?(?<!`)\1(?!`)")
LINK_START = re.compile(r"\]\((?:<([^>]+)>)?")
LINK_END = re.compile(r'(?:\s+"[^"]*")?\)')


def destinations(line):
    """Find link destinations outside inline code on one line.

    >>> list(destinations("Write `[Example](example.md)`. See [Guide](docs/Guide(v2).md)."))
    ['docs/Guide(v2).md']
    >>> list(destinations('``a ` [skip](fake.md)`` [`label`](a(b(c)).md#part "Title")'))
    ['a(b(c)).md#part']
    >>> list(destinations('[Guide](<docs/A guide(v2).md>) [Unclosed](file(v2)'))
    ['docs/A guide(v2).md']
    >>> list(destinations('[Guide](a.md "Example [inner](fake.md)") [Next](b.md)'))
    ['a.md', 'b.md']
    """
    line = CODE_SPAN.sub(" ", line)
    resume = 0
    for match in LINK_START.finditer(line):
        if match.start() < resume:  # Inside the previous link or its title.
            continue
        end = match.end()
        if match[1] is None:  # Bare destinations can contain balanced parentheses.
            depth = 0
            while end < len(line):
                char = line[end]
                if char.isspace() or (char == ")" and depth == 0):
                    break
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                end += 1
            if depth:
                continue
        closing = LINK_END.match(line, end)
        if closing:
            resume = closing.end()
            yield match[1] or line[match.end():end]


def links(document, heading):
    """Yield line numbers and local targets of inline Markdown links."""
    fence = None
    in_quick_start = False
    for number, line in enumerate(document.read_text(encoding="utf-8").splitlines(), 1):
        if fence:
            if re.fullmatch(r" {0,3}" + fence + r"+\s*", line):
                fence = None
            continue
        marker = re.match(r"^ {0,3}(```+|~~~+)", line)
        if marker:
            fence = marker[1]
            continue
        if in_quick_start and line.startswith("## "):
            break
        if heading and line.startswith(heading):
            in_quick_start = True
        for target in destinations(line):
            url = urlsplit(target)
            if url.path and not url.scheme and not url.netloc:
                yield number, unquote(url.path)


def main():
    missing = 0
    checked = 0
    for name, heading in GUIDES.items():
        document = ROOT / name
        for number, target in links(document, heading):
            checked += 1
            if not (document.parent / target).is_file():
                print(f"{name}:{number}: missing file {target}", file=sys.stderr)
                missing += 1
    print(f"Checked {checked} local links, {missing} missing")
    return int(missing != 0)


if __name__ == "__main__":
    sys.exit(main())
