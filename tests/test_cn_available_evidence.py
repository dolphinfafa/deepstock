"""Synthetic chronology, historical identity and component coverage checks."""
import gzip
from itertools import permutations

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_available_evidence import (
    Audit, checked_row, compare, disagreement_key, observations, reconcile, scan_check,
)
from scripts.report_cn_filing_checks import amount_digest

CODE = "000001.SZ"
NAME = dict(ts_code=CODE, list_date="20080101", delist_date="")


def row(end, stamp, value, flag="1"):
    return dict(ts_code=CODE, end_date=end, ann_date="20090101", f_ann_date=stamp,
                n_income_attr_p=value, report_type="1", update_flag=flag)


def copy(day, value, state="unmarked"):
    return dict(publication=day, amount_sha256=amount_digest(value) or "", state=state)


def test_each_part_has_its_own_date_and_cutoff_is_exclusive():
    rows = [row("20121231", "20130301", 57), row("20130331", "20130429", 20),
            row("20120331", "20120427", -12), row("20121231", "20130531", 45, "0")]
    days = ["20130301", "20130329", "20130430", "20130531", "20130628"]
    observed = list(observations(NAME, rows, days))
    assert list(observations(NAME, rows, ["20120427"])) == [("20120427", "not_yet_available", {})]
    assert observed[0] == ("20130301", "incomplete", {})
    assert observed[1][2] == {"current": ("20121231", "20130301", 57)}
    assert observed[2][2] == observed[3][2] == {
        "current": ("20130331", "20130429", 20),
        "prior_period": ("20120331", "20120427", -12),
        "prior_annual": ("20121231", "20130301", 57),
    }
    assert observed[-1][2] == dict(observed[3][2], prior_annual=("20121231", "20130531", 45))
    for order in permutations(rows):
        assert list(observations(NAME, order, days)) == observed


def test_conflicting_prior_annual_never_inherits_the_update_flag():
    one = row("20121231", "20130301", 57)
    rows = [one, one, row("20121231", "20130301", 56, "0"), row("20130331", "20130429", 20),
            row("20120331", "20120427", -12), row("20121231", "20130601", None),
            row("20121231", "20130810", 45)]
    days = ["20130430", "20130628", "20130830"]
    results = list(observations(NAME, rows, days))
    assert results[:2] == [(days[0], "conflicting_input", {}), (days[1], "incomplete", {})]
    assert results[-1][1] == "available"
    assert list(observations(NAME, rows[::-1], days)) == results
    assert list(observations(NAME, [one, one], days))[0][1] == "available"
    assert list(observations(NAME, rows[3:5], days))[0][1] == "incomplete"


def test_issuer_boundary_and_changed_clock():
    name = dict(NAME, list_date="20130429", delist_date="20130628")
    days = ["20130329", "20130430", "20130531", "20130628"]
    bad = row("20120831", "20130301", 57)
    assert list(observations(name, [bad], days)) == [(day, "invalid_history", {}) for day in days[1:3]]
    with pytest.raises(DataQualityError):
        list(observations(NAME, [dict(bad, ts_code="000002.SZ")], days))
    with pytest.raises(DataQualityError):
        list(observations(NAME, [], ["20210129"]))
    with pytest.raises(DataQualityError):
        list(observations(NAME, [], days[::-1]))
    with pytest.raises(DataQualityError):
        reconcile({}, {"value": 1})


def test_public_day_ties_precision_and_warning_are_separate():
    cutoff = "20130531"

    def assess(rows):
        return compare(rows, cutoff, "20130415", 51.99)

    a = copy("20130403", 51.99, "previous")
    b = copy("20130415", 52, "updated")
    c = copy("20130430", 52)
    d = copy(cutoff, 51.99)
    assert assess([]) == ("unreviewed", None, False)
    assert assess([d]) == ("not_earlier", None, False)
    assert assess([d, a]) == ("same", "earlier", True)
    assert assess([a, b, d]) == ("different", "same_day", False)
    assert assess([d, a, c, b]) == ("different", "later", False)
    assert assess([a, a.copy()]) == ("tie", None, True)
    assert assess([c, copy(c["publication"], 52.01)]) == ("tie", None, False)
    assert assess([a, copy("20130427", None)]) == ("precision", None, False)
    with pytest.raises(DataQualityError):
        compare([a], cutoff, cutoff, 52)


