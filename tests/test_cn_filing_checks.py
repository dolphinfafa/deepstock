"""Retrospective filing comparisons cannot populate a trading panel."""
from collections import Counter, defaultdict
import hashlib

import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, exchange_symbol
from scripts import report_cn_filing_checks as check


def test_pinned_public_filings_and_signed_fen(tmp_path, monkeypatch):
    rows = check.filing_index()
    assert len(rows) == 49 and len({r["source"] for r in rows}) == 47
    assert Counter(r["category"] for r in rows) == {
        "prior_listing": 33, "annual_sample": 12, "updated_report": 1, "comparative": 2, "context": 1}
    assert check.amount_digest(-21.04) == hashlib.sha256(b"-2104").hexdigest()
    assert check.amount_digest(21) == check.amount_digest(21.00) != check.amount_digest(-21.0)
    for value in (float("nan"), 1.005, True):
        with pytest.raises(DataQualityError):
            check.amount_digest(value)
    path = tmp_path / "changed.csv"
    path.write_bytes(check.FILINGS.read_bytes() + b"\n")
    monkeypatch.setattr(check, "FILINGS", path)
    with pytest.raises(DataQualityError, match="Unreviewed"):
        check.filing_index()


def test_comparison_keeps_date_amount_and_security_identity_distinct():
    r = {"symbol": "600087.SH", "period": "20101231", "publication": "20110304",
         "amount_sha256": check.amount_digest(100)}
    entry = {"ts_code": "601975.SH", "end_date": "20101231", "f_ann_date": "20110304",
             "report_type": "1", "n_income_attr_p": 100}
    assert check.compare(r, [entry, entry]) == "exact"
    revised = {**entry, "n_income_attr_p": -50}
    assert check.compare(r, [entry, revised]) == "ambiguous"
    assert check.compare(r, [revised]) == "same_date_other_amount"
    assert check.compare(r, [{**entry, "f_ann_date": "20120412"}]) == "same_amount_other_date"
    assert check.compare(r, [{**revised, "f_ann_date": "20120412"}]) == "other_date_and_amount"
    assert check.compare(r, [{**entry, "report_type": "2"}, {**entry, "f_ann_date": "20210104"}]) == "no_period"
    with pytest.raises(DataQualityError, match="Mixed"):
        check.compare(r, [{**entry, "ts_code": "600087.SH"}])
    assert "600087.SH" not in CODE_CHANGES and exchange_symbol("601975.SH", "20130604") == "601975.SH"
    with pytest.raises(DataQualityError, match="extend"):
        check.comparison_key("600087.SH", "20140605")
    assert check.comparison_key("000022.SZ", "20180307") == "001872.SZ"
    with pytest.raises(DataQualityError, match="Obsolete"):
        check.comparison_key("000022.SZ", "20181226")


def test_old_slots_stop_at_delisting_and_never_count_a_same_day_filing():
    old, new = "600087.SH", "601975.SH"
    names = {old: {"list_date": "19970612", "delist_date": "20140605"}, new: {"list_date": "20190108"}}
    def filing(code, stamp):
        return {"ts_code": code, "end_date": "20131231", "report_type": 1,
                "f_ann_date": stamp, "n_income_attr_p": 1}
    histories = {old: [filing(old, "20140605")], new: [filing(new, "20140430")]}
    days = ["20140430", "20140530", "20140605", "20150601", "20190108"]
    result = check.old_listing_check(old, names, histories, days)
    assert result == {"cutoffs": 2, "original": {"no_visible_record": 2},
                      "comparison": {"no_visible_record": 1, "complete_components": 1}}
    assert histories[old][0]["ts_code"] == old and histories[new][0]["ts_code"] == new
    names[new]["list_date"] = "20140605"
    with pytest.raises(DataQualityError, match="bounds"):
        check.old_listing_check(old, names, histories, days)


def test_annual_pair_can_span_two_cutoff_classes_and_counts_once():
    code = "600000.SH"
    name = {"ts_code": code, "list_date": "20100104", "delist_date": None}
    def income(p, day, nominal):
        return {"ts_code": code, "end_date": p, "report_type": 1, "ann_date": nominal,
                "f_ann_date": day, "n_income_attr_p": 12}
    data = [income("20200331", "20200408", "20200408"), income("20190331", "20190403", "20190403"),
            income("20191231", "20200831", "20200630")]
    pairs, stats = defaultdict(Counter), Counter()
    check.count_gaps(name, data, ["20200529", "20200630", "20200731", "20200831", "20200930"], pairs, stats)
    assert stats["incomplete_after_year"] == 4
    row = {"symbol": code, "category": "annual_sample", "publication": "20200630", "period": "20191231"}
    result = check.annual_sample(pairs, [row])
    assert result["unique_pairs"] == result["issuers"] == 1
    assert result["groups"]["later"]["cutoffs"] == result["groups"]["earlier_nominal"]["cutoffs"] == 2
    with pytest.raises(DataQualityError, match="sample"):
        check.annual_sample(pairs, [{**row, "period": "20181231"}])
