"""Preserve the printed scale, signs and currency columns of C1 reports."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_display_statements as audit


def test_integer_accounting_parentheses_and_unknown_dash():
    assert [audit.field(t) for t in ("0", "-", "10,825", "( 210 )", "-1,400")] == [0, None, 10825, -210, -1400]
    for invalid in ("- 3", "001", "1,12", "1.00", "4%", "(-50)", "(3"):
        with pytest.raises(DataQualityError):
            audit.field(invalid)
    assert audit.read_row(["Parent\ninterest (1,250) - 2 13"], "Parentinterest", 4) == [-1250, None, 2, 13]
    for row in ("Parent 10 7 5", "Parent 17-4", "Parent 4 9%", "Parent 2 6\nParent 1 5"):
        with pytest.raises(DataQualityError):
            audit.read_row([row], "Parent", 2)


def test_rounding_and_minority_cross_check():
    assert [audit.rounded(n, 10) for n in (14, 15, -15, -14, 0)] == [10, 20, -20, -10, 0]
    for v, step in ((10, 0), (True, 12), (1.0, 100)):
        with pytest.raises(DataQualityError):
            audit.rounded(v, step)
    audit.allocation([1, 8, -5], [4, 8, -4], [-3, None, -1])
    for net, parent, minority in ((5, 2, None), (None, 1, 3), (0, None, 0), (4, 2, -2)):
        with pytest.raises(DataQualityError):
            audit.allocation([net], [parent], [minority])


def test_verified_ytd_index_is_applied_after_testing_all_columns(monkeypatch):
    monkeypatch.setattr(audit, "headers", lambda *_: ("net", "Parent", "Minority", 2, 100000))
    rows = iter(([10, 12, -5, 0], [9, 12, -3, 0], [1, None, -2, 0]))
    monkeypatch.setattr(audit, "read_row", lambda *_: next(rows))
    report, field = audit.statement([""]*14, "63219144", "601186", "20130930")
    assert field == -300000 and report["missing"] == 1 and report["column"] == 2
    with pytest.raises(DataQualityError):
        audit.allocation([9, 12, -5, 0], [9, 10, -3, 0], [0, None, -2, 0])
