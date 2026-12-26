"""All 200 original releases and the seven previously selected GAAP comparisons."""
from datetime import datetime, date
from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_release_window as study


def test_disjoint_census_reproduces_all_previous_observations():
    obs, previous = study.observations()
    assert set(obs) == set(range(200)) and len(previous) == 69
    assert len({r["source"] for r in obs.values()} - {""}) == 199
    _, matches = study.read_tables()
    result = [study.comparison(obs[i], datetime.fromisoformat(r["results_accepted_utc"]), date.fromisoformat(r["session"]))
              for i, r in enumerate(matches)]
    assert sum(bool(r["bounds"]) for r in result) == 190
    assert [i for i, r in enumerate(result) if r["decision"] == "earlier"] == [69, 99, 102, 126]
    assert [i for i, r in enumerate(result) if r["decision"] == "unknown"] == [3, 13, 26, 29, 30, 31, 59, 73, 85, 181]
    assert result[130]["relation"] == "later" and result[130]["bounds"] == ["2024-08-01"] * 2


def test_notices_do_not_establish_attachment_delivery():
    obs = study.observations()[0]
    assert obs[99]["event"] == "investor_day" and study.RELATED == {99, 119}
    assert obs[119]["event"] == "Q2_24_results"
    assert obs[31]["kind"] == "issuer_copy" and obs[31]["clock_et"] == ""
    assert obs[59]["kind"] == "unlocated"
    for i, change in [(31, dict(clock_et="16:15", zone="EST")), (59, dict(publication_day="2024-04-24")),
                      (13, dict(kind="wire")), (99, dict(issuer="")), (165, dict(wire="GlobeNewswire")),
                      (122, dict(source="https://www.globenewswire.com.invalid/story")), (17, dict(zone=""))]:
        with pytest.raises(DataQualityError):
            study.source(dict(obs[i], **change))


def test_net_and_continuing_are_different_fields():
    fields = study.verified(study.DOCS / study.FIELDS, study.FIELDS_SHA)
    readings = {k: v for r in fields for k, v in study.signed_cells(r).items()}
    assert len(readings) == 34
    assert readings[13, "total", "basic", "previous"] == Decimal("0.05")
    assert readings[13, "continuing_only", "basic", "previous"] == Decimal("-1.00")
    assert readings[28, "total", "diluted", "current"] == Decimal("-0.87")
    assert readings[191, "pre_split", "diluted", "current"] == Decimal("8.56")
    assert readings[191, "post_split", "diluted", "current"] == Decimal("0.86")
    assert not any(k[0] in (17, 122) and k[2] == "basic" for k in readings)
    by_number = {int(r["index"]): r for r in fields}
    for i, change in [(13, dict(group="three_first_two")), (17, dict(basic="1.00")),
                      (28, dict(diluted="(0.87)")), (106, dict(current="2024-06-30")),
                      (122, dict(basic="0.52")), (165, dict(previous="2024-06-30")), (191, dict(basis="total"))]:
        with pytest.raises(DataQualityError):
            study.signed_cells(dict(by_number[i], **change))
    with pytest.raises(DataQualityError):
        study.amounts(fields + [fields[-1]], [], {})
