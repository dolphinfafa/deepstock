"""The physical statement location determines the column, without looking for any expected number."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_primary_locations as paper


def test_separate_quarter_from_cumulative_columns():
    h = ("\u5408\u5e76\u5229\u6da6\u88682016\u5e741-9\u6708\u5355\u4f4d:\u5143\u9879\u76ee\u672c\u671f\u91d1\u989d(7-9\u6708)\u4e0a\u671f\u91d1\u989d(7-9\u6708)"
         "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)")
    assert paper.interval(h, "600318", "20160930") == 2
    for mistake in [h.replace("\u5e74\u521d", "\u5b63\u5ea6"), h.replace("2016", "2015"), h.replace("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4e07\u5143")]:
        with pytest.raises(DataQualityError):
            paper.interval(mistake, "600318", "20160930")


def test_ownership_order_cannot_be_reversed():
    heading = "\u5229\u6da6\u8868 2011\u5e741-3\u6708 \u5355\u4f4d:(\u4eba\u6c11\u5e01)\u5143 2011\u5e741-3\u6708 2010\u5e741-3\u6708 \u9879\u76ee \u5408\u5e76 \u6bcd\u516c\u53f8 \u5408\u5e76 \u6bcd\u516c\u53f8"
    assert paper.interval(heading, "000155", "20110331") == 0
    for wrong in [heading.replace("\u5408\u5e76 \u6bcd\u516c\u53f8", "\u6bcd\u516c\u53f8 \u5408\u5e76"), heading.replace("2010", "2011")]:
        with pytest.raises(DataQualityError):
            paper.interval(wrong, "000155", "20110331")


def test_broken_alignment_on_another_column_does_not_reconstruct_it():
    label = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\n\u8005\u7684\u51c0\u5229\u6da6\n"
    row = label + "3,7 24,862.13 26,345.81 -5,481,393.40 55,239.55"
    result = paper.parent_line(row, "1201745563", 4, 2)
    assert result["cells"][0] is None and result["cells"][2] == paper.amount(-548139340)
    with pytest.raises(DataQualityError):
        paper.parent_line(row, "1201745563", 4, 0)
    with pytest.raises(DataQualityError):
        paper.parent_line(row+"\n"+row, "1201745563", 4, 2)


def test_wrapped_number_must_not_borrow_from_the_next_owner():
    line = paper.PARENT + "\n-1,243,600.10\n\n2,643,922.19"
    assert paper.parent_line(line, "1200730166", 2, 0)["cells"][0] == paper.amount(-124360010)
    for incorrect in (line.replace("\n\n", "\n\u5c11\u6570\u80a1\u4e1c\u635f\u76ca "), line.replace("-1", "- 1")):
        with pytest.raises(DataQualityError):
            paper.parent_line(incorrect, "1200730166", 2, 0)
