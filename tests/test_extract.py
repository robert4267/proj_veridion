import pytest

from vatfind.extract import VAT_RE, html_to_text, vat_candidates
from vatfind.vatnum import is_plausible, normalise


def found(text):
    return [normalise(m.group(1)) for m in vat_candidates(text)]


@pytest.mark.parametrize("text,vrn", [
    ("VAT Reg. No GB 372 4477 80 x", "372447780"),
    ("VAT No: GB 169 285 327.", "169285327"),
    ("Registered in England. GB-255-222-916", "255222916"),
    ("VAT: 311-0698-35", "311069835"),
    ("Vat Reg No 311 0698 35", "311069835"),
    ("VAT/EORI GB551510280", "551510280"),
    ("VAT number GB332459015 | Company 12224720", "332459015"),
])
def test_formats(text, vrn):
    assert vrn in found(text)
    assert is_plausible(vrn)


@pytest.mark.parametrize("text", [
    "politika privatnosti 123456789",
    "Company number 12224720",
    "Call 0800 123 4567",
    "VAT 1234567890123",
])
def test_no_false_candidates(text):
    assert found(text) == []


def test_same_number_reported_once():
    assert found("VAT No: GB 169 285 327") == ["169285327"]


@pytest.mark.parametrize("text,expected", [
    ("VAT Reg. No GB 372 4477 80 x", "GB 372 4477 80"),
    ("VAT No: GB 123 456 789.", "GB 123 456 789"),
    ("VAT: 123-4567-89", "123-4567-89"),
    ("VAT/EORI GB551510280", "GB551510280"),
    ("politika privatnosti 123456789", None),
    ("vat number 123456789", "123456789"),  # any case
    ("VAT 1234567890123", None),
])
def test_vat_re_captures_the_number_as_written(text, expected):
    m = VAT_RE.search(text)
    assert (m.group(1) if m else None) == expected


def test_html_to_text():
    raw = "<p>VAT&amp;No</p><script>x=1</script>  <b>GB 1</b>"
    assert html_to_text(raw) == " VAT&No GB 1 "


def test_html_to_text_is_linear_on_broken_html():
    import time
    for raw in ("<script" * 20000, "<" * 100000, "<style>" * 15000):
        t = time.perf_counter()
        html_to_text(raw)
        assert time.perf_counter() - t < 1.0


def test_unclosed_script_and_stray_angle_brackets():
    assert html_to_text("VAT GB 1 <script>var x = 1;").strip() == "VAT GB 1"
    assert html_to_text("price < 5 GBP").strip() == "price < 5 GBP"
