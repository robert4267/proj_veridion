"""Experiment 03b, step 1: check whether the Peppol directory allows bulk paging.

Fetches robots.txt and the REST API docs page, records what they say about
/search/ and paging limits, and writes data/peppol/peppol_terms_check.json.
Never queries /search/ itself.

Usage:
    python scripts/peppol_probe.py
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from env_check import load_dotenv, make_session

BASE = "https://directory.peppol.eu"
DOCS = f"{BASE}/public/menuitem-docs-rest-api"
OUT = ROOT / "data" / "peppol"


def disallowed_for_all(robots: str) -> list[str]:
    """Disallow lines in the 'User-agent: *' group."""
    # Consecutive User-agent lines share one group (RFC 9309).
    out, in_star, agents_open = [], False, False
    for line in robots.splitlines():
        line = line.split("#", 1)[0].strip()
        if line.lower().startswith("user-agent:"):
            agent = line.split(":", 1)[1].strip()
            in_star = (in_star and agents_open) or agent == "*"
            agents_open = True
        elif line:
            agents_open = False
            if in_star and line.lower().startswith("disallow:"):
                out.append(line.split(":", 1)[1].strip())
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true",
                    help="overwrite the tracked evidence file data/peppol/peppol_terms_check.json")
    args = ap.parse_args(argv)
    out_file = OUT / "peppol_terms_check.json"
    if out_file.exists() and not args.force:
        print(f"Refusing to overwrite tracked evidence {out_file.relative_to(ROOT)}. "
              "Pass --force to re-check and replace it.", file=sys.stderr)
        return 1
    load_dotenv(ROOT / ".env")
    s = make_session()
    robots = s.get(f"{BASE}/robots.txt", timeout=30)
    docs = s.get(DOCS, timeout=30)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", docs.text)))
    cap = re.search(r"It is not possible to return more than (\d+) entries", text)
    rate = re.search(r"only allowed to run (\d+) queries per second", text)
    disallow = disallowed_for_all(robots.text)
    result = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "robots_http": robots.status_code,
        "robots_comment": next((ln for ln in robots.text.splitlines() if ln.startswith("#")), None),
        "robots_disallow_star": disallow,
        "search_path_disallowed": any("/search/".startswith(d) for d in disallow if d),
        "docs_http": docs.status_code,
        "docs_max_entries_per_query": int(cap.group(1)) if cap else None,
        "docs_rate_limit_qps": int(rate.group(1)) if rate else None,
    }
    # No readable robots.txt means no permission was shown, so fail closed.
    result["bulk_paging_allowed"] = (robots.status_code == 200
                                     and not result["search_path_disallowed"])
    OUT.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if not result["bulk_paging_allowed"]:
        print("STOP: robots.txt disallows /search/ for all agents; no bulk paging done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
