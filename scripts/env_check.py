"""Step 0: check that this machine can reach every data source.

Probes Companies House, HMRC, Common Crawl, Find a Tender, Peppol and VIES.
Each result is appended to data/env/env_check_<timestamp>.jsonl as soon as it
finishes, and a summary table is printed. Tokens and keys are never logged.

Usage:
    python scripts/env_check.py                       # reachability only
    python scripts/env_check.py --test-vrn 123456789  # + HMRC sandbox lookup
    python scripts/env_check.py --download-ch         # + download CH snapshot, count rows
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import os
import re
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "env"
RAW_DIR = ROOT / "data" / "raw"

CH_BULK_PAGE = "https://download.companieshouse.gov.uk/en_output.html"
CH_API = "https://api.company-information.service.gov.uk"
HMRC_SANDBOX = "https://test-api.service.hmrc.gov.uk"
HMRC_PROD = "https://api.service.hmrc.gov.uk"
CC_COLLINFO = "https://index.commoncrawl.org/collinfo.json"
FIND_TENDER = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"
PEPPOL = "https://directory.peppol.eu/search/1.0/json"
VIES_PROBE = "https://ec.europa.eu/taxation_customs/vies/rest-api/ms/DE/vat/000000000"


def load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines into os.environ without overriding existing values."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


def make_session() -> requests.Session:
    s = requests.Session()
    contact = os.environ.get("CONTACT_EMAIL")
    if not contact:
        print("WARNING: CONTACT_EMAIL is not set in .env; requests carry no contact.",
              file=sys.stderr)
        contact = "unset"
    s.headers["User-Agent"] = f"vatfind-research/0.2 (feasibility study; contact: {contact})"
    return s


def record(name: str, url: str, started: float, **fields) -> dict:
    return {"check": name, "url": url, "elapsed_s": round(time.monotonic() - started, 2), **fields}


def check_ch_bulk(s: requests.Session, download: bool) -> dict:
    t = time.monotonic()
    try:
        r = s.get(CH_BULK_PAGE, timeout=30)
    except requests.RequestException as e:
        return record("ch_bulk_page", CH_BULK_PAGE, t, ok=False, detail=repr(e))
    links = sorted(set(re.findall(r'BasicCompanyDataAsOneFile-\d{4}-\d{2}-\d{2}\.zip', r.text)))
    result = record("ch_bulk_page", CH_BULK_PAGE, t, ok=r.ok and bool(links),
                    http=r.status_code, snapshot_files=links)
    if not links:
        return result
    zip_url = f"https://download.companieshouse.gov.uk/{links[-1]}"
    head = s.head(zip_url, timeout=30)
    result["snapshot_url"] = zip_url
    result["snapshot_bytes"] = int(head.headers.get("Content-Length", 0)) or None
    if download:
        result.update(download_and_count(s, zip_url))
    return result


def download_and_count(s: requests.Session, zip_url: str) -> dict:
    """Download the snapshot to data/raw/ unless a complete copy exists, then count rows.

    A partial download restarts from zero.
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    dest = RAW_DIR / zip_url.rsplit("/", 1)[-1]
    expected = int(s.head(zip_url, timeout=30).headers.get("Content-Length", 0))
    if not (dest.exists() and dest.stat().st_size == expected):
        tmp = dest.with_suffix(".part")
        with s.get(zip_url, stream=True, timeout=60) as r, tmp.open("wb") as fh:
            r.raise_for_status()
            for chunk in r.iter_content(chunk_size=1 << 20):
                fh.write(chunk)
        tmp.replace(dest)
    with zipfile.ZipFile(dest) as zf:
        inner = zf.namelist()[0]
        with zf.open(inner) as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", errors="replace", newline=""))
            header = next(reader)
            rows = sum(1 for _ in reader)
    return {"snapshot_path": str(dest.relative_to(ROOT)), "snapshot_csv": inner,
            "snapshot_rows": rows, "snapshot_columns": len(header)}


def hmrc_token(s: requests.Session, base: str, cid: str, secret: str) -> tuple[str | None, dict]:
    r = s.post(f"{base}/oauth/token", timeout=30, data={
        "client_id": cid, "client_secret": secret, "grant_type": "client_credentials"})
    info = {"token_http": r.status_code}
    if r.ok:
        body = r.json()
        info.update(token_scope=body.get("scope"), token_expires_in=body.get("expires_in"))
        return body.get("access_token"), info
    info["token_error"] = r.text[:300]
    return None, info


