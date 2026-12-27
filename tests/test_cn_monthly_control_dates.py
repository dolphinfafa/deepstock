"""Never alter the original population or let near cases become clean controls."""
from datetime import date, timedelta

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_control_dates import CLOCKS, dated, population, uses


def test_calendar_edges_and_identity():
    def stamp(i):
        return (date(2015, 1, 1)+timedelta(days=i)).strftime("%Y%m%d")
    days = {stamp(i): i for i in range(252)}
    subset = [(i, dict(day=stamp(i), code="002564.SZ")) for i in (0, 1, 230, 231, 250, 251)]
    window = uses(subset, "002564.SZ", stamp(250), days)
    assert window == [[1, 249], [230, 20], [231, 19], [250, 0]]
    with pytest.raises(DataQualityError):
        uses(subset, "002565.SZ", stamp(250), days)
    a = dict(original=dict.fromkeys(CLOCKS, False), earlier=False, complete=True, window=window)
    v = population([a, dict(a, original=dict.fromkeys(CLOCKS, True), window=[[1, 180]])])
    assert (v["months"], v["long_uses"], v["short_uses"], v["short"], v["today"]) == (2, 5, 2, 1, 1)
    assert v["cutoff_issuer_new"] == 1


def test_peer_control_cannot_override_a_rate():
    base = dict(day="20150311", code="002564.SZ")
    pair = (base["day"], "rate", "002563.SZ", base["code"])
    item = dict(base, group="peer", kind="rate", daily_market=True, price_same=True, own_float=True, own_total=True,
                rate=True, free_rate=True)
    quote = dict(base, group="peer", label="rate", within_rate=False, first_fits4=True, second_fits4=False,
                 second_fits6=False, proof="proof", price=True, shares=True)
    peer = dict(base, side="peer", label="rate", close=False, source="proof", floating={"wide": False}, invalid=False)
    checked = dated(pair, quote, item, peer)
    assert checked["different"] and not checked["other_fits"]
    for change in (dict(rate=False), dict(group="case"), dict(day="20150312")):
        with pytest.raises(DataQualityError):
            dated(pair, quote, dict(item, **change), peer)
