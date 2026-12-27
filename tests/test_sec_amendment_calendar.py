"""Synthetic controls for SEC calendar clocks, amendments, publication limits and retained primary receipts."""
from datetime import date, datetime, timedelta, timezone
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_amendment_calendar as calendar
from scripts import report_sec_nonreliance_context as context


EVENT = datetime.fromisoformat("2024-01-30T21:08:00+00:00")
CUTOFF = datetime.fromisoformat("2024-01-31T14:00:00+00:00")


def record(key=1, form="10-Q", when=EVENT, end="2023-12-31", items="", issuer=8324):
    return dict(accession=f"0000008324-24-{key:06d}", form=form, acceptance_bulk=when.strftime("%Y-%m-%dT%H:%M:%SZ"),
                filing_date=when.date().isoformat(), report_date=end, cik=issuer, items_raw=items,
                primary_document="issuer.htm")


def timed(*args, **kwargs):
    return calendar.timed(record(*args, **kwargs), 8324, "utc")


@pytest.mark.parametrize(("when", "outcome"), [
    (EVENT - timedelta(days=1), "prior_eligible"),
    (EVENT - timedelta(hours=3), "prior_too_late"),
    (EVENT, "simultaneous"),
    (EVENT + timedelta(seconds=1), "after_before_cutoff"),
    (CUTOFF, "at_or_after_cutoff"),
])
def test_exact_clock_boundaries(when, outcome):
    assert calendar.event_window(when, when.date(), EVENT, CUTOFF) == outcome


def test_prior_lag_requires_strictly_earlier_filing_day_and_instant():
    after_midnight = datetime(2024, 2, 1, 5, 20, tzinfo=timezone.utc)
    boundary = after_midnight - calendar.LAG
    yesterday = date(2024, 1, 31)
    assert calendar.event_window(boundary, yesterday, after_midnight, after_midnight + calendar.LAG) == "prior_too_late"
    assert calendar.event_window(boundary - timedelta(seconds=1), yesterday, after_midnight,
                                 after_midnight + calendar.LAG) == "prior_eligible"
    for bad in (after_midnight.replace(tzinfo=None), after_midnight.astimezone(timezone(timedelta(hours=3)))):
        with pytest.raises(DataQualityError):
            calendar.event_window(bad, yesterday, after_midnight, after_midnight + calendar.LAG)
    with pytest.raises(DataQualityError):
        calendar.event_window(EVENT, EVENT.date(), EVENT, EVENT)


@pytest.mark.parametrize("bad", [
    {"filing_date": "2024-01-20"}, {"report_date": "2024-01-30"}, {"cik": 1},
    {"accession": "ticker"}, {"form": "6-K"}, {"filing_date": "2025-01-02"},
])
def test_wrong_period_and_clock(bad):
    with pytest.raises(DataQualityError):
        calendar.timed(dict(record(), **bad), 8324, "utc")


def test_backdated_exception_cannot_swallow_other_notices():
    issued = datetime(2023, 2, 17, 12, 22, 18, tzinfo=timezone.utc)
    original = dict(record(form="8-K", issuer=916365, items="5.02,9.01", when=issued, end="2023-02-09"),
                    accession=calendar.OMIT, filing_date="2023-02-09")
    assert calendar.excluded(original, set(), "utc")
    assert not calendar.excluded(dict(original, accession="0000916365-23-000038"), set(), "utc")
    for case, events in [(dict(original, items_raw="2.02"), set()), (original, {calendar.OMIT}),
                         (dict(original, cik=1), set()), (dict(original, report_date="2023-02-08"), set())]:
        with pytest.raises(DataQualityError):
            calendar.excluded(case, events, "utc")