def check_hmrc(s: requests.Session, base: str, label: str, cid: str | None,
               secret: str | None, vrn: str | None) -> dict:
    """Try the VAT lookup with and without a token, for API versions 1.0 and 2.0."""
    t = time.monotonic()
    out: dict = {"attempts": []}
    token = None
    if cid and secret:
        try:
            token, info = hmrc_token(s, base, cid, secret)
            out.update(info)
        except requests.RequestException as e:
            out["token_error"] = repr(e)
    else:
        out["token_http"] = "skipped (no credentials in .env)"
    probe = vrn or "000000000"
    for version in ("1.0", "2.0"):
        for use_token in (False, True):
            if use_token and not token:
                continue
            headers = {"Accept": f"application/vnd.hmrc.{version}+json"}
            if use_token:
                headers["Authorization"] = f"Bearer {token}"
            url = f"{base}/organisations/vat/check-vat-number/lookup/{probe}"
            try:
                r = s.get(url, headers=headers, timeout=30)
                body = r.text[:600]
                out["attempts"].append({"version": version, "auth": use_token,
                                        "http": r.status_code, "body": body})
            except requests.RequestException as e:
                out["attempts"].append({"version": version, "auth": use_token,
                                        "error": repr(e)})
    ok = any(a.get("http") == 200 for a in out["attempts"])
    reachable = any("http" in a for a in out["attempts"])
    return record(label, base, t, ok=ok, reachable=reachable, probe_vrn=probe, **out)


def check_ch_api(s: requests.Session, key: str | None) -> dict:
    t = time.monotonic()
    url = f"{CH_API}/company/00000006"
    if not key:
        return record("ch_api", url, t, ok=False, detail="skipped (no CH_API_KEY in .env)")
    try:
        r = s.get(url, auth=(key, ""), timeout=30)
        return record("ch_api", url, t, ok=r.ok, http=r.status_code,
                      company_name=r.json().get("company_name") if r.ok else None)
    except requests.RequestException as e:
        return record("ch_api", url, t, ok=False, detail=repr(e))


def check_common_crawl(s: requests.Session, domain: str) -> dict:
    t = time.monotonic()
    try:
        crawls = s.get(CC_COLLINFO, timeout=30).json()
    except (requests.RequestException, ValueError) as e:
        return record("common_crawl", CC_COLLINFO, t, ok=False, detail=repr(e))
    latest = crawls[0]["id"]
    cdx = f"https://index.commoncrawl.org/{latest}-index"
    # The CDX server returns 502/504 under load: retry 5xx and keep every status.
    statuses: list[int | str] = []
    r = None
    for wait in (0, 10, 30, 90):
        time.sleep(wait)
        try:
            r = s.get(cdx, params={"url": f"{domain}/*", "output": "json", "limit": 200},
                      timeout=90)
            statuses.append(r.status_code)
            if r.status_code < 500:
                break
        except requests.RequestException as e:
            statuses.append(repr(e)[:80])
    if r is None or r.status_code >= 500:
        return record("common_crawl", cdx, t, ok=False, latest_crawls=[c["id"] for c in crawls[:3]],
                      cdx_statuses=statuses, http=r.status_code if r is not None else None)
    captures = [json.loads(line) for line in r.text.splitlines() if line.startswith("{")]
    result = record("common_crawl", cdx, t, ok=r.ok, http=r.status_code, cdx_statuses=statuses,
                    latest_crawls=[c["id"] for c in crawls[:3]], domain=domain,
                    captures_returned=len(captures),
                    sample_urls=[c.get("url") for c in captures[:5]])
    # The archive is a separate host: fetch one record and check it is WARC.
    hit = next((c for c in captures
                if c.get("status") == "200" and "html" in c.get("mime", "")), None)
    if hit:
        result.update(fetch_warc_record(s, hit))
    result["ok"] = bool(result["ok"] and result.get("warc_ok"))
    return result


