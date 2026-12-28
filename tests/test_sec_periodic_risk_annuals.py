"""No source selection by nearest year or substitution of unavailable annual filings."""
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError


from scripts import capture_sec_periodic_risk_annuals as annual


Q = dict(form="10-Q", cik=14, period="2023-03-31", accepted="2023-05-02T15:00:00+00:00", filed="2023-05-02")
A = dict(form="10-K", cik=14, period="2022-12-31", accepted="2023-02-02T15:00:00+00:00", filed="2023-02-02",
         accession="a", url="a.htm")
REF = dict(selection=annual.pin(Q), label="unique", latest=True, retained=True, annual=A)


def test_strict_annual_selection():
    assert annual.candidate(Q, REF, {14: {"a": A}}, {A["url"]: A}) == A
    absent = dict(REF, label="unmatched", annual=None)
    assert annual.candidate(Q, absent, {}, {}) is None
    for change in (dict(selection="other"), dict(latest=False), dict(retained=False), dict(label="undated")):
        with pytest.raises(DataQualityError):
            annual.candidate(Q, dict(REF, **change), {14: {"a": A}}, {A["url"]: A})


@pytest.mark.parametrize("change", [dict(form="10-K/A"), dict(cik=42), dict(period=Q["period"]),
                                    dict(filed=Q["filed"]), dict(accepted=Q["accepted"])])
def test_no_missing_year_or_other_filer_fallback(change):
    with pytest.raises(DataQualityError):
        annual.candidate(Q, REF, {14: {"a": dict(A, **change)}}, {A["url"]: A})


def test_prior_inventory_does_not_consume_request_budget(monkeypatch):
    queue = dict(order=["c", "d"], found={"a": "one"})
    monkeypatch.setattr(annual, "QUEUE", annual.pin(queue))
    assert annual.stage_urls(queue, 2) == ["c", "d"]
    with pytest.raises(DataQualityError):
        annual.stage_urls(queue, True)
    with pytest.raises(DataQualityError):
        annual.stage_urls(dict(queue, order=["d", "c"]), 2)
    queue["found"]["c"] = "two"
    monkeypatch.setattr(annual, "QUEUE", annual.pin(queue))
    with pytest.raises(DataQualityError):
        annual.stage_urls(queue, 2)


def test_failed_attempt_stops_acquisition(tmp_path):
    row = dict(annuals={"a": A}, order=["a"])
    assert annual.files(tmp_path, row, collecting=True) == set()
    annual.write_json(tmp_path / "attempts" / (annual.pin(A)+".json"), {})
    with pytest.raises(DataQualityError):
        annual.files(tmp_path, row, collecting=True)
    with pytest.raises(DataQualityError):
        annual.files(tmp_path, dict(annuals={}, order=[]), collecting=True)


def test_time_gate_and_storage_reserve(tmp_path, monkeypatch):
    good = datetime(2026, 12, 28, 2, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(annual.shutil, "disk_usage", lambda p: SimpleNamespace(free=13*2**30))
    annual.reserve(tmp_path, 1, good)
    for remaining, received in ((0, good), (101, good), (1, annual.END), (1, good.replace(tzinfo=None))):
        with pytest.raises(DataQualityError):
            annual.reserve(tmp_path, remaining, received)


def test_check_site_receipt_time_and_identity(monkeypatch):
    valid = dict(facts=[["form", "10-K"], ["cik", "14"], ["period", A["period"]]], text="Report")
    monkeypatch.setattr(annual, "structural", lambda b: valid)
    ref = dict(observed_at=Q["accepted"], url=A["url"])
    assert annual.verify("", ref, A)["identity"] == "single"
    for other in (dict(url="other.htm"), dict(observed_at=A["accepted"])):
        with pytest.raises(DataQualityError):
            annual.verify("", dict(ref, **other), A)
    with pytest.raises(DataQualityError):
        annual.verify("", ref, dict(A, cik=42))


def test_one_sided_coverage_is_not_a_pair():
    item = dict(original=False, identity="single", receipt=dict(observed_at=Q["accepted"]))
    record = dict(records={"a": item, "b": item}, links={"q1": "a", "q2": "b", "q3": "d"},
                  events=[dict(status="quarterly", annuals=keys) for keys in (["a", "b"], ["a", None], [None, "d"])])
    counts = annual.counts(record)
    assert counts["links"] == 2 and counts["both"] == counts["one"] == counts["neither"] == 1
