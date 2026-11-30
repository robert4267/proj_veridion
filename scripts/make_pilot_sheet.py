"""Make the step 2 pilot sheet: 30 firms from Frame A and 30 from Frame B.

A: first 30 of a seeded shuffle of data/frame_a.csv. B: 8 per stratum, 6 from
no_accounts_yet. Rows alternate A, B, so any even-length prefix covers both frames
equally. Writes experiments/02_pilot.csv with the manual columns left empty;
refuses to overwrite it without --force.
HMRC's name and postcode are left out: for a sole trader they are personal data.

Usage:
    python scripts/make_pilot_sheet.py [--force]
"""
from __future__ import annotations

import argparse
import csv
import io
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261126
B_PER_STRATUM = {"micro": 8, "small": 8, "medium_large": 8, "no_accounts_yet": 6}
PREFILLED = ["frame", "stratum", "crn", "name", "postcode", "sic1"]
MANUAL = ["site_found", "site_url", "how_found", "crn_on_site", "vat_on_site", "page_type",
          "vrn_as_shown", "hmrc_result", "same_entity",
          "minutes_spent", "notes"]


class FrameError(ValueError):
    pass


def _pad(crn: str) -> str:
    s = crn.strip().upper()
    if s.isdigit():
        return s.zfill(8)
    if len(s) > 2 and s[:2].isalpha() and s[2:].isdigit():
        return s[:2] + s[2:].zfill(6)
    return s


def read(name: str) -> list[dict]:
    """Frame rows with padded CRNs. Blank rows are skipped; a missing crn column, a
    non-UTF-8 file or a duplicate CRN is a FrameError."""
    path = ROOT / "data" / name
    try:
        text = path.read_text(encoding="utf-8-sig")  # Excel's "CSV UTF-8" adds a BOM
    except UnicodeDecodeError:
        raise FrameError(f"{name}: not UTF-8") from None
    rows = [r for r in csv.DictReader(io.StringIO(text, newline=""))
            if any((v or "").strip() for v in r.values() if isinstance(v, str))]
    if rows and "crn" not in rows[0]:
        raise FrameError(f"{name}: no crn column")
    seen = set()
    for r in rows:
        r["crn"] = _pad(r["crn"] or "")
        if r["crn"] in seen:
            raise FrameError(f"{name}: duplicate CRN {r['crn']}")
        seen.add(r["crn"])
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true",
                    help="overwrite an existing experiments/02_pilot.csv (it holds the pilot's "
                         "filled-in results)")
    args = ap.parse_args(argv)
    out = ROOT / "experiments" / "02_pilot.csv"
    if out.exists() and not args.force:
        print(f"Refusing to overwrite {out.relative_to(ROOT)}: it holds the pilot results. "
              "Pass --force to regenerate a blank sheet.")
        return 1
    try:
        a, b = read("frame_a.csv"), read("frame_b.csv")
    except OSError as e:
        print(f"Cannot read the frames ({e}); run build_frame_a.py and build_frame_b.py first.",
              file=sys.stderr)
        return 1
    except FrameError as e:
        print(f"Bad frame file: {e}. Nothing written.", file=sys.stderr)
        return 1
    short = {s: k for s, k in B_PER_STRATUM.items()
             if sum(r.get("stratum") == s for r in b) < k}
    if len(a) < 30:
        print(f"Frame A too small: {len(a)} rows, need 30. Nothing written.", file=sys.stderr)
        return 1
    if short:
        print(f"Frame B too small in strata {short} (rows needed). Nothing written.",
              file=sys.stderr)
        return 1
    rng = random.Random(SEED)
    rng.shuffle(a)
    picked = [{"frame": "A", **r} for r in a[:30]]
    picked_b = []
    for stratum, k in B_PER_STRATUM.items():
        rows = [r for r in b if r["stratum"] == stratum]
        picked_b += [{"frame": "B", **r} for r in rng.sample(rows, k)]
    rng.shuffle(picked_b)  # mix strata so any prefix of B is a fair sample
    picked = [row for pair in zip(picked, picked_b) for row in pair]
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=PREFILLED + MANUAL, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(picked)
    print(f"Written: {out.relative_to(ROOT)} ({len(picked)} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
