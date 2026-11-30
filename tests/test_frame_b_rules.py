import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from frame_b_rules import SECTOR_PREFIXES, frame_b_reason, sic_code, stratum


def row(status="Active", acc="MICRO ENTITY", sic="46900 - Non-specialised wholesale trade"):
    return {"CompanyStatus": status, "Accounts.AccountCategory": acc, "SICCode.SicText_1": sic}


def test_eligible_row():
    assert frame_b_reason(row(), SECTOR_PREFIXES) is None


def test_rules_in_order():
    assert frame_b_reason(row(status="Liquidation", acc="DORMANT")) == "r1_not_active"
    assert frame_b_reason(row(status="Active - Proposal to Strike off")) == "r1_not_active"
    assert frame_b_reason(row(acc="DORMANT")) == "r2_dormant_accounts"
    assert frame_b_reason(row(sic="")) == "r3_no_primary_sic"
    assert frame_b_reason(row(sic="None Supplied")) == "r3_no_primary_sic"
    assert frame_b_reason(row(sic="99999 - Dormant Company")) == "r4_non_trading_sic"
    assert frame_b_reason(row(sic="74990 - Non-trading company")) == "r4_non_trading_sic"


def test_sector_filter_only_with_prefixes():
    retail = row(sic="47110 - Retail sale in non-specialised stores")
    assert frame_b_reason(retail) is None
    assert frame_b_reason(retail, SECTOR_PREFIXES) == "r5_out_of_sector"
    assert frame_b_reason(row(sic="43210 - Electrical installation"), SECTOR_PREFIXES) is None


def test_whitespace_is_stripped():
    assert frame_b_reason(row(status=" Active ", acc=" MICRO ENTITY "), SECTOR_PREFIXES) is None


def test_sic_code():
    assert sic_code(" 46900 - Non-specialised wholesale trade") == "46900"


def test_stratum():
    assert stratum("MICRO ENTITY") == "micro"
    assert stratum("TOTAL EXEMPTION FULL") == "small"
    assert stratum("GROUP") == "medium_large"
    assert stratum("NO ACCOUNTS FILED") == "no_accounts_yet"
    assert stratum("DORMANT") == "other"


def test_sector_list():
    assert "46" in SECTOR_PREFIXES and "47" not in SECTOR_PREFIXES
    assert "41" not in SECTOR_PREFIXES and "43" in SECTOR_PREFIXES
