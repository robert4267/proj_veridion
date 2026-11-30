"""Step 2 pilot helper: look for a company's CRN and VAT number on its own site.

Fetches up to max_pages pages, honouring robots.txt, and prints JSON. Writes each
match with +/-150 chars of page text to experiments/02_evidence/<crn>.txt.
Not part of the pipeline.

Usage:
    python scripts/pilot_fetch.py <crn> <home_url[,seed_url...]> [max_pages=6]
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from vatfind.extract import vat_candidates

EVID = Path(__file__).resolve().parents[1] / "experiments" / "02_evidence"
UA = "vatfind-research/0.2 (feasibility study; pilot)"
MIN_GAP_S = 1.0
KEYWORDS = ("contact", "terms", "privacy", "about", "legal", "imprint", "impressum", "conditions",
            "company-info",
            "cookie", "policy")
ORDER = ("contact", "terms", "privacy", "about")


def page_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def crn_regex(crn: str) -> re.Pattern:
    m = re.fullmatch(r"([A-Z]*)(\d+)", crn.strip().upper())
    prefix, digits = m.groups()
    core = digits.lstrip("0") if not prefix else digits
    zeros = "0*" if not prefix else ""
    spaced = r"\s?".join(core)
    return re.compile(rf"(?<![0-9A-Za-z]){prefix}\s?{zeros}{spaced}(?![0-9])", re.IGNORECASE if prefix else 0)


def crn_arg(raw: str) -> str:
    """CRN as Companies House writes it: 8 digits, or 2 letters + 6 digits, zero-padded."""
    s = raw.strip().upper()
    if s.isascii() and s.isdigit() and len(s) <= 8:
        return s.zfill(8)
    if (len(s) > 2 and s[:2].isascii() and s[:2].isalpha() and s[2:].isascii()
            and s[2:].isdigit() and len(s) <= 8):
        return s[:2] + s[2:].zfill(6)
    raise argparse.ArgumentTypeError(f"not a Companies House number: {raw!r}")


def http_urls(raw: str) -> list[str]:
    urls = [u.strip() for u in raw.split(",")]
    for u in urls:
        p = urlparse(u)
        if p.scheme not in ("http", "https") or not p.netloc:
            raise argparse.ArgumentTypeError(f"not an http(s) URL: {u!r}")
    return urls


def positive_int(raw: str) -> int:
    n = int(raw)
    if n < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("crn", type=crn_arg, help="Companies House number, e.g. 02081369")
    ap.add_argument("seeds", type=http_urls,
                    help="home URL, optionally followed by more URLs, comma-separated")
    ap.add_argument("max_pages", nargs="?", type=positive_int, default=6)
    ap.add_argument("--force", action="store_true",
                    help="overwrite an existing experiments/02_evidence/<crn>.txt")
    args = ap.parse_args(argv)
    crn, seeds, max_pages = args.crn, args.seeds, args.max_pages
    evidence = EVID / f"{crn}.txt"
    if evidence.exists() and not args.force:  # checked before any network request
        print(f"Refusing to overwrite existing evidence {evidence.name}; pass --force.",
              file=sys.stderr)
        return 1
    home = seeds[0]
    s = requests.Session()
    s.headers["User-Agent"] = UA
    host = urlparse(home)
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = s.get(f"{host.scheme}://{host.netloc}/robots.txt", timeout=15)
        rp.parse(r.text.splitlines() if r.status_code == 200 else [])
    except requests.RequestException:
        rp.parse([])
    queue, seen, pages, problems = list(seeds), set(), [], []
    crn_re = crn_regex(crn)
    hits = {"crn": [], "vat": []}
    while queue and len(pages) < max_pages:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        if not rp.can_fetch(UA, url):
            problems.append(f"robots disallow {url}")
            continue
        time.sleep(MIN_GAP_S)  # one request per second to the firm's site
        try:
            r = s.get(url, timeout=20)
        except requests.RequestException as e:
            problems.append(f"{url}: {e!r:.100}")
            pages.append({"url": url, "http": None})
            continue
        fetched = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        pages.append({"url": r.url, "http": r.status_code})
        if r.status_code >= 400:
            problems.append(f"{r.url}: HTTP {r.status_code}")
            continue
        if "html" not in r.headers.get("Content-Type", "html"):
            continue
        # A UTF-8 BOM would otherwise decode as "ï»¿" when the server sends no charset.
        body = (r.content.decode("utf-8-sig", errors="replace")
                if r.content.startswith(b"\xef\xbb\xbf") else r.text)
        text = page_text(body)
        found = [("crn", m) for m in crn_re.finditer(text)]
        found += [("vat", m) for m in vat_candidates(text)]
        for kind, m in found:
            val = m.group(1) if kind == "vat" else m.group(0)
            key = re.sub(r"\D", "", val) if kind == "vat" else val.strip()
            if any((re.sub(r"\D", "", h["value"]) if kind == "vat" else h["value"].strip()) == key
                   for h in hits[kind]):
                continue
            a, b = max(0, m.start() - 150), min(len(text), m.end() + 150)
            hits[kind].append({"value": val, "url": r.url, "fetched_utc": fetched,
                               "excerpt": text[a:b]})
        if r.url.rstrip('/') == home.rstrip('/') or len(pages) == 1:  # queue same-site legal pages from home
            links = re.findall(r'(?is)<a\s[^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', r.text)
            cand = []
            for href, label in links:
                full = urljoin(r.url, href.strip())
                if urlparse(full).netloc.replace("www.", "") != urlparse(r.url).netloc.replace("www.", ""):
                    continue
                key = (href + " " + page_text(label)).lower()
                for rank, kw in enumerate(ORDER + KEYWORDS):
                    if kw in key:
                        cand.append((rank, full))
                        break
            queue += [u for _, u in sorted(set(cand))]
    if hits["crn"] or hits["vat"]:
        EVID.mkdir(parents=True, exist_ok=True)
        lines = []
        for kind in ("crn", "vat"):
            for h in hits[kind]:
                lines += [f"[{kind}] {h['value']}", f"url: {h['url']}", f"fetched_utc: {h['fetched_utc']}",
                          f"excerpt: ...{h['excerpt']}...", ""]
        evidence.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"crn": crn, "pages": pages, "problems": problems,
                      "crn_hits": [(h["value"], h["url"]) for h in hits["crn"]],
                      "vat_hits": [(h["value"], h["url"]) for h in hits["vat"]]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
