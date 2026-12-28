import pytest

from deepstock.data.store import DataQualityError

from datetime import datetime, timedelta

from scripts import report_sec_periodic_coincident_minute as check


BASE = datetime.fromisoformat("2024-05-01T11:00:00+00:00")


def seconds(n):
    return BASE + timedelta(seconds=n)


def test_two_interior_points_and_open_stop():
    result = check.partition(BASE, seconds(60), seconds(11), seconds(29), seconds(1829), seconds(7200))
    assert result["remaining"] == [5340, 5371] and result["acceptance_gap_seconds"] == 18
    assert result["latest_exclusive"] == seconds(1860).isoformat()
    assert result["earliest_inclusive"] == seconds(1829).isoformat()
    for x, label in [(0, "before"), (10.999, "before"), (11, "at_8k"), (11.01, "between"), (29, "at_q"),
                     (29.1, "after"), (59.999, "after"), (60, None)]:
        hits = [k for k, a, b, left, right in result["alternatives"]
                if (a < x or (left and x == a)) and (x < b or (right and x == b))]
        assert hits == ([label] if label else [])


@pytest.mark.parametrize("index,stamp", [
    (0, BASE.replace(tzinfo=None)), (1, seconds(61)), (2, BASE), (2, seconds(29)),
    (2, seconds(30)), (3, seconds(60)), (3, seconds(29.1)), (4, seconds(1828)), (5, seconds(1860)),
])
def test_minute_precision_and_boundaries(index, stamp):
    values = [BASE, seconds(60), seconds(11), seconds(29), seconds(1829), seconds(7200)]
    values[index] = stamp
    with pytest.raises(DataQualityError):
        check.partition(*values)


def test_local_observation_must_be_checked_separately():
    old = seconds(100).isoformat()
    late = seconds(7500).isoformat()
    item = dict(observed=late, arrived=False)
    calendar = dict(cutoff=seconds(7200).isoformat(), periodic=[item]*2, annuals=[item]*2)
    readings = {k: [[k, late, "later"]] for k in ("primary", "chosen", "current", "prior")}
    row = dict(accession="0000950170-24-050880", cutoff=calendar["cutoff"], additional=[], **readings)
    assert check.receipts(row, calendar)["annuals"] == [late, late]
    with pytest.raises(DataQualityError):
        check.receipts(dict(row, chosen=[["unchanged", old, "later"]]), calendar)
    with pytest.raises(DataQualityError):
        check.receipts(row, dict(calendar, annuals=[dict(item, arrived=True), item]))
