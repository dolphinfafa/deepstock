"""Period uniqueness, heading removal and phrase overlap are independent tests."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import us_h2_amendment_primaries as pair


def test_distinct_earlier_candidate_and_ambiguous_claim():
    a = dict(origin=True, item=True, source="first", tests=dict(period=False))
    b = dict(origin=False, item=True, source="earlier", tests=dict(period=True))
    assert pair.selection([a, b]) == {"origin": "first", "period": "earlier"}
    with pytest.raises(DataQualityError):
        pair.selection([a, b, dict(b, source="third")])


def test_no_common_item_heading_or_generic_sequence():
    body, removed = pair.tokens(" ".join(pair.TITLE)+" Growth.")
    assert body == ["growth"] and removed
    assert not pair.windows(["the", "ceo", "2024"] * 5)
    assert pair.windows("the green blue red team held a meeting on monday with the staff".split())


def test_dates_and_repeated_words_are_kept_separate():
    old = "The CEO advised both committees that arrangements to conclude the office transition began on May 5, 2024."
    new = old+" The new agreement was signed on May 6, 2024."
    found = pair.compare(old, new, "2024-05-06", "2024-05-07")
    assert found["common_dates"] == found["nonfiling_dates"] == 1
    assert found["longest"] >= 12 and found["repeated"] and not found["exact"]
    assert found["roles"]["ceo"]["mentioned"] == [True, True]
    assert "committees" not in str(found)
    with pytest.raises(DataQualityError):
        pair.compare("", old, "2024-05-06", "2024-05-07")
