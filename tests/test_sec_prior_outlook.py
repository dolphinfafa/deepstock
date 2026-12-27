"""Synthetic issuer, fiscal period, timing, release and accounting checks for prior outlooks."""
import csv
from datetime import datetime, timedelta, timezone
import gzip

import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.provenance import text_sha256
from scripts import capture_sec_intervening_exhibits as receipt
from scripts import capture_sec_prior_outlook as primary
from scripts import capture_sec_prior_releases as releases
from scripts import report_sec_prior_outlook as outlook
from scripts import report_sec_prior_outlook_calendar as timing


def documents():
    with outlook.ANNOTATIONS.open(encoding="ascii", newline="") as stream:
        return {int(v["index"]): v for v in csv.DictReader(stream)}


def test_fixed_public_source_rows():
    rows = documents()
    assert tuple(rows) == timing.CASES and text_sha256(outlook.ANNOTATIONS) == outlook.TABLE
    result = {i: outlook.fields(i, row) for i, row in rows.items()}
    assert [i for i in result if result[i]["revenue"]] == [65, 129, 186]
    assert [i for i in result if result[i]["gaap"]] == [65]
    assert [i for i in result if result[i]["adjusted"]] == [65, 186]
    for name, item in zip(releases.NAMES, rows.values(), strict=True):
        assert timing.document_url(int(item["cik"]), item["accession"], name) == item["source"]
        assert outlook.quarter(item["target_fiscal"]) == 1 + outlook.quarter(item["prior_fiscal"])


@pytest.mark.parametrize(("ix", "key", "bad"), [
    (65, "gaap_eps_usd", "0.25"), (65, "revenue_low_usd_million", "12.2"), (65, "condition", "annual_only"),
    (65, "gaap_eps_usd", "0.13"), (65, "adjusted_eps_high_usd", ""),
    (95, "gaap_eps_usd", "6.45"), (120, "adjusted_eps_low_usd", "6.30"),
    (121, "gaap_eps_usd", "4.25"), (124, "adjusted_eps_high_usd", "8.10"),
    (129, "gaap_eps_usd", "0.64"), (129, "revenue_high_usd_million", "1.65"),
    (186, "gaap_eps_usd", "0.80"), (186, "adjusted_eps_high_usd", "3.65"),
    (186, "revenue_high_usd_million", "3902.2"), (188, "gaap_eps_usd", "0.25"),
    (188, "gaap_eps_usd", "NaN"), (188, "condition", "adjusted"),
])
def test_no_annual_substitution_loss_sign_change_or_imputation(ix, key, bad):
    changed = dict(documents()[ix], **{key: bad})
    with pytest.raises(DataQualityError):
        outlook.fields(ix, changed)


def test_quarter_forms_and_real_dates():
    item = documents()[186]
    cutoff = datetime(2024, 11, 27, 14, tzinfo=timezone.utc)
    reports = [dict(cik=1535527, accession=k, form="10-Q", period=d,
                    accepted=f"{filed}T11:00:00+00:00", filed=filed)
               for k, d, filed in (("first", "2024-07-31", "2024-08-29"), ("last", "2024-10-31", "2024-11-27"))]
    assert outlook.periods(item, reports[::-1], cutoff) == ["first", "last"]
    for row in (dict(item, prior_fiscal="2024Q2"), dict(item, target_fiscal="2025Q4"),
                dict(item, prior_end="2024-07-30"), dict(item, target_end="2025-01-31"),
                dict(item, target_fiscal="2024Q5")):
        with pytest.raises(DataQualityError):
            outlook.periods(row, reports, cutoff)
    for alt in (reports[:1], reports + [dict(reports[0], form="10-Q/A")],
                [dict(reports[0], form="10-K"), reports[1]], [reports[0], dict(reports[1], cik=10)],
                [reports[0], dict(reports[1], accepted=cutoff.isoformat())]):
        with pytest.raises(DataQualityError):
            outlook.periods(item, alt, cutoff)


def test_empty_outlook_and_hidden_forecast_are_different_from_visible_text():
    text = "<html><body>Apple reports third quarter results <b hidden>guidance</b> " \
           "fiscal 2024 third quarter ended June 29, 2024</body></html>"
    assert len(outlook.anchors(188, outlook.visible(text))) == 2
    with pytest.raises(DataQualityError):
        outlook.anchors(188, outlook.visible(text.replace(" hidden", "")))
    assert "fourthquarter" not in outlook.visible("<p>2024</p><p style='display:none'>fourth quarter</p>")


