"""Test SEC-independent mainland correction triage, coordinates and strict clocks."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_correction_evidence import amount, read_checks
from scripts.report_cn_correction_layouts import (
    REVIEW, anchors, arithmetic, disclosure_clocks, header_match, inspect_lines, read_layouts,
)


def test_all_orders_require_one_signed_exact_delta():
    old, new = amount(300000), amount(-120099)

    def classify(*values):
        return arithmetic(values, list(map(amount, values)), old, new)

    assert classify(300000, -120099, -420099) == "before_after_delta"
    assert classify(-120099, 300000, -420099) == "after_before_delta"
    assert classify(300000, -420099, -120099) == "before_delta_after"
    assert classify(300000, 420099, -120099) == "not_additive"
    assert classify(300000, -420098, -120099) == "not_additive"
    assert classify(300000, -120099, -120099) == "repeated_value"
    assert classify(-420099, 300000, -120099) == "other_order"
    assert classify(300000, -120099) == "two_values"
    assert classify(300000, -420099, -120099, 456789) == "more_than_three"


def test_nearest_explicit_report_header_year_units_and_subject():
    statement = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 -1,200.99 3,000.00 -4,200.99"
    lines = ["2013\u5e74\u5ea6", "\u5355\u4f4d\uff1a\u4eba\u6c11\u5e01\u5143", "\u5229\u6da6\u8868 \u8ffd\u6eaf\u8c03\u6574\u540e \u8ffd\u6eaf\u8c03\u6574\u524d \u5f71\u54cd", statement]
    tag = "after_before_delta"
    assert anchors(lines, 3, "20131231", tag) == (3, 1, 2)
    assert anchors(lines, 3, "20130630", tag) is None
    assert anchors(["2013\u5e741-6\u6708", *lines[1:]], 3, "20130630", tag) == (3, 1, 2)
    assert anchors(lines, 3, "20131231", "before_after_delta") is None
    assert anchors([statement], 0, "20131231", tag) is None
    assert not header_match("\u8c03\u6574\u524d\u8c03\u6574\u91d1\u989d\u8c03\u6574\u540e\u8c03\u6574\u524d\u8c03\u6574\u91d1\u989d\u8c03\u6574\u540e")
    for i, replacement in [(0, "2013\u5e74\u5ea6\u4e0a\u534a\u5e74"), (0, "2013\u5e74\u5ea6\u4e0e2012\u5e74\u5ea6"), (0, "2011\u5e74\u5ea6"),
                           (1, "\u91d1\u989d\u5355\u4f4d:\u4e07\u5143"), (2, "\u66f4\u6b63\u540e\u66f4\u6b63\u524d"),
                           (3, statement.replace("\u51c0\u5229\u6da6", "\u7efc\u5408\u6536\u76ca\u603b\u989d")),
                           (3, statement.replace("\u51c0\u5229\u6da6", "\u6263\u9664\u975e\u7ecf\u5e38\u635f\u76ca\u540e\u7684\u51c0\u5229\u6da6")),
                           (3, statement + " 23.00")]:
        altered = list(lines)
        altered[i] = replacement
        assert anchors(altered, 3, "20131231", tag) is None


def test_coordinates_and_repeated_amounts_need_separate_subject_checks():
    period, key = "20131231", "ABC/20140426"
    request = {key: {period: (amount(300000), amount(-120099))}}
    page = ["2013\u5e74\u5ea6", "\u91d1\u989d\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "\u8c03\u6574\u524d\u91d1\u989d \u8c03\u6574\u91d1\u989d \u8c03\u6574\u540e\u91d1\u989d",
            "\u51c0\u5229\u6da6 3,000.00 -4,200.99 -1,200.99",
            "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 3,000.00 -4,200.99 -1,200.99",
            "\u7efc\u5408\u6536\u76ca\u603b\u989d 3,000.00 -4,200.98 -1,200.99"]
    docs = [("selected", key, "issuer", ["\n".join(page)])]
    review = {(key, period): ("issuer", "before_delta_after", 1, 5, 3, 1, 2)}
    rows, counts, equations, prior = inspect_lines(request, docs, review, [])
    assert rows[key, period] == 3 and counts == {"before_delta_after": 2, "not_additive": 1}
    assert equations == {(key, period): {"before_delta_after"}} and not prior
    with pytest.raises(DataQualityError):
        inspect_lines(request, docs, {}, [])
    with pytest.raises(DataQualityError):
        inspect_lines(request, docs * 2, review, [])


def test_missing_components_count_once_without_backdating_corrections():
    keys = [("A/20140423", "20131231"), ("A/20140425", "20130331"), ("B/20140423", "20131231")]
    missing = {"A": {"20140421": ["20131231"], "20140423": ["20131231", "20130331"],
                     "20140430": ["20131231", "20130331"]}, "C": {"20140423": ["20131231"]}}
    first = {("A", "20131231"): {"publication": "20140422", "state": "unmarked"},
             ("A", "20130331"): {"publication": "20130412", "state": "cancelled"}}
    stats = disclosure_clocks(keys, missing, first)
    assert (stats["issuer_months"], stats["issuers"]) == (3, 1)
    assert stats["earliest_date"] == {"before": 1, "same_day": 1, "later": 1}
    assert stats["matched_first_copies"] == {"earlier_with_warning": 2, "not_all_earlier": 1}


def test_layout_review_preserves_earlier_checks_and_rejects_edits(tmp_path):
    records = read_layouts()
    prior = {(row["symbol"] + "/" + row["publication"], row["period"]) for row in read_checks()}
    assert len(records) == 33 and len(set(r[0] for r in records.values())) == 23
    assert len(prior & records.keys()) == 2 and len(prior | records.keys()) == 44
    changed = tmp_path / "layout.csv"
    changed.write_bytes(REVIEW.read_bytes().replace(b"after_before_delta", b"before_after_delta"))
    with pytest.raises(DataQualityError):
        read_layouts(changed)
