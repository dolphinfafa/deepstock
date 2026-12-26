"""Preserve exact sub-fen, missing and conflicting values from the same row on its own clock."""
from copy import deepcopy
from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_prior_balances as study
from scripts.report_cn_correction_evidence import amount


def row(*, parent=12, net=17, minority=5, flag="1", kind="4", **kw):
    values = dict(ts_code="000001.SZ", end_date="20180331", ann_date="20190420", f_ann_date="20190423",
                  update_flag=flag, report_type=kind, n_income_attr_p=parent, n_income=net, minority_gain=minority,
                  total_profit=48, revenue=91, basic_eps=Decimal("0.0031"), _offset=1)
    return dict(values, **kw)


def test_fen_and_eps_have_different_precision_and_null_is_distinct_from_zero():
    assert study.token(None) == "-"
    assert study.token(Decimal("1.200")) == amount(120)
    assert study.token(Decimal("-1.23000000000000000000000000000001")) == "!"
    assert study.token(Decimal("-0.005")) == "!"
    assert study.residual(row(net=12, minority=None)) == "missing"
    assert study.residual(row(net=12, minority=0)) == "zero"
    assert study.residual(row(net=Decimal("17.001"))) == "precision"
    assert study.residual(row(net=Decimal("16.99"))) == "negative"
    assert study.variant([row()], "basic_eps") == "single"


def test_same_parent_and_changed_other_fields_or_opposite_missing_rows_must_survive():
    a, b = row(), row(revenue=92, basic_eps=None, flag="0")
    assert study.sibling([a, b]) == "revenue+basic_eps"
    assert study.difference([a], [b, a], "basic_eps") == "partial"
    assert study.difference([a], [b, a], "revenue") == "overlap"
    assert study.difference([a], [b], "revenue") == "changed"
    assert study.difference([b], [a], "basic_eps") == "missing_prior"
    assert study.difference([a], [b], "basic_eps") == "missing_later"
    assert study.difference([b], [b], "basic_eps") == "both_null"
    assert study.difference([a, b], [b, a], "revenue") == "equal_sets"
    assert study.difference([a, b], [row(revenue=110)], "revenue") == "disjoint"
    assert study.outcome([row(minority=None), row(net=None)]) == "missing"


def test_a_zero_residual_alone_does_not_identify_a_distribution():
    a, b = row(flag="0", parent=10), row()
    assert study.split([a, b]) == study.split([b, a]) == "zero_1"
    assert study.split([dict(a, update_flag="1"), dict(b, update_flag="0")]) == "zero_0"
    assert study.split([dict(a, n_income=15), b]) == "different_components"
    assert study.split([dict(a, n_income_attr_p=12), b]) == "same_parent"
    assert study.split([dict(a, minority_gain=None), b]) == "incomplete"
    assert study.split([a, row(parent=11)]) == "neither"
    with pytest.raises(DataQualityError):
        study.split([a, a])


@pytest.mark.parametrize("stamp,state", [(None, "missing"), ("20210104", "late"), ("20180105", "outside"),
                                          ("20191231", "dated")])
def test_no_nominal_date_fallback(stamp, state):
    assert study.classify_date(row(f_ann_date=stamp)) == state


def source():
    record = dict(item=["000001.SZ", "20180331", "20180420", amount(1200), "20190423", "?", "20190430",
                        "interim", "20190331", "20190423", "original"],
                  attributes=dict(state="includes_prior"),
                  marks=[["0", "20190420", amount(1000)], ["1", "20190420", amount(1200)]])
    index = {}
    for role, period, stamp, kind in (("prior", "20180331", "20180420", "5"),
                                      ("current", "20190331", "20190423", "1"),
                                      ("intervening", "20181231", "20190425", "1"),
                                      ("comparison", "20180331", "20190423", "4")):
        items = [row(end_date=period, f_ann_date=stamp, kind=kind)]
        if kind == "4":
            items.append(row(parent=10, flag="0", _offset=2))
        record[role] = [[stamp, [[kind, study.token(r[study.PARENT])] for r in items]]]
        index["000001.SZ", period, stamp, kind] = items
    return index, record


def test_role_dates_and_side_by_side_candidates_survive_multiple_months():
    index, original = source()
    a = study.analyze(index, original)
    assert a["change"]["n_income_attr_p"] == "overlap" and a["split"] == "zero_1"
    assert a["by_flag"]["0"]["n_income_attr_p"] == "changed"
    assert a["by_flag"]["1"]["n_income_attr_p"] == "same"
    assert a["flags"] == {"1": "zero", "0": "positive"} and not a["net"]
    other = deepcopy(original)
    other["item"][6] = "20190531"
    b = study.analyze(index, other)
    totals = study.summary([a, b])
    assert totals["pairs"]["all"]["pairs"] == 1 and totals["months"]["uses"] == 2
    b["offsets"]["prior"][0][2] = 7
    with pytest.raises(DataQualityError):
        study.same_pairs([a, b])


@pytest.mark.parametrize("change", ["cutoff", "nominal", "version", "extra", "missing", "late", "issuer"])
def test_no_unmatched_data_can_satisfy_an_original_role(change):
    index, original = source()
    terms = index["000001.SZ", "20180331", "20190423", "4"]
    if change == "cutoff":
        original["item"][6] = "20190423"
    elif change == "nominal":
        terms[0]["ann_date"] = "20190422"
    elif change == "version":
        terms[0]["update_flag"] = "0"
    elif change == "extra":
        terms.append(dict(terms[1]))
    elif change == "missing":
        terms.pop()
    elif change == "late":
        terms[0]["f_ann_date"] = "20190531"
    else:
        terms[0]["ts_code"] = "000002.SZ"
    with pytest.raises(DataQualityError):
        study.analyze(index, original)
