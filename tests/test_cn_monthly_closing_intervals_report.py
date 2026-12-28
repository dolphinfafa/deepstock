import pytest

from deepstock.data.store import DataQualityError


from scripts import report_cn_monthly_closing_intervals as report


def case(pairs, labels=(896, 897, 900)):
    dates = dict(day="20201023", symbol="601801.SH")
    bounds = dict(dates, bounds=[[20, 24], [20, 25]])
    item = dict(dates, limits=report.pin(bounds), source="match", comparisons=pairs)
    checks = [dict(time=k, match=None if k < 900 else "total", both=None if k < 900 else False)
              for k in report.LABELS]
    old = dict(dates, primary=checks, secondary=checks, side="case", uses=2, tail=labels,
               all_five=True, by_secondary=True, same_daily=True, final=True, source="match")
    return item, old, bounds


def test_skip_both_retains_single_rate_agreement():
    data = case([[-1, -1]]*2+[[1, 0]]*3+[[1, 1]])
    row = report.evaluate(*data)
    assert row["skipped"] == [[896, 897]] and row["split"] == [897, 898, 899] and not row["joint"]
    assert row["first"] is None and row["last"] is None
    out = report.counts(dict(records=[row]))
    assert out["uses"]["records"] == 2 and out["singles"]["records"] == 1


def test_duration_with_repeated_total():
    r = report.evaluate(*case([[-1, -1]]+[[0, 0]]*4+[[1, 1]]))
    assert (r["first"], r["last"], r["joint"]) == (896, 899, [896, 897, 898, 899])
    assert not r["skipped"]


@pytest.mark.parametrize("pairs", [
    [[-1, -1]]*5, [[0, 0]]*6, [[True, True]]*6, [[-1, -1]]*3+[[0, 0]]*2+[[1, 1]],
    [[1, 1]]*3+[[0, 0]]*2+[[1, 1]], [[-1, 2]]*6,
])
def test_missing_impossible_or_changed_endpoints(pairs):
    with pytest.raises(DataQualityError):
        report.evaluate(*case(pairs))


def test_different_key_or_source():
    rec, historic, bounds = case([[-1, -1]]*2+[[0, 0]]*3+[[1, 1]])
    for change in (dict(day="20200101"), dict(limits="wrong"), dict(source="wrong")):
        with pytest.raises(DataQualityError):
            report.evaluate(dict(rec, **change), historic, bounds)
