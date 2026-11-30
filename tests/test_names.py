import pytest

from vatfind.names import normalise_name, same_entity, split_name


@pytest.mark.parametrize("a,b", [
    ("FUELCARE LTD", "FUELCARE LIMITED"),
    ("B BRAUN MEDICAL LTD", "B. BRAUN MEDICAL LIMITED"),
    ("KNOWLES ASSOCIATES TOTAL FLEET MANAGEMENT LIMITED",
     "KNOWLES ASSOCIATES-TOTAL FLEET MANAGEMENT LIMITED"),
    ("THE SPACE BETWEEN LTD", "SPACE BETWEEN LIMITED"),
    ("MAPLETHORPE AND MOONEY LTD", "MAPLETHORPE & MOONEY LTD"),
    ("ECCLESIASTICAL INSURANCE OFFICE PLC",
     "ECCLESIASTICAL INSURANCE OFFICE PUBLIC LIMITED COMPANY"),
    ("ACME P.L.C.", "ACME PLC"),
    ("ACME LIMITED T/A ACME WIDGETS", "ACME LIMITED"),  # trading as: compare the legal name
    ("ACME LTD TRADING AS ROADRUNNER", "ACME LIMITED"),
])
def test_same(a, b):
    assert same_entity(a, b) == "y"


@pytest.mark.parametrize("a,b", [
    ("ACME PRODUCTS", "ACME CORPORATION LIMITED"),  # another entity in the same group
    ("NORTH MIND LTD", "SOUTH MIND LTD"),
    ("ACME PLC", "ACME LIMITED"),  # different legal form
    ("ACME WIDGETS LLP", "ACME WIDGETS LIMITED"),
    ("", "ACME LIMITED"),
    ("LIMITED", "ACME LIMITED"),  # empty core after normalisation
    ("THE", "THE"),
])
def test_different(a, b):
    assert same_entity(a, b) == "n"


def test_missing_legal_form_goes_to_review():
    assert same_entity("JOHN SMITH", "JOHN SMITH LIMITED") == "review"


def test_split_name():
    assert split_name("A.B.C. (UK) Ltd.") == ("A B C UK", "LIMITED")
    assert split_name("Acme Public Limited Company") == ("ACME", "PLC")
    assert normalise_name("B. BRAUN MEDICAL LTD") == "B BRAUN MEDICAL LIMITED"


@pytest.mark.parametrize("a,b", [
    ("ACME LIMITED", "ACME CYFYNGEDIG"),
    ("ACME LTD", "ACME CYF"),
    ("ACME PLC", "ACME CCC"),
    ("ACME LLP", "ACME LIMITED LIABILITY PARTNERSHIP"),
    ("ACME LTD (T/A WIDGETS)", "ACME LIMITED"),
])
def test_welsh_long_and_bracketed_forms(a, b):
    assert same_entity(a, b) == "y"
