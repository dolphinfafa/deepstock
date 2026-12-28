import pytest

from deepstock.data.store import DataQualityError


from scripts import report_cn_monthly_minute_seconds as audit


def notice(a, b, exact=True):
    return dict(start=a, end=b, start_seconds=exact, end_seconds=exact)


def test_twenty_seconds_between_two_halts():
    result = audit.examine([notice(34200, 37801), notice(37821, 53820)], [570, 631])
    only, = result
    assert only["end_free"] == 20 and only["start_free"] == 0
    assert only["seconds_supported"] and only["prior_touches"] and only["kind"] == "split"


def test_adjoining_minute_precision_caps_inference():
    result = audit.examine([notice(34204, 37860, False), notice(37910, 46920)], [632])
    only, = result
    assert only["end_free"] == 50 and only["prior_touches"] and not only["seconds_supported"]


@pytest.mark.parametrize("a,expected,quantity", [(34200, "exact_edge", 0), (34203, "split", 3), (34259, "split", 59)])
def test_seconds_vs_literal_conflict(a, expected, quantity):
    result = audit.examine([notice(a, 37860)], [570, 571, 572, 631])
    assert len(result) == 2 and result[0]["kind"] == expected and result[0]["end_free"] == quantity
    assert result[1]["both"] and result[1]["kind"] == "deeper"


def test_no_seconds_inferred_and_no_lunch():
    r, = audit.examine([notice(34200, 36000, False)], [571])
    assert r["kind"] == "minute_only" and not r["seconds_supported"]
    assert audit.available(46770, 46830, [notice(46820, 54000)]) == 20


@pytest.mark.parametrize("periods", [
    [], [notice(34200, 36000), notice(35999, 36990)], [notice(34200, 34200)], [notice(34260, 54100)],
])
def test_invalid_periods(periods):
    with pytest.raises(DataQualityError):
        audit.examine(periods, [571])


def test_date_only_never_counted_as_observed_interval():
    r = dict(timed=False, original=[34260])
    assert audit.profile([r], "primary")["compared"] == 0
    assert audit.profile([r], "primary")["prior"] == 1
