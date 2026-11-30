import pytest

from vatfind.vatnum import check_digits, checksum_scheme, eori_from_vrn, is_plausible, normalise

# VRNs HMRC confirmed as valid in the pilot, with their checksum scheme.
CONFIRMED = {
    "804946811": "mod97", "551510280": "mod97", "169285327": "mod97",
    "705706839": "mod97", "568338992": "mod97", "676689461": "mod97",
    "332459015": "mod9755", "311069835": "mod9755", "255222916": "mod9755",
    "372447780": "mod9755",
}


@pytest.mark.parametrize("vrn,scheme", CONFIRMED.items())
def test_confirmed_vrns_pass_checksum(vrn, scheme):
    assert checksum_scheme(vrn) == scheme
    assert is_plausible(vrn)


@pytest.mark.parametrize("raw,expected", [
    ("GB 332459015", "332459015"),
    ("311 0698 35", "311069835"),
    ("GB 804 9468 11", "804946811"),
    ("GB255 2229 16", "255222916"),
    ("gb551510280", "551510280"),
    ("XI 169285327", "169285327"),
    ("GB551510280000", "551510280"),  # EORI: VRN + 000
    ("12345678", None),
    ("1234567890", None),
    ("", None),
])
def test_normalise(raw, expected):
    assert normalise(raw) == expected


def test_one_digit_change_breaks_checksum():
    assert checksum_scheme("804946812") is None


def test_rejects_malformed():
    assert checksum_scheme("80494681") is None
    assert checksum_scheme("80494681x") is None
    assert not is_plausible("000000000")


def test_non_ascii_digits_are_not_vrns():
    # str.isdigit() is True for these.
    assert checksum_scheme("12345678²") is None  # superscript two
    assert checksum_scheme("７０５７０６８３９") is None
    assert normalise("７０５７０６８３９") is None


def test_check_digits_round_trip():
    for vrn, scheme in CONFIRMED.items():
        assert check_digits(vrn[:7])[scheme] == vrn[7:]


def test_eori():
    assert eori_from_vrn("551510280") == "GB551510280000"


@pytest.mark.parametrize("raw", [
    "DE169285327", "EL169285327", "GR169285327", "PT169285327", "ES169285327",
    "RO169285327", "CHE169285327", "CHE-169.285.327 MWST", "NO169285327MVA", "FR12169285327",
])
def test_foreign_prefixes_are_rejected(raw):
    assert normalise(raw) is None


def test_uk_prefixes_still_accepted():
    assert normalise("GB169285327") == "169285327"
    assert normalise("XI169285327") == "169285327"
    assert normalise(" gb 169 2853 27 ") == "169285327"


@pytest.mark.parametrize("raw", ["+44 1234 567890", "441234567890", "+441234567"])
def test_phone_numbers_are_not_vrns(raw):
    assert normalise(raw) is None


def test_twelve_digits_need_a_prefix():
    assert normalise("GB551510280000") == "551510280"
    assert normalise("551510280000") is None


def test_all_zero_is_not_plausible_even_though_checksum_passes():
    assert checksum_scheme("000000000") == "mod97"
    assert not is_plausible("000000000")


@pytest.mark.parametrize("raw", ["123456789" + chr(0xB2), "GB 332459015 " + chr(0x661),
                                 chr(0xFF13) + "32459015"])
def test_non_ascii_digits_are_rejected_not_dropped(raw):
    assert normalise(raw) is None
