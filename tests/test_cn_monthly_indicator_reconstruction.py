import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_indicator_reconstruction import (
    GUARDS, counts, link_register, observe, pin,
)


def fixture(day="20140424"):
    code = "002563.SZ"
    bar = dict(ts_code=code, trade_date=day, vol=0.35, close=1.)
    basic = dict(ts_code=code, trade_date=day, total_share=67000., float_share=67000.,
                 total_mv=67000., circ_mv=67000., turnover_rate=.0001)
    return bar, basic, (35, 1), (35, 50), [dict(cutoff="20140430", age=4, source="test")], {}, None


def test_signed_half_up_and_six_decimal_tie():
    row = observe(*fixture())
    assert row["daily"] and row["support"] == {"first": "edge", "wide": "in", "second": "in"}
    assert row["before"]["circ_mv"] != row["proposed"]["circ_mv"]
    assert row["before"]["turnover_rate"] == row["proposed"]["turnover_rate"]
    assert counts([row])["restriction"]["ties"] == 1
    assert GUARDS["holdout_locked"] and not GUARDS["orders_authorized"]


@pytest.mark.parametrize("other", [(35, 51), (35, 49), (35, 101), (36, 50)])
def test_tie_needs_exact_corroboration(other):
    args = list(fixture())
    args[3] = other
    with pytest.raises(DataQualityError):
        observe(*args)


def test_source_day_blocked_but_later_evidence_possible():
    args = list(fixture(day="20140416"))
    row = observe(*args)
    assert not row["daily"] and not row["direct"] and counts([row])["restriction"]["later"] == 1
    args[4][0].update(age=0, cutoff="20140416")
    with pytest.raises(DataQualityError):
        observe(*args)


def test_direct_comparison_requires_original_fields():
    args = list(fixture(day="20140430"))
    args[4][0].update(age=0)
    args[-1] = dict(inputs=pin([(35, 1), (35, 50), 670000000, 670000000, 100, 670000000, 670000000]),
                    source="test", filing="63850640", issue="restriction", published="20140416")
    assert observe(*args)["direct"]
    args[-1]["source"] = "revised"
    with pytest.raises(DataQualityError):
        observe(*args)


def test_distinct_dates_retain_all_clocks():
    a, b = "20140424", "20140425"
    code = "002563.SZ"
    event = dict(day=a, age=1, historical=code, original="restriction")
    item = dict(issuer=code, historical=code, cutoff=b, days=[event])
    another = dict(issuer="002564.SZ", cutoff=b, days=[dict(day=b, age=0, secondary="later")])
    result, rest = link_register([item, another], [a, b])
    assert result[code, a] == [dict(cutoff=b, age=1, source=pin(item))]
    assert rest == [["002564.SZ", b]]
    with pytest.raises(DataQualityError):
        link_register([item, item], [a, b])
    for change in [dict(age=0), dict(historical="123456.SZ"), dict(original="exercise"), dict(original="other")]:
        with pytest.raises(DataQualityError):
            link_register([dict(item, days=[dict(event, **change)])], [a, b])
