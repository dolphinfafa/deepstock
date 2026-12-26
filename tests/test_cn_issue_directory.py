"""Exhaust dated searches and preserve mismatches, amendments and cancellations."""
from datetime import datetime, timezone
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError, digest, write_json
from scripts import report_cn_issue_directory as issuer


def entry(name="1234", org="abc", code="002111", day="2011-08-02"):
    time = int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000)
    return dict(secCode=code, adjunctUrl="finalpage/" + day + "/" + name + ".PDF",
                announcementTitle=issuer.LISTING, announcementTime=time, adjunctSize=100, orgId=org)


def page(base, i, total, batch, stock=""):
    args = issuer.params(issuer.LISTING, "2011-08-02", "2011-08-03", i, stock)
    file = base / "directory" / (issuer.pin(args) + ".json.gz")
    file.parent.mkdir(exist_ok=True)
    file.write_bytes(gzip.compress(json.dumps(dict(totalAnnouncement=total, announcements=batch)).encode()))
    write_json(file.with_suffix(""), dict(url=issuer.API, params=args, http=200, sha256=digest(file),
                                        received_at="2026-12-27T09:00:00+08:00"))
    return file


def query(root, proofs, stock=""):
    return issuer.query(root, issuer.LISTING, "2011-08-02", "2011-08-03", proofs, stock)


def test_nonoverlapping_issuer_windows_cap_days_and_clip_left():
    days = ["20100101", "20100109", "20100119", "20100207"]
    assert issuer.windows(days[::-1] + days) == [
        ("2010-01-01", "2010-01-16"), ("2010-01-17", "2010-01-19"),
        ("2010-01-26", "2010-02-07")]
    for d in ("20091231", "20210101"):
        with pytest.raises(DataQualityError):
            issuer.windows([d])
    with pytest.raises(DataQualityError):
        issuer.params("t", "2011-08-02", "2011-08-18", 1)
    with pytest.raises(DataQualityError):
        issuer.params("t", "2011-08-02", "2011-08-08", 33)


def test_listing_query_checks_all_pages_and_source_hash(tmp_path):
    rows = [entry(str(10000000 + i)) for i in range(31)]
    page(tmp_path, 1, 31, rows[:30])
    f = page(tmp_path, 2, 31, rows[30:])
    proofs = {}
    results = query(tmp_path, proofs)
    assert len(results) == 31 and len(proofs) == 2
    assert issuer.matches(results[0], "002111", "20110814")
    assert not issuer.matches(results[0], "002111", "20110815")
    assert not issuer.matches(results[0], "002111", "20110801")
    with pytest.raises(DataQualityError):
        issuer.matches(results[0], "002112", "20110803")
    f.write_bytes(b"!")
    with pytest.raises(DataQualityError):
        query(tmp_path, {})
    page(tmp_path, 2, 31, [rows[0]])
    with pytest.raises(DataQualityError):
        query(tmp_path, {})
    page(tmp_path, 2, 32, [rows[30], entry("87654321")])
    with pytest.raises(DataQualityError):
        query(tmp_path, {})


def test_listing_empty_page_and_single_org_requirements(tmp_path):
    page(tmp_path, 1, 0, None)
    proofs = {}
    assert query(tmp_path, proofs) == [] and len(proofs) == 1
    stock = "002111,abc"
    for item in [entry(org="changed"), entry(code="002112"), entry(day="2011-08-04")]:
        page(tmp_path, 1, 1, [item], stock)
        with pytest.raises(DataQualityError):
            query(tmp_path, {}, stock)
    page(tmp_path, 1, 31, [entry()], stock)
    with pytest.raises(DataQualityError):
        query(tmp_path, {}, stock)
