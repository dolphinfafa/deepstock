"""Historical fields have different lookbacks. No exposure ranking or price values are required."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_field_uses import attribution, explain, fields, segment


def daily():
    return dict(issuer="001872.SZ", day="20131114", historical="000022.SZ", published="20131114",
                flags=dict(rate=False, capital=True), issue="external_disagreement", daily_clocks=False,
                agreement=False, volumes=True)


def test_bounds_release_timing_and_session_zero():
    observations = [(0, daily())]
    days = {"20131114": 10, "20131113": 9, "20131129": 21, "20131231": 30, "20141201": 260}
    assert not attribution(observations, days, "20131113", 250)
    current = attribution(observations, days, "20131114", 20)
    assert current == [dict(index=0, age=0, at_cutoff=False)]
    assert "capital_today" in fields(current, [daily()])[0]
    previous = attribution(observations, days, "20131129", 20)
    assert previous == [dict(index=0, age=11, at_cutoff=True)]
    flags, _ = fields(previous, [daily()])
    assert {"past_capital_only", "other_rate", "notice_same_day"} <= set(flags)
    assert "capital_today" not in flags
    assert not attribution(observations, days, "20131231", 20)
    assert attribution(observations, days, "20131231", 250)
    assert not attribution(observations, days, "20141201", 250)


def test_preserve_external_rate_failure_on_a_locally_balanced_day():
    entry = dict(normal=True, clock={"cutoff_issuer": True}, missing=0, fiscal=None,
                 reasons=["external_disagreement"], checks=["other_rate", "capital"])
    assert segment(entry) == "distributors"
    assert segment(dict(entry, checks=[], reasons=["reclassification", "distribution"])) == "scale"
    for bad in [dict(entry, missing=3), dict(entry, normal=False), dict(entry, reasons=["master_only"]),
                dict(entry, fiscal={"status": "annual_later"})]:
        with pytest.raises(DataQualityError):
            segment(bad)


def test_lookup_withholds_future_publications_and_retains_master():
    row = dict(code="001872.SZ", cutoff="20131114", trace=[dict(index=0, age=0, at_cutoff=False)],
               missing=0, fiscal=None, reasons=["retrospective"])
    dated = explain(row, [daily()])
    assert dated["days"][0]["earlier_notice"] is None
    assert dated["days"][0]["symbol"] == "000022.SZ" and "reasons" not in dated
    with pytest.raises(DataQualityError):
        explain(row, [dict(daily(), historical="001872.SZ")])
    early = deepcopy(row)
    early["trace"][0]["at_cutoff"] = True
    with pytest.raises(DataQualityError):
        explain(early, [daily()])
