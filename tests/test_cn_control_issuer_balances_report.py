"""Require prior knowledge of a precise daily class for the exact match test."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_control_issuer_balances import CLASSES, eligible, identify, point, reference, summaries


def test_unknown_is_distinct_from_a_miss():
    n = "63868852"
    samples = {"limited": {30}, "open": {70, 80}, "issued": {100}}
    claims = {s: {k: reference(n, s, k, v) for k, v in dict(limited=30, open=75, issued=105).items()}
              for s in ("opening", "closing")}
    matched = identify({n: dict(number=n, claims=claims)}, samples)
    assert matched == {(n, s, "limited"): 30 for s in claims}
    row = point("20140101", dict(open=70, limited=30, issued=100), matched, (1, 2), (1, 3),
                (n, "opening"), dict(day="20140102"))
    assert row == dict(exact=["limited"], timing="published_later")
    del claims["closing"][CLASSES[0]]
    with pytest.raises(DataQualityError):
        identify({n: dict(number=n, claims=claims)}, samples)


@pytest.mark.parametrize("day,timing", [("20140418", "published_later"), ("20140419", "same_day"),
                                         ("20140420", "published_before")])
def test_publication_boundaries(day, timing):
    assert eligible(dict(day="20140419"), day) == timing


def test_multiple_observations_and_gaps():
    item = dict(timing="same_day", exact=list(CLASSES), rates=dict(first="edge", wide="in", second="out"))
    summary = summaries([dict(observations=dict(a=item)), dict(day="absent")], "a")
    assert summary["first_same_day"] == summary["first_edge"] == summary["complete"] == 1
    assert not summary.get("second")
