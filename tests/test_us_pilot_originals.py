"""The SEC original list and amendment list cannot substitute for one another."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_us_live_amendments as collect
from scripts import report_us_live_amendments as header
from scripts import report_us_pilot_originals as audit


def test_union_checks_issuer_and_scope_including_competitors():
    link = dict(key="m", cik=1, at_link=[], same_period=["c"], candidates=["a", "b", "c"])
    row = dict(key="m", cik=1, link=audit.pin(link), choices=[], matches=["b", "a"])
    first = dict(form="8-K", complete=True, filers=[1], filed="2026-12-17", sha="h")
    group = dict(links=[link], records={k: first.copy() for k in "abc"})
    result = audit.selection(dict(records=[row]), group)
    assert [r["original"] for r in result] == list("abc")
    for bad in (dict(matches=["d"]), dict(choices=["b"]), dict(cik=2), dict(link="x")):
        with pytest.raises(DataQualityError):
            audit.selection(dict(records=[dict(row, **bad)]), group)
    for bad in (dict(form="8-K/A"), dict(filers=[2]), dict(complete=False), dict(filed="2026-12-22")):
        group["records"]["c"] = dict(first, **bad)
        with pytest.raises(DataQualityError):
            audit.selection(dict(records=[row]), group)


def test_original_header_and_request_form_are_explicit():
    key = "0000000001-26-000111"
    url = header.sec_edgar.header_url(1, key)
    raw = ('<DOCUMENT>\n<TYPE>8-K\n<SEQUENCE>1\n<FILENAME>one.htm\n'
           '<a href="one.htm">Document 1 - file: one.htm</a>\n</DOCUMENT>')
    doc = header.primary(raw, url, key, 1, form="8-K")
    row = dict(accession=key, form="8-K", cik=1, header="a"*64, url=doc, filed="2026-12-08",
               accepted="2026-12-08T21:00:00+00:00", observed="2026-12-08T21:02:00+00:00")
    collect.validate(row, original=True)
    with pytest.raises(DataQualityError):
        collect.validate(row)
    for bad in ("8-K/A", "10-K"):
        with pytest.raises(DataQualityError):
            header.primary(raw, url, key, 1, form=bad)
    for bad in (dict(form="8-K/A"), dict(url=doc+"?a=1"), dict(observed="2026-12-08T20:59:00+00:00")):
        with pytest.raises(DataQualityError):
            collect.validate(dict(row, **bad), original=True)


def test_wrong_manifest_fails_before_network_and_overlap_uses_presence_only(monkeypatch, tmp_path):
    monkeypatch.setattr(audit, "SOURCE", tmp_path)
    monkeypatch.setattr(collect, "acquire", lambda *_a, **_kw: pytest.fail("network"))
    rows = [dict(accession=f"0000000001-26-{i:06d}") for i in range(11)]
    key = rows[2]["accession"]
    path = tmp_path / "documents" / key[:10] / (key+".json.gz")
    path.parent.mkdir(parents=True)
    path.write_bytes(b"unreadable payload")
    assert audit.earlier_receipts(rows) == [key]
    with pytest.raises(DataQualityError):
        collect.collect(fetch=True, selected=rows)
    allowed = rows[:2] + rows[3:]
    monkeypatch.setattr(audit, "REQUESTS", audit.pin(rows))
    monkeypatch.setattr(audit, "ORIGINALS", audit.pin(allowed))
    assert audit.approved(rows, [key]) == allowed
    for invalid in ([], [rows[0]["accession"]], [key, key]):
        with pytest.raises(DataQualityError):
            audit.approved(rows, invalid)
