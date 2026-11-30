"""UK VAT number (VRN) normalisation and checksum.

A VRN is 9 digits: a 7-digit payload and a 2-digit check pair. Two schemes:

  mod97  : (8*d1 + 7*d2 + ... + 2*d7 + check) % 97 == 0
  mod9755: (8*d1 + 7*d2 + ... + 2*d7 + 55 + check) % 97 == 0   (series from Nov 2009)

About 2 in 97 random 9-digit strings pass, so the checksum is a pre-filter only.

Provenance: the weights and the 55 offset came from memory. Verified on the 10
VRNs HMRC confirmed in the pilot: all pass, 6 mod97 and 4 mod9755
(experiments/02_pilot.md). n = 10 is small.
"""
from __future__ import annotations

import re

WEIGHTS = (8, 7, 6, 5, 4, 3, 2)
_NON_DIGIT = re.compile(r"[^0-9]")  # ASCII only: "\D" keeps fullwidth digits
_NINE_DIGITS = re.compile(r"[0-9]{9}")


def normalise(raw: str) -> str | None:
    """The 9-digit VRN, or None. Letters other than a leading GB/XI mean a foreign id.

    A 12-digit form (branch suffix or EORI) is cut to 9 only with a GB/XI prefix:
    a bare 12-digit run is more often a phone or order number.
    """
    s = raw.strip().upper()
    prefixed = s.startswith(("GB", "XI"))  # XI = Northern Ireland
    if prefixed:
        s = s[2:]
    if s.lstrip().startswith("+"):  # international phone number
        return None
    if any(c.isalpha() for c in s):
        return None
    # A digit outside 0-9 (superscript, Arabic-Indic, fullwidth) means a mangled number.
    if any(c.isdigit() and not c.isascii() for c in s):
        return None
    digits = _NON_DIGIT.sub("", s)
    if len(digits) == 12 and prefixed:
        digits = digits[:9]
    return digits if len(digits) == 9 else None


def _weighted(vrn: str) -> int:
    return sum(int(d) * w for d, w in zip(vrn[:7], WEIGHTS))


def checksum_scheme(vrn: str) -> str | None:
    """'mod97', 'mod9755' or None. vrn must be exactly 9 digits."""
    if not _NINE_DIGITS.fullmatch(vrn):  # str.isdigit() accepts "²", which int() rejects
        return None
    total, check = _weighted(vrn), int(vrn[7:])
    if (total + check) % 97 == 0:
        return "mod97"
    if (total + 55 + check) % 97 == 0:
        return "mod9755"
    return None


def is_plausible(vrn: str) -> bool:
    return checksum_scheme(vrn) is not None and vrn != "000000000"


def check_digits(payload7: str) -> dict[str, str]:
    """Both valid check pairs for a 7-digit payload."""
    total = _weighted(payload7)
    return {
        "mod97": f"{(97 - total % 97) % 97:02d}",
        "mod9755": f"{(97 - (total + 55) % 97) % 97:02d}",
    }


def eori_from_vrn(vrn: str) -> str:
    """GB EORI usually issued to a VAT-registered trader (a convention, not a rule)."""
    return f"GB{vrn}000"