def test_component_reuse_and_unreviewed_periods_are_distinct():
    terms = {("A", "20120331"): [copy("20120412", 52.00)],
             ("A", "20121231"): [copy("20130412", 74.00)],
             ("B", "20121231"): [copy("20130420", 3.00, "cancelled")]}
    key = ("A", "20120331", "20130420", amount_digest(52), amount_digest(51.99))
    audit = Audit(terms, {key: "reviewed"})
    parts = {"current": ("20130331", "20130422", 20),
             "prior_period": ("20120331", "20130420", 51.99),
             "prior_annual": ("20121231", "20130412", 74)}
    for day in ["20130430", "20130531"]:
        audit.include("A", day, parts)
    audit.include("B", "20130430", {"current": ("20121231", "20130420", 3)})
    audit.include("C", "20130430", {"current": ("20121231", "20130420", 5)})
    result = audit.counts()
    assert result["issuers"]["any_difference"] == result["periods"]["different"] == 1
    assert result["months"]["any_key"] == 3 and result["months"]["any_difference"] == 2
    assert result["months"]["any_match"] == 3 and result["months"]["complete_agreement"] == 1
    assert result["months"]["complete_agreement_without_warning"] == 0
    assert result["component_uses"] == {"same": 3, "unreviewed": 3, "different": 2}
    assert result["follow_up"]["reviewed"] == {"occurrences": 2, "months": 2, "issuers": 1, "periods": 1,
                                                "pairs": 1}


def test_correction_needs_the_exact_date_period_and_both_amounts():
    rows = [copy("20130327", -15), copy("20130414", -12)]
    key = (CODE, "20121231", "20130411", amount_digest(-15), amount_digest(14))
    examples = [(rows, "20130411", 14), (rows[:1], "20130412", 14), (rows[:1], "20130411", -14)]
    for register, date, value in examples:
        audit = Audit({(CODE, "20121231"): register}, {key: "reviewed"})
        audit.include(CODE, "20130430", {"current": ("20121231", date, value)})
        assert set(audit.counts()["follow_up"]) == {"unresolved"}
    with pytest.raises(DataQualityError):
        disagreement_key(CODE, "20121231", "20130430", [*rows, rows[1]], "20130415", 15)


def test_adjustment_rows_are_bound_to_subject_period_order_and_sign():
    header = "2014 \u5143 \u8c03\u6574\u524d \u8c03\u6574\u540e"
    subject = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
    old, new = amount_digest(7234), amount_digest(5234)

    def check(row="7234.00 -2000.00 5234.00", title=header, label=subject, year="20141231"):
        page = title + "\n" * 28 + label + " " + row
        return checked_row(5, ["", page], year, old, new)

    assert check() == "adjustment_equation"
    for changes in [dict(row="7234.00 2000.00 5234.00"), dict(row="7234.00 5234.00 -2000.00"),
                    dict(label="Revenue"), dict(title="2014"), dict(year="20151231")]:
        with pytest.raises(DataQualityError):
            check(**changes)
    other = subject + " 7234.00 5234.00 -2000.00"
    assert checked_row(12, [""] * 3 + [header, "\n" * 24 + other],
                       "20141231", old, new) == "adjustment_equation"


def test_same_period_comparison_and_later_only_are_different():
    subject = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
    prior = "\u4e0a\u5e74\u540c\u671f \u5143 \u8c03\u6574\u524d \u8c03\u6574\u540e"
    row = "\n" * 36 + subject + " 7425.00 6342.00 5840.00"
    amounts = (amount_digest(6342), amount_digest(5840))
    assert checked_row(3, ["2018", prior + row], "20170630", *amounts) == "comparative_columns"
    for period in ("20160630", "20171231"):
        with pytest.raises(DataQualityError):
            checked_row(3, ["2018", prior + row], period, *amounts)
    heading = "2017 \u5408\u5e76\u5229\u6da6\u8868 \u5143"
    pages = [""] * 6 + [heading + row]
    assert checked_row(0, pages, "20171231", amounts[0], amount_digest(7425)) == "later_amount_only"
    with pytest.raises(DataQualityError):
        checked_row(0, pages, "20171231", *amounts)


def test_scan_multiple_readings_do_not_upgrade_the_evidence(tmp_path):
    receipts = tmp_path / "ocr"
    receipts.mkdir()
    files = [receipts / f"columns-8-3-{r}.txt.gz" for r in (300, 400, 480)]
    body = b"7234.00\n-2000.00\n5234.00"
    for path in files:
        path.write_bytes(gzip.compress(body))
    args = tmp_path, 8, amount_digest(7234), amount_digest(5234)
    pins = []
    assert scan_check(*args, pins) == "scan_lead" and len(pins) == 3
    for change in (body + b"\n", body.replace(b"-", b""), body.replace(b"5234", b"5235")):
        files[1].write_bytes(gzip.compress(change))
        with pytest.raises(DataQualityError):
            scan_check(*args, [])
