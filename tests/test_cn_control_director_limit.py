"""A transfer ceiling, existing holdings and release quantity have different meanings."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_director_limit as board


def test_one_distinct_pledge_and_six_undisputed():
    table = [[]] + [[str(i), str(i), "10000", "10000", "10000", ""] for i in range(7)]
    table[1][-2:] = ["3000", "\u8d28\u62bc\u51bb\u7ed37,000\u80a1"]
    table.append(["", "", "", "70000", "63000", ""])
    issuer = [row[:4] for row in table]
    assert board.register(issuer, table) == ("0", 10000, 3000, 60000)
    table[1][-1] = "\u8d28\u62bc\u51bb\u7ed37,001\u80a1"
    with pytest.raises(DataQualityError):
        board.register(issuer, table)


def test_verify_year_end_holdings_independently():
    body = "".join(board.HEADS)+" Z \u5883\u5185\u81ea\u7136\u4eba 15.00% 108,003 0 100,000 8,003 \u8d28\u62bc 91,000"
    assert board.year_end("Z", body) == (108003, 100000, 8003, 91000)
    for changed in [body+" Z", body.replace(" 0 ", " 9 "), body.replace("108,003", "108,004")]:
        with pytest.raises(DataQualityError):
            board.year_end("Z", changed)


def test_transfer_ceiling_uses_round_half_up_and_retains_old_class():
    packets = board.alternatives(100000, 10000, 5000, 104003, (108003, 100000, 8003, 91000))
    assert packets == dict(nominal=105000, actual=15000, annual=32001, annual_net=23998, notice=31001, notice_net=26998)
    with pytest.raises(DataQualityError):
        board.alternatives(100000, 10000, 5000, 104003, (108003, 100000, 8003, 90000))


def test_annual_publication_keeps_its_own_clock():
    original = dict(open=100, limited=900, issued=1000)
    opening = {k: (d, original) for k, d in [("march", board.POSTED), ("june", "20130801"), ("december", "20140419")]}
    data = board.make(opening, dict.fromkeys(board.METHODS, 10))
    assert len(data) == 18 and data["march/annual"]["day"] == "20140419"
    assert data["june/notice"]["day"] == board.POSTED
    assert data["december/nominal"]["day"] == "20140419"
