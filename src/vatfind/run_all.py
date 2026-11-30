"""Recompute the README numbers offline from cached files in data/ and experiments/.

Writes results/summary.json (tracked: counts, rates, VRNs, schemes; no HMRC names).

Usage:
    python -m vatfind.run_all      (or: make all)
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median

from vatfind.stats import rate as _rate
from vatfind.stats import wilson
from vatfind.vatnum import checksum_scheme, is_plausible, normalise

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
EXP = ROOT / "experiments"
OUT = ROOT / "results" / "summary.json"

STAGES = ("site", "problem", "crn", "vat", "hmrc_valid", "same_entity")


# Must equal the keys of scripts/frame_b_rules.STRATA (checked in tests/test_run_all.py).
STRATA = ("micro", "small", "medium_large", "no_accounts_yet")
FLAG_VALUES = {
    "site_found": {"y", "n", "unsure"},
    "crn_on_site": {"y", "n", "na"},
    "vat_on_site": {"y", "n", "na"},
    "hmrc_result": {"", "valid", "invalid"},
    "same_entity": {"", "y", "n", "unsure"},
}


class InputError(ValueError):
    """A cached input file does not have the shape run_all relies on."""


def _read_text(path: Path) -> str:
    """File text as UTF-8 (a BOM is dropped). Missing or non-UTF-8 files are InputErrors."""
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        raise InputError(f"{path}: file not found") from None
    except UnicodeDecodeError:
        raise InputError(f"{path}: not UTF-8 (re-save it as 'CSV UTF-8')") from None
    except OSError as e:
        raise InputError(f"{path}: cannot read ({e.strerror})") from None


def _csv(path: Path) -> list[dict]:
    reader = csv.DictReader(io.StringIO(_read_text(path), newline=""))
    try:
        header = reader.fieldnames or []
        dupes = sorted({h for h in header if header.count(h) > 1})
        if dupes:
            raise InputError(f"{path}: duplicate column(s) {dupes}")
        return list(reader)
    except csv.Error as e:
        raise InputError(f"{path}: not a readable CSV ({e})") from None


def _bad(path: Path, rownum: int, column: str, value) -> InputError:
    rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    return InputError(f"{rel}: row {rownum}: column {column!r}: bad value {value!r}")


def norm_crn(raw: str) -> str:
    """CRN zero-padded to 8 characters ('1830283' -> '01830283', 'sc89966' -> 'SC089966').

    Excel drops leading zeros, so every loader and join goes through this."""
    s = raw.strip().upper()
    if s.isdigit():
        return s.zfill(8)
    if len(s) > 2 and s[:2].isalpha() and s[2:].isdigit():
        return s[:2] + s[2:].zfill(6)
    return s


def _rows_checked(path: Path, required: tuple[str, ...]) -> list[tuple[int, dict]]:
    """(line number, row) pairs, header = line 1. Rejects an empty file, blank rows,
    missing columns and extra fields beyond the header."""
    rows = _csv(path)
    if not rows:
        raise InputError(f"{path}: no data rows")
    out = []
    for i, r in enumerate(rows, start=2):
        if None in r:  # csv.DictReader puts fields beyond the header under the key None
            raise _bad(path, i, "*", f"{len(r[None])} field(s) more than the header")
        if not any((v or "").strip() for v in r.values()):
            raise _bad(path, i, "*", "blank row")
        for col in required:
            if r.get(col) is None:
                raise _bad(path, i, col, "missing column")
        out.append((i, r))
    return out


def load_pilot_sheet(path: Path, *, holdout_placeholders: bool) -> list[dict]:
    """Validated first-pass rows with flags lower-cased and stripped.

    holdout_placeholders drops rows noted 'holdout'; their data is in HOLDOUT."""
    required = ("frame", "stratum", "crn", "notes", "vrn_as_shown", *FLAG_VALUES)
    rows = []
    for i, r in _rows_checked(path, required):
        if holdout_placeholders and "holdout" in r["notes"]:
            continue
        r = dict(r)
        r["crn"] = norm_crn(r["crn"])
        r["frame"] = r["frame"].strip().upper()
        if r["frame"] not in ("A", "B"):
            raise _bad(path, i, "frame", r["frame"])
        r["stratum"] = r["stratum"].strip().lower()
        if r["stratum"] not in STRATA:
            raise _bad(path, i, "stratum", r["stratum"])
        for col, allowed in FLAG_VALUES.items():
            r[col] = r[col].strip().lower()
            if r[col] not in allowed:
                raise _bad(path, i, col, r[col])
        for key in ("searches", "pages"):
            if not re.search(rf"{key}=[0-9]+", r["notes"]):
                raise _bad(path, i, "notes", f"no {key}=N in {r['notes'][:60]!r}")
        _cross_check(path, i, r)
        r["_line"] = i
        rows.append(r)
    return rows


# 8 digits, 2 letters + 6 digits (SC, NI, OC...), or the older IP/SP form ending in R.
_CRN_RE = re.compile(r"[0-9]{8}|[A-Z]{2}[0-9]{6}|[A-Z]{2}[0-9]{5}R")


def _cross_check(path: Path, i: int, r: dict) -> None:
    """Reject rows whose columns contradict each other (a hand-edit or transcription slip)."""
    def bad(column: str, reason: str) -> InputError:
        return _bad(path, i, column, f"{r[column]} ({reason})")

    if not _CRN_RE.fullmatch(r["crn"]):
        raise bad("crn", "not 8 digits, 2 letters + 6 digits, or 2 letters + 5 digits + R")
    if r["site_found"] == "n" and (r["crn_on_site"] != "na" or r["vat_on_site"] != "na"):
        raise bad("site_found", "no site, so crn_on_site and vat_on_site must be na")
    if r["vat_on_site"] == "y" and r["site_found"] != "y":
        raise bad("vat_on_site", "VAT on site but site_found is not y")
    if r["crn_on_site"] == "y" and r["site_found"] != "y":
        raise bad("crn_on_site", "CRN on site but site_found is not y")
    if r["vat_on_site"] == "y" and not r["vrn_as_shown"].strip():
        raise bad("vat_on_site", "VAT on site but vrn_as_shown is empty")
    if r["hmrc_result"] and r["vat_on_site"] != "y":
        raise bad("hmrc_result", "set, but vat_on_site is not y")
    if r["hmrc_result"]:
        vrn = normalise(r["vrn_as_shown"])
        if vrn is None:
            raise bad("hmrc_result", f"set, but vrn_as_shown {r['vrn_as_shown']!r} is not a VRN")
        if r["hmrc_result"] == "valid" and checksum_scheme(vrn) is None:
            raise bad("hmrc_result", "HMRC-valid VRN fails checksum: check transcription")
    if r["same_entity"] and r["hmrc_result"] != "valid":
        raise bad("same_entity", "set, but hmrc_result is not valid")


def _no_duplicates(rows: list[dict], key: str, path: Path) -> None:
    seen: dict[str, int] = {}
    for r in rows:
        v = r[key].strip()
        if v in seen:
            raise _bad(path, r.get("_line", 0), key, f"duplicate {v} (first on row {seen[v]})")
        seen[v] = r.get("_line", 0)


def load_to_verify(path: Path) -> list[dict]:
    rows = []
    for i, r in _rows_checked(path, ("frame", "crn", "vrn_as_shown", "vrn_normalised",
                                     "hmrc_result", "same_entity")):
        if r["frame"].strip().upper() not in ("A", "B"):
            raise _bad(path, i, "frame", r["frame"])
        if normalise(r["vrn_as_shown"]) != r["vrn_normalised"].strip():
            raise _bad(path, i, "vrn_normalised", r["vrn_normalised"])
        for col in ("hmrc_result", "same_entity"):
            if r[col].strip().lower() not in FLAG_VALUES[col]:
                raise _bad(path, i, col, r[col])
        rows.append({**r, "crn": norm_crn(r["crn"]), "_line": i})
    _no_duplicates(rows, "crn", path)
    return rows


def check_to_verify(to_verify: list[dict], pilot: list[dict], holdout: set[str]) -> None:
    """02_to_verify.csv must list exactly the main-pass VAT rows, with the same results."""
    path = EXP / "02_to_verify.csv"
    expected = {r["crn"]: r for r in pilot if r["vat_on_site"] == "y" and r["crn"] not in holdout}
    got = {r["crn"]: r for r in to_verify}
    if set(got) != set(expected):
        raise InputError(f"{path}: CRNs {sorted(got)} != pilot VAT rows {sorted(expected)}")
    for crn, t in got.items():
        p = expected[crn]
        mine = (t["vrn_normalised"].strip(), t["hmrc_result"].strip().lower(),
                t["same_entity"].strip().lower())
        theirs = (normalise(p["vrn_as_shown"]), p["hmrc_result"], p["same_entity"])
        if mine != theirs:
            raise _bad(path, t["_line"], "vrn/hmrc_result/same_entity",
                       f"{mine} but the pilot sheet has {theirs}")


def load_hmrc_checks(path: Path) -> list[dict]:
    rows = []
    for i, r in _rows_checked(path, ("vrn", "checker_result")):
        if normalise(r["vrn"]) != r["vrn"].strip():
            raise _bad(path, i, "vrn", r["vrn"])
        if r["checker_result"].strip().lower() not in ("valid", "invalid"):
            raise _bad(path, i, "checker_result", r["checker_result"])
        rows.append({"vrn": r["vrn"].strip(),
                     "checker_result": r["checker_result"].strip().lower(), "_line": i})
    if not rows:
        raise InputError(f"{path}: no HMRC checks")
    _no_duplicates(rows, "vrn", path)
    return rows


def _jsonl(path: Path) -> list[dict]:
    """One JSON object per non-blank line."""
    out = []
    for n, line in enumerate(_read_text(path).splitlines(), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"{path}: line {n}: not valid JSON ({e.msg})") from None
        except RecursionError:
            raise InputError(f"{path}: line {n}: JSON nested too deeply") from None
        if not isinstance(obj, dict):
            raise InputError(f"{path}: line {n}: expected a JSON object")
        out.append(obj)
    return out


def _json(path: Path) -> dict:
    try:
        obj = json.loads(_read_text(path))
    except json.JSONDecodeError as e:
        raise InputError(f"{path}: not valid JSON ({e.msg})") from None
    if not isinstance(obj, dict):
        raise InputError(f"{path}: expected a JSON object")
    return obj


def _count(path: Path, obj: dict, key: str) -> int:
    """obj[key] as a positive int, or an InputError naming the file and key."""
    v = obj.get(key)
    if not isinstance(v, int) or isinstance(v, bool) or v <= 0:
        raise InputError(f"{path}: {key} must be a positive integer, got {v!r}")
    return v


# Pilot design, as in scripts/make_pilot_sheet.py.
PILOT_PER_FRAME = 30
PILOT_B_PER_STRATUM = {"micro": 8, "small": 8, "medium_large": 8, "no_accounts_yet": 6}
PILOT = EXP / "02_pilot.csv"
HOLDOUT = DATA / "pilot" / "pass1_holdout.csv"


def pilot_rows() -> list[dict]:
    """All 60 first-pass rows: the tracked sheet plus the 10 holdout rows."""
    rows = (load_pilot_sheet(PILOT, holdout_placeholders=True)
            + load_pilot_sheet(HOLDOUT, holdout_placeholders=False))
    _no_duplicates(rows, "crn", Path("02_pilot.csv + pass1_holdout.csv"))
    check_design(rows)
    return rows


def check_design(rows: list[dict]) -> None:
    a = [r for r in rows if r["frame"] == "A"]
    b = [r for r in rows if r["frame"] == "B"]
    if len(a) != PILOT_PER_FRAME or len(b) != PILOT_PER_FRAME:
        raise InputError(f"pilot: expected {PILOT_PER_FRAME} rows per frame "
                         f"(scripts/make_pilot_sheet.py), got A={len(a)}, B={len(b)}")
    per_b = dict(Counter(r["stratum"] for r in b))
    if per_b != PILOT_B_PER_STRATUM:
        raise InputError(f"pilot: frame B rows per stratum {per_b} != "
                         f"{PILOT_B_PER_STRATUM} (scripts/make_pilot_sheet.py)")


# Marker the pilot pass wrote in notes for a site it found but could not read.
PROBLEM_MARK = "PROBLEM:"


def stages(r: dict) -> dict[str, bool]:
    return {
        "site": r["site_found"] == "y",
        # site found but unreadable (403/429/timeout)
        "problem": r["site_found"] == "y" and PROBLEM_MARK in r["notes"],
        "crn": r["crn_on_site"] == "y",
        "vat": r["vat_on_site"] == "y",
        "hmrc_valid": r["hmrc_result"] == "valid",
        "same_entity": r["same_entity"] == "y",
    }


def counts(rows: list[dict]) -> dict[str, int]:
    c = Counter()
    for r in rows:
        c.update(k for k, v in stages(r).items() if v)
    return {s: c[s] for s in STAGES}


def frames() -> dict:
    pa, pb = DATA / "frame_a.meta.json", DATA / "frame_b.meta.json"
    a, b = _json(pa), _json(pb)
    prof = _json(DATA / "env" / "ch_snapshot_profile.json")
    _count(pa, a, "eligible_r1_r4")
    _count(pb, b, "eligible")
    pops = b.get("population_per_stratum")
    if not isinstance(pops, dict) or set(pops) != set(STRATA):
        raise InputError(f"{pb}: population_per_stratum must have the strata {list(STRATA)}")
    for k in pops:
        _count(pb, pops, k)
    if sum(pops.values()) != b["eligible"]:
        raise InputError(f"{pb}: population_per_stratum sums to {sum(pops.values())}, "
                         f"not eligible = {b['eligible']}")
    return {
        "ch_snapshot_rows": prof["rows"],
        "ch_active_non_dormant": prof["active_non_dormant"],
        "frame_a": {"release_window": [a["release_date_min"], a["release_date_max"]],
                    "distinct_supplier_crns": a["distinct_supplier_crns"],
                    "eligible": a["eligible_r1_r4"],
                    "eligible_per_stratum": a["eligible_per_stratum"],
                    "sample_per_stratum": a["sample_per_stratum"]},
        "frame_b": {"eligible": b["eligible"],
                    "population_per_stratum": b["population_per_stratum"],
                    "sample_per_stratum": b["sample_per_stratum"]},
    }


def funnel(rows: list[dict], pop_b: dict[str, int], eligible_a: int) -> dict:
    a = [r for r in rows if r["frame"] == "A"]
    b = [r for r in rows if r["frame"] == "B"]
    if not a or not b:
        raise InputError("pilot: frame A or frame B has no rows")
    strata_b = {r["stratum"] for r in b}
    if strata_b != set(pop_b):
        raise InputError(f"pilot: frame B strata {sorted(strata_b)} do not match the "
                         f"population strata {sorted(pop_b)} in frame_b.meta.json")
    ca = counts(a)
    out: dict = {"n_total": len(rows),
                 "frame_a": {"n": len(a), **{s: _rate(ca[s], len(a)) for s in STAGES}}}
    readable = [r for r in a if stages(r)["site"] and not stages(r)["problem"]]
    if not readable:
        raise InputError("pilot: frame A has no readable site")
    out["frame_a"]["crn_among_readable_sites"] = _rate(
        sum(stages(r)["crn"] for r in readable), len(readable))
    total_pop = sum(pop_b.values())
    weighted = dict.fromkeys(STAGES, 0.0)
    per_stratum, yield_lo, yield_hi, yield_pt = {}, 0.0, 0.0, 0.0
    for s, pop in pop_b.items():
        g = [r for r in b if r["stratum"] == s]
        cs = counts(g)
        per_stratum[s] = {"n": len(g), **cs}
        for k in STAGES:
            weighted[k] += pop / total_pop * cs[k] / len(g)
        lo, hi = wilson(cs["same_entity"], len(g))
        yield_lo += lo * pop
        yield_hi += hi * pop
        yield_pt += cs["same_entity"] / len(g) * pop
    out["frame_b"] = {"n": len(b), "per_stratum": per_stratum,
                      "unweighted": counts(b),
                      "weighted_pct": {k: round(100 * v, 1) for k, v in weighted.items()}}
    # Per-stratum Wilson bounds x population, summed: wider than a joint interval.
    lo_a, hi_a = wilson(ca["same_entity"], len(a))
    out["extrapolation_same_entity_firms"] = {
        "frame_b_population": total_pop,
        "frame_b_point": round(yield_pt), "frame_b_bounds": [round(yield_lo), round(yield_hi)],
        "frame_a_population": eligible_a,
        "frame_a_point": round(ca["same_entity"] / len(a) * eligible_a),
        "frame_a_bounds": [round(lo_a * eligible_a), round(hi_a * eligible_a)],
        "method": "per-stratum Wilson 95% bounds x stratum population, summed (B); "
                  "Wilson 95% x eligible population (A)",
    }
    # Effort from the "searches=N pages=M" note on each row.
    effort = {}
    for name, g in (("frame_a", a), ("frame_b", b)):
        s = [int(re.search(r"searches=([0-9]+)", r["notes"]).group(1)) for r in g]
        p = [int(re.search(r"pages=([0-9]+)", r["notes"]).group(1)) for r in g]
        found = counts(g)["same_entity"]
        effort[name] = {"firms": len(g), "searches": sum(s), "pages": sum(p),
                        "searches_per_firm": round(sum(s) / len(g), 2),
                        "pages_per_firm": round(sum(p) / len(g), 2),
                        "same_entity_found": found,
                        "firms_per_found_number": round(len(g) / found, 1) if found else None}
    out["live_pass_effort"] = effort
    valid = [r for r in rows if r["hmrc_result"] == "valid"]
    out["false_positive_same_entity_n"] = _rate(sum(r["same_entity"] == "n" for r in valid),
                                                len(valid))
    on_site = [r for r in rows if r["vat_on_site"] == "y"]
    out["hmrc_valid_when_vat_on_site"] = _rate(sum(r["hmrc_result"] == "valid" for r in on_site),
                                               len(on_site))
    out["vat_on_site_without_crn_on_site"] = sum(
        r["vat_on_site"] == "y" and r["crn_on_site"] != "y" for r in rows)
    return out


def checksum_check(pilot: list[dict], pass2_vrns: set[str] = frozenset()) -> dict:
    """Checksum result for every VRN HMRC confirmed as valid."""
    # Tracked copy without HMRC names; the full log is untracked.
    path = DATA / "verify" / "hmrc_checks_public.csv"
    rows = load_hmrc_checks(path)
    vrns = sorted({r["vrn"] for r in rows if r["checker_result"] == "valid"})
    logged = {r["vrn"]: r["checker_result"] for r in rows}
    for r in pilot:
        if r["hmrc_result"]:
            v = normalise(r["vrn_as_shown"])
            if logged.get(v) != r["hmrc_result"]:
                raise InputError(f"{path}: pilot CRN {r['crn']} says {v} is {r['hmrc_result']}, "
                                 f"the HMRC log says {logged.get(v, 'nothing')}")
    # Every logged VRN must be one the pilot or the second pass actually found.
    found = {normalise(r["vrn_as_shown"]) for r in pilot if r["hmrc_result"]} | set(pass2_vrns)
    if set(logged) != found:
        raise InputError(f"{path}: logged VRNs do not match the numbers found "
                         f"(not found anywhere: {sorted(set(logged) - found)}, "
                         f"found but not logged: {sorted(found - set(logged))})")
    schemes = {v: checksum_scheme(v) for v in vrns}
    passed = sum(s is not None for s in schemes.values())
    return {"confirmed_vrns": len(vrns), "pass": _rate(passed, len(vrns)),
            "by_scheme": dict(Counter(schemes.values())), "schemes": schemes,
            "hmrc_checks_logged": len(rows),
            "hmrc_check_provenance": "unresolved between two check sessions "
                                     "(see experiments/02_pilot.md)"}


PASS2_FLAGS = {"site_found": {"y", "n", "unsure"}, "crn_on_site": {"y", "n", "na"}}


def load_pass2(path: Path) -> dict[str, dict]:
    """Second-pass rows keyed by padded CRN, with flags lower-cased and checked."""
    out: dict[str, dict] = {}
    rows = _jsonl(path)
    if not rows:
        raise InputError(f"{path}: no second-pass rows")
    for n, j in enumerate(rows, start=1):
        if not isinstance(j.get("crn"), str):
            raise InputError(f"{path}: line {n}: crn must be a string, got {j.get('crn')!r}")
        crn = norm_crn(j["crn"])
        if crn in out:
            raise InputError(f"{path}: line {n}: duplicate CRN {crn}")
        j = {**j, "crn": crn}
        for col, allowed in PASS2_FLAGS.items():
            j[col] = str(j.get(col) or "").strip().lower()
            if j[col] not in allowed:
                raise InputError(f"{path}: line {n}: {col} {j[col]!r} not in {sorted(allowed)}")
        if not isinstance(j.get("vrn_as_shown", ""), str):
            raise InputError(f"{path}: line {n}: vrn_as_shown must be a string")
        out[crn] = j
    return out


def pass2_agreement(hold: list[dict]) -> dict:
    p2 = load_pass2(DATA / "pilot" / "pass2_chrome.jsonl")
    agree = Counter()
    either = first_found = 0
    for r in hold:
        q = p2.get(r["crn"])
        if q is None:
            raise InputError(f"pass2_chrome.jsonl: no row for holdout CRN {r['crn']}")
        v1, v2 = normalise(r["vrn_as_shown"] or ""), normalise(q.get("vrn_as_shown") or "")
        site = r["site_found"] == q["site_found"]
        crn = r["crn_on_site"] == q["crn_on_site"]
        vrn = v1 == v2  # True also when neither pass found a number
        agree.update({"site_found": site, "crn_on_site": crn, "vrn": vrn,
                      "all_three": site and crn and vrn})
        if v1 or v2:
            either += 1
            first_found += v1 is not None and v1 == v2
    n = len(hold)
    out = {"label": "aceeași metodă, rulare separată (agreement, not recall)",
           **{k: _rate(agree[k], n) for k in ("site_found", "crn_on_site", "vrn", "all_three")}}
    # Of the firms where either pass found a VRN, how many got the same VRN in both.
    out["vrn_positive_agreement"] = _rate(first_found, either) if either else None
    return out


# The 03a run the README reports. Pinned; use --cc-file for another run.
CC_RUN = DATA / "cc" / "cc_probe_20261126T135813Z.jsonl"


def _check_cc_rows(path: Path, rows: list[dict], expected: set[str] | None) -> None:
    seen: set[str] = set()
    for n, r in enumerate(rows, start=1):
        def bad(msg: str, n: int = n) -> InputError:
            return InputError(f"{path}: line {n}: {msg}")
        if r.get("frame") not in ("A", "B"):
            raise bad(f"frame must be A or B, got {r.get('frame')!r}")
        crn = r.get("crn")
        if not isinstance(crn, str) or norm_crn(crn) in seen:
            raise bad(f"missing or duplicate crn {crn!r}")
        seen.add(norm_crn(crn))
        for key in ("requests", "bytes", "captures"):
            v = r.get(key)
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                raise bad(f"{key} must be a non-negative integer, got {v!r}")
        if not isinstance(r.get("cdx_statuses"), list) or not r["cdx_statuses"]:
            raise bad("cdx_statuses must be a non-empty list")
        live = r.get("live_vrn")
        if live is not None and (not isinstance(live, str) or normalise(live) != live):
            raise bad(f"live_vrn must be null or a 9-digit string, got {live!r}")
        hits = r.get("hits")
        if not isinstance(hits, list) or any(
                not isinstance(h, dict) or not isinstance(h.get("vrn"), (str, type(None)))
                for h in hits):
            raise bad("hits must be a list of objects with a string or null vrn")
    if expected is not None and seen != expected:
        raise InputError(f"{path}: has {len(seen)} firms; the pilot has {len(expected)} with a "
                         f"site found (missing {sorted(expected - seen)[:5]}, "
                         f"extra {sorted(seen - expected)[:5]})")


def common_crawl(path: Path = CC_RUN, expected: set[str] | None = None) -> dict:
    if path.is_dir() or not str(path).strip(". "):
        raise InputError(f"{path}: --cc-file must be a file, not a folder")
    if not path.is_file():
        raise InputError(f"{path}: Common Crawl run file not found")
    rows = _jsonl(path)
    if not rows:
        raise InputError(f"{path}: Common Crawl run file is empty")
    _check_cc_rows(path, rows, expected)
    out = {"run_file": path.name, "firms": len(rows),
           "requests_total": sum(r["requests"] for r in rows),
           "bytes_total": sum(r["bytes"] for r in rows)}
    statuses = [s for r in rows for s in r["cdx_statuses"]]
    out["cdx_status_counts"] = dict(Counter(map(str, statuses)))
    out["cdx_first_try_5xx"] = sum(r["cdx_statuses"][0] in (502, 503, 504) for r in rows)
    for fr in ("A", "B"):
        g = [r for r in rows if r["frame"] == fr]
        if not g:
            raise InputError(f"{path}: no frame {fr} rows")
        found = lambda r: {h["vrn"] for h in r["hits"] if h["vrn"] and is_plausible(h["vrn"])}
        live = [r for r in g if r["live_vrn"]]
        answered = [r for r in g if isinstance(r["cdx_statuses"][-1], int)
                    and r["cdx_statuses"][-1] in (200, 404)]
        out[f"frame_{fr.lower()}"] = {
            "n": len(g), "cdx_answered": len(answered),
            "any_capture": _rate(sum(r["captures"] > 0 for r in g), len(g)),
            "live_vrn": len(live),
            "same_vrn_as_live": sum(r["live_vrn"] in found(r) for r in live),
            "same_vrn_as_live_rate": (_rate(sum(r["live_vrn"] in found(r) for r in live),
                                            len(live)) if live else None),
            "new_or_different_vrn": sum(bool(found(r) - {r["live_vrn"]}) for r in g),
            "requests_per_firm": {"mean": round(mean(r["requests"] for r in g), 1),
                                  "median": median(r["requests"] for r in g),
                                  "max": max(r["requests"] for r in g)},
            "kb_per_firm": {"mean": round(mean(r["bytes"] for r in g) / 1024),
                            "median": round(median(r["bytes"] for r in g) / 1024),
                            "max": round(max(r["bytes"] for r in g) / 1024)},
        }
    return out


def build_summary(cc_file: Path = CC_RUN) -> dict:
    fr = frames()
    rows = pilot_rows()
    hold = load_pilot_sheet(HOLDOUT, holdout_placeholders=False)
    check_to_verify(load_to_verify(EXP / "02_to_verify.csv"), rows, {r["crn"] for r in hold})
    pass2_vrns = {v for q in load_pass2(DATA / "pilot" / "pass2_chrome.jsonl").values()
                  if (v := normalise(q.get("vrn_as_shown") or ""))}
    summary = {
        "frames": fr,
        "pilot_funnel": funnel(rows, fr["frame_b"]["population_per_stratum"],
                               fr["frame_a"]["eligible"]),
        "checksum": checksum_check(rows, pass2_vrns),
        "pass2_agreement": pass2_agreement(hold),
        "common_crawl_03a": common_crawl(
            cc_file, expected={r["crn"] for r in rows if r["site_found"] == "y"}),
        "peppol_03b": _json(DATA / "peppol" / "peppol_terms_check.json"),
    }
    return summary


def render(summary: dict) -> str:
    """The exact text written to results/summary.json."""
    return json.dumps(summary, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m vatfind.run_all",
        description="Recompute the README numbers offline from data/ into results/summary.json.")
    ap.add_argument("--cc-file", type=Path, default=CC_RUN,
                    help=f"Common Crawl run to summarise (default: {CC_RUN.relative_to(ROOT)})")
    ap.add_argument("--out", type=Path, default=OUT,
                    help="where to write the summary (default: results/summary.json)")
    args = ap.parse_args(argv)
    out = args.out
    try:
        summary = build_summary(args.cc_file)
    except InputError as e:
        print(f"run_all: invalid input: {e}", file=sys.stderr)
        return 2
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        # newline="\n": the committed file has LF; text mode on Windows would write CRLF.
        with out.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(render(summary))
    except OSError as e:
        print(f"run_all: cannot write {out}: {e.strerror or e}", file=sys.stderr)
        return 1
    print(f"written {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
