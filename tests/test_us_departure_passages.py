"""Verify evidence on the intended accession and never treat body-only support as section evidence."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_departure_passages as trace
from scripts.report_us_departure_sample import normalize

A = "0000012345-24-000001"
KEY = ["0000012345", A, "2024-01-24"]
S = normalize("A possible separation following a voluntary termination is described here.")
B = normalize("Notice concerning a different borrower and the terms of an acquisition.")
M = normalize("A passage found in neither of the two original sources.")


def source():
    row = dict(filing=KEY, body=trace.pin(S+B), section=trace.pin(S))
    row.update({k: k == "conditional" for k in trace.GROUPS})
    req = [KEY, trace.fingerprint(A, "section", S), sorted(trace.fingerprint(A, "support", x) for x in (S, B, M))]
    return row, req, (S, S+B)


def test_section_full_filing_and_no_match_are_separate():
    out = trace.compare(*source())
    assert out["equal"] and out["groups"] == ["conditional"]
    assert set(out["passages"]) == {"section", "body", "unverified"}
    result = trace.counts([out, dict(out, passages=["body"]), dict(out, passages=["unverified"]), dict(out, passages=[])])
    flags = result["observations"]
    assert flags["filings"] == 4 and flags["queries"] == 3 and flags["other_only"] == 1
    assert flags["anywhere"] == 2 and flags["all_verified"] == 1 and flags["none_verified"] == 1
    assert result["distinct_within_filing"] == {"section": 1, "body": 2, "unverified": 2}


def test_no_truncation_or_transfer_to_another_accession():
    keys = [trace.fingerprint(A, "support", S)]
    assert not trace.contained(A, S[:-1], keys)
    assert not trace.contained("0000012345-24-000002", S, keys)
    assert not trace.contained(A, S, [trace.fingerprint(A, "section", S)])
    assert trace.contained(A, "prefix"+S, keys) == {tuple(keys[0])}
    with pytest.raises(DataQualityError):
        trace.contained(A, S, [[11, "0"*64]])


def test_no_substitution_or_duplicated_reference():
    row, packet, evidence = source()
    with pytest.raises(DataQualityError):
        trace.compare(row, packet, (S, M))
    packet[2].append(packet[2][-1])
    with pytest.raises(DataQualityError):
        trace.compare(row, packet, evidence)


def test_absent_sections_are_never_equal():
    row, packet, evidence = source()
    packet[1] = None
    assert not trace.compare(row, packet, evidence)["equal"]
    assert normalize("A: 2.4 - Unusual/Form") == normalize("a 24 unusual form")
