import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_opening_classes import (
    auction_range, classify_restoration, cross_reference, diagnose, issuer_status, older,
)


@pytest.mark.parametrize("day,board,expected", [
    ("20101020", "SZ", (None, 9045)),
    ("20121022", "SH", (503, 9045)),
    ("20140117", "SH", (804, 1206)),
    ("20140219", "SZ", (804, 1206)),
])
def test_auction_scope_and_rounding(day, board, expected):
    assert auction_range(day, board, 1005)[1:] == expected


@pytest.mark.parametrize("day,board,basis", [
    ("20091231", "SZ", 300), ("20130506", "SZ", 700), ("20140301", "SH", 100),
    ("20101010", "BJ", 700), ("20101010", "SZ", -1), ("20121120", "SH", True),
])
def test_no_extrapolation(day, board, basis):
    with pytest.raises(DataQualityError):
        auction_range(day, board, basis)


def test_daily_open_can_exceed_the_auction_range():
    row = dict(state="exact", issue_fen=1000, direction="above", from_issue="ordinary",
               day="20140219", subscription="20140210", symbol="002713.SZ", reference="same")
    assert diagnose(row, 1200, 1100, 900)["relation"] == "upper"
    assert diagnose(row, 1201, 1100, 900)["relation"] == "above"
    assert diagnose(dict(row, direction="below"), 800, 1100, 900)["relation"] == "lower"
    assert diagnose(dict(row, direction="below"), 799, 1100, 900)["relation"] == "below"
    for first in (900, 1100, 0):
        with pytest.raises(DataQualityError):
            diagnose(row, first, 1100, 900)


def test_issuer_only_leaves_original_evidence_missing():
    row = dict(symbol="002330.SZ", day="20100106", direction="above",
               state="missing", issue_fen=None, reference="unknown")
    doc = dict(kind="ipo", earlier=True, full=True, amount="issuer_only")
    assert diagnose(row, 1470, 1450, 1186)["relation"] is None
    out = cross_reference(row, doc, 1318, dict(pre_close=13.18), 1470, 1450, 1186)
    assert out["issuer"] == "earlier_issuer_only" and out["issuer_range"]["upper"] == 11862
    assert out["relation"] is None and row["issue_fen"] is None
    with pytest.raises(DataQualityError):
        cross_reference(row, doc, 1318, dict(pre_close=13.19), 1470, 1450, 1186)


@pytest.mark.parametrize("kind", ["separation", "merger"])
def test_special_transaction_never_uses_offer(kind):
    data = dict(kind=kind, earlier=True, full=True, amount="special")
    assert issuer_status(data, None, None) == kind
    for inputs in [(1000, None), (None, 1000), (1000, 1000)]:
        with pytest.raises(DataQualityError):
            issuer_status(data, *inputs)


def test_publication_and_cancellation_controls():
    data = dict(kind="ipo", earlier=True, full=True)
    assert issuer_status(data, None, 100) == "earlier_two_sources"
    assert issuer_status(dict(data, earlier=False), None, 100) == "same_day"
    assert issuer_status(dict(data, full=False), None, 100) == "literal_exception"
    assert issuer_status(dict(data, kind="cancelled"), None, 100) == "cancelled"


def test_first_subsequent_quote_is_not_the_restore_date():
    end, day = "20150818", "20151218"
    item = dict(kind="resumption", end=end, delay=81, symbol="000520.SZ",
                observations=dict(ending=dict(day=end, halt=True),
                                  quoted=dict(day=day, quote=True, band=True, withheld=True)))
    lookup = classify_restoration(dict(records=[item]))
    assert older((item["symbol"], end), lookup, "20150817", False)["group"] == "other_notice"
    assert len(lookup) == 1
    data = older((item["symbol"], day), lookup, day, True)
    assert data["group"] == "later_quote" and not data["earlier"] and not lookup
    with pytest.raises(DataQualityError):
        classify_restoration(dict(records=[item, item]))
    with pytest.raises(DataQualityError):
        older((item["symbol"], end), {}, day, True)
