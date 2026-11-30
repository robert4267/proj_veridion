"""CLI checks: --help exits 0 without side effects; scripts refuse to overwrite evidence."""
import hashlib
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "experiments" / "02_pilot.csv"


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True,
                          check=False,
                          timeout=60)


TRACKED = [PILOT, ROOT / "data" / "peppol" / "peppol_terms_check.json",
           ROOT / "results" / "summary.json"]


@pytest.mark.parametrize("args", [
    ["scripts/make_pilot_sheet.py"], ["scripts/peppol_probe.py"], ["scripts/cc_probe.py"],
    ["scripts/count_fts_identifiers.py"], ["scripts/pilot_fetch.py"], ["scripts/ixbrl_probe.py"], ["-m", "vatfind.run_all"],
])
def test_help_exits_zero_without_side_effects(args):
    before = [_sha(p) for p in TRACKED]
    cc_runs = sorted((ROOT / "data" / "cc").glob("cc_probe_*.jsonl"))
    r = _run(*args, "--help")
    assert r.returncode == 0, r.stderr
    assert "usage" in r.stdout.lower()
    assert [_sha(p) for p in TRACKED] == before
    assert sorted((ROOT / "data" / "cc").glob("cc_probe_*.jsonl")) == cc_runs


def test_peppol_probe_refuses_to_rewrite_evidence():
    before = _sha(TRACKED[1])
    r = _run("scripts/peppol_probe.py")
    assert r.returncode == 1
    assert "--force" in r.stderr
    assert _sha(TRACKED[1]) == before


def test_count_fts_fails_instead_of_writing_zeros(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import count_fts_identifiers as cfi
    monkeypatch.setattr(cfi, "CACHE", tmp_path / "fts")
    monkeypatch.setattr(cfi, "OUT", tmp_path / "out.json")
    (tmp_path / "fts").mkdir()
    assert cfi.main([]) == 1
    assert not (tmp_path / "out.json").exists()


def test_make_pilot_sheet_refuses_to_overwrite():
    before = _sha(PILOT)
    r = _run("scripts/make_pilot_sheet.py")
    assert r.returncode == 1
    assert "--force" in r.stdout
    assert _sha(PILOT) == before


def test_pilot_fetch_follows_impressum_links():
    sys.path.insert(0, str(ROOT / "scripts"))
    import pilot_fetch
    assert "impressum" in pilot_fetch.KEYWORDS


def test_pilot_fetch_refuses_to_overwrite_evidence():
    ev = ROOT / "experiments" / "02_evidence" / "12224720.txt"
    before = _sha(ev)
    # Refuses before any network request; the URL is never contacted.
    r = _run("scripts/pilot_fetch.py", "12224720", "http://example.invalid/")
    assert r.returncode == 1
    assert "--force" in r.stderr
    assert _sha(ev) == before


def test_ixbrl_probe_on_a_tiny_zip(tmp_path, monkeypatch):
    import json
    import zipfile
    sys.path.insert(0, str(ROOT / "scripts"))
    import ixbrl_probe
    z = tmp_path / "Accounts_Bulk_Data-test.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("Prod224_0001_02385625_20261031.html",
                    "<html><p>VAT registration number: GB551510280</p></html>")
        zf.writestr("Prod224_0001_12345678_20261031.html",
                    "<html><p>Other creditors including VAT 12,345</p></html>")
        zf.writestr("Prod224_0001_SC389966_20261031.html", "<html><p>No tax here</p></html>")
    monkeypatch.setattr(ixbrl_probe, "OUT", tmp_path / "out")
    assert ixbrl_probe.main([str(z)]) == 0
    s = json.loads((tmp_path / "out" / "ixbrl_probe_Accounts_Bulk_Data-test.json").read_text())
    assert s["html_files"] == 3
    assert s["files_with_vat_word"]["k"] == 2
    assert s["files_with_plausible_vrn"]["k"] == 1
    cand = (tmp_path / "out" / "candidates_Accounts_Bulk_Data-test.jsonl").read_text().splitlines()
    assert json.loads(cand[0])["crn"] == "02385625"


# script error paths
def _script(name):
    sys.path.insert(0, str(ROOT / "scripts"))
    sys.path.insert(0, str(ROOT / "src"))
    return __import__(name)


def test_peppol_robots_groups_and_fail_closed():
    pp = _script("peppol_probe")
    nl = chr(10)
    grouped = f"User-agent: *{nl}User-agent: Googlebot{nl}Disallow: /search/{nl}"
    assert pp.disallowed_for_all(grouped) == ["/search/"]
    other = f"User-agent: Googlebot{nl}Disallow: /x/{nl}{nl}User-agent: *{nl}Allow: /{nl}"
    assert pp.disallowed_for_all(other) == []


def test_ixbrl_probe_rejects_non_zip(tmp_path):
    p = tmp_path / "not.zip"
    p.write_text("hello", encoding="utf-8")
    r = _run("scripts/ixbrl_probe.py", str(p))
    assert r.returncode == 1 and "not a zip" in r.stderr


