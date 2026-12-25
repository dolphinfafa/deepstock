"""No external datasets or event outcomes in the departure-context controls."""
import gzip
from hashlib import sha256
import json

import pytest

from deepstock.data.store import DataQualityError
from deepstock.strategies.us.sec_events import rules
from scripts.build_sec_event_history import document_url
from scripts.report_sec_departure_context import (
    USECOLS, check_identity, checked_section, context, original_text,
)


def test_negation_requires_whitespace_and_counts_occurrences_separately():
    stem = "The chief financial officer resigned. There was "
    for cue in ("no", "not", "never", "without"):
        result, terms = context(stem + cue + " such disagreement.")
        assert terms == {"disagreement"}
        assert result["negative_any"] == result["negative_all"] == 1
    mixed, _ = context(stem + "no disagreement, but a second disagreement.")
    assert mixed["negative_any"] == 1 and not mixed["negative_all"]
    other, _ = context(stem + "no disagreement. The decision was effective immediately.")
    assert not other["only_disagreement"] and not other["negative_any"]
    assert context(stem + "no " + "word " * 9 + "disagreement")[0]["negative_all"]
    assert not context(stem + "no " + "word " * 10 + "disagreement")[0]["negative_all"]
    for token in ("no. ", "not, ", "no one-sided ", "unknown ", "no 12 "):
        assert not context(stem + token + "disagreement")[0]["negative_any"]


def test_termination_can_be_both_the_departure_and_the_marker():
    stem = "A CFO payment is due "
    result, terms = context(stem + "if employment is terminated for cause.")
    assert terms == {"terminated", "for cause"}
    assert result["only_termination"] == result["conditional_all"] == result["same_line"] == 1
    example = stem + "if " + "word " * 12 + "terminated for cause."
    result, _ = context(example)
    assert result["conditional_any"] and not result["conditional_all"]
    assert not context(stem + "if " + "word " * 13 + "terminated.")[0]["conditional_any"]
    assert not context(stem + "if dismissed for cause by the interim chief.")[0]["only_termination"]
    split, markers = context("CEO and CFO\nThe agreement was terminated for\ncause.")
    assert split["both_roles"] == 1 and not split["same_line"] and "for cause" in markers
    with pytest.raises(DataQualityError):
        context("A director resigned after a disagreement.")


def test_exact_stored_fields_and_section_boundary():
    text = ("Item 5.02\nOur CFO resigned for personal reasons unrelated to any disagreement.\n"
            "Item 9.01\nThe contract may be terminated effective immediately.")
    saved = {"rule_" + k: str(v) for k, v in rules.departure_rule(text).items()}
    assert context(checked_section(text, saved))[1] == {"disagreement"}
    with pytest.raises(DataQualityError):
        checked_section(text, dict(saved, rule_roles="ceo"))
    with pytest.raises(DataQualityError):
        checked_section(text.replace("5.02", "5.01"), saved)
    assert set(USECOLS) == {"accession", "cik", "form", "session", "filing_date", "primary_document"} | set(saved)


def test_shared_accession_needs_both_submission_histories_and_exact_primary(tmp_path):
    acc = "0000000001-20-000012"
    row = dict(cik="2", accession=acc, form="8-K", filing_date="2020-03-04",
               primary_document="issuer.htm", session="2020-03-05")
    template = dict(row, items_raw="5.02,9.01", acceptance_bulk="2020-03-04T22:00:00Z",
                    report_date="2020-03-03")
    directory = tmp_path / "submissions"
    directory.mkdir()

    def save(cik, **fields):
        data = {"cik": cik, "rows": [dict(template, cik=cik, **fields)]}
        (directory / f"{cik}.json").write_text(json.dumps(data))

    save(2)
    save(1)
    url = document_url(1, acc, "issuer.htm")
    when = "2026-12-10T10:00:00+00:00"
    saved = dict(cik=1, accession=acc, items=["5.02"], url=url, text="From the original document.",
                 observed_at=when, capture_version="test")
    assert check_identity(tmp_path, row, saved)[:2] == (2, 1)
    for delta in ({"items_raw": "2.02"}, {"form": "8-K/A"}, {"filing_date": "2020-03-05"},
                  {"report_date": "2020-03-04"}, {"acceptance_bulk": "2020-03-04T22:00:01Z"},
                  {"primary_document": "other.htm"}):
        save(1, **delta)
        with pytest.raises(DataQualityError):
            check_identity(tmp_path, row, saved)
    save(1)
    with pytest.raises(DataQualityError):
        check_identity(tmp_path, row, dict(saved, url=document_url(2, acc, "issuer.htm")))
    folder = tmp_path / "documents" / acc[:10]
    folder.mkdir(parents=True)
    (folder / (acc + ".json.gz")).write_bytes(gzip.compress(json.dumps(saved).encode()))
    raw = tmp_path / "capture.json"
    response = dict(body="<p>From the original document.</p>", url=url, observed_at=when, http_status=200)

    class Local:
        def get(self, version):
            return dict(id=version, provider="SEC", origin="provider_response",
                        contract={"provider": "SEC", "endpoint": "filing-primary-document"},
                        raw_sha256=sha256(raw.read_bytes()).hexdigest())

        def verified_path(self, manifest, layer):
            assert layer == "raw"
            return raw

    raw.write_text(json.dumps(response))
    assert original_text(tmp_path, Local(), row)[0] == saved["text"]
    for change in ({"http_status": 404}, {"url": url + "other"}, {"body": "changed"},
                   {"observed_at": "2026-12-10T10:01:00+00:00"}):
        raw.write_text(json.dumps(dict(response, **change)))
        with pytest.raises(DataQualityError):
            original_text(tmp_path, Local(), row)
    with pytest.raises(DataQualityError):
        original_text(tmp_path, Local(), dict(row, session="2025-01-02"))
