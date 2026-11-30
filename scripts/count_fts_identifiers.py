"""Count Find a Tender suppliers by identifier type over all cached pages.

Classifies each supplier as GB-COH, GB-PPON only, or neither, so the share Frame A
drops is known. Counts entries (one per release) and distinct parties (keyed by
the first identifier id, else the lower-cased name).

Usage:
    python scripts/count_fts_identifiers.py
Reads data/raw/fts/*.json, writes data/env/fts_identifier_counts.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "raw" / "fts"
OUT = ROOT / "data" / "env" / "fts_identifier_counts.json"


def classify(party: dict) -> str:
    schemes = {i.get("scheme") for i in [party.get("identifier") or {},
                                         *(party.get("additionalIdentifiers") or [])]}
    if "GB-COH" in schemes:
        return "has_gb_coh"
    if "GB-PPON" in schemes:
        return "ppon_only"
    return "neither"


def party_key(party: dict) -> str:
    for ident in [party.get("identifier") or {}, *(party.get("additionalIdentifiers") or [])]:
        if ident.get("id"):
            return f"{ident.get('scheme')}:{ident['id']}"
    return "name:" + party.get("name", "").strip().lower()


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    pages = sorted((p for p in CACHE.glob("*.json") if p.stem.isdigit()), key=lambda p: int(p.stem))
    if not pages:
        print(f"No cached Find a Tender pages in {CACHE}; nothing written. "
              "Run scripts/build_frame_a.py first.", file=sys.stderr)
        return 1
    numbers = [int(p.stem) for p in pages]
    if numbers != list(range(1, len(numbers) + 1)):
        missing = sorted(set(range(1, max(numbers) + 1)) - set(numbers))
        print(f"Cached pages are not 1..N without gaps (missing: {missing[:10]}); "
              "nothing written.", file=sys.stderr)
        return 1
    entries: Counter = Counter()
    distinct: dict[str, str] = {}
    releases = 0
    seen_releases: set[tuple] = set()
    for page in pages:
        try:
            data = json.loads(page.read_text(encoding="utf-8-sig"))
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            print(f"{page}: not readable JSON ({e}); nothing written.", file=sys.stderr)
            return 1
        page_releases = data.get("releases") if isinstance(data, dict) else None
        if not page_releases:
            print(f"{page}: no releases; nothing written.", file=sys.stderr)
            return 1
        for rel in page_releases:
            key = (rel.get("ocid"), rel.get("id"))
            if key in seen_releases:  # a page saved twice under two numbers
                print(f"{page}: release {key} already seen on an earlier page; "
                      "nothing written.", file=sys.stderr)
                return 1
            seen_releases.add(key)
            releases += 1
            for party in rel.get("parties", []):
                if "supplier" in party.get("roles", []):
                    kind = classify(party)
                    entries[kind] += 1
                    distinct.setdefault(party_key(party), kind)
    if releases == 0:
        print("The cached pages contain no releases; nothing written.", file=sys.stderr)
        return 1
    result = {"pages": len(pages), "releases": releases,
              "entries": dict(entries), "entries_total": sum(entries.values()),
              "distinct": dict(Counter(distinct.values())), "distinct_total": len(distinct)}
    OUT.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
