"""Blinded excerpt parsing on synthetic rows with signed sibling columns."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_primary_excerpt_rows as rows


def test_complete_label_money_precision_and_percentages():
    row = rows.locate(["Paren", "t -1,012.32 +3.1% +202.00 -1.12%"], "Parent", "M%M%")
    assert row["tokens"] == [rows.amount(-101232), None, rows.amount(20200), None]
    assert (row["start"], row["stop"]) == (1, 2)
    for line in ("OtherParent 1.00 -3.00 13.00%", "Parent - 1.00 -3.00 13.00%",
                 "Parent 1.0 -3.00 13.00%", "Parent 1.00 -3.00 13.00", "Parent 1.00 -3.00 13.00% extra"):
        with pytest.raises(DataQualityError):
            rows.locate([line], "Parent", "MM%")
    with pytest.raises(DataQualityError):
        rows.locate(["Parent 1.00 2.00 3.00"] * 2, "Parent", "MMR")


def test_same_selected_token_does_not_override_a_sibling_conflict():
    row = rows.locate(["Owner -1.23 3.45 0.12"], "Owner", "MMR")
    a = dict(first=row, second=row, issuer="id", period="20200331", unit=1, kind="comparative",
             page=2, layout="MMR", column=1, value=rows.amount(345))
    assert rows.agreement(dict(pdfium=a, pypdf=a))["value"] == rows.amount(345)
    b = deepcopy(a)
    b["second"]["tokens"][0] = rows.amount(123)
    with pytest.raises(DataQualityError):
        rows.agreement(dict(pdfium=a, pypdf=b))
    c = dict(a, column=0)
    with pytest.raises(DataQualityError):
        rows.agreement(dict(pdfium=c, pypdf=c))


def test_mixed_header_requires_both_orders_and_current_duration():
    markers = rows.markers("60133778")
    rows.period_head("".join(markers), markers)
    with pytest.raises(DataQualityError):
        rows.period_head("".join(markers[:-1]), markers)
