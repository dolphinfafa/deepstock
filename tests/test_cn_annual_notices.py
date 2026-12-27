"""Tests of annual adjustment arithmetic, position controls and separation from original full annuals."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_annual_notice_dates as dates
from scripts import report_cn_annual_notices as review
from scripts import report_cn_lead_image_inventory as images


def clean(n):
    return [["", "", "", ""] for _ in range(n)]


def grant():
    prose = "\u8c03\u51cf2019\u5e74\u5ea6\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da68,937,834.71\u5143"
    pages = ["\u8bc1\u5238\u4ee3\u7801:603166 2020-050 " + prose, prose]
    lines = clean(32)
    lines[23][0] = "(2)\u5bf9\u5408\u5e76\u5229\u6da6\u8868\u7684\u5f71\u54cd"
    lines[24] = ["\u62a5\u8868\u9879\u76ee", *review.COLUMNS]
    lines[25] = ["\u5176\u4ed6\u6536\u76ca", "51,472,611.17", "-10,515,099.66", "40,957,511.51"]
    lines[26] = ["\u5229\u6da6\u603b\u989d", "153,760,508.54", "-10,515,099.66", "143,245,408.88"]
    lines[27] = ["\u6240\u5f97\u7a0e\u8d39\u7528", "11,516,061.47", "-1,577,264.95", "9,938,796.52"]
    lines[28] = ["\u51c0\u5229\u6da6", "142,244,447.07", "-8,937,834.71", "133,306,612.36"]
    lines[29][0] = "\u5176\u4e2d:\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709"
    lines[30] = ["", *lines[28][1:]]
    lines[31][0] = "\u8005\u7684\u51c0\u5229\u6da6"
    return pages, lines


def retail():
    prose = "\u51cf\u5c11\u516c\u53f82018\u5e74\u5ea6\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6113.29\u4e07\u5143\u589e\u52a0\u516c\u53f82017\u5e74\u5ea6\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da61,536.11\u4e07\u5143"
    pages = ["\u8bc1\u5238\u4ee3\u7801:600778 \u4e342019-042 " + prose, prose]
    a, b = clean(41), clean(2)
    a[25][0], a[26][-1] = "(\u4e8c)\u5408\u5e76\u5229\u6da6\u8868", "\u5355\u4f4d:\u5143"
    a[27] = ["\u5e74\u5ea6\u62a5\u8868\u9879\u76ee", *review.COLUMNS]
    a[28] = ["\u8425\u4e1a\u6536\u5165", "5,637,638,394.82", "-4,327,200.22", "5,633,311,194.60"]
    a[29] = ["\u7ba1\u7406\u8d39\u7528", "759,327,148.64", "-4,318,376.74", "755,008,771.90"]
    a[30][0], a[32][0] = "2018", "\u5e74\u5ea6"
    a[31] = ["\u6295\u8d44\u6536\u76ca", "17,991,865.78", "325,917.15", "18,317,782.93"]
    a[33] = ["\u5176\u4ed6\u6536\u76ca", "2,845,458.69", "-1,450,000.00", "1,395,458.69"]
    a[34] = ["\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u51c0\u5229\u6da6", "37,293,225.27", "-1,132,906.33", "36,160,318.94"]
    a[35] = ["\u8425\u4e1a\u6536\u5165", "5,879,400,451.48", "5,247,429.52", "5,884,647,881.00"]
    a[36][0], a[38][0], a[40][1] = "2017", "\u5e74\u5ea6", "3"
    a[37] = ["\u7ba1\u7406\u8d39\u7528", "1,096,904,399.82", "-8,182,077.99", "1,088,722,321.83"]
    a[39] = ["\u6295\u8d44\u6536\u76ca", "39,446,393.66", "481,588.53", "39,927,982.19"]
    b[0] = ["\u5176\u4ed6\u6536\u76ca", "4,220,834.13", "1,450,000.00", "5,670,834.13"]
    b[1] = ["\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u51c0\u5229\u6da6", "-485,830,599.78", "15,361,096.04", "-470,469,503.74"]
    return pages, a, b


def test_annual_parent_adjustments_and_separate_years():
    row = review.grant_table(*grant())
    assert row[3] == row[-1] == [14224444707, -893783471, 13330661236]
    out = review.retail_table(*retail())
    assert out["2017"][-1] == [-48583059978, 1536109604, -47046950374]
    assert out["2018"][-1] == [3729322527, -113290633, 3616031894]
    assert review.grid([(10, 10, "A"), (90, 10, "B"), (95, 9, "C")], (20, 80, 95)) == [["A", "", "B", "C"]]


@pytest.mark.parametrize("j,k,val", [(24, 2, "\u8c03\u6574\u524d\u91d1\u989d"), (25, 2, "10,515,099.66"),
                                     (26, 1, "1,537.60"), (29, 0, "\u51c0\u5229\u6da6"), (30, 1, ""), (31, 1, "0.00")])
def test_omit_no_tax_or_wrapped_parent_row(j, k, val):
    pages, rows = grant()
    rows[j][k] = val
    with pytest.raises(DataQualityError):
        review.grant_table(pages, rows)


@pytest.mark.parametrize("j,k,val", [(26, 3, "\u5355\u4f4d:\u4e07\u5143"), (27, 1, "\u8c03\u6574\u540e\u91d1\u989d"), (30, 0, "2017"),
                                     (29, 2, "-4,318,376.73"), (34, 0, "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u7efc\u5408\u6536\u76ca"),
                                     (36, 0, "2018"), (39, 2, "481588.53")])
def test_keep_year_header_sign_and_accounting_labels(j, k, val):
    pages, a, b = retail()
    a[j][k] = val
    with pytest.raises(DataQualityError):
        review.retail_table(pages, a, b)


def test_no_inference_from_any_other_column_or_absent_amount():
    tokens = [review.amount(i) for i in (11, -2, 9)]
    assert [dates.version(k, tokens) for k in tokens] == ["earlier", "change", "corrected"]
    assert dates.version(None, tokens) == "unavailable"
    assert dates.version(review.amount(13), tokens) == "other"
    with pytest.raises(DataQualityError):
        dates.version(tokens[-1], [tokens[-1]] * 3)


def test_ocr_leads_cannot_create_a_second_issuer_month():
    record = dict(uses=[[0, "20181231", "annual"]], day="20190727", full=True,
                  signals={"20181231": {"aligned": [3], "dated": [2]}})
    originals = [dict(index=0, symbol="600778.SH", cutoff="20190830", role="annual", period="20181231",
                      day="20190727", partial=["first", "second"])]
    outcome = images.membership({"first": record, "second": record}, originals)
    assert outcome["counts"]["aligned"]["months"] == 1
    assert set(outcome["uses"]["0"]) == {"first", "second"}
    invalid = deepcopy(record)
    invalid["uses"][0][2] = "current"
    with pytest.raises(DataQualityError):
        images.membership({"first": invalid}, originals)
