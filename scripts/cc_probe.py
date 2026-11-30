"""Experiment 03a: look for VAT numbers in Common Crawl copies of the pilot sites.

For each pilot firm with a site, queries the CC-MAIN-2026-47 CDX index, fetches up
to 6 HTML records by byte range (home, contact, terms, privacy, about, one more
legal page) and runs the VAT pattern over the text. Writes one JSON line per firm
to data/cc/cc_probe_<timestamp>.jsonl.

Usage:
    python scripts/cc_probe.py
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
import zlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from env_check import load_dotenv, make_session

from vatfind import extract
from vatfind.run_all import pilot_rows
from vatfind.vatnum import checksum_scheme, is_plausible, normalise

CRAWL = "CC-MAIN-2026-47"
CDX = f"https://index.commoncrawl.org/{CRAWL}-index"
DATA = "https://data.commoncrawl.org/"
OUT = ROOT / "data" / "cc"
MIN_GAP_S = 1.1
CDX_WAITS = (0, 10, 30, 90)
MAX_RECORDS = 6

VAT_RE = extract.VAT_RE
CATEGORIES = [
    ("contact", re.compile(r"contact", re.IGNORECASE)),
    ("terms", re.compile(r"terms|conditions|legal|imprint|company-registration", re.IGNORECASE)),
    ("privacy", re.compile(r"privacy", re.IGNORECASE)),
    ("about", re.compile(r"about", re.IGNORECASE)),
]

_last = 0.0


def polite_get(s: requests.Session, url: str, **kw) -> requests.Response:
    global _last
    gap = time.monotonic() - _last
    if gap < MIN_GAP_S:
        time.sleep(MIN_GAP_S - gap)
    try:
        return s.get(url, **kw)
    finally:
        _last = time.monotonic()


def cdx_query(s: requests.Session, host: str) -> tuple[list[dict], list, int]:
    statuses: list = []
    nbytes = 0
    for wait in CDX_WAITS:
        time.sleep(wait)
        try:
            r = polite_get(s, CDX, params={"url": f"{host}/*", "output": "json", "limit": 3000,
                                           "filter": ["=status:200", "~mime:.*html"]},
                           timeout=120)
            statuses.append(r.status_code)
            nbytes += len(r.content)
            if r.status_code == 404:  # pywb: no captures
                return [], statuses, nbytes
            if r.status_code < 500 and r.status_code != 429:
                caps = []
                for x in r.text.splitlines():
                    if x.startswith("{"):
                        try:
                            caps.append(json.loads(x))
                        except ValueError:  # a garbled index line: skip it, keep the rest
                            continue
                return caps, statuses, nbytes
        except requests.RequestException as e:
            statuses.append(repr(e)[:80])
    return [], statuses, nbytes


def pick(caps: list[dict], host: str) -> list[tuple[str, dict]]:
    latest: dict[str, dict] = {}
    for c in caps:
        k = c["urlkey"]
        if k not in latest or c["timestamp"] > latest[k]["timestamp"]:
            latest[k] = c
    by_len = sorted(latest.values(), key=lambda c: (len(c["url"]), c["url"]))
    chosen: list[tuple[str, dict]] = []
    used: set[str] = set()
    home = next((c for c in by_len if urlparse(c["url"]).path.rstrip("/") in
                 ("", "/en-gb", "/uk-en", "/index.html", "/index.php")), None)
    if home:
        chosen.append(("home", home)); used.add(home["urlkey"])
    for name, rx in CATEGORIES + [CATEGORIES[1]]:  # second legal page fills slot 6
        c = next((c for c in by_len if c["urlkey"] not in used
                  and rx.search(urlparse(c["url"]).path)), None)
        if c:
            chosen.append((name, c)); used.add(c["urlkey"])
    return chosen[:MAX_RECORDS]


def fetch_record(s: requests.Session, c: dict) -> tuple[str, int, int]:
    off, ln = int(c["offset"]), int(c["length"])
    try:
        r = polite_get(s, DATA + c["filename"], headers={"Range": f"bytes={off}-{off + ln - 1}"},
                       timeout=60)
    except requests.RequestException:
        return "", 0, 0
    if r.status_code != 206:
        return "", r.status_code, len(r.content)
    try:
        raw = gzip.decompress(r.content)
    except (OSError, EOFError, zlib.error):  # truncated, corrupt or non-gzip body
        return "", r.status_code, len(r.content)
    parts = raw.split(b"\r\n\r\n", 2)  # WARC headers, HTTP headers, body
    body = parts[2] if len(parts) == 3 else b""
    m = re.search(rb"charset=([\w-]+)", parts[1] if len(parts) > 1 else b"")
    enc = m.group(1).decode() if m else "utf-8"
    try:
        text = body.decode(enc, errors="replace")
    except LookupError:
        text = body.decode("utf-8", errors="replace")
    return extract.html_to_text(text), r.status_code, len(r.content)


def load_firms() -> list[dict]:
    """The 60 pilot rows (validated by run_all), keeping those with a site found."""
    return [r for r in pilot_rows() if r["site_found"] == "y"]


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__,
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    load_dotenv(ROOT / ".env")
    s = make_session()
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = OUT / f"cc_probe_{stamp}.jsonl"
    for f in load_firms():
        host = urlparse(f["site_url"]).netloc.lower().removeprefix("www.")
        caps, statuses, nbytes = cdx_query(s, host)
        requests_n = len(statuses)
        records, hits = [], []
        for kind, c in pick(caps, host):
            text, code, b = fetch_record(s, c)
            requests_n += 1; nbytes += b
            records.append({"kind": kind, "url": c["url"], "timestamp": c["timestamp"], "http": code})
            for m in extract.vat_candidates(text):
                vrn = normalise(m.group(1))
                hits.append({"url": c["url"], "as_shown": m.group(1), "vrn": vrn,
                             "scheme": checksum_scheme(vrn) if vrn and is_plausible(vrn) else None,
                             "snippet": text[max(0, m.start() - 80): m.end() + 40]})
        row = {"frame": f["frame"], "stratum": f["stratum"], "crn": f["crn"], "host": host,
               "live_vrn": normalise(f["vrn_as_shown"]) if f["vrn_as_shown"] else None,
               "cdx_statuses": statuses, "captures": len(caps), "records": records,
               "hits": hits, "requests": requests_n, "bytes": nbytes}
        with out_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(f["frame"], f["crn"], host, statuses, len(caps), len(records),
              sorted({h["vrn"] for h in hits if h["scheme"]}), flush=True)
    print("written", out_path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
