import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_advanced_age as age


def test_fiscal_period_is_independent_of_publication_order():
    result = age.ages("20200529", ("20191231", "20200515"), ("20200331", "20200430"))
    assert result == dict(quarters=1, old_age=150, new_age=59, age_saved=91,
                          old_release_age=14, new_release_age=29, order="earlier")
    assert age.ages("20200529", ("20190930", "20200430"), ("20200331", "20200430"))["order"] == "same"
    assert age.ages("20200529", ("20190630", "20190805"), ("20200331", "20200430"))["quarters"] == 3


@pytest.mark.parametrize("latest", [
    ("20191231", "20200430"), ("20200229", "20200430"), ("20200331", "20200529"), ("20200331", "20200331"),
])
def test_no_stale_or_future_substitution(latest):
    with pytest.raises(DataQualityError):
        age.ages("20200529", ("20191231", "20200515"), latest)


@pytest.mark.parametrize("a,b,expected", [(2, -1, "opposite"), (-1, 20, "opposite"), (0, 3, "zero"),
                                           (0, 0, "equal"), (2, 1, "same_sign"), (-2, None, "new_gap"),
                                           (None, 0, "addition")])
def test_effect_has_an_explicit_denominator(a, b, expected):
    assert age.crossing(a, b) == expected


def test_missing_both_and_nonliteral_values_are_rejected():
    for a, b in [(None, None), (3.1, 5), (False, -10)]:
        with pytest.raises(DataQualityError):
            age.crossing(a, b)


def test_empty_and_even_samples_do_not_fabricate_a_median_day():
    with pytest.raises(DataQualityError):
        age.distribution([])
    assert age.distribution([55, 60, 2, 90]) == [2, 55, 60, 90]
    assert age.distribution([5]) == [5, 5, 5, 5]


def test_invalid_terminal_changes_do_not_modify_the_dated_effect():
    old, new = ("20181231", "20190417"), ("20191231", "20200401")
    cut = "20200430"
    issuer = "000001.SZ"
    values = {age.amount(k): k for k in (100, -200)}
    def row(dates, v):
        return [["current", *dates, age.amount(v)]]
    a, b = row(old, 100), row(new, -200)
    entry = [issuer, {"1": a, "joined": b}, {"1": a[0][-1], "joined": b[0][-1]}, None]
    ident = age.pin(entry)
    data = [issuer, cut, "advanced_period", ident, "all_sole", {"current": [*b[0][1:], "sole", ["ref"]]}]
    effects = []
    for terminal in (-200, 100):
        checks = {(issuer, cut, "1"): (old, 100, 100), (issuer, cut, "joined"): (new, -200, terminal)}
        dated, invalid = age.compare(data, {ident: entry}, values, checks)
        assert not checks and dated["difference"] == "opposite"
        effects.append((dated, invalid))
    assert effects[0][0] == effects[1][0]
    assert [r[1] for r in effects] == ["equal", "opposite"]
