import pytest

from vatfind.stats import wilson


def test_known_values():
    lo, hi = wilson(1, 8)
    assert round(lo, 3) == 0.022 and round(hi, 3) == 0.471
    lo, hi = wilson(7, 30)
    assert round(lo, 3) == 0.118 and round(hi, 3) == 0.409


def test_edges_stay_in_unit_interval():
    assert wilson(0, 10)[0] == 0.0
    assert wilson(10, 10)[1] == 1.0
    lo, _hi = wilson(10, 10)
    assert 0.72 < lo < 0.73


def test_contains_point_estimate():
    for k in range(31):
        lo, hi = wilson(k, 30)
        assert lo <= k / 30 <= hi


@pytest.mark.parametrize("k,n", [(1, 0), (-1, 5), (6, 5)])
def test_invalid(k, n):
    with pytest.raises(ValueError):
        wilson(k, n)


def test_contains_point_estimate_for_all_small_n():
    for n in range(1, 301):
        for k in range(n + 1):
            lo, hi = wilson(k, n)
            assert 0.0 <= lo <= k / n <= hi <= 1.0


def test_exact_edges():
    assert wilson(6, 6)[1] == 1.0
    assert wilson(0, 11)[0] == 0.0


def test_rate_rejects_k_without_n():
    from vatfind.stats import rate
    with pytest.raises(ValueError):
        rate(5, 0)
    assert rate(0, 0)["pct"] is None
