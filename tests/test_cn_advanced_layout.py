"""Independent physical column and signed amount controls."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_advanced_layout as layout
from scripts import cn_prior_annual_fields as annual
from scripts import report_cn_advanced_quarter_grid as grid
from scripts import report_cn_advanced_readings as reader
from scripts.report_cn_correction_evidence import amount

LABEL = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
YTD = "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b(1-9\u6708) \u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b(1-9\u6708) \u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)"
PAIR = ["\u5355\u4f4d:\u5143 \u5e01\u79cd:\u4eba\u6c11\u5e01", YTD, "\u8425\u4e1a\u6536\u5165 999,999.00 99,999.00 10.05", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8",
        "\u80a1\u4e1c\u7684\u51c0\u5229\u6da6", "-11,000.55 12,000.81 -191.67", "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6"]
HEAD = "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\n\u5355\u4f4d:\u5143 \u5e01\u79cd:\u4eba\u6c11\u5e01\n2018\u5e74 2017\u5e74 \u672c\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%) 2016\u5e74\n\u8425\u4e1a\u6536\u5165 12,000.30 11,000.18 9.5 10,322.04"
RAW = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\n\u6da6\n-11,000.55 12,000.81 -191.67 10,433.37"
STATEMENT = "\u5408\u5e76\u5229\u6da6\u8868 2018\u5e74\u5ea6 \u5355\u4f4d:\u5143 \u9879\u76ee \u672c\u671f\u91d1\u989d \u4e0a\u671f\u91d1\u989d\n\u8425\u4e1a\u603b\u6536\u5165 110,000.00 120,000.32"
INCOME = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 -11,000.55 12,000.81"


def test_cumulative_needs_same_span_and_unbroken_direction():
    expected = [[6, "reported_ytd", amount(-1100055), amount(1200081)]]
    assert list(layout.summaries(PAIR, "20180930")) == expected
    assert not list(layout.summaries(PAIR, "20180331"))
    first = [line.replace("(1-9\u6708)", "") for line in PAIR]
    assert list(layout.summaries(first, "20180331")) == expected
    assert not list(layout.summaries(first, "20180930"))
    assert not list(layout.summaries(PAIR, "20180630"))
    for old, new in [("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4e07\u5143"), ("(1-9\u6708)", "(7-9\u6708)"), ("\u51c0\u5229\u6da6", "\u6263\u975e\u51c0\u5229\u6da6"),
                     ("\u51c0\u5229\u6da6", "\u51c0\u5229\u6da6(\u5143/\u80a1)"), ("\u8425\u4e1a\u6536\u5165", "\u9879\u76ee"), ("12,000.81", "12,000.811"),
                     ("-11", "- 11"), ("-11", "+11"), (" -191.67", " -191.67 2,000.00"),
                     ("12,000.81", "(12,000.81)"), ("-11", "11%"), ("\u4e0a\u5e74\u521d", "\u8c03\u6574\u524d\u4e0a\u5e74\u521d")]:
        words = [line.replace(old, new) for line in PAIR]
        assert not list(layout.summaries(words, "20180930")), (old, new)


def test_quarter_only_and_cumulative_are_distinct():
    source = ["2018\u5e747-9\u6708 \u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%) 2018\u5e741-9\u6708 \u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)",
              "\u8425\u4e1a\u603b\u6536\u5165(\u5143) 99,999.23 25% 122,000.84 12%", LABEL + "(\u5143) 22,111.22 9% -18,007.90 -8%"]
    assert list(layout.summaries(source, "20180930")) == [[3, "third_rates", amount(-1800790), None]]
    for change in ("2017\u5e74", "2018\u5e741-9\u6708", "2018\u5e744-6\u6708"):
        assert not list(layout.summaries([source[0].replace("2018\u5e747-9\u6708", change), *source[1:]], "20180930"))
    assert not list(layout.summaries([*source[:-1], source[-1].replace("9%", "9")], "20180930"))
    other = ["\u62a5\u544a\u671f(7-9\u6708) \u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b(1-9\u6708) \u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)", source[1],
             LABEL + "(\u5143) 5,555.11 -35,999.21 \u4e0d\u9002\u7528"]
    assert list(layout.summaries(other, "20180930")) == [[3, "third_periods", amount(-3599921), None]]


def test_annual_and_half_year_amounts():
    table = HEAD + "\n" + RAW
    assert layout.scan([table], "20181231") == [[1, 7, "annual_three", amount(-1100055), amount(1200081)]]
    for pattern, replacement in [("2016\u5e74", "2015\u5e74"), ("2018\u5e74", "2017\u5e74"), ("(%)", "(\u5143)"),
                                 ("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u7f8e\u5143"), ("12,000.81", "10,000.21 12,000.81"),
                                 ("\u8425\u4e1a\u6536\u5165", "\u8425\u4e1a\u6536\u5165 \u8c03\u6574\u524d \u8c03\u6574\u540e"), ("-11,000.55", "- 11,000.55")]:
        assert not layout.scan([table.replace(pattern, replacement)], "20181231")
    half = "\u5355\u4f4d:\u5143\n\u672c\u62a5\u544a\u671f(1-6\u6708) \u4e0a\u5e74\u540c\u671f \u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)\n\u8425\u4e1a\u6536\u5165 50,000.10 49,999.99 0.01\n"
    assert layout.scan([half + LABEL + " -12,000.02 3,000.21 \u4e0d\u9002\u7528"], "20180630") == [
        [1, 4, "first_half", amount(-1200002), amount(300021)]]


def test_consolidated_direction_and_currency():
    table = STATEMENT + "\n" + INCOME
    assert layout.scan([table], "20181231") == [[1, 3, "dated_consolidated", amount(-1100055), amount(1200081)]]
    for old, new in [("\u5408\u5e76\u5229\u6da6\u8868", "\u6bcd\u516c\u53f8\u5229\u6da6\u8868"), ("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u5343\u5143"), ("2018\u5e74\u5ea6", "2017\u5e74\u5ea6"),
                     ("\u672c\u671f\u91d1\u989d \u4e0a\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d \u672c\u671f\u91d1\u989d")]:
        assert not layout.scan([table.replace(old, new)], "20181231")
    assert not layout.scan([table.replace("2018\u5e74\u5ea6", "2018\u5e747-9\u6708")], "20180930")
    full = table.replace("\u5408\u5e76\u5229\u6da6\u8868", "\u5229\u6da6\u8868").replace("\u4e0a\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d \u5408\u5e76 \u6bcd\u516c\u53f8 \u5408\u5e76 \u6bcd\u516c\u53f8")
    full = full.replace("12,000.81", "6,333.44 12,000.81 7,000.00")
    assert layout.scan([full], "20181231") == [[1, 3, "dated_four", amount(-1100055), amount(1200081)]]


def test_sentence_before_parent_label_uses_neither_amount():
    text = HEAD + "\n\u5b9e\u73b0\u4e3b\u8425\u4e1a\u52a1\u6536\u5165\n99,900.00 \u5143\uff0c\u5f52\u5c5e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 11,345.66 \u5143\uff0c\u540c\u6bd4\u589e\u957f\u3002"
    assert annual.narrative(text.splitlines()[-1])
    pages = ["\u6d4b\u8bd5\u80a1\u4efd\u6709\u9650\u516c\u53f82018\u5e74\u5e74\u5ea6\u62a5\u544a\n\u80a1\u7968\u4ee3\u7801:000001", text, STATEMENT + "\n" + INCOME]
    data = dict(pages={k: pages for k in ("pdfium", "pypdf")}, issues=dict(pdfium=[], pypdf=[]), source="version")
    previous = reader.reader(set(), first_pass=True)(data, "000001", "20181231", "proof")
    default = reader.reader(set())(data, "000001", "20181231", "proof")
    assert previous["conflict"] == [True] and len(previous["common"]) == 2
    assert not any(default["conflict"]) and default["common"] == [[3, "statement", amount(-1100055)]]
    assert not layout.scan([text], "20181231")
    assert not annual.narrative(INCOME)


def test_quarter_sum_sizes_and_grid_limits():
    assert layout.portion(1000, 1000) == "equal"
    assert layout.portion(-2, 0) == "through_two_fen"
    assert layout.portion(-101, -1) == "through_yuan"
    assert layout.portion(-11000, -11110) == "through_one_percent"
    assert layout.portion(11000, 11111) == "larger"
    assert grid.interval([(0, [(0, "label"), (2, "left"), (5, "right")])], 0, 2, 5) == "left"
    assert grid.value("-11,000.55") == -1100055
    for selected in ("- 11,000.55", "-11,000.555", "11,000.55%", "11,000.55 12,000.00"):
        with pytest.raises(DataQualityError):
            grid.value(selected)
