"""Count original flags, held controls and added monthly evidence exactly once."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_control_months import CLOCKS, qualify, summarize, window


def records(days):
    return [dict(code="002564.SZ", day=d, held=i == 0, peer=i == 0, matches=["after"] if i else [])
            for i, d in enumerate(days)]


def test_peer_joins_and_nonoverlap():
    k = "002564.SZ"
    days = ["20141231", "20150105", "20150130"]
    data = records(days)
    old = {(k, days[-1]): [(days[0], 20)]}
    pos = dict(zip(days, [1, 2, 21]))
    order = list(enumerate(data))
    flags = dict.fromkeys(CLOCKS, False)
    first = window(k, days[-1], order, pos, old, flags, False, True, True, True)
    extra = dict(first, paired=False, window=first["window"][1:])
    prior = dict(extra, original=dict.fromkeys(CLOCKS, True))
    answer = summarize([first, extra, prior], data)
    assert answer["long_uses"] == 7 and answer["short_uses"] == 6
    assert answer["peer_month"] == answer["additional"] == answer["new_today"] == 1
    assert answer["later_long"] == 3
    with pytest.raises(DataQualityError):
        window(k, days[-1], order, pos, {}, flags, False, True, True, True)
    with pytest.raises(DataQualityError):
        window(k, days[-1], order, pos, old, flags, False, False, True, True)


def test_one_preselected_case_is_not_an_additional_peer():
    item = dict(close=True, quantity=True, held=True, zero=False, different=True,
                readings=dict(current=dict(first="in", second="out"), after=dict(second="in")))
    source = dict(records={"002357.SZ": [dict(item, day="20130715")], "002564.SZ": [dict(item, day="20141231")]})
    peer = dict(controls=[dict(day="20141231", code="002564.SZ", different=True)])
    a, b = qualify(source, peer)
    assert a["held"] and not a["peer"] and b["peer"] and a["matches"] == ["after"]
    with pytest.raises(DataQualityError):
        qualify(source, dict(controls=[]))
    source["records"]["002564.SZ"] *= 2
    with pytest.raises(DataQualityError):
        qualify(source, peer)