def test_revenue_midpoint_and_negative_sign_are_required():
    page = "Business Outlook first quarter of 2024 Q1 2024 GAAP non-GAAP revenue $12.2-13.2 billion " \
           "Intel-diluted $(0.25) $0.13 at the mid-point of the revenue range"
    assert len(outlook.anchors(65, outlook.normalized(page))) == 6
    for text in (page.replace("(0.25)", "0.25"), page.replace("0.13", "0.25"),
                 page.replace("mid-point", "end"), page.replace("first quarter", "full year")):
        with pytest.raises(DataQualityError):
            outlook.anchors(65, outlook.normalized(text))


def filing(name="result", day="2024-04-25", at="14:00:00"):
    return dict(cik=123, accession=name, form="8-K", items=["2.02"], filed=day, accepted=f"{day}T{at}+00:00")


def test_calendar_preserves_amendment_without_using_it_and_rejects_same_day():
    target = filing()
    mark = datetime.fromisoformat(target["accepted"])
    first = (mark - timedelta(days=150)).date().isoformat()
    too_early = (mark - timedelta(days=151)).date().isoformat()
    others = [target, filing("same_day"), filing("outside", too_early), filing("first", first),
              dict(filing("nonresults", "2024-03-06"), items=["5.02"]),
              dict(filing("amend", "2024-03-04"), items=["5.02", "9.01"], form="8-K/A")]
    records = timing.search(others, target, mark, mark)
    assert [r["row"]["accession"] for r in records] == ["first", "amend", "same_day"]
    assert [r["eligible"] for r in records] == [True, False, False]
    assert records[0]["days"] == 150 and records[-1]["same_day"]
    with pytest.raises(DataQualityError):
        timing.search(others + [others[3]], target, mark, mark)


def test_prior_period_must_precede_both_announcement_clocks():
    target = filing()
    mark = datetime.fromisoformat(target["accepted"])
    prior = filing("previous", "2024-04-23")
    assert not timing.search([prior], target, mark, mark - timedelta(days=2))[0]["eligible"]
    assert not timing.search([prior], target, mark, mark - timedelta(days=2) + timing.LAG)[0]["eligible"]
    for change in (dict(prior, cik=999), dict(prior, accepted="2024-04-23T14:00:00")):
        with pytest.raises(DataQualityError):
            timing.search([change], target, mark, mark)


def test_release_selection_uses_only_matching_visible_links_and_one_source():
    prior, originals = [], []
    for i, name in zip(timing.CASES, releases.NAMES, strict=True):
        row = documents()[i]
        request = dict(i=i, cik=int(row["cik"]), accession=row["accession"], accepted="2024-02-02T10:00:00+00:00",
                       filed=row["filed"], form="8-K", url=row["source"].rsplit("/", 1)[0] + "/file.htm")
        item = dict(row=dict(request, items=["2.02"]), eligible=True, results=True, sample=None,
                    held_exhibit_record=False, held_primary=False, url=request["url"])
        prior.append(dict(i=i, cik=request["cik"], anchor={"accession": "a"}, calendar=[item]))
        originals.append(dict(request=request, receipt=dict(url=request["url"]),
                              links=[[name, "a", True], [name, "b", True], ["ignore.htm", "z", False]]))
    assert primary.chosen(prior) == [o["request"] for o in originals]
    assert sum(r["links"] for r in releases.choose(originals)) == 16
    for key, new in (("eligible", False), ("held_exhibit_record", True), ("sample", 1), ("held_primary", True)):
        changed = dict(prior[0], calendar=[dict(prior[0]["calendar"][0], **{key: new})])
        with pytest.raises(DataQualityError):
            primary.chosen([changed, *prior[1:]])
    for links in ([], [["unrelated.htm", "text", True]], originals[0]["links"] + [["extra.htm", "x", True]]):
        with pytest.raises(DataQualityError):
            releases.choose([dict(originals[0], links=links), *originals[1:]])


def test_saved_release_cannot_be_substituted_across_endpoint_types(tmp_path):
    row = {"accepted": "2024-02-01T10:00:00+00:00", "url": "https://www.sec.gov/Archives/example.htm"}
    data = dict(url=row["url"], observed_at="2026-12-26T00:00:00+00:00", body="<html>Prior</html>", http_status=200)
    file = tmp_path / (receipt.pin(row) + ".json.gz")
    for tag in (releases.ENDPOINT, receipt.ENDPOINT):
        payload = receipt.canonical(dict(provider="SEC", endpoint=tag, source=row, data=data))
        file.write_bytes(gzip.compress(payload, mtime=0))
        assert receipt.version(tmp_path, row, expected=tag)[0] == data["body"]
        if tag == receipt.ENDPOINT:
            assert receipt.version(tmp_path, row)[0] == data["body"]
        else:
            with pytest.raises(DataQualityError):
                receipt.version(tmp_path, row)
    with pytest.raises(DataQualityError):
        receipt.version(tmp_path, row, expected="wrong")
