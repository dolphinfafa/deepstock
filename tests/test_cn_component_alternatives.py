"""Separate quarter arithmetic, prior comparative timing and non-original attachments."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_component_alternatives as extra
from scripts.report_cn_correction_evidence import amount


def test_rolling_discrete_quarters_needs_all_dates_signs_and_cents():
    targets = list(map(amount, [305, -4, -25]))
    full = amount(420)
    assert extra.rolled([305, -309, -21, 445], targets, full) == [*targets, full]
    for quarters in ([305, -309], [305, 309, -21, 445], [305, -309, -21, 444],
                     [305, -309, -21, 445.0]):
        with pytest.raises(DataQualityError):
            extra.rolled(quarters, targets, full)


def test_column_coordinates_require_a_complete_row_and_header():
    text = ["\u5355\u4f4d:\u5143 \u672c\u671f \u4e0a\u671f\n\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6  1,234.56  -4,321.00"]
    assert extra.parent_amount(text, 1, 2, 2, 1, amount(-432100), ["\u5355\u4f4d:\u5143", "\u672c\u671f\u4e0a\u671f"]) == [1, 2, 2, 2]
    for pg, ln, col, tag, label in [(1, 2, 0, -432100, "\u5355\u4f4d:\u5143"), (1, 2, 1, 432100, "\u5355\u4f4d:\u5143"),
                                    (1, 2, 1, -432100, "\u4e07\u5143"), (0, 2, 1, -432100, "\u5355\u4f4d:\u5143"),
                                    (1, 0, 1, -432100, "\u5355\u4f4d:\u5143"), (1, 2, -1, -432100, "\u5355\u4f4d:\u5143")]:
        with pytest.raises(DataQualityError):
            extra.parent_amount(text, pg, ln, 2, col, amount(tag), [label])


def test_break_inside_loss_explanation_is_not_a_broad_label_search():
    row = ["1.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u51c0\u4e8f", "-1,000.00 2,345.00", "\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"]
    assert extra.between_lines(row, 1)
    assert not extra.between_lines(["\u5c11\u6570\u80a1\u4e1c", *row[1:]], 1)
    assert not extra.between_lines([row[0], "1,000.00", row[-1]], 1)
    assert not extra.between_lines([*row[:2], "\u51c0\u5229\u6da6"], 1)
    assert not extra.between_lines([*row[:1], row[1] + "\u4e07\u5143", row[-1]], 1)


def test_actual_publication_and_provider_dates_must_both_precede_cutoff():
    key = ("600734", "20200331", "20200625", "sha")
    item = dict(c="600734.SH", cut="20200630", category="strict",
                terms=[["current", "20200331", "20200625", "sha", "current", None]])
    assert extra.affected([item], key, "20200629") == [["20200630", "strict"]]
    for other, day in ((dict(item, cut="20200629"), "20200629"), (dict(item, cut="20200625"), "20200623"),
                       (dict(item, c="600735.SH"), "20200629"), (item, "20200701")):
        with pytest.raises(DataQualityError):
            extra.affected([other], key, day)


def test_changed_notice_scope_does_not_supply_profit():
    with pytest.raises(DataQualityError):
        extra.earlier([], ["2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u90e8\u5206\u8d22\u52a1\u6570\u636e\u7684\u66f4\u6b63\u516c\u544a,\u51c0\u5229\u6da6"], "hash")
    with pytest.raises(DataQualityError):
        extra.supplement([], [], ["\u8865\u5145\u516c\u544a"], "hash")
    with pytest.raises(DataQualityError):
        extra.corrected([], ["\u4fee\u8ba2\u62a5\u544a"], "hash")
