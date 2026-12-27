"""Inventory coverage remains pair-preserving and stops at the original disputed session."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_share_inventory import interval, selection, spans


def test_interval_ignores_revisions_on_or_after_the_session():
    def entry(day, kind="1", end="20191231"):
        return dict(f_ann_date=day, report_type=kind, end_date=end)
    rows = [entry("20200425"), entry("20201023"), entry("20201024"), entry("20200828", "5"),
            entry("20200831", end="20200930"), entry("")]
    assert interval("20201023", rows) == ("20200425", "20200425")
    assert interval("20201023", rows + [entry("20200828")]) == ("20200625", "20200828")
    with pytest.raises(DataQualityError, match="earlier"):
        interval("20201023", rows[1:])


def test_partial_issuer_intervals_exclude_only_already_held_days():
    history = [("20200225", "20200227"), ("20200226", "20200228"), ("20200301", "20200301"),
               ("20200303", "20200430"), ("20200307", "20200307"), ("20190901", "20191001")]
    assert spans("20200227", "20200304", history) == [["20200229", "20200229"], ["20200302", "20200302"]]
    assert not spans("20200225", "20200228", history)
    assert spans("20200301", "20200301", []) == [["20200301", "20200301"]]
    with pytest.raises(DataQualityError):
        spans("20200430", "20200228", history)


def test_rate_selection_keeps_controls_and_rejects_a_reused_day():
    case = dict(group="case", day="20150703", code="600001.SH", label="rate", within_rate=False)
    peer = dict(case, group="peer", code="600002.SH", within_rate=True)
    assert selection([case, peer]) == [[case, peer]]
    assert not selection([dict(case, within_rate=True), dict(peer, within_rate=False)])
    for rows in ([case, dict(peer, code="000001.SZ")], [case, peer] * 2, [case, dict(peer, label="other")]):
        with pytest.raises(DataQualityError):
            selection(rows)
    with pytest.raises(ValueError):
        selection([case])
