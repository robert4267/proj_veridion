"""Build Frame B: a stratified random sample of eligible Companies House companies.

One pass over the snapshot, applying rules r1-r5 from frame_b_rules. Draws 50 per
stratum by seeded reservoir sampling, so the same snapshot gives the same sample.

Usage:
    python scripts/build_frame_b.py data/raw/BasicCompanyDataAsOneFile-2026-11-01.zip
Writes data/frame_b.csv and data/frame_b.meta.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from frame_b_rules import (
    ROOT,
    RULES,
    SECTOR_PREFIXES,
    STRATA,
    frame_b_reason,
    iter_ch_rows,
    stratum,
)

SEED = 20261126
PER_STRATUM = 50
COLUMNS = ["crn", "name", "status", "accounts_category", "stratum", "sic1", "postcode",
           "incorporation_date"]


def frame_row(row: dict) -> dict:
    """The output columns shared by Frame A and Frame B."""
    return {"crn": row["CompanyNumber"].strip(), "name": row["CompanyName"].strip(),
            "status": row["CompanyStatus"].strip(),
            "accounts_category": row["Accounts.AccountCategory"].strip(),
            "stratum": stratum(row["Accounts.AccountCategory"]),
            "sic1": row["SICCode.SicText_1"].strip(),
            "postcode": row["RegAddress.PostCode"].strip(),
            "incorporation_date": row["IncorporationDate"].strip()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("zip_path", type=Path)
    args = ap.parse_args()
    rng = random.Random(SEED)
    removed, population = Counter(), Counter()
    reservoir: dict[str, list[dict]] = {s: [] for s in STRATA}
    stats: dict = {}
    rows = 0
    for row in iter_ch_rows(args.zip_path, stats):
        rows += 1
        reason = frame_b_reason(row, SECTOR_PREFIXES)
        if reason:
            removed[reason] += 1
            continue
        s = stratum(row["Accounts.AccountCategory"])
        population[s] += 1
        bucket = reservoir.setdefault(s, [])
        if len(bucket) < PER_STRATUM:
            bucket.append(frame_row(row))
        else:
            j = rng.randrange(population[s])
            if j < PER_STRATUM:
                bucket[j] = frame_row(row)

    funnel, left = [], rows
    for rule in RULES:
        left -= removed[rule]
        funnel.append({"rule": rule, "removed": removed[rule], "remaining": left})
    sample = [r for s in reservoir for r in sorted(reservoir[s], key=lambda r: r["crn"])]
    with (ROOT / "data" / "frame_b.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(sample)
    meta = {"input": str(args.zip_path), "seed": SEED, "per_stratum": PER_STRATUM,
            "sic_prefixes": list(SECTOR_PREFIXES), "start_rows": rows,
            "short_rows_skipped": stats["short_rows_skipped"], "funnel": funnel,
            "eligible": left, "population_per_stratum": dict(population),
            "sample_per_stratum": {s: len(b) for s, b in reservoir.items()},
            "run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    (ROOT / "data" / "frame_b.meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    print(f"| step | removed | remaining |\n|---|---|---|\n| start | | {rows:,} |")
    for f in funnel:
        print(f"| {f['rule']} | {f['removed']:,} | {f['remaining']:,} |")
    print("\n| stratum | population | sample |\n|---|---|---|")
    for s, b in reservoir.items():
        print(f"| {s} | {population[s]:,} | {len(b)} |")
    print(f"\nWritten: data/frame_b.csv ({len(sample)} rows), data/frame_b.meta.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
