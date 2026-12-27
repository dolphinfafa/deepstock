"""Header aliases and distinct registrants on the original clock."""
from collections import defaultdict

import pytest

from deepstock.data.sec_edgar import parse_filing_header
from deepstock.data.store import DataQualityError
from scripts.report_us_feed_registrants import accumulate, check_caption, party_rows

A = "0000000031-26-000001"
STAMP = "2026-12-08T13:50:00+00:00"


def packet(label):
    body = (
        "<ACCEPTANCE-DATETIME>20261208084000\n"
        f"ACCESSION NUMBER:\t{A}\nCONFORMED SUBMISSION TYPE:\t8-K\nFILED AS OF DATE:\t20261208\n"
        f"ITEM INFORMATION:\t{label}\r\nFILER:\nCENTRAL INDEX KEY:\t0000000031\n"
    )
    r = parse_filing_header(body, A)
    rec = dict(r, filer_ciks=[31], capture_raw_sha256="a"*64, accession=A,
               captured_at_utc=STAMP, replay_status=r["status"])
    return rec, dict(body=body, observed_at=STAMP, http_status=200)


@pytest.mark.parametrize("label, expected", [
    ("Cost Associated with Exit or Disposal Activities", "2.05"),
    ("Material Modifications to Rights of Security Holders", "3.03"),
    ("Shareholder Nominations Pursuant to Exchange Act Rule 14a-11", "5.08"),
    ("  ", "blank"),
])
def test_item_is_evidence_only(label, expected):
    rec, doc = packet(label)
    result = check_caption(rec, doc)
    assert result["item"] == expected
    assert result["lines"] == 1
    assert (result["status"] == "unparsed") == (expected == "blank")


def test_unknown_and_transport_failures_are_not_aliases():
    rec, doc = packet("unknown")
    with pytest.raises(DataQualityError, match="error"):
        check_caption(rec, doc)
    with pytest.raises(DataQualityError, match="original"):
        check_caption(rec, dict(doc, http_status=403))
    with pytest.raises(DataQualityError, match="original"):
        check_caption(rec, dict(doc, observed_at="2026-12-08T13:50:01+00:00"))


def test_distinguish_in_poll_duplicate_and_shared_accession():
    lines = [dict(accession=A, cik=c, form="8-K") for c in (1, 2, 2)]
    facts = {A: ["8-K"]}
    items, more, duplicates = party_rows(lines, facts)
    assert (more, duplicates) == (1, 1)
    assert items == {A: [[1, 1], [2, 2]]}
    with pytest.raises(DataQualityError, match="issuer"):
        party_rows([dict(lines[0], cik=True)], facts)
    with pytest.raises(DataQualityError, match="issuer"):
        party_rows([dict(lines[0], form="8-K/A")], facts)


def test_party_change_is_not_a_second_receipt():
    spans, parties = defaultdict(list), defaultdict(list)
    for i, labels in enumerate(([[1, 1]], [[1, 1]], [[2, 1]])):
        accumulate({A: labels}, i+21, i, spans, parties)
    assert spans[A] == [[0, 2]]
    assert parties[A] == [[21, 22, [[1, 1]]], [23, 23, [[2, 1]]]]
    with pytest.raises(DataQualityError, match="Duplicate"):
        accumulate({A: [[1, 1]]}, 24, 2, spans, parties)
