"""Experiment 03c: count VAT numbers in a Companies House accounts bulk zip.

Offline. For each iXBRL/HTML file, counts "VAT" mentions, VAT_RE candidates and
plausible VRNs. The CRN is taken from the file name.
Writes data/ixbrl/ixbrl_probe_<zip stem>.json (summary) and
data/ixbrl/candidates_<zip stem>.jsonl (one line per plausible candidate).

Usage:
    python scripts/ixbrl_probe.py data/raw/Accounts_Bulk_Data-2026-11-27.zip
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from vatfind.extract import VAT_RE, html_to_text
from vatfind.stats import rate as _rate
from vatfind.vatnum import checksum_scheme, is_plausible, normalise

OUT = ROOT / "data" / "ixbrl"
VAT_WORD = re.compile(r"(?i)\bVAT\b")
CRN_IN_NAME = re.compile(r"_([A-Z]{2}\d{6}|\d{8})_\d{8}\.x?html?$", re.IGNORECASE)


def text_of(raw: bytes) -> str:
    return html_to_text(raw.decode("utf-8", errors="replace"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("zip_path", type=Path)
    args = ap.parse_args(argv)
    if args.zip_path.is_dir():
        print(f"{args.zip_path}: is a folder; pass the downloaded zip file.", file=sys.stderr)
        return 1
    if not args.zip_path.is_file():
        print(f"{args.zip_path}: not found. Download it first.", file=sys.stderr)
        return 1
    files = mention = with_candidate = with_plausible = 0
    candidates = plausible = 0
    rows = []
    if not zipfile.is_zipfile(args.zip_path):
        print(f"{args.zip_path}: not a zip file.", file=sys.stderr)
        return 1
    with zipfile.ZipFile(args.zip_path) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith((".html", ".xhtml", ".htm"))]
        for name in names:
            files += 1
            try:
                text = text_of(zf.read(name))
            except zipfile.BadZipFile as e:  # e.g. a CRC error in one entry
                print(f"{args.zip_path}: {name}: {e}; nothing written.", file=sys.stderr)
                return 1
            if not VAT_WORD.search(text):
                continue
            mention += 1
            m_crn = CRN_IN_NAME.search(name)
            crn = m_crn.group(1).upper() if m_crn else ""
            found = [(m, normalise(m.group(1))) for m in VAT_RE.finditer(text)]
            if found:
                with_candidate += 1
                candidates += len(found)
            good = [(m, v) for m, v in found if v and is_plausible(v)]
            if good:
                with_plausible += 1
                plausible += len(good)
            for m, v in good:
                rows.append({"file": name, "crn": crn, "as_shown": m.group(1), "vrn": v,
                             "scheme": checksum_scheme(v),
                             "snippet": text[max(0, m.start() - 60): m.end() + 40]})
    if files == 0:
        print(f"{args.zip_path}: no .html/.xhtml accounts inside; nothing written.",
              file=sys.stderr)
        return 1
    # Files whose name carries no CRN cannot be attributed, so they are counted apart.
    distinct = sorted({(r["crn"], r["vrn"]) for r in rows if r["crn"]})
    summary = {
        "zip": args.zip_path.name, "zip_bytes": args.zip_path.stat().st_size,
        "html_files": files,
        "files_with_vat_word": _rate(mention, files, digits=2),
        "files_with_vat_number_candidate": _rate(with_candidate, files, digits=2),
        "files_with_plausible_vrn": _rate(with_plausible, files, digits=2),
        "candidates": candidates, "plausible_candidates": plausible,
        "candidates_passing_checksum": _rate(plausible, candidates, digits=2) if candidates else None,
        "distinct_crn_vrn_pairs": len(distinct),
        "plausible_candidates_without_crn": sum(not r["crn"] for r in rows),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    stem = args.zip_path.stem
    (OUT / f"ixbrl_probe_{stem}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with (OUT / f"candidates_{stem}.jsonl").open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
