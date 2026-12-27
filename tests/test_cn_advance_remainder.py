"""Duplicated headings still require a unique amount pair and a balanced allocation."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_advance_remainder as remaining


def sample(count):
    p = [""]*31
    p[0] = "\u5c71\u4e1c\u9ad8\u901f\u8def\u6865\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f82016\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a"
    lines = ["x"] * 21
    lines[11] = "\u672c\u62a5\u544a\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf"
    lines[18:21] = ["\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c", "\u7684\u51c0\u5229\u6da6(\u5143)", "9,000.00 8.00% 15,000.00 -3.00%"]
    p[2] = "\n".join(lines)
    p[23] = "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868"*count + "\u5355\u4f4d:\u5143 \u9879\u76ee \u672c\u671f\u53d1\u751f\u989d \u4e0a\u671f\u53d1\u751f\u989d"
    p[24] = "\n".join(["\u4e94\u3001\u51c0\u5229\u6da6 16,000.00 18,000.00", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 15,000.00 16,000.00",
                       "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca 1,000.00 2,000.00"])
    return p


def test_duplicate_headings_need_one_valid_statement_and_allocation():
    assert remaining.page_group(sample(2))["cells"] == remaining.page_group(sample(4))["cells"]
    for index, before, after in [(2, "15,000.00", "15,009.00"), (24, "1,000.00", "2,000.00"),
                                 (23, "\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4e07\u5143"), (23, "\u5408\u5e76", "\u6bcd\u516c\u53f8")]:
        p = sample(2)
        p[index] = p[index].replace(before, after)
        with pytest.raises(DataQualityError):
            remaining.page_group(p)
    with pytest.raises(DataQualityError):
        remaining.page_group(sample(3))


def test_file_specific_assistance_is_not_a_general_detector():
    with pytest.raises(DataQualityError):
        remaining.highway({"source": "f"*64})
