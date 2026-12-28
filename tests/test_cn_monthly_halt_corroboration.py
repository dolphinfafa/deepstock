import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_monthly_halt_corroboration import ISSUE, compare, resolution, rounded, selected


def span(a, b, signed=1):
    return dict(start=a, end=b, start_seconds=True, end_seconds=False, signed=signed)


def test_signed_accuracy_and_printed_precision_are_separate():
    intervals = [span(34204, 37860), span(37950, 53820, 0)]
    row = dict(symbol="000622.SZ", day="20130208", raw=[[34200, 37860], [37920, 53820]], calendar=[])
    source = dict(periods=intervals, conflict=False, signed=False, date_only=0)
    result = compare(row, source)
    assert result["status"] == "printed_minutes" and result["signed_intervals"] == 1
    assert result["nonzero_starts"] == 2 and not result["signed"]
    with pytest.raises(DataQualityError):
        compare(row, dict(source, signed=True))
    with pytest.raises(DataQualityError):
        rounded([dict(intervals[0], start_seconds=False)])


def test_complete_third_start_checked_against_retained_copy():
    evidence = [span(34204, 37860), span(37910, 46920), span(47622, 53820)]
    source = dict(periods=evidence, conflict=False, signed=True, date_only=0)
    raw = [[34200, 37860], [37860, 46920], [49320, 53820]]
    exact = [[v["start"], v["end"]] for v in evidence]
    row = dict(symbol=ISSUE[0], day=ISSUE[1], raw=raw, calendar=rounded(evidence),
               supplemental=dict(exact_starts=exact))
    assert compare(row, source)["status"] == "calendar_only"
    with pytest.raises(DataQualityError):
        compare(row, dict(source, periods=evidence[:2]))
    with pytest.raises(DataQualityError):
        compare(row, dict(source, conflict=True))


def test_open_end_does_not_acquire_a_same_day_end():
    days = ["20180828", "20180829"]
    key = "000979.SZ", days[0]
    prior = dict(recorded="10:37-")
    r = dict(raw=[], group="open_end", agreement="no_identity")

    def read(day, api):
        assert api == "suspend_d"
        return [dict(ts_code=key[0], trade_date=day, suspend_type="S", suspend_timing="10:37-")] if day == days[0] else []

    result = resolution(key, prior, r, days, read)
    assert result["assigned_end"] is None and result["return_day"] == days[-1]
    assert not result["historical_delivery_verified"]
    with pytest.raises(DataQualityError):
        resolution(key, prior, r, days[:1], read)


@pytest.mark.parametrize("group", ["multiple", "blank_pair", "open_end"])
def test_take_all_special_rows_and_only_conflicting_controls(group):
    assert selected(dict(group=group, difference=None))
    assert not selected(dict(group="single", difference=None))
    assert selected(dict(group="single", difference=dict(category="midday")))
