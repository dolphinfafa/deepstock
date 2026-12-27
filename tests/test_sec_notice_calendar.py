"""Local SEC notice capture, role, chronology, duration and separate receipt controls."""
from datetime import datetime
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_notice_calendar as nt


EVENT = datetime.fromisoformat("2024-11-18T21:34:57+00:00")
CUTOFF = datetime.fromisoformat("2024-11-19T14:00:00+00:00")
DOC = "0000012345-24-000012"
PERIOD = "2024-09-30"


def raw(form="NT 10-Q", **updates):
    note = dict(accession=DOC, cik=12345, form=form, report_date=PERIOD, filing_date="2024-11-12",
                acceptance_bulk="2024-11-12T21:36:27.000Z", items_raw="", primary_document="report.htm",
                receipt="abc")
    return dict(note, **updates)


def calendar():
    return dict(i=1, anchor=dict(accepted=EVENT.isoformat(), cik=12345, accession=DOC),
                cutoff=CUTOFF.isoformat(), non_reliance=[], searches=[])


def test_notice_is_not_a_proxy_for_a_periodic_original():
    notice = nt.notice(raw(), 12345, [raw("10-K"), raw("10-Q", report_date="2024-09-28")], "utc")
    assert notice["target"] == "10-Q" and not notice["originals"]
    outcome = nt.align(calendar(), [["current", "10-Q", PERIOD, []]], [notice])
    seen, = outcome["matched"]
    assert seen["periodic"] is None and seen["timing"] == "prior_eligible" and seen["days"] == -6


def test_same_day_report_with_less_than_thirty_minutes_is_not_a_prior_filing():
    key = "0000012345-24-000015"
    report = raw("10-Q", acceptance_bulk="2024-11-18T21:05:08Z", filing_date="2024-11-18", accession=key)
    notice = nt.notice(raw("NT 10-Q/A"), 12345, [report], "utc")
    assert notice["originals"][0]["order"] == "later"
    observed = nt.align(calendar(), [["current", "10-Q", PERIOD, [key]]], [notice])["matched"][0]
    assert observed["timing"] == "prior_eligible"
    periodic = observed["periodic"]
    assert periodic["seconds_before_event"] == 1789 and periodic["timing"] == "prior_too_late"
    assert periodic["day_delta"] == 0 and periodic["lag_before_cutoff"]
    with pytest.raises(DataQualityError):
        nt.align(calendar(), [["current", "10-Q", PERIOD, []]], [notice])


def test_next_decision_and_unrelated_period_are_separate():
    notice = nt.notice(raw(filing_date="2024-11-19", acceptance_bulk=CUTOFF.isoformat()[:19] + "Z"),
                       12345, [], "utc")
    for term in (["current", "10-K", PERIOD, []], ["current", "10-Q", "2024-09-29", []]):
        result = nt.align(calendar(), [term], [notice])
        assert result["other"] == [DOC] and not result["matched"]
    confirmed = nt.align(calendar(), [["prior", "10-Q", PERIOD, []]], [notice])["matched"][0]
    assert confirmed["timing"] == "at_or_after_cutoff" and not confirmed["lag_before_cutoff"]
    assert confirmed["role"] == "prior"


def test_missing_period_and_file_day_shift_are_recorded():
    notice = nt.notice(raw(report_date=None, filing_date="2024-11-14"), 12345, [], "utc")
    assert not notice["period"] and notice["moved"] and not notice["originals"]
    assert not nt.align(calendar(), [["current", "10-Q", PERIOD, []]], [notice])["matched"]


@pytest.mark.parametrize("changes", [
    dict(cik=1), dict(form="10-Q"), dict(report_date="2024-11-13"), dict(filing_date="2024-11-01"),
    dict(accession="wrong"),
])
def test_issuer_clock_and_form(changes):
    with pytest.raises(DataQualityError):
        nt.notice(raw(**changes), 12345, [], "utc")


def test_duplicate_or_unrelated_original_is_not_used():
    for rows in ([raw("10-Q"), raw("10-Q")], [raw("10-K", cik=7)]):
        with pytest.raises(DataQualityError):
            nt.notice(raw(), 12345, rows, "utc")
    with pytest.raises(DataQualityError):
        nt.align(calendar(), [], [dict(cik=987)])


def test_original_calendar_and_recovered_reference_are_deduplicated():
    prior = calendar()
    quarter = dict(role="current", form="10-Q", end=PERIOD, originals=[])
    prior["searches"] = [dict(quarter, source="spacing")]
    extra = dict(i=1, accession=DOC, prior_calendar=nt.pin(prior), group="new_date",
                 searches=[quarter, dict(quarter, form="10-K")])
    assert nt.terms(prior, extra) == [["current", "10-Q", PERIOD, []]]
    extra["searches"][0]["originals"] = ["other"]
    with pytest.raises(DataQualityError):
        nt.terms(prior, extra)


def test_keep_every_in_range_form_before_extracting_notices():
    columns = {k: ["a", "b", "c", "d"] for k in nt.NAMES}
    columns["filingDate"] = ["2021-12-31", "2022-01-01", "2024-12-31", "2025-01-01"]
    assert nt.within(columns, 4)["items"] == ["b", "c"]
    with pytest.raises(DataQualityError):
        nt.within(columns, 3)
    with pytest.raises(DataQualityError):
        nt.within(dict(columns, items=[]))


def test_receipt_requires_exact_url_endpoint_digest_and_aware_observation(tmp_path):
    path = tmp_path / "raw"
    url = "https://data.sec.gov/submissions/CIK0000012345.json"
    meta = dict(provider="SEC", endpoint="submissions", origin="provider_response", market="US")
    version = "b" * 64

    class Store:
        def get(self, key):
            return dict(id=version, provider="SEC", contract=meta, origin="provider_response",
                        status="evidence", raw_sha256="c" * 64)

        def verified_path(self, manifest, layer):
            assert layer == "raw"
            return path

    evidence = dict(body="{}", url=url, http_status=200, observed_at=EVENT.isoformat())
    path.write_text(json.dumps(evidence))
    assert nt.receipt(Store(), version, url, "submissions")[0] == {}
    for inputs in ((version, url + "2", "submissions"), (version, url, "submissions-page"), ("x", url, "submissions")):
        with pytest.raises(DataQualityError):
            nt.receipt(Store(), *inputs)
    path.write_text(json.dumps(dict(evidence, observed_at=str(EVENT.replace(tzinfo=None)))))
    with pytest.raises(DataQualityError):
        nt.receipt(Store(), version, url, "submissions")
