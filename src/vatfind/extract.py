"""Find UK VAT number candidates in page text.

Used by scripts/pilot_fetch.py and scripts/cc_probe.py. Callers still run
vatnum.normalise() and vatnum.is_plausible() on each match.
"""
from __future__ import annotations

import html
import re
from collections.abc import Iterator

# 9 digits, optionally separated by single spaces or hyphens, plus an optional
# 3-digit branch suffix. (?!\d) rejects part of a longer digit run.
_NINE = r"\d(?:[ -]?\d){8}(?:[ -]?\d{3})?(?!\d)"

# "VAT" as a whole word (not "privatnosti"), any case, then up to 40 non-digit,
# non-bracket characters, then the number.
VAT_RE = re.compile(rf"(?i)\bVAT\b[^0-9<>]{{0,40}}?\b((?:(?:GB|XI)[ -]?)?{_NINE})")

# GB/XI-prefixed number with no "VAT" nearby.
PREFIXED_RE = re.compile(rf"\b((?:GB|XI)[ -]?{_NINE})")

PATTERNS = (VAT_RE, PREFIXED_RE)


def vat_candidates(text: str) -> Iterator[re.Match]:
    """Matches of all patterns in text order, each span once."""
    seen: set[tuple[int, int]] = set()
    matches = [m for rx in PATTERNS for m in rx.finditer(text)]
    for m in sorted(matches, key=lambda m: m.start(1)):
        span = m.span(1)
        if span not in seen:
            seen.add(span)
            yield m


# An unclosed <script>/<style> runs to the end of the text, and a tag cannot contain "<":
# both keep the scan linear on broken HTML.
_TAGS = re.compile(r"<script\b.*?(?:</script>|\Z)|<style\b.*?(?:</style>|\Z)|<[^<>]*>",
                   re.DOTALL | re.IGNORECASE)


def html_to_text(raw: str) -> str:
    """Drop scripts, styles and tags, unescape entities, collapse whitespace."""
    return re.sub(r"\s+", " ", html.unescape(_TAGS.sub(" ", raw)))
