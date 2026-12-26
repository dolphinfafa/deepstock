"""Keep the components of a restatement and an apparent swap distinct across their publication dates."""
from copy import deepcopy
from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_prior_minority as allocation
from scripts import report_cn_prior_minority_join as join
from scripts import report_cn_prior_minority_pages as pages


def item(net, parent, minority):
    return dict(n_income=net, n_income_attr_p=parent, minority_gain=minority)


def test_an_exact_exchange_can_occur_without_a_sign_reversal():
    before = item(-13, -6, -7)
    after = item(-13, -7, -6)
    x = allocation.compare([before], [after, after])
    assert x["swapped"] and not x["opposite"] and not x["other_opposite"]
    assert x["parent"] == "negative/negative" and not x["parent_up"]
    assert allocation.compare([item(-3, -6, 3)], [item(-3, 3, -6)])["opposite"]
    change = allocation.compare([item(10, -2, 12)], [item(10, 1, 9)])
    assert change["opposite"] and not change["swapped"] and not change["other_opposite"]
    for bad in (item(-14, -7, -7), item(-13, -7, None), item(-13, -7, 0),
                item(-13, Decimal("-7.001"), Decimal("-5.999")), before):
        with pytest.raises(DataQualityError):
            allocation.compare([before], [bad])
    with pytest.raises(DataQualityError):
        allocation.compare([before], [after, before])


def test_four_headers_require_four_row_values_and_the_same_row_balance():
    s = ("\u4e94\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)12.00-4.001,012.003.00"
         "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da610.00-3.001,000.00-1.00\u5c11\u6570\u80a1\u4e1c\u635f\u76ca2.00-1.0012.004.00\u516d\u3001\u5176\u4ed6\u7efc\u5408\u6536\u76ca")
    assert pages.triple(s, 4)[2:] == [[101200, 100000, 1200], [300, -100, 400]]
    for broken in (s.replace("4.00\u516d", "4.01\u516d"), s.replace("-1.00\u5c11", "1.00\u5c11"),
                   s.replace("1,000.00", "1000.00"), s.replace("10.00-", "10.001-"),
                   s.replace("3.00\u5f52", "3.00%\u5f52"), s.replace("\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", "\u5176\u4ed6")):
        with pytest.raises(DataQualityError):
            pages.triple(broken, 4)
    with pytest.raises(DataQualityError):
        pages.triple(s, 2)


def test_public_percentage_and_quarter_check_distinguish_the_older_amount():
    assert pages.basis_change(-37619328857, 518894609) == -734990
    assert pages.basis_change(-37619328857, -4724963889) == -69618
    with pytest.raises(DataQualityError):
        pages.basis_change(1, 0)
    label = pages.SUMMARY
    txt = ("\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807" + label + "(\u5143)18,271,411.67\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6"
           + label + "-42,949,365.9525,291,886.2222,846,425.8213,082,465.58\u5f52\u5c5e\u4e8e")
    assert pages.four_quarters(txt)["first_three"] == 518894609
    for broken in (txt.replace("411.67", "411.68"), txt.replace("\u7b2c\u56db\u5b63\u5ea6", "\u5168\u5e74")):
        with pytest.raises(DataQualityError):
            pages.four_quarters(broken)


def test_signed_policy_change_is_separate_from_the_investment_correction():
    before = [3446683481, 1399195187, 2047488294]
    disclosed = dict(implied_half=131512869, september_quarter=96248182, cumulative=227761051)
    result = join.control(before, join.MANUAL, 131512869, disclosed)
    assert result == dict(annual=277943648, half=131512869, quarter=96248182,
                          cumulative=227761051, implied_last=50182597)
    for x in (319481100, 1163566530, 131512868):
        with pytest.raises(DataQualityError):
            join.control(before, join.MANUAL, x, disclosed)
    scan = deepcopy(join.MANUAL)
    scan[0][1] += 1
    scan[0][2] += 1
    with pytest.raises(DataQualityError):
        join.control(before, scan, 131512869, disclosed)
