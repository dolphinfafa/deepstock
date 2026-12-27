"""Date, scope, signs and empty cells in the two exact-day C1 lead diagnostics."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_lead_context as context
from scripts import report_cn_lead_history as history
from scripts import report_cn_lead_statements as audit


def sources():
    quarter = {
        "6": dict(sales=[5, 12], revenue=[5, 12], owner=[-12, 17], parent=[-12, 17], minority=[-2, 1],
                  net=[-14, 18], company=[-4, -6]),
        "0": dict(sales=[0, 11], revenue=[0, 5], owner=[-1, -12], net=[-1, -14]),
        "2": dict(sales=[None, 5], revenue=[None, 5], owner=[-1, -12], net=[-1, -14]),
    }
    half = dict(sales=[101, 22], revenue=[101, 22], net=[-43, 5], parent=[-34, 4], owner=[-34, 4],
                minority=[-9, 1], company=[-33, -9], sales_change=[107, 101], statement_change=[107, 101],
                minority_change=[-5, -9], owner_change=[-28, -34], audited_sales=107, audited_net=[-33, 8],
                retained=[11, -28, -17])
    return quarter, half


def support():
    q, h = sources()
    x = dict(parent=[2, -6], minority=[1, 3], net=[3, -3], quarters=[[5, 4, 2, 0], [-12, 7, 7, 1]],
             revenue=[11, 12])
    y = dict(parent=[5, 9], minority=[1, 2], net=[6, 11])
    z = dict(parent=[12, -34], minority=[None, -9], sales=[21, 101], net=[12, -43])
    return [x, deepcopy(x), y, deepcopy(y), z], dict(quarter=q, half=h)


def test_physical_pages_and_unaltered_first_amounts():
    assert len(audit.FIELDS) == 17 and len(context.PAGES) == 13
    assert len({p for p, *_ in audit.DOCUMENTS + context.SUPPORT}) == 12
    q, h = sources()
    result = audit.compact(q, h)
    assert len(result["quarter"]) == len(result["half"]) == 6
    assert result["quarter"][2:4] == [audit.amount(-12), audit.amount(-14)]
    assert result["half"][:2] == [audit.amount(-34), audit.amount(-28)]
    assert audit.cents("", missing=True) is None and audit.cents("0.0") == 0
    assert audit.cents("-1,047.21") == -104721


@pytest.mark.parametrize("bad", ["", "0", "-0.00", "1,23.01", "(2,112.00)", "10.3", "2.35%", "1.000", "1 2.00"])
def test_wrong_sign_precision_and_omitted_cell_are_not_zero(bad):
    with pytest.raises(DataQualityError):
        audit.cents(bad)


def test_order_and_an_alternate_signed_row_must_not_be_lost():
    lines = [["", "old", "new", ""], ["A", "-1.00", "-2.00", ""], ["B", "", "", ""]]
    assert audit.pair(lines, 1, "AB", wrap=1) == [-100, -200]
    with pytest.raises(DataQualityError):
        audit.headers(lines, 0, "new", "old")
    lines[2][1] = "-3.00"
    with pytest.raises(DataQualityError):
        audit.pair(lines, 1, "AB", wrap=1)


@pytest.mark.parametrize("case,name,idx,value", [
    ("6", "parent", 0, -14), ("0", "owner", 1, -14), ("2", "sales", 0, 0),
    ("2", "revenue", 1, 11), ("0", "net", 0, 1), ("half", "minority", 0, 9),
    ("half", "owner_change", 0, -34), ("half", "sales_change", 0, 101),
    ("half", "audited_net", 0, 33), ("half", "retained", 2, -18),
])
def test_drop_ambiguous_or_reversed_entries(case, name, idx, value):
    q, h = sources()
    (h if case == "half" else q[case])[name][idx] = value
    with pytest.raises(DataQualityError):
        audit.verify_sums(q, h)


@pytest.mark.parametrize("which,index,field,value", [
    (0, 0, "parent", 3), (2, 1, "net", -1), (4, 0, "minority", 0),
    (4, 1, "parent", -28), (4, 1, "net", -33), (4, 1, "minority", -5),
])
def test_preserve_the_later_comparison_even_if_an_audit_intervened(which, index, field, value):
    rows, original = support()
    flags = context.verify(rows, original)
    assert flags["latest_interim"] == "original" and flags["annual_gap"] == audit.amount(1)
    rows[which][field][index] = value
    with pytest.raises(DataQualityError):
        context.verify(rows, original)


def case(i=202):
    q, h = sources()
    values = audit.compact(q, h)
    annual = [[audit.amount(9), audit.amount(3)]] * 4 + [[audit.amount(12), audit.amount(-34)]]
    refs = history.source(i, values["quarter"], values["half"], annual)
    paths = [k[0] for k in context.SUPPORT[:2] if k[0][10:20].replace("-", "") < history.DATES_TO_REVIEW[i]]
    src, roles = {}, {}
    for k, (stamp, v) in refs.items():
        data = paths if k == "annual" else []
        version = "before" if k == "comparison" else "sole"
        token = audit.amount(77) if k == "comparison" else next(iter(v.values()))
        src[k] = ["20160331", stamp, token, version, data]
        roles[k] = dict(stamp=stamp, period="20160331", state=version, paths=data,
                        exact=dict(status=["same"] * len(history.LEVELS), before="not_seen"))
    entry = ["600145.SH", history.DATES_TO_REVIEW[i], "pair", "no_exact", src]
    row = dict(source=history.pin(entry), roles=roles, joint=["different_day"] * len(history.LEVELS), order="after")
    return entry, row, refs


@pytest.mark.parametrize("i,has_later", [(202, False), (203, True), (204, True)])
def test_annual_reference_is_visible_only_after_its_own_date(i, has_later):
    entry, row, refs = case(i)
    detail = history.compare(i, entry, row, refs)["detail"]
    assert ("later_annual" in detail["annual"]["matches"]) == has_later
    assert detail["comparison"]["matches"] == [] and len(detail) == 4
    row["order"] = "same"
    with pytest.raises(DataQualityError):
        history.compare(i, entry, row, refs)


def test_month_key_and_exact_day_are_required():
    entry, row, refs = case()
    assert len(history.DATES_TO_REVIEW) == 5
    with pytest.raises(DataQualityError):
        history.compare(203, entry, row, refs)
    refs["current"] = ("20160430", refs["current"][1])
    with pytest.raises(DataQualityError):
        history.compare(202, entry, row, refs)
