"""Build Frame A: Find a Tender suppliers joined to Companies House.

Pages through the Find a Tender OCDS API (cached in data/raw/fts/<n>.json) and
keeps suppliers with a GB-COH identifier. Applies rules r1-r4 (no sector filter)
and draws a simple random sample, so A keeps the real size mix of suppliers.

Usage:
    python scripts/build_frame_a.py data/raw/BasicCompanyDataAsOneFile-2026-11-01.zip
Writes data/frame_a.csv and data/frame_a.meta.json.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import requests
from build_frame_b import COLUMNS, SEED, frame_row
from env_check import FIND_TENDER, load_dotenv, make_session
from frame_b_rules import ROOT, STRATA, frame_b_reason, iter_ch_rows

CACHE = ROOT / "data" / "raw" / "fts"
TARGET_CRNS = 2000
SAMPLE_SIZE = 200


def normalise_crn(raw: str) -> str | None:
    """'6437699' -> '06437699', 'sc 215164' -> 'SC215164'. None if not CRN-shaped."""
    m = re.fullmatch(r"([A-Z]{0,2})(\d{1,8})", re.sub(r"\s", "", raw).upper())
    if not m:
        return None
    prefix, digits = m.groups()
    return prefix + digits.zfill(8 - len(prefix))


def get_page(s: requests.Session, n: int, url: str) -> dict:
    path = CACHE / f"{n}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    r = None
    for wait in (0, 5, 15, 45, 120):
        time.sleep(max(wait, 1))  # at most 1 request per second
        try:
            r = s.get(url, timeout=60)
        except requests.RequestException as e:
            print(f"page {n}: {e!r:.120}, retrying")
            continue
        if r.status_code != 429 and r.status_code < 500:
            break
    if r is None:
        raise RuntimeError(f"page {n}: no response after retries")
    r.raise_for_status()
    path.write_text(r.text, encoding="utf-8")
    return r.json()


def collect_suppliers(s: requests.Session) -> tuple[Counter, dict]:
    """CRN -> number of releases naming it as supplier, plus fetch stats."""
    CACHE.mkdir(parents=True, exist_ok=True)
    crns: Counter = Counter()
    dates: list[str] = []
    url, n = f"{FIND_TENDER}?limit=100", 0
    while url and len(crns) < TARGET_CRNS:
        n += 1
        page = get_page(s, n, url)
        for rel in page.get("releases", []):
            dates.append(rel["date"])
            seen = set()
            for party in rel.get("parties", []):
                if "supplier" not in party.get("roles", []):
                    continue
                for ident in [party.get("identifier", {}), *party.get("additionalIdentifiers", [])]:
                    if ident.get("scheme") == "GB-COH" and (crn := normalise_crn(str(ident.get("id", "")))):
                        seen.add(crn)
            crns.update(seen)
        url = page.get("links", {}).get("next") if page.get("releases") else None
    return crns, {"pages_fetched": n, "releases_seen": len(dates),
                  "release_date_min": min(dates, default=None),
                  "release_date_max": max(dates, default=None)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("zip_path", type=Path)
    args = ap.parse_args()
    load_dotenv(ROOT / ".env")
    if not os.environ.get("CONTACT_EMAIL"):
        print("WARNING: CONTACT_EMAIL is not set in .env")
    crns, fetch = collect_suppliers(make_session())

    joined, eligible = 0, []
    for row in iter_ch_rows(args.zip_path):
        crn = row["CompanyNumber"].strip()
        if crn in crns:
            joined += 1
            if frame_b_reason(row) is None:  # r1-r4 only, no sector filter
                eligible.append({**frame_row(row), "fts_release_count": crns[crn]})
    eligible.sort(key=lambda r: r["crn"])

    sample = random.Random(SEED).sample(eligible, min(SAMPLE_SIZE, len(eligible)))
    population = Counter({s: 0 for s in STRATA})
    population.update(r["stratum"] for r in eligible)

    with (ROOT / "data" / "frame_a.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=[*COLUMNS, "fts_release_count"])
        writer.writeheader()
        writer.writerows(sample)
    meta = {"input": str(args.zip_path), "seed": SEED, **fetch,
            "distinct_supplier_crns": len(crns), "joined_to_ch": joined,
            "eligible_r1_r4": len(eligible), "sampling": "simple random",
            "eligible_per_stratum": dict(population),
            "sample_per_stratum": dict(Counter(r["stratum"] for r in sample)),
            "run_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    (ROOT / "data" / "frame_a.meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
