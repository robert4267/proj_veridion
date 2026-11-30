"""Profile the Companies House bulk snapshot.

Counts rows by status, accounts category, company category and SIC division.

Usage:
    python scripts/profile_snapshot.py data/raw/BasicCompanyDataAsOneFile-2026-11-01.zip
Writes data/env/ch_snapshot_profile.json and prints the top 15 of each counter.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "env" / "ch_snapshot_profile.json"


def sic_division(sic_text: str) -> str | None:
    """'62020 - IT consultancy' -> '62'. None when no usable primary SIC."""
    code = sic_text.strip().split(" ", 1)[0]
    return code[:2] if code[:2].isdigit() else None


def profile(zip_path: Path) -> dict:
    counters = {name: Counter() for name in
                ("company_status", "account_category", "company_category",
                 "status_x_category", "sic_division")}
    rows = no_sic = short = active_non_dormant = 0
    with zipfile.ZipFile(zip_path) as zf:
        inner = zf.namelist()[0]
        with zf.open(inner) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline="")
            reader = csv.reader(text)
            header = [h.strip() for h in next(reader)]  # some names have leading spaces
            col = {h: i for i, h in enumerate(header)}
            for row in reader:
                rows += 1
                if len(row) < len(header):  # malformed line: count it, don't guess fields
                    short += 1
                    continue
                status = row[col["CompanyStatus"]].strip()
                category = row[col["CompanyCategory"]].strip()
                counters["company_status"][status] += 1
                account = row[col["Accounts.AccountCategory"]].strip()
                counters["account_category"][account] += 1
                if status == "Active" and account != "DORMANT":
                    active_non_dormant += 1
                counters["company_category"][category] += 1
                counters["status_x_category"][f"{status} | {category}"] += 1
                division = sic_division(row[col["SICCode.SicText_1"]])
                if division is None:
                    no_sic += 1
                else:
                    counters["sic_division"][division] += 1
    return {"source": str(zip_path), "csv": inner, "rows": rows,
            "rows_without_primary_sic": no_sic, "short_rows_skipped": short,
            "active_non_dormant": active_non_dormant,
            **{name: dict(c.most_common()) for name, c in counters.items()}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("zip_path", type=Path)
    result = profile(ap.parse_args().zip_path)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"rows: {result['rows']:,}  without primary SIC: {result['rows_without_primary_sic']:,}"
          f"  short rows skipped: {result['short_rows_skipped']:,}")
    print(f"active_non_dormant (Active and accounts != DORMANT): {result['active_non_dormant']:,}")
    for name in ("company_status", "account_category", "company_category",
                 "status_x_category", "sic_division"):
        print(f"\n## {name} (top 15 of {len(result[name])})")
        for key, n in list(result[name].items())[:15]:
            print(f"{n:>10,}  {key or '(empty)'}")
    print(f"\nWritten: {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
