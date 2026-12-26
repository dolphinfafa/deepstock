"""Former listings, comparative dates and a documented adjustment with a change of sign."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_historical_disclosures as reports


def test_old_listing_cannot_cross_the_gap_or_use_later_code():
    code = "600087.SH"
    for issuer, end in [("601975.SH", "20140605"), (code, "20190108")]:
        with pytest.raises(DataQualityError):
            reports.verify_old(code, {"ts_code": issuer, "delist_date": end}, [], [], {}, 1)


def test_comparison_enters_on_its_own_date_only_after_the_day():
    events = {"20110930": {"20111025": {4}}, "20101231": {"20110304": {3}}}
    prior = ("20100930", "20111025", 2)
    assert reports.prior_observation(events, "20111025", prior)[0] == "original"
    assert reports.prior_observation(events, "20111026", None) == ("incomplete", None)
    kind, key = reports.prior_observation(events, "20111026", prior)
    assert kind == "contemporaneous_comparison" and key
    # A recovered original keeps its own stamp. A later comparison never overwrites it.
    events["20100930"] = {"20101020": {7}}
    kind, other = reports.prior_observation(events, "20111026", prior)
    assert kind == "original" and other != key
    assert reports.prior_observation(events, "20111026", None) == (kind, other)


def test_revised_amount_at_original_stamp_is_rejected():
    corrected = reports.amount(-39165848000)
    wrong = ("20110427", {corrected})
    rows = [dict(publication="20110427", amount_sha256=reports.amount(106524406953), state="unmarked"),
            dict(publication="20110721", amount_sha256=corrected, state="updated")]
    assert reports.public_check(rows, "20110427", wrong) == "too_late"
    assert reports.public_check(rows, "20110721", wrong) == "different_value"
    assert reports.public_check(rows, "20110722", wrong) == "different_date"
    assert reports.public_check(rows, "20110722", ("20110721", {corrected})) == "exact"


def test_recent_current_period_changes_the_missing_component_question():
    gaps = {"code": {"20120131": ("20100930",), "20120430": ("20100930",)}}
    base = [dict(f_ann_date="20111025", end_date="20110930", n_income_attr_p=3)]
    new = [dict(f_ann_date="20120411", end_date="20111231")]
    result = reports.check_prelisting(gaps, "code", "20100930", None, (300, 4), "20111025", base, new)
    assert result == {"observations": 2, "known_from_listing": 0, "known_from_comparison": 2, "later_current_period": 1}


def test_reject_ambiguous_page_and_wrong_reporting_column():
    target = reports.amount(-345600)
    assert reports.on_page(["base", "-3,456.00"], target) == (2, -345600)
    with pytest.raises(DataQualityError):
        reports.on_page(["-3,456.00", "-3,456.00"], target)
    header = ["\u5408\u5e76\u5229\u6da6\u8868 \u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a 1-9 1-9"]
    lines = ["\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8", "1,111.11 2,222.22 3,333.33 -4,444.44",
             "\u7684\u51c0\u5229\u6da6"]
    assert reports.prior_ytd(header, lines, 2, -444444) == (333333, -444444)
    with pytest.raises(DataQualityError):
        reports.prior_ytd(header, lines, 2, 222222)