def test_identical_end_does_not_make_a_quarter_an_annual_filing():
    annual, quarter = timed(1, "10-K"), timed(2)
    changed = timed(3, "10-Q/A", EVENT + timedelta(days=7))
    def locate(group):
        return calendar.related(group, 8324, "10-Q", quarter["period"], EVENT, CUTOFF)

    assert locate([annual, changed])["amendments"][0]["link"] == "missing"
    found = locate([annual, changed, quarter])
    assert found["originals"] == [quarter["accession"]] and found["amendments"][0]["link"] == "unique"
    calendar.verify_original(quarter, found)
    assert locate([quarter, changed, timed(4)])["amendments"][0]["link"] == "ambiguous"
    assert locate([timed(5, "10-Q/A"), quarter])["amendments"][0]["link"] == "missing"
    for bad in ([quarter, quarter], [dict(quarter, cik=7)]):
        with pytest.raises(DataQualityError):
            locate(bad)


def test_issuer_context_and_result_date_use_distinct_filters():
    a = timed(1, "8-K", items="2.02,9.01")
    b = timed(2, "8-K/A", EVENT + timedelta(hours=1), items="2.02, 9.01")
    c = timed(3, "8-K/A", EVENT + timedelta(hours=2), end="2023-12-30", items="2.02,4.02")
    d = timed(4, "8-K", EVENT - timedelta(days=365), end="2023-01-25", items="4.02")
    e = timed(5, "8-K", EVENT - timedelta(days=366), end="2023-01-24", items="4.02")
    out = calendar.notices([a, b, c, d, e], a, EVENT, CUTOFF)
    assert [v["day_delta"] for v in out["non_reliance"]] == [0, -365]
    assert [v["record"] for v in out["same_day_item"]] == [b]
    with pytest.raises(DataQualityError):
        calendar.notices([a, dict(c, cik=7)], a, EVENT, CUTOFF)


def test_censoring_counts_events_and_documents_once():
    def make(i, day):
        start = datetime(2024, 12, day, 18, tzinfo=timezone.utc)
        first = timed(1, "8-K", start)
        history = [calendar.stamp(timed(j + 2, "8-K", start + timedelta(days=delta)), start,
                                   start + timedelta(hours=8)) for j, delta in enumerate((-1, 0, 29))]
        search = dict(source="frozen", role="current", amendments=history)
        return dict(i=i, anchor=first, searches=[search, search], non_reliance=history, same_day_item=[])

    sample = [make(0, 1), make(1, 2)]
    report = calendar.horizon(sample, 30)["all"]
    assert report["events"] == report["amendments"]["documents"] == report["amendments"]["events"] == 1
    assert report["non_reliance"]["indices"] == [0]
    assert calendar.horizon(sample, 90)["all"]["events"] == 0


@pytest.mark.parametrize("case", [9, 92, 175])
def test_local_notice_scope_is_not_inferred_from_item_tag(case):
    label, words = context.CONTEXT[case]
    assert context.scope(case, "  ".join(words))["description"] == label
    for bad in ("4.02", " ".join(words[:-1]), " ".join(reversed(words))):
        with pytest.raises(DataQualityError):
            context.scope(case, bad)


def test_primary_identity_and_observation_have_to_survive_a_second_read(tmp_path, monkeypatch):
    rec = timed(1, "8-K", items="4.02")
    key = rec["accession"]
    url = context.document_url(rec["cik"], key, "sample.htm")
    path = tmp_path / "documents" / key[:10] / (key + ".json.gz")
    path.parent.mkdir(parents=True)
    content = " ".join(context.CONTEXT[9][1])
    sample = dict(accession=key, url=url, items=rec["items"], cik=rec["cik"], text=content, capture_version="v",
                  observed_at=CUTOFF.isoformat(sep=" "))
    monkeypatch.setattr(context, "verified", lambda *args: ("body", dict(observed_at=CUTOFF.isoformat())))
    monkeypatch.setattr(context.rules, "html_to_text", lambda text: content)
    monkeypatch.setattr(context.rules, "item_section", lambda text, key: text)
    def load(**change):
        path.write_bytes(gzip.compress(json.dumps(dict(sample, **change)).encode()))
        return context.primary(9, rec, url, tmp_path, object())

    assert load()["original"] == context.pin(sample)
    for changed in (dict(text="other"), dict(observed_at=EVENT.isoformat()), dict(cik=9),
                    dict(items=["5.02"]), dict(url=url + "a")):
        with pytest.raises(DataQualityError):
            load(**changed)
