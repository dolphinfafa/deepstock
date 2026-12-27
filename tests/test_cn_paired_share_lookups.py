"""Public issuer lookup controls have no automatic retry path."""
from datetime import datetime, timedelta, timezone
import json
from types import SimpleNamespace

import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_paired_share_lookups as lookup


def event(title, number="1201111111", org="g1", code="603421"):
    return dict(secCode=code, orgId=org, announcementTitle=title, adjunctSize=123,
                announcementTime=int(datetime(2020, 8, 26, tzinfo=timezone.utc).timestamp() * 1000),
                adjunctUrl="finalpage/2020-08-26/" + number + ".PDF")


def test_summary_and_other_issuers_cannot_supply_a_full_report_key():
    full = event("2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a")
    short = event("2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981", "1202222222")
    def inspect(*rows):
        return lookup.identified("603421", "20200826", dict(totalAnnouncement=len(rows), announcements=list(rows)))
    assert inspect(full, short)["issuer"] == "g1"
    assert not inspect(short, dict(full, secCode="603422"))["issuer"]
    assert not inspect(dict(full, adjunctUrl="finalpage/2020-08-27/1201111111.PDF"))["issuer"]
    for args in ((full, full), (full, dict(short, orgId="g2"))):
        with pytest.raises(DataQualityError):
            inspect(*args)
    with pytest.raises(DataQualityError):
        lookup.ask("603421", "20200827")


def test_public_request_requires_the_exact_scope_and_a_fresh_marker(tmp_path, monkeypatch):
    monkeypatch.setattr(lookup.shutil, "disk_usage", lambda _: SimpleNamespace(free=lookup.SPACE+1))
    args = lookup.ask("603421", "20200826")
    check = lookup.gate(tmp_path, 2, lambda v: v == args)
    good = httpx.Request("POST", lookup.API, data=args)
    for request in (httpx.Request("GET", lookup.API, data=args),
                    httpx.Request("POST", lookup.API, data=dict(args, pageNum="2")),
                    httpx.Request("POST", lookup.API, content=good.content + b"&pageNum=1")):
        with pytest.raises(DataQualityError):
            check(request)
    check(good)
    with pytest.raises(FileExistsError):
        check(good)


def test_timing_check_rejects_orphan_markers_and_back_to_back_receipts(tmp_path):
    a, d = tmp_path / "attempts", tmp_path / "directory"
    a.mkdir()
    d.mkdir()
    start = datetime(2026, 12, 27, tzinfo=timezone.utc)
    def add(k, offset):
        now = start + timedelta(seconds=offset)
        (a / (k + ".json")).write_text(json.dumps(dict(key=k, time=now.isoformat())))
        (d / (k + ".json")).write_text(json.dumps(dict(received_at=now.isoformat())))
        (d / (k + ".json.gz")).touch()
    add("one", 0)
    add("two", 0.5)
    with pytest.raises(DataQualityError, match="serial"):
        lookup.exact(tmp_path, ["one", "two"])
    add("two", 1.3)
    assert len(lookup.exact(tmp_path, ["one", "two"])) == 2
    (a / "three.json").touch()
    with pytest.raises(DataQualityError, match="Incomplete"):
        lookup.exact(tmp_path, ["one", "two"])
