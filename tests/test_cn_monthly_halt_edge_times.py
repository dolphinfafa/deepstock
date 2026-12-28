import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_halt_edge_times as review


def notice(**fields):
    v = dict(periods=[], signed=False, headline=[], body=[], hour_mentions=0, conflict=False)
    v.update(fields)
    return dict(notice=v, issuer=None, news="opening_hour")


@pytest.mark.parametrize("args,kind", [({"headline": [1]}, "headline"), ({"hour_mentions": 1}, "duration"),
                                       ({}, "incomplete")])
def test_no_automatic_anchor(args, kind):
    assert review.choose(("abc", "20120131"), notice(**args), {}) == (kind, [])


def test_public_reference_requires_bound_url():
    k = next(iter(review.REVIEW))
    with pytest.raises(DataQualityError):
        review.choose(k, notice(), {"public_source": "elsewhere"})
    role, periods = review.choose(k, notice(), {"public_source": review.REVIEW[k]})
    assert role == "public_review" and periods[0]["end"] == 37800


def test_preserve_conflict():
    assert review.choose(next(iter(review.DISAGREE)), None, None) == ("conflict", [])
    with pytest.raises(DataQualityError):
        review.choose(next(iter(review.DISAGREE)), notice(body=[1]), None)


def test_precision_and_gap():
    periods = [dict(start=34574, end=36000, start_seconds=True, end_seconds=False),
               dict(start=36120, end=37800, start_seconds=False, end_seconds=False)]
    row = review.clock(periods, {"positive": hex(2**7+2**31+2**34)}, 577)
    assert row["interior"][0]["end_free"] == 14 and row["interior"][0]["kind"] == "split"
    assert row["robust"] and row["gaps"][0]["positive"] == [36060]


def test_missing_and_wrong_first():
    assert review.clock([], {}, None)["positive"] == 0 and review.clock([], None, None) is None
    with pytest.raises(DataQualityError):
        review.clock([], {}, 570)


def test_duplicate_daily_mask():
    with pytest.raises(DataQualityError):
        review.observations({"records": [dict(symbol="a", observations=[{"day": "b"}]*2)]})
