"""Two event clocks, previous outlook days, document boundaries and manual context checks."""
from datetime import datetime

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_sec_notice_exhibits as attachments
from scripts import capture_sec_outlook_notices as primaries
from scripts import capture_sec_outlook_periodics as periodic
from scripts import report_sec_notice_context as context
from scripts import report_sec_outlook_notices as calendar


def notice(acc, at, form="8-K", filed=None):
    return dict(accession=acc, cik=1, form=form, accepted=at + "+00:00", filed=filed or at[:10],
                period="2023-12-31", items=["7.01", "8.01", "9.01"])


def timing(row, minute="2024-04-26T12:00:00+00:00"):
    return calendar.clocks(row, notice("prior", "2024-01-25T20:00:00"),
                           notice("current", "2024-04-26T13:00:00"), datetime.fromisoformat(minute))


@pytest.mark.parametrize("at,expected", [
    ("2024-01-24T20:00:00", None),
    ("2024-01-25T19:55:00", "prior_or_tied"),
    ("2024-01-25T20:00:00", "prior_or_tied"),
    ("2024-01-25T20:45:00", "earlier_day"),
    ("2024-02-01T15:12:00", "interior"),
    ("2024-04-25T21:30:00", "interior"),
    ("2024-04-26T11:55:00", "event_day_or_later"),
    ("2024-04-26T12:00:00", "between_event_clocks"),
    ("2024-04-26T12:59:59", "between_event_clocks"),
    ("2024-04-26T13:00:00", "at_or_after_both"),
    ("2024-04-27T15:05:00", None),
])
def test_exact_open_interior_and_both_boundaries(at, expected):
    timing_row = timing(notice("other", at))
    assert (timing_row and timing_row["label"]) == expected


@pytest.mark.parametrize("form", sorted(calendar.NOTICE | calendar.PERIODIC))
def test_announcement_items_and_amendments(form):
    state = timing(notice("other", "2024-02-12T17:00:00", form))
    assert state["label"] == "interior" and state["amendment"] == form.endswith("/A")
    assert state["focus"] == ["7.01", "8.01"] and state["before_release"] and state["before_sec"]


def test_release_and_sec_order_can_reverse():
    timing_row = timing(notice("other", "2024-04-26T13:05:00"), "2024-04-26T13:45:00+00:00")
    assert timing_row["label"] == "between_event_clocks"
    assert not timing_row["before_sec"] and timing_row["before_release"]


def test_public_clock_must_precede_release_strictly():
    row = notice("other", "2024-04-25T21:31:00", "8-K/A")
    assert timing(row)["public"] == "2024-04-26T10:00:00+00:00"
    assert timing(row, "2024-04-26T10:00:00+00:00")["label"] == "insufficient_lag"
    assert timing(row, "2024-04-26T10:00:01+00:00")["label"] == "interior"


def test_late_filing_of_prior_acceptance_remains_visible():
    row = notice("other", "2024-04-25T21:31:00", filed="2024-04-29")
    assert timing(row)["label"] == "event_day_or_later"


def test_lag_crosses_eastern_day():
    row = notice("other", "2024-04-26T03:45:00", "10-Q", filed="2024-04-25")
    assert timing(row, "2024-04-26T04:15:00+00:00")["label"] == "insufficient_lag"


@pytest.mark.parametrize("key,value", [("cik", 2), ("form", "6-K"), ("accepted", "2024-04-25T12:00:00")])
def test_changes_to_issuer_form_and_clock_rejected(key, value):
    row = notice("unrelated", "2024-04-25T12:00:00")
    row[key] = value
    with pytest.raises(DataQualityError):
        timing(row)


@pytest.mark.parametrize("key", ["prior", "current"])
def test_named_anchors_never_count_as_an_intervening_document(key):
    assert timing(notice(key, "2024-04-25T17:30:00")) is None


def test_aggregate_keeps_item_overlap_and_current_reports_distinct():
    rows = []
    for i, form in enumerate(["8-K", "8-K/A", "10-Q"]):
        r = notice(str(i), "2024-02-01T14:10:00", form)
        rows.append(dict(row=r, timing=timing(r)))
    data = calendar.summary([dict(notices=rows)])
    assert data["items"] == {"7.01": 2, "8.01": 2, "9.01": 2}
    assert data["total"] == data["unique"] == 3 and data["focus"] == 2
    assert data["current_by_case"] == [2] and data["amendments"] == 1


def test_missing_or_partial_queues_do_not_allow_acquisition():
    for module in (primaries, attachments, periodic):
        with pytest.raises(DataQualityError):
            module.choose([])


def test_an_event_day_periodic_does_not_open_current_results(monkeypatch):
    entry = notice("other", "2024-04-26T12:01:00", "10-Q")
    event = dict(i=65, cik=1, period="2024-03-30", notices=[dict(row=entry, timing=timing(entry), url="unused")])
    monkeypatch.setattr(periodic, "EXPECTED", {})
    assert periodic.choose([event]) == []


def test_each_exhibit_must_have_the_exact_visible_link():
    notices = []
    for i in range(17):
        name = attachments.TARGETS.get(i)
        links = [[name, "attachment", True]] * (6 if i == 3 else 1) if name else []
        req = notice(f"0000000001-24-{i:06d}", "2024-02-01T14:10:00")
        url = attachments.document_url(1, req["accession"], "primary.htm")
        notices.append(dict(request=dict(req, i=65, url=url), receipt=dict(url=url), links=links))
    expected = attachments.choose(notices)
    assert len(expected) == 5 and expected[1]["links"] == 6
    notices[0]["links"].append(["new991.htm", "another", True])
    with pytest.raises(DataQualityError):
        attachments.choose(notices)
    notices[0]["links"].clear()
    notices[2]["links"][0][-1] = False
    with pytest.raises(DataQualityError):
        attachments.choose(notices)


def test_different_fiscal_period_reference_kept_in_context():
    txt = "by the end of 2027, incremental run-rate core eps, not a gaap measure. non-gaap outlook."
    req = dict(request=dict(i=121, accession="doc", accepted="2024-06-24T20:00:00+00:00"))
    entry = context.annotate(121, *context.OTHER[7], txt, req, "2026-12-27T12:00:00+00:00")
    assert entry["role"] == "long_term_core_eps" and len(entry["locations"]["guidance"]) == 1
    assert "value" not in entry and "price" not in entry
    with pytest.raises(DataQualityError):
        context.annotate(121, *context.OTHER[7], txt.replace("2027", "2024"), req, "2026-12-27T12:00:00+00:00")


@pytest.mark.parametrize("case,body,stamp", [
    (66, "guide", "2026-12-27T12:00:00+00:00"), (65, "", "2026-12-27T12:00:00+00:00"),
    (65, "guide", "2024-04-01T12:00:00+00:00"),
])
def test_label_receipt_and_issuer_validation(case, body, stamp):
    req = dict(request=dict(i=65, accession="doc", accepted="2024-04-02T20:00:00+00:00"))
    with pytest.raises(DataQualityError):
        context.annotate(case, "test", "guide", body, req, stamp)
