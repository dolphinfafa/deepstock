"""Verify signs, column orientation and growth independently of a supplier amount."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_sign_restatements as revision


def amounts(*fields):
    runs = [(1, "A")]
    for i, field in enumerate(fields):
        runs.extend((100*(i+1) + 5*j, t) for j, t in enumerate(field))
    return dict(runs=runs, text="".join(t for _, t in runs))


def test_changing_sign_is_not_a_display_convention():
    a = revision.signed(amounts("-123.10", "2,333.20", "-8.49%"), 1)
    assert a["values"] == [-12310, 233320, -849] and a["percent"] == [2]
    revision.checked_ratio(-101, -100, -100)
    revision.checked_ratio(101, 100, 100)
    revision.checked_ratio(20001, 20000, 1)
    with pytest.raises(DataQualityError, match="growth"):
        revision.checked_ratio(-101, -100, 100)


@pytest.mark.parametrize("bad", ["00.15", "-0.00", "1.2", "+1.13", "1,23.23", "3.4.5", "1.00%%", "--1.00"])
def test_malformed_or_ambiguous_amount(bad):
    with pytest.raises(DataQualityError):
        revision.signed(amounts(bad), 1)


def test_overlapping_label_or_digits():
    a = amounts("103.11")
    a["runs"][2] = (100, "0")
    with pytest.raises(DataQualityError, match="Overlapping"):
        revision.signed(a, 1)
    with pytest.raises(DataQualityError, match="inside label"):
        revision.signed(amounts("200.10"), 2)


@pytest.mark.parametrize("period", ["20200630", "20190930"])
def test_ordered_summary_and_both_signed_percentages(monkeypatch, period):
    early = period == "20190930"
    row = (amounts("1.00", "0.90", "2.00", "-50.00%", "5.00", "-2.00", "4.00", "25.00%")
           if early else amounts("5.00", "4.00", "-2.00", "25.00"))
    row.update(page=2, y=8)
    n = 8 if early else 4
    side = dict(width=n, positions=[[100*i, 100*i+3] for i in range(1, n+1)], left=10, prefix=1, line=row,
                changed=6 if early else 1, earlier=5 if early else 2, reason="synthetic")
    monkeypatch.setattr(revision, "header", lambda *args: side)
    result = revision.extract({2: {}}, period)
    assert result["before_first"] == early
    assert result["monetary"] == [revision.amount(x) for x in (500, 400, -200)]
    side["changed"], side["earlier"] = side["earlier"], side["changed"]
    with pytest.raises(DataQualityError):
        revision.extract({2: {}}, period)
