"""Never relabel an assigned office after reading a later amendment."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_us_h2_amendment_candidates as report


def test_competing_primary_cannot_inherit_assignment():
    flags = [dict(flags=dict(same_day=True, cover=dict(flag=False)))]
    old = dict(links=flags, filing="origin")
    prior = dict(flags=flags, assignment=[dict(office="ceo")])
    rows = [dict(origin=orig, item=True, source=str(orig), tests=dict.fromkeys(report.RULES, not orig))
            for orig in [True, False]]
    entry = dict(input=report.pin(flags[0]), same_day=True, flag=False, candidates=rows)
    evidence = dict(source=report.pin("origin"), amendments=[entry])
    result = report.join(old, prior, evidence)
    assert result["links"][0]["all"]["period_extended"] == "different"
    assert result["assignments"] == prior["assignment"]
    assert report.counts(dict(records=[result]))["ceo"]["hidden"] == 0
    with pytest.raises(DataQualityError):
        report.join(old, prior, dict(evidence, source="changed"))
    entry["same_day"] = False
    with pytest.raises(DataQualityError):
        report.join(old, prior, evidence)