def fetch_warc_record(s: requests.Session, hit: dict) -> dict:
    offset, length = int(hit["offset"]), int(hit["length"])
    url = f"https://data.commoncrawl.org/{hit['filename']}"
    r = s.get(url, headers={"Range": f"bytes={offset}-{offset + length - 1}"}, timeout=60)
    out = {"warc_url": url, "warc_http": r.status_code, "warc_bytes": len(r.content)}
    if r.status_code == 206:
        record_bytes = gzip.decompress(r.content)
        out["warc_ok"] = record_bytes.startswith(b"WARC/1.")
        out["warc_target"] = hit.get("url")
        out["warc_has_html"] = b"<html" in record_bytes[:20000].lower()
    else:
        out["warc_ok"] = False
    return out


def check_simple(s: requests.Session, name: str, url: str, params: dict | None = None) -> dict:
    t = time.monotonic()
    try:
        r = s.get(url, params=params, timeout=30)
        return record(name, r.url, t, ok=r.ok, http=r.status_code, bytes=len(r.content),
                      body_head=r.text[:300])
    except requests.RequestException as e:
        return record(name, url, t, ok=False, detail=repr(e))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--test-vrn", help="a sandbox test VRN from the HMRC docs")
    ap.add_argument("--prod-vrn", help="a real VRN to try against production (needs prod creds)")
    ap.add_argument("--cc-domain", default="companieshouse.gov.uk",
                    help="domain to look up in the Common Crawl index")
    ap.add_argument("--download-ch", action="store_true",
                    help="download the CH snapshot (~500 MB) and count its rows")
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    s = make_session()
    env = os.environ.get
    checks = [
        ("ch_bulk_page", lambda: check_ch_bulk(s, args.download_ch)),
        ("ch_api", lambda: check_ch_api(s, env("CH_API_KEY"))),
        ("hmrc_sandbox", lambda: check_hmrc(s, HMRC_SANDBOX, "hmrc_sandbox",
                                            env("HMRC_SANDBOX_CLIENT_ID"),
                                            env("HMRC_SANDBOX_CLIENT_SECRET"), args.test_vrn)),
        ("common_crawl", lambda: check_common_crawl(s, args.cc_domain)),
        ("find_a_tender_ocds", lambda: check_simple(s, "find_a_tender_ocds", FIND_TENDER,
                                                    {"limit": 1})),
        ("peppol_directory", lambda: check_simple(s, "peppol_directory", PEPPOL,
                                                  {"country": "GB", "rpc": 1})),
        ("vies_rest", lambda: check_simple(s, "vies_rest", VIES_PROBE)),
    ]
    if args.prod_vrn:
        checks.append(("hmrc_prod", lambda: check_hmrc(s, HMRC_PROD, "hmrc_prod",
                                                       env("HMRC_CLIENT_ID"),
                                                       env("HMRC_CLIENT_SECRET"), args.prod_vrn)))

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"env_check_{stamp}.jsonl"
    with out_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"run_at_utc": stamp, "python": sys.version}) + "\n")

    results = []
    for name, fn in checks:
        t = time.monotonic()
        try:
            res = fn()
        except Exception as e:  # noqa: BLE001 - record any failure, keep going
            res = record(name, "", t, ok=False, detail=f"unhandled: {e!r}")
        results.append(res)
        with out_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(res) + "\n")

    print("| check | ok | status | elapsed_s |\n|---|---|---|---|")
    for r in results:
        print(f"| {r['check']} | {r['ok']} | {summary_status(r)} | {r['elapsed_s']} |")
    print(f"\nRaw evidence: {out_path.relative_to(ROOT)}")
    return 0


def summary_status(r: dict) -> str:
    """Status cell for the table. For HMRC, the best lookup status per API version."""
    if "attempts" in r:
        best: dict[str, int | str] = {}
        for a in r["attempts"]:
            code = a.get("http", "err")
            prev = best.get(a["version"])
            if prev is None or code == 200:
                best[a["version"]] = code
        lookups = " ".join(f"v{v}:{c}" for v, c in best.items())
        return f"{lookups} (token {r.get('token_http')})"
    if "warc_http" in r:
        return f"index {r.get('http')}, warc {r['warc_http']}"
    return str(r.get("http") or r.get("detail", "")[:60])


if __name__ == "__main__":
    raise SystemExit(main())
