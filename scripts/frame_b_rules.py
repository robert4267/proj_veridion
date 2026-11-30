"""Frame B eligibility rules, and a count of how many snapshot rows each removes.

Rules are applied in order; the first one a row fails is its exclusion reason.
build_frame_a and build_frame_b import frame_b_reason() so all use the same rules.
Writes data/env/frame_b_rules.json.

  r1_not_active        CompanyStatus != "Active"
  r2_dormant_accounts  Accounts.AccountCategory == "DORMANT"
  r3_no_primary_sic    primary SIC (SICCode.SicText_1) empty or "None ..."
  r4_non_trading_sic   primary SIC code in {99999, 74990}
  r5_out_of_sector     only with --sic-prefixes: code not starting with a prefix

Usage:
    python scripts/frame_b_rules.py data/raw/BasicCompanyDataAsOneFile-2026-11-01.zip
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "env" / "frame_b_rules.json"
RULES = ("r1_not_active", "r2_dormant_accounts", "r3_no_primary_sic",
         "r4_non_trading_sic", "r5_out_of_sector")
NON_TRADING_SIC = {"99999", "74990"}

# SIC 2007 divisions a mid-sized manufacturer buys from (rule r5).
SECTOR_DIVISIONS = [*range(10, 34), *range(35, 40), 43, 46, *range(49, 54), 62, 63,
                    *range(69, 75), 77, 78, 80, 81, 82]
SECTOR_PREFIXES = tuple(f"{d:02d}" for d in SECTOR_DIVISIONS)

STRATA = {
    "micro": {"MICRO ENTITY"},
    "small": {"TOTAL EXEMPTION FULL", "TOTAL EXEMPTION SMALL", "UNAUDITED ABRIDGED",
              "AUDITED ABRIDGED", "SMALL", "PARTIAL EXEMPTION"},
    "medium_large": {"FULL", "MEDIUM", "GROUP", "AUDIT EXEMPTION SUBSIDIARY",
                     "FILING EXEMPTION SUBSIDIARY"},
    "no_accounts_yet": {"NO ACCOUNTS FILED", "ACCOUNTS TYPE NOT AVAILABLE"},
}


def stratum(account_category: str) -> str:
    """Map Accounts.AccountCategory to a sampling stratum, or "other"."""
    category = account_category.strip()
    for name, members in STRATA.items():
        if category in members:
            return name
    return "other"


def iter_ch_rows(zip_path: Path, stats: dict | None = None):
    """Yield snapshot rows as dicts. Short rows are skipped and counted in stats."""
    stats = {} if stats is None else stats
    stats["short_rows_skipped"] = 0
    with zipfile.ZipFile(zip_path) as zf, zf.open(_first_csv(zf, zip_path)) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline=""))
        first = next(reader, None)
        if first is None:  # empty CSV member
            return
        header = [h.strip() for h in first]  # some names have leading spaces
        for values in reader:
            if len(values) < len(header):
                stats["short_rows_skipped"] += 1
                continue
            yield dict(zip(header, values))


def _first_csv(zf: zipfile.ZipFile, zip_path: Path) -> str:
    members = [n for n in zf.namelist() if n.lower().endswith(".csv")]
    if not members:
        raise SystemExit(f"{zip_path}: no CSV file inside")
    return members[0]


def sic_code(sic_text: str) -> str:
    return sic_text.strip().split(" - ", 1)[0].strip()


def frame_b_reason(row: dict, sic_prefixes: tuple[str, ...] = ()) -> str | None:
    """Name of the first rule the row fails, or None if it is eligible."""
    if row["CompanyStatus"].strip() != "Active":
        return "r1_not_active"
    if row["Accounts.AccountCategory"].strip() == "DORMANT":
        return "r2_dormant_accounts"
    sic = row["SICCode.SicText_1"].strip()
    if not sic or sic.startswith("None"):
        return "r3_no_primary_sic"
    code = sic_code(sic)
    if code in NON_TRADING_SIC:
        return "r4_non_trading_sic"
    if sic_prefixes and not code.startswith(sic_prefixes):
        return "r5_out_of_sector"
    return None


def count(zip_path: Path, sic_prefixes: tuple[str, ...]) -> dict:
    removed, eligible_by_acc = Counter(), Counter()
    rows = strike_off = 0
    stats: dict = {}
    for row in iter_ch_rows(zip_path, stats):
        rows += 1
        reason = frame_b_reason(row, sic_prefixes)
        if reason is None:
            eligible_by_acc[row["Accounts.AccountCategory"].strip()] += 1
        else:
            removed[reason] += 1
            strike_off += row["CompanyStatus"].strip() == "Active - Proposal to Strike off"
    short = stats["short_rows_skipped"]
    funnel, left = [], rows
    for rule in RULES:
        if rule == "r5_out_of_sector" and not sic_prefixes:
            continue
        left -= removed[rule]
        funnel.append({"rule": rule, "removed": removed[rule], "remaining": left})
    return {"source": str(zip_path), "short_rows_skipped": short, "start_rows": rows,
            "sic_prefixes": list(sic_prefixes), "funnel": funnel,
            "r1_of_which_proposal_to_strike_off": strike_off, "eligible": left,
            "eligible_by_account_category": dict(eligible_by_acc.most_common())}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("zip_path", type=Path)
    ap.add_argument("--sic-prefixes", default="", help="comma-separated, e.g. 10,11,46")
    args = ap.parse_args()
    prefixes = tuple(p.strip() for p in args.sic_prefixes.split(",") if p.strip())
    if not zipfile.is_zipfile(args.zip_path):
        print(f"{args.zip_path}: not a zip file.", file=sys.stderr)
        return 1
    res = count(args.zip_path, prefixes)
    if res["start_rows"] == 0:
        print(f"{args.zip_path}: no company rows; {OUT.name} not written.", file=sys.stderr)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(f"| step | removed | remaining |\n|---|---|---|\n| start | | {res['start_rows']:,} |")
    for f in res["funnel"]:
        print(f"| {f['rule']} | {f['removed']:,} | {f['remaining']:,} |")
    print(f"| eligible | | {res['eligible']:,} |")
    print(f"\nr1 of which 'Active - Proposal to Strike off': "
          f"{res['r1_of_which_proposal_to_strike_off']:,}; short rows skipped: "
          f"{res['short_rows_skipped']:,}\n\n## eligible by Accounts.AccountCategory")
    for k, n in res["eligible_by_account_category"].items():
        print(f"{n:>10,}  {k or '(empty)'}")
    print(f"\nWritten: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
