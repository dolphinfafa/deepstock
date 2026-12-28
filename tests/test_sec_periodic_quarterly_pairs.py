import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_periodic_quarterly_pairs import clocks, comparison, revised


def test_only_earlier_amendments_can_precede_current():
    current = "2024-09-01T00:00:00+00:00"
    amendments = [
        dict(original="earlier", accepted="2024-08-31T23:59:59+00:00"),
        dict(original="current", accepted="2024-08-31T20:00:00-04:00"),
        dict(original=None, accepted="2024-08-31T00:00:00+00:00"),
    ]
    result = clocks(["current", "earlier"], amendments, current)
    assert [(r["position"], r["before_current"]) for r in result] == [(1, True), (0, False)]


@pytest.mark.parametrize("same,long,discussion,valid,expect", [
    (True, True, True, True, (True, True, True)),
    (True, True, False, True, (True, True, False)),
    (False, True, True, True, (True, False, False)),
    (True, False, True, True, (False, False, False)),
    (True, True, True, False, (False, False, False)),
])
def test_revised_gates_preserve_fiscal_identity_and_length(same, long, discussion, valid, expect):
    report = dict(same=same, details=dict(flags=dict(risk_long=long, mdna_linked=discussion)))
    rows = [dict(revised=dict(status="both")), dict(revised=dict(status="both" if valid else "no_caption"))]
    result = revised(report, rows, "revised")
    assert (result["qualified"], result["risk"], result["both"]) == expect


def test_cannot_remove_a_previously_verified_section(monkeypatch):
    report = dict(same=True, details=dict(flags=dict(risk_long=1, risk_linked=True, mdna_linked=False)),
                  risk=True, both=False)
    monkeypatch.setattr("scripts.report_sec_periodic_quarterly_pairs.review", lambda *args: report)
    missing = dict(original=dict(status="both"), revised=dict(status="no_caption"), status="long")
    with pytest.raises(DataQualityError):
        comparison({}, {}, (), [missing, missing], report)
    with pytest.raises(DataQualityError):
        comparison({}, {}, (), [missing, missing], {"different": True})
