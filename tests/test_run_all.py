
from vatfind.run_all import OUT, build_summary


def test_summary_matches_committed_file():
    # Byte comparison (key order, rounding, formatting); line endings may differ on checkout.
    from vatfind.run_all import render
    committed = OUT.read_bytes().replace(b"\r\n", b"\n")
    assert render(build_summary()).encode("utf-8") == committed


# input validation
import csv
import sys
from pathlib import Path

import pytest

from vatfind import run_all
from vatfind.run_all import InputError, load_hmrc_checks, load_pilot_sheet

HEADER = ["frame", "stratum", "crn", "name", "postcode", "sic1", "site_found", "site_url",
          "how_found", "crn_on_site", "vat_on_site", "page_type", "vrn_as_shown",
          "hmrc_result", "same_entity", "minutes_spent", "notes"]
GOOD = {"frame": "A", "stratum": "small", "crn": "12224720", "name": "X LTD", "postcode": "",
        "sic1": "", "site_found": "y", "site_url": "", "how_found": "", "crn_on_site": "y",
        "vat_on_site": "n", "page_type": "", "vrn_as_shown": "", "hmrc_result": "",
        "same_entity": "", "minutes_spent": "", "notes": "searches=1 pages=2 | ok"}


def _write(path: Path, rows: list[dict], bom: bool = False) -> Path:
    with path.open("w", encoding="utf-8-sig" if bom else "utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=HEADER)
        w.writeheader()
        w.writerows(rows)
    return path


def test_bom_is_accepted(tmp_path):
    rows = load_pilot_sheet(_write(tmp_path / "p.csv", [GOOD], bom=True),
                            holdout_placeholders=False)
    assert rows[0]["frame"] == "A"


def test_case_and_whitespace_are_normalised(tmp_path):
    rows = load_pilot_sheet(_write(tmp_path / "p.csv", [{**GOOD, "site_found": " Y "}]),
                            holdout_placeholders=False)
    assert rows[0]["site_found"] == "y"


@pytest.mark.parametrize("column,value", [
    ("frame", "C"), ("stratum", "huge"), ("site_found", "yes"), ("crn_on_site", "maybe"),
    ("vat_on_site", "1"), ("hmrc_result", "ok"), ("same_entity", "x"),
    ("notes", "no counters here"),
])
def test_bad_values_name_file_row_and_value(tmp_path, column, value):
    path = _write(tmp_path / "bad.csv", [GOOD, {**GOOD, "crn": "1", column: value}])
    with pytest.raises(InputError) as e:
        load_pilot_sheet(path, holdout_placeholders=False)
    msg = str(e.value)
    assert "bad.csv" in msg and "row 3" in msg and column in msg


def test_blank_row_is_rejected(tmp_path):
    path = tmp_path / "blank.csv"
    path.write_text(",".join(HEADER) + "\n" + ",".join(GOOD.values()) + "\n"
                    + "," * (len(HEADER) - 1) + "\n", encoding="utf-8")
    with pytest.raises(InputError, match="row 3"):
        load_pilot_sheet(path, holdout_placeholders=False)


def test_duplicate_crn_is_rejected(tmp_path, monkeypatch):
    sheet = _write(tmp_path / "sheet.csv", [GOOD])
    hold = _write(tmp_path / "hold.csv", [GOOD])
    monkeypatch.setattr(run_all, "PILOT", sheet)
    monkeypatch.setattr(run_all, "HOLDOUT", hold)
    with pytest.raises(InputError, match="duplicate 12224720"):
        run_all.pilot_rows()


def test_hmrc_checks_validated(tmp_path):
    path = tmp_path / "h.csv"
    path.write_text("vrn,checked_at_utc,checker_result\n12345678,x,valid\n", encoding="utf-8")
    with pytest.raises(InputError, match="row 2"):
        load_hmrc_checks(path)


def test_main_exits_nonzero_on_bad_input(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(run_all, "PILOT", _write(tmp_path / "p.csv", [{**GOOD, "frame": "Z"}]))
    assert run_all.main([]) == 2
    assert "p.csv" in capsys.readouterr().err


def test_strata_match_frame_b_rules():
    sys.path.insert(0, str(Path(run_all.ROOT) / "scripts"))
    from frame_b_rules import STRATA
    assert set(STRATA) == set(run_all.STRATA)


# pinned Common Crawl run
def test_missing_cc_file_is_a_clear_error(tmp_path, capsys):
    assert run_all.main(["--cc-file", str(tmp_path / "nope.jsonl")]) == 2
    assert "nope.jsonl" in capsys.readouterr().err


def test_run_all_help_exits_zero(capsys):
    with pytest.raises(SystemExit) as e:
        run_all.main(["--help"])
    assert e.value.code == 0
    assert "--cc-file" in capsys.readouterr().out


# CRN zero-padding
@pytest.mark.parametrize("raw,expected", [
    ("1830283", "01830283"), ("01830283", "01830283"), (" 24869 ", "00024869"),
    ("SC389966", "SC389966"), ("sc89966", "SC089966"),
])
def test_norm_crn(raw, expected):
    assert run_all.norm_crn(raw) == expected


def test_excel_stripped_crn_still_joins(tmp_path):
    rows = load_pilot_sheet(_write(tmp_path / "p.csv", [{**GOOD, "crn": "1830283"}]),
                            holdout_placeholders=False)
    assert rows[0]["crn"] == "01830283"


def test_duplicate_detected_after_padding(tmp_path, monkeypatch):
    monkeypatch.setattr(run_all, "PILOT", _write(tmp_path / "s.csv", [{**GOOD, "crn": "7109819"}]))
    monkeypatch.setattr(run_all, "HOLDOUT", _write(tmp_path / "h.csv", [{**GOOD, "crn": "07109819"}]))
    with pytest.raises(InputError, match="duplicate 07109819"):
        run_all.pilot_rows()


# cross-column checks
VAT_ROW = {**GOOD, "vat_on_site": "y", "vrn_as_shown": "GB 332459015", "hmrc_result": "valid",
           "same_entity": "y"}


def test_consistent_vat_row_passes(tmp_path):
    assert load_pilot_sheet(_write(tmp_path / "p.csv", [VAT_ROW]), holdout_placeholders=False)


@pytest.mark.parametrize("change,reason", [
    ({"site_found": "n"}, "no site"),
    ({"site_found": "unsure"}, "site_found is not y"),
    ({"vrn_as_shown": ""}, "vrn_as_shown is empty"),
    ({"vrn_as_shown": "DE332459015"}, "is not a VRN"),
    ({"vrn_as_shown": "GB 332459016"}, "fails checksum: check transcription"),
    ({"hmrc_result": "", "same_entity": "y"}, "hmrc_result is not valid"),
    ({"crn": "ABC123"}, "not 8 digits"),
    ({"crn": "123456789"}, "not 8 digits"),
])
def test_inconsistent_rows_are_rejected(tmp_path, change, reason):
    path = _write(tmp_path / "x.csv", [{**VAT_ROW, **change}])
    with pytest.raises(InputError, match=reason):
        load_pilot_sheet(path, holdout_placeholders=False)


def test_prefixed_crn_is_fine(tmp_path):
    assert load_pilot_sheet(_write(tmp_path / "p.csv", [{**GOOD, "crn": "SC389966"}]),
                            holdout_placeholders=False)


def test_funnel_on_hand_computed_fixture():
    # A: 2 firms, one with VAT + same entity. B: one firm per stratum, only micro found.
    def row(frame, stratum, crn, vat=False):
        r = {**GOOD, "frame": frame, "stratum": stratum, "crn": crn}
        return {**r, **({k: VAT_ROW[k] for k in ("vat_on_site", "vrn_as_shown", "hmrc_result",
                                                 "same_entity")} if vat else {})}
    a = [row("A", "small", "00000001", vat=True), row("A", "small", "00000002")]
    b = [row("B", s, f"0000001{i}", vat=(s == "micro")) for i, s in enumerate(run_all.STRATA)]
    pop = {"micro": 300, "small": 100, "medium_large": 50, "no_accounts_yet": 50}
    f = run_all.funnel(a + b, pop, eligible_a=1000)
    assert f["frame_a"]["same_entity"]["k"] == 1 and f["frame_a"]["same_entity"]["n"] == 2
    assert f["frame_b"]["weighted_pct"]["same_entity"] == 60.0  # 300/500
    assert f["extrapolation_same_entity_firms"]["frame_b_point"] == 300
    assert f["extrapolation_same_entity_firms"]["frame_a_point"] == 500
    assert f["frame_a"]["crn_among_readable_sites"]["n"] == 2


def test_missing_b_stratum_is_an_error():
    rows = [{**GOOD, "_line": 2}, {**GOOD, "frame": "B", "stratum": "micro", "_line": 3}]
    with pytest.raises(InputError, match="strata"):
        run_all.funnel(rows, {"micro": 1, "small": 1}, eligible_a=10)


# malformed JSONL
def test_non_jsonl_cc_file_is_invalid_input(tmp_path, capsys):
    bad = tmp_path / "bad.jsonl"
    bad.write_text("".join(['{"frame": "A"}', chr(10), "this is not json", chr(10)]),
                   encoding="utf-8")
    assert run_all.main(["--cc-file", str(bad)]) == 2
    err = capsys.readouterr().err
    assert "invalid input" in err and "line 2" in err


# positive agreement
def test_vrn_agreement_is_reported_on_positives_too():
    s = build_summary()["pass2_agreement"]
    # 7 of the 8 "vrn" agreements are firms where neither pass found a number.
    assert s["vrn"]["k"] == 8
    assert (s["vrn_positive_agreement"]["k"], s["vrn_positive_agreement"]["n"]) == (1, 3)


# pilot design
def _design(a=30, b=None):
    b = b or run_all.PILOT_B_PER_STRATUM
    rows = [{"frame": "A", "stratum": "small"} for _ in range(a)]
    rows += [{"frame": "B", "stratum": s} for s, k in b.items() for _ in range(k)]
    return rows


def test_real_design_passes():
    run_all.check_design(_design())


def test_wrong_frame_size_is_an_error():
    with pytest.raises(InputError, match="expected 30 rows per frame"):
        run_all.check_design(_design(a=29))


def test_wrong_b_strata_split_is_an_error():
    with pytest.raises(InputError, match="per stratum"):
        run_all.check_design(_design(b={"micro": 9, "small": 7, "medium_large": 8,
                                         "no_accounts_yet": 6}))


# rows that passed validation but inflated counts
@pytest.mark.parametrize("change,reason", [
    ({"site_found": "n", "crn_on_site": "na", "vat_on_site": "na"}, "vat_on_site is not y"),
    ({"vat_on_site": "n"}, "vat_on_site is not y"),
    ({"site_found": "unsure", "vat_on_site": "n", "hmrc_result": "", "same_entity": ""},
     "CRN on site but site_found is not y"),
])
def test_rows_that_used_to_slip_through(tmp_path, change, reason):
    path = _write(tmp_path / "x.csv", [{**VAT_ROW, **change}])
    with pytest.raises(InputError, match=reason):
        load_pilot_sheet(path, holdout_placeholders=False)


def test_ip_crn_with_r_suffix_is_accepted(tmp_path):
    assert load_pilot_sheet(_write(tmp_path / "p.csv", [{**GOOD, "crn": "IP28811R"}]),
                            holdout_placeholders=False)


def test_problem_marker_is_exact():
    row = {"site_found": "y", "crn_on_site": "n", "vat_on_site": "n", "hmrc_result": "",
           "same_entity": "", "notes": "searches=1 pages=1 | NO PROBLEM here"}
    assert not run_all.stages(row)["problem"]
    assert run_all.stages({**row, "notes": "PROBLEM: HTTP 403"})["problem"]


# the other input files
import json as _json_mod
import shutil


def _jsonl_file(path: Path, rows: list[dict]) -> Path:
    path.write_text("".join(_json_mod.dumps(r) + chr(10) for r in rows), encoding="utf-8")
    return path


P2 = {"crn": "01830283", "site_found": "y", "crn_on_site": "n", "vrn_as_shown": ""}


def test_pass2_duplicate_crn(tmp_path):
    with pytest.raises(InputError, match="duplicate CRN 01830283"):
        run_all.load_pass2(_jsonl_file(tmp_path / "p2.jsonl", [P2, {**P2, "crn": "1830283"}]))


@pytest.mark.parametrize("change", [{"site_found": "maybe"}, {"crn": 1830283},
                                    {"crn_on_site": None, "site_found": "x"}])
def test_pass2_bad_values(tmp_path, change):
    with pytest.raises(InputError, match="line 1"):
        run_all.load_pass2(_jsonl_file(tmp_path / "p2.jsonl", [{**P2, **change}]))


def test_duplicate_csv_header(tmp_path):
    p = tmp_path / "h.csv"
    p.write_text("vrn,checker_result,checker_result" + chr(10) + "332459015,valid,invalid" + chr(10),
                 encoding="utf-8")
    with pytest.raises(InputError, match="duplicate column"):
        load_hmrc_checks(p)


def test_hmrc_checks_duplicate_and_empty(tmp_path):
    p = tmp_path / "h.csv"
    nl = chr(10)
    p.write_text(f"vrn,checker_result{nl}332459015,valid{nl}332459015,invalid{nl}", encoding="utf-8")
    with pytest.raises(InputError, match="duplicate 332459015"):
        load_hmrc_checks(p)
    p.write_text(f"vrn,checker_result{nl}", encoding="utf-8")
    with pytest.raises(InputError, match="no data rows"):
        load_hmrc_checks(p)


def test_hmrc_log_must_agree_with_pilot(tmp_path, monkeypatch):
    (tmp_path / "verify").mkdir()
    nl = chr(10)
    (tmp_path / "verify" / "hmrc_checks_public.csv").write_text(
        f"vrn,checker_result{nl}332459015,invalid{nl}", encoding="utf-8")
    monkeypatch.setattr(run_all, "DATA", tmp_path)
    row = {"crn": "12224720", "hmrc_result": "valid", "vrn_as_shown": "GB 332459015"}
    with pytest.raises(InputError, match="HMRC log says invalid"):
        run_all.checksum_check([row])


CC = {"frame": "A", "crn": "12224720", "requests": 3, "bytes": 10, "captures": 2,
      "cdx_statuses": [200], "live_vrn": "332459015", "hits": []}


@pytest.mark.parametrize("rows,msg", [
    ([CC, CC], "duplicate crn"),
    ([{**CC, "frame": "b"}], "frame must be A or B"),
    ([{**CC, "requests": -1}], "requests must be"),
    ([{**CC, "cdx_statuses": []}], "cdx_statuses"),
    ([{**CC, "live_vrn": 332459015}], "live_vrn"),
    ([{**CC, "hits": [{"vrn": 1}]}], "hits"),
])
def test_cc_rows_validated(rows, msg):
    with pytest.raises(InputError, match=msg):
        run_all._check_cc_rows(Path("cc.jsonl"), rows, None)


def test_cc_rows_must_match_pilot_firms():
    with pytest.raises(InputError, match="has 1 firms; the pilot has 2"):
        run_all._check_cc_rows(Path("cc.jsonl"), [CC], {"12224720", "10999594"})


def _meta_dir(tmp_path, **b_changes):
    for name in ("frame_a.meta.json", "frame_b.meta.json"):
        shutil.copy(run_all.DATA / name, tmp_path / name)
    (tmp_path / "env").mkdir()
    shutil.copy(run_all.DATA / "env" / "ch_snapshot_profile.json", tmp_path / "env")
    b = _json_mod.loads((tmp_path / "frame_b.meta.json").read_text(encoding="utf-8"))
    b.update(b_changes)
    (tmp_path / "frame_b.meta.json").write_text(_json_mod.dumps(b), encoding="utf-8")
    return tmp_path


def test_meta_population_must_sum_to_eligible(tmp_path, monkeypatch):
    monkeypatch.setattr(run_all, "DATA", _meta_dir(tmp_path, eligible=1))
    with pytest.raises(InputError, match="sums to"):
        run_all.frames()


def test_meta_population_must_be_positive(tmp_path, monkeypatch):
    pops = {"micro": -1, "small": 1, "medium_large": 1, "no_accounts_yet": 1}
    monkeypatch.setattr(run_all, "DATA", _meta_dir(tmp_path, population_per_stratum=pops))
    with pytest.raises(InputError, match="positive integer"):
        run_all.frames()


def test_missing_bom_and_non_utf8_files(tmp_path):
    with pytest.raises(InputError, match="file not found"):
        run_all._json(tmp_path / "nope.json")
    bom = tmp_path / "bom.json"
    bom.write_text('{"a": 1}', encoding="utf-8-sig")
    assert run_all._json(bom) == {"a": 1}
    cp = tmp_path / "cp.csv"
    cp.write_bytes("crn,name\n1,CAF\xc9\n".encode("cp1252"))
    with pytest.raises(InputError, match="not UTF-8"):
        run_all._csv(cp)


# black-box pass
def test_summary_is_written_with_lf(tmp_path, monkeypatch):
    out = tmp_path / "summary.json"
    monkeypatch.setattr(run_all, "OUT", out)
    assert run_all.main([]) == 0
    assert b"\r\n" not in out.read_bytes()


def test_unwritable_output_is_a_clear_error(tmp_path, monkeypatch, capsys):
    blocker = tmp_path / "results"
    blocker.write_text("a file where the folder should be", encoding="utf-8")
    monkeypatch.setattr(run_all, "OUT", blocker / "summary.json")
    assert run_all.main([]) == 1
    assert "cannot write" in capsys.readouterr().err


def test_oversized_csv_field_is_invalid_input(tmp_path):
    p = tmp_path / "big.csv"
    p.write_text("vrn,checker_result" + chr(10) + '"' + "x" * 200_000 + '",valid' + chr(10),
                 encoding="utf-8")
    with pytest.raises(InputError, match="not a readable CSV"):
        load_hmrc_checks(p)


def test_deeply_nested_json_is_invalid_input(tmp_path):
    p = tmp_path / "deep.jsonl"
    p.write_text("[" * 100_000 + "]" * 100_000 + chr(10), encoding="utf-8")
    with pytest.raises(InputError, match="line 1"):
        run_all._jsonl(p)


def test_hmrc_log_with_a_number_nobody_found(tmp_path, monkeypatch):
    (tmp_path / "verify").mkdir()
    nl = chr(10)
    (tmp_path / "verify" / "hmrc_checks_public.csv").write_text(
        f"vrn,checker_result{nl}332459015,valid{nl}123456782,valid{nl}", encoding="utf-8")
    monkeypatch.setattr(run_all, "DATA", tmp_path)
    row = {"crn": "12224720", "hmrc_result": "valid", "vrn_as_shown": "GB 332459015"}
    with pytest.raises(InputError, match=r"not found anywhere: \['123456782'\]"):
        run_all.checksum_check([row])
    assert run_all.checksum_check([row], {"123456782"})["confirmed_vrns"] == 2


TV_ROW = {"crn": "12224720", "vrn_normalised": "332459015", "hmrc_result": "valid",
          "same_entity": "y", "_line": 2}
PILOT_ROW = {"crn": "12224720", "vat_on_site": "y", "vrn_as_shown": "GB 332459015",
             "hmrc_result": "valid", "same_entity": "y"}


def test_to_verify_must_match_the_pilot():
    run_all.check_to_verify([TV_ROW], [PILOT_ROW], set())
    with pytest.raises(InputError, match="pilot sheet has"):
        run_all.check_to_verify([{**TV_ROW, "same_entity": "n"}], [PILOT_ROW], set())
    with pytest.raises(InputError, match="pilot VAT rows"):
        run_all.check_to_verify([], [PILOT_ROW], set())
    run_all.check_to_verify([], [PILOT_ROW], {"12224720"})  # holdout rows are not listed


# black-box round 2
def test_extra_fields_beyond_header_are_rejected(tmp_path):
    p = tmp_path / "h.csv"
    nl = chr(10)
    p.write_text(f"vrn,checker_result{nl}332459015,valid,invalid{nl}", encoding="utf-8")
    with pytest.raises(InputError, match="more than the header"):
        load_hmrc_checks(p)
    p.write_text(f"vrn,checked_at_utc,checker_result{nl}332459015,x,valid{nl},,,{nl}",
                 encoding="utf-8")
    with pytest.raises(InputError, match="row 3"):
        load_hmrc_checks(p)


def test_empty_sheet_and_empty_pass2(tmp_path):
    p = tmp_path / "p.csv"
    p.write_text(",".join(HEADER) + chr(10), encoding="utf-8")
    with pytest.raises(InputError, match="no data rows"):
        load_pilot_sheet(p, holdout_placeholders=False)
    q = tmp_path / "p2.jsonl"
    q.write_text("", encoding="utf-8")
    with pytest.raises(InputError, match="no second-pass rows"):
        run_all.load_pass2(q)


def test_cc_file_folder_and_out_option(tmp_path, capsys):
    assert run_all.main(["--cc-file", str(tmp_path)]) == 2
    assert "must be a file" in capsys.readouterr().err
    out = tmp_path / "other.json"
    assert run_all.main(["--out", str(out)]) == 0
    committed = run_all.OUT.read_bytes().replace(b"\r\n", b"\n")
    assert out.read_bytes() == committed
