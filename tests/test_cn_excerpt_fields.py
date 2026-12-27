"""Abridged releases require explicit currency, period and column order."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_excerpt_fields as read


def test_two_money_and_two_percent_columns():
    row = "Parent\n(CNY)\n-100.99 21.33% 3,000.15 -0.31%"
    assert read.cells(row, "Parent(CNY)", "M%M%") == [-10099, None, 300015, None]
    for bad in (row.replace("21.33%", "21.33"), row.replace("-100", "- 100"),
                row.replace("3,000", "3,00"), row+" 5.00", row+"\n"+row):
        with pytest.raises(DataQualityError):
            read.cells(bad, "Parent(CNY)", "M%M%")


def test_annual_and_quarter_cross_checks_are_independent():
    first = "\n".join(label+" 4.00 3.50 14.29% 3.00" for label in read.SUBLINES)
    table = "\n".join(label+" 1.00 1.00 1.00 1.00" for label in read.SUBLINES)
    table = "\u5355\u4f4d:\u5143 \u7b2c\u4e00\u5b63\u5ea6 \u7b2c\u4e8c\u5b63\u5ea6 \u7b2c\u4e09\u5b63\u5ea6 \u7b2c\u56db\u5b63\u5ea6\n"+table+"\n\u4e0a\u8ff0\u8d22\u52a1\u6307\u6807\u6216\u5176\u52a0\u603b\u6570 \u5b58\u5728\u91cd\u5927\u5dee\u5f02 \u25a1\u662f\u221a\u5426"
    good = read.published_totals(first, table)
    assert all(r["equal"] for r in good.values())
    changed = read.published_totals(first.replace("4.00", "3.90", 1), table)
    assert not changed["revenue"]["equal"] and not changed["revenue"]["within_two_fen"]
    assert changed["revenue"]["direction"] == -1 and changed["parent"] == good["parent"]
    with pytest.raises(DataQualityError, match="duration"):
        read.published_totals(first, table.replace("\u7b2c\u56db\u5b63\u5ea6", "\u7b2c\u4e09\u5b63\u5ea6"))


def test_signature_is_not_a_publication_claim():
    assert read.check_dates(["\u8463\u4e8b\u957f:\u67d0\u4eba\u4e8cO\u4e8cO\u5e74\u516b\u6708\u4e8c\u5341\u516b\u65e5"], "1208355661") == "20200828"
    with pytest.raises(DataQualityError):
        read.check_dates(["2020\u5e744\u670830\u65e5"], "1207704379")
    with pytest.raises(DataQualityError):
        read.check_dates(["2020\u5e749\u67081\u65e5 \u8463\u4e8b\u957f:\u67d0\u4eba\u4e8c\u3007\u4e8c\u3007\u5e74\u516b\u6708\u4e8c\u5341\u516b\u65e5"], "1208355661")
