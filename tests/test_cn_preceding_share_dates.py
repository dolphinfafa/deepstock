"""Keep missing dates and public notices separate in share transition comparisons."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_preceding_share_releases import claims
from scripts.report_cn_preceding_share_dates import fields, legs, raw_row, state_counts, transitions


def dataset():
    n = "62121114"
    rows = [["20130208", 20, 100, "valid"], ["20130218", 70, 100, "valid"]]
    packet = claims(n, ([fields(row) for row in rows], 50))
    return n, rows, packet


def test_release_delta_agrees_and_does_not_depend_on_the_announced_day():
    n, rows, packet = dataset()
    record, = legs(rows, n, packet)
    assert record["quantity"] == ["limited-", "open+"]
    assert len(record["after"]) == len(record["before"]) == 3
    assert state_counts(rows, n, "after", packet)["first"] == "20130218"


def test_unknown_change_day_never_bridges_absent_row():
    n, rows, packet = dataset()
    rows.insert(1, raw_row("20130209", "code", None))
    assert not legs(rows, n, packet) and transitions(rows)[0]["gap"] == 1
    assert state_counts(rows, n, "before", packet)["complete"] == 1


def test_partial_or_crossed_shares_do_not_count():
    row = dict(trade_date="20130218", ts_code="code", float_share="100.1", total_share="99")
    assert raw_row("20130218", "code", row)[-1] == "invalid"
    with pytest.raises(DataQualityError):
        raw_row("20130218", "other", row)
    with pytest.raises(DataQualityError):
        fields(["d", 4, 3, "valid"])