def test_frame_b_rules_refuses_empty_snapshot(tmp_path):
    import zipfile
    z = tmp_path / "ch.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("folder/", "")
        zf.writestr("BasicCompanyData.csv", "CompanyName, CompanyNumber" + chr(10))
    out = ROOT / "data" / "env" / "frame_b_rules.json"
    before = _sha(out) if out.exists() else None
    r = _run("scripts/frame_b_rules.py", str(z))
    assert r.returncode == 1 and "not written" in r.stderr
    assert (_sha(out) if out.exists() else None) == before


def test_count_fts_skips_odd_pages_and_null_identifiers(tmp_path, monkeypatch):
    import json
    cfi = _script("count_fts_identifiers")
    (tmp_path / "fts").mkdir()
    rel = {"releases": [{"parties": [{"roles": ["supplier"], "identifier": None,
                                      "additionalIdentifiers": None, "name": "X LTD"}]}]}
    (tmp_path / "fts" / "1.json").write_text(json.dumps(rel), encoding="utf-8")
    (tmp_path / "fts" / "meta.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(cfi, "CACHE", tmp_path / "fts")
    monkeypatch.setattr(cfi, "OUT", tmp_path / "out.json")
    assert cfi.main([]) == 0
    assert json.loads((tmp_path / "out.json").read_text())["entries"] == {"neither": 1}


def test_cc_probe_survives_corrupt_gzip(monkeypatch):
    cc = _script("cc_probe")

    class Resp:
        status_code = 206
        content = b"\x1f\x8b\x08\x00" + b"garbage" * 10

    monkeypatch.setattr(cc, "polite_get", lambda *a, **k: Resp())
    text, code, n = cc.fetch_record(None, {"offset": "0", "length": "10", "filename": "x"})
    assert (text, code) == ("", 206) and n == len(Resp.content)


def test_pilot_fetch_crn_regex_accepts_lower_case():
    pf = _script("pilot_fetch")
    assert pf.crn_regex("sc089966").search("Reg. SC089966")


def test_count_fts_refuses_gaps_in_cached_pages(tmp_path, monkeypatch):
    import json
    cfi = _script("count_fts_identifiers")
    (tmp_path / "fts").mkdir()
    for n in (1, 2, 4):
        (tmp_path / "fts" / f"{n}.json").write_text(json.dumps({"releases": []}), encoding="utf-8")
    monkeypatch.setattr(cfi, "CACHE", tmp_path / "fts")
    monkeypatch.setattr(cfi, "OUT", tmp_path / "out.json")
    assert cfi.main([]) == 1
    assert not (tmp_path / "out.json").exists()


# black-box pass: pilot_fetch against a local server
def test_pilot_fetch_rejects_bad_crn_and_page_count():
    for args in (["abc", "http://127.0.0.1:9/"], ["../../pwn", "http://127.0.0.1:9/"],
                 ["12224720", "http://127.0.0.1:9/", "0"]):
        r = _run("scripts/pilot_fetch.py", *args)
        assert r.returncode == 2 and "Traceback" not in r.stderr


def test_pilot_fetch_local_site(tmp_path, monkeypatch, capsys):
    import functools
    import http.server
    import json
    import threading
    site = tmp_path / "site"
    site.mkdir()
    page = "<html><body><a href='/missing'>x</a>Company No. 24869. VAT No: GB 332 4590 15</body>"
    (site / "index.html").write_bytes(b"\xef\xbb\xbf" + page.encode("utf-8"))
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        pf = _script("pilot_fetch")
        monkeypatch.setattr(pf, "EVID", tmp_path / "evidence")
        url = f"http://127.0.0.1:{srv.server_address[1]}/"
        assert pf.main(["24869", url + "index.html," + url + "missing", "3"]) == 0
    finally:
        srv.shutdown()
    out = json.loads(capsys.readouterr().out)
    assert any("HTTP 404" in p for p in out["problems"])
    ev = (tmp_path / "evidence" / "00024869.txt").read_text(encoding="utf-8")
    assert "332 4590 15" in ev and "ï»¿" not in ev


def test_ixbrl_probe_folder_crc_and_crnless_files(tmp_path, monkeypatch):
    import json
    import zipfile
    r = _run("scripts/ixbrl_probe.py", str(tmp_path))
    assert r.returncode == 1 and "is a folder" in r.stderr
    ix = _script("ixbrl_probe")
    monkeypatch.setattr(ix, "OUT", tmp_path / "out")
    z = tmp_path / "Accounts_Bulk_Data-x.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.writestr("weird_name.html", "<p>VAT registration number: GB551510280</p>")
    assert ix.main([str(z)]) == 0
    s = json.loads((tmp_path / "out" / "ixbrl_probe_Accounts_Bulk_Data-x.json").read_text())
    assert s["distinct_crn_vrn_pairs"] == 0 and s["plausible_candidates_without_crn"] == 1
    empty = tmp_path / "Accounts_Bulk_Data-empty.zip"
    zipfile.ZipFile(empty, "w").close()
    assert ix.main([str(empty)]) == 1
    assert not (tmp_path / "out" / "ixbrl_probe_Accounts_Bulk_Data-empty.json").exists()
    from vatfind.stats import rate
    assert rate(0, 0)["wilson95_pct"] is None


def test_make_pilot_sheet_bad_frames(tmp_path, monkeypatch, capsys):
    mps = _script("make_pilot_sheet")
    (tmp_path / "experiments").mkdir()
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(mps, "ROOT", tmp_path)
    assert mps.main(["--force"]) == 1
    assert "Cannot read the frames" in capsys.readouterr().err
    for name in ("frame_a.csv", "frame_b.csv"):
        (tmp_path / "data" / name).write_text("crn,stratum" + chr(10), encoding="utf-8")
    assert mps.main(["--force"]) == 1
    assert "too small" in capsys.readouterr().err
    assert not (tmp_path / "experiments" / "02_pilot.csv").exists()


def _frames_dir(tmp_path, mutate_a=None):
    import shutil
    (tmp_path / "experiments").mkdir()
    (tmp_path / "data").mkdir()
    for name in ("frame_a.csv", "frame_b.csv"):
        shutil.copy(ROOT / "data" / name, tmp_path / "data" / name)
    if mutate_a:
        p = tmp_path / "data" / "frame_a.csv"
        p.write_bytes(mutate_a(p.read_bytes()))
    return tmp_path


def _crns(path):
    import csv
    with open(path, encoding="utf-8") as fh:
        return [(r["frame"], r["crn"]) for r in csv.DictReader(fh)]


@pytest.mark.parametrize("mutate", [
    lambda b: b"\xef\xbb\xbf" + b,                                    # Excel "CSV UTF-8"
    lambda b: b.replace(b",0", b","),                                 # leading zeros dropped
    lambda b: b.rstrip(b"\r\n") + b"\r\n" + b"," * 10 + b"\r\n",      # trailing blank row
])
def test_make_pilot_sheet_survives_excel_round_trips(tmp_path, monkeypatch, mutate):
    if not (ROOT / "data" / "frame_a.csv").exists():
        pytest.skip("frames not present")
    mps = _script("make_pilot_sheet")
    monkeypatch.setattr(mps, "ROOT", _frames_dir(tmp_path, mutate))
    assert mps.main(["--force"]) == 0
    assert _crns(tmp_path / "experiments" / "02_pilot.csv") == _crns(PILOT)


def test_make_pilot_sheet_rejects_duplicates_and_cp1252(tmp_path, monkeypatch, capsys):
    if not (ROOT / "data" / "frame_a.csv").exists():
        pytest.skip("frames not present")
    mps = _script("make_pilot_sheet")
    lines = lambda b: b.splitlines(keepends=True)
    monkeypatch.setattr(mps, "ROOT", _frames_dir(tmp_path, lambda b: b + lines(b)[1]))
    assert mps.main(["--force"]) == 1
    assert "duplicate CRN" in capsys.readouterr().err
    (tmp_path / "data" / "frame_a.csv").write_bytes("crn,name\n1,CAF\xc9\n".encode("cp1252"))
    assert mps.main(["--force"]) == 1
    assert "not UTF-8" in capsys.readouterr().err


@pytest.mark.parametrize("bad", ["", "{", "{}", "COPY_OF_1"])
def test_count_fts_bad_pages(tmp_path, monkeypatch, capsys, bad):
    import json
    cfi = _script("count_fts_identifiers")
    (tmp_path / "fts").mkdir()
    page1 = json.dumps({"releases": [{"ocid": "o1", "id": "r1", "parties": []}]})
    (tmp_path / "fts" / "1.json").write_text(page1, encoding="utf-8")
    (tmp_path / "fts" / "2.json").write_text(page1 if bad == "COPY_OF_1" else bad,
                                             encoding="utf-8")
    monkeypatch.setattr(cfi, "CACHE", tmp_path / "fts")
    monkeypatch.setattr(cfi, "OUT", tmp_path / "out.json")
    assert cfi.main([]) == 1
    assert "2.json" in capsys.readouterr().err
    assert not (tmp_path / "out.json").exists()


def test_pilot_fetch_rejects_non_http_seeds():
    for seed in ("notaurl", ",", "file:///C:/x.html"):
        r = _run("scripts/pilot_fetch.py", "12224720", seed)
        assert r.returncode == 2 and "http(s) URL" in r.stderr


def test_ixbrl_probe_corrupt_crc(tmp_path, monkeypatch, capsys):
    import zipfile
    ix = _script("ixbrl_probe")
    monkeypatch.setattr(ix, "OUT", tmp_path / "out")
    z = tmp_path / "Accounts_Bulk_Data-crc.zip"
    body = b"<p>VAT registration number: GB551510280</p>"
    with zipfile.ZipFile(z, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("Prod224_0001_02385625_20261031.html", body)
    raw = z.read_bytes()
    z.write_bytes(raw.replace(body, body.replace(b"VAT", b"VAX"), 1))  # same length, bad CRC
    assert ix.main([str(z)]) == 1
    assert "Prod224_0001_02385625_20261031.html" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
