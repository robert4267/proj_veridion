"""same_entity(hmrc_name, ch_name): does the HMRC name for a VRN match the CH company?

  "y"       same core name and same legal form (LTD = LIMITED, P.L.C. = PLC)
  "review"  same core name, HMRC shows no legal form but CH does (maybe a sole trader)
  "n"       anything else, including a different legal form or an empty name

"X LIMITED T/A Y" is compared on X.
"""
from __future__ import annotations

import re
from typing import Literal

Verdict = Literal["y", "n", "review"]

_PUNCT = re.compile(r"[^\w\s]|_")
_TRADING_AS = re.compile(r"[\s(](?:T\s*/\s*A|TRADING\s+AS)\s.*$")
# Multi-word forms first, each mapped to a canonical form.
_FORMS = [
    (("PUBLIC", "LIMITED", "COMPANY"), "PLC"),
    (("LIMITED", "LIABILITY", "PARTNERSHIP"), "LLP"),
    (("P", "L", "C"), "PLC"),
    (("PLC",), "PLC"),
    (("LIMITED",), "LIMITED"),
    (("LTD",), "LIMITED"),
    (("CYFYNGEDIG",), "LIMITED"),  # Welsh forms, accepted by Companies House
    (("CYF",), "LIMITED"),
    (("CCC",), "PLC"),
    (("L", "L", "P"), "LLP"),
    (("LLP",), "LLP"),
]
_NOISE = {"THE"}


def split_name(name: str) -> tuple[str, str | None]:
    """(core name, legal form or None), upper-cased, without punctuation, THE or T/A part."""
    s = _TRADING_AS.sub("", " " + name.upper() + " ").strip()
    s = _PUNCT.sub(" ", s.replace("&", " AND "))
    words = [w for w in s.split() if w not in _NOISE]
    for tokens, form in _FORMS:
        n = len(tokens)
        if len(words) >= n and tuple(words[-n:]) == tokens:
            return " ".join(words[:-n]), form
    return " ".join(words), None


def normalise_name(name: str) -> str:
    """'B. BRAUN MEDICAL LTD' -> 'B BRAUN MEDICAL LIMITED'."""
    core, form = split_name(name)
    return f"{core} {form}".strip() if form else core


def same_entity(hmrc_name: str, ch_name: str) -> Verdict:
    h_core, h_form = split_name(hmrc_name)
    c_core, c_form = split_name(ch_name)
    if not h_core or not c_core or h_core != c_core:
        return "n"
    if h_form == c_form:
        return "y"
    if h_form is None and c_form is not None:
        return "review"
    return "n"
