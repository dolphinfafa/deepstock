from decimal import Decimal
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_monthly_gap_turnover as study
from scripts.cn_monthly_minute_source import CLOCK


def test_monetary_heading_and_adjacent_rate():
    cells = ["\u65e5\u671f", "\u5f00\u76d8", "\u6536\u76d8", "\u6da8\u8dcc\u989d", "\u6da8\u8dcc\u5e45", "\u6700\u4f4e", "\u6700\u9ad8", "\u6210\u4ea4\u91cf(\u624b)", "\u6210\u4ea4\u91d1\u989d(\u4e07)", "\u6362\u624b\u7387", "\u76d8\u540e\u91cf(\u624b)"]
    def run(labels):
        text = "<title>x(600052)</title><table><tr>"+"".join(f"<th>{c}</th>" for c in labels)+"</tr></table>"
        return study.amounts(["600052", "", "", "label", ""], text.encode("gb18030"))
    assert run(cells) is None
    cells[8], cells[9] = cells[9], cells[8]
    with pytest.raises(DataQualityError):
        run(cells)


def reading(value):
    row = ["2012-03-06"]+[""]*6+["16", value, "4.50%"]
    raw = json.dumps([dict(code="cn_600052", status=0, hq=[row])]).encode()
    return study.amounts(["600052", "20120306", "20120306", "daily", ""], raw)


def test_money_in_hundreds():
    assert reading("2.50") == ({"20120306": 16}, {"20120306": 250})
    assert study.token("s", "d", "yuan", Decimal("23")) == study.token("s", "d", "yuan", Decimal("23.00"))
    assert study.token("s", "d", "yuan", Decimal("23")) != study.token("s", "d", "hundreds", Decimal("23"))


@pytest.mark.parametrize("invalid", ["2.5", "2", "2.505", "0.00", "NaN", "2.5%", "1e03", 2.50])
def test_unexpected_amount(invalid):
    with pytest.raises(DataQualityError):
        reading(invalid)


@pytest.mark.parametrize("amount,nearest,floor", [
    ("9949.99", "below", "below"), ("9950", "overlap", "below"), ("10050", "overlap", "overlap"),
    ("10050.01", "above", "overlap"), ("10100", "above", "overlap"), ("10100.01", "above", "above"),
])
def test_two_interval_conventions(amount, nearest, floor):
    for name, expected in (("nearest", nearest), ("floor", floor)):
        assert study.classify(Decimal(amount), Decimal("100"), 100, name)["direction"] == expected


def test_range_and_relative_cutoffs():
    case = study.classify(Decimal("9000"), Decimal("950"), 100, "nearest")
    assert case == dict(direction="below", largest="straddles", certain=[1, 5], possible=[1, 5, 10])
    with pytest.raises(DataQualityError):
        study.classify(Decimal("9000"), Decimal("950"), 100, "different")


def test_unrounded_sum_and_minute_mismatches():
    lots = {"20120306": 5}
    quantities = [(t, int(t >= 632)) for t in CLOCK if t != 631]
    rows = [(t, q, 0.005 if t == 620 else 0.0 if t == 640 else float(q)) for t, q in quantities]
    old = dict(study.observe("s", "20120306", quantities, printed=lots), versions=[1], main=True)
    def project(values, parent):
        return study.summarize("s", "20120306", values, lots, 3, parent, [1])
    check = project(rows, old)
    assert check["subfen"] == check["zero_shares"] == check["zero_amount"] == 1
    assert check["time_conflicts"] == [620, 640]
    expected = Decimal(sum(q for _, q in quantities)-1)+Decimal("0.005")
    assert check["measured"] == study.token("s", "20120306", "yuan", expected)
    with pytest.raises(DataQualityError):
        project(rows, dict(old, versions=[2]))
    with pytest.raises(DataQualityError):
        project([(t, q+1, v) for t, q, v in rows], old)
    for bad in (-0.1, float("inf"), float("nan"), None, True):
        with pytest.raises(DataQualityError):
            project([(t, q, bad) for t, q, v in rows], old)
