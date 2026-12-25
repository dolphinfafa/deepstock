"""No-network checks for C1 correction diagnostics."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_correction_evidence import (
    COLUMNS, amount, compare_rows, investigate, read_checks, values, verify_columns,
)


def test_fen_tokens_keep_sign_and_reject_partial_matches():
    fields = list(values("\u22121,204,012.90 7000.02 - 1234.00 (5,302.90) 9,876.001 1234.00%"))
    assert fields == [-120401290, 700002]
    original, revised = map(amount, fields)
    assert compare_rows(["-1,204,012.90 7000.02"], original, revised)
    assert not compare_rows(["1,204,012.90 7000.02"], original, revised)
    assert not compare_rows(["-1,204,012.90\n7000.02"], original, revised)
    assert not compare_rows(["7000.02 7000.02"], revised, revised)


def test_both_table_layouts_must_reconcile_to_one_fen():
    old, new = amount(340000), amount(-105001)
    verify_columns("3,400.00 -1,050.01 -4,450.01", old, new, 2)
    verify_columns("3,400.00 -4,450.01 -1,050.01", old, new, 3)
    for line in ("3,400.00 -4,450.00 -1,050.01", "3,400.00 -1,050.01 -4,450.01",
                 "3,400.00 -4,450.01 -1,050.01 1,050.01"):
        with pytest.raises(DataQualityError):
            verify_columns(line, old, new, 3)


def test_source_inventory_and_tampering(tmp_path):
    checks = read_checks()
    assert {r["period"] for r in checks if r["period"].endswith("1231")} == {
        f"{y}1231" for y in range(2010, 2020)}
    assert {r["period"][4:] for r in checks} == {"0331", "0630", "0930", "1231"}
    copy = tmp_path / "changed.csv"
    copy.write_bytes(COLUMNS.read_bytes().replace(b".PDF", b".TXT", 1))
    with pytest.raises(DataQualityError):
        read_checks(copy)


def test_no_double_count_for_same_day_and_no_numeric_substitution():
    original = {("A", "20121231"): {"publication": "20130320", "amount_sha256": amount(450000)}}
    dated = {"A": {"20121231": {"20130320": [amount(450000)], "20140318": [amount(540000)]}}}
    days = {"A/20140318": ["title"]}
    docs = [(batch, "A/20140318", url, ["4,500.00 5,400.00"]) for batch, url in
            [("selected", "first"), ("secondary", "later")]]
    result = investigate(original, dated, days, docs, [])
    assert result["dated_periods"] == result["combined_same_line"] == 1
    assert not result["additional_same_line"] and not result["column_checks"]
    assert not result["input_changes"] and result["holdout_locked"] and not result["returns_evaluated"]
    with pytest.raises(DataQualityError):
        investigate(original, dated, {}, docs, [])
    with pytest.raises(DataQualityError):
        investigate(original, dated, days, docs, [{"source": "absent"}])
