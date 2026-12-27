"""Scope, provenance and date tests for issuer-only fiscal review."""
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import json

import pytest

from deepstock.data.store import DataQualityError, write_json
from scripts import capture_cn_advanced_documents as originals
from scripts import capture_cn_advanced_identity as covers
from scripts import cn_advanced_identity as directory
from scripts import report_cn_advanced_covers as readers


SUBJECT = dict(code="000001", organization="A1", period="20190930", day="20191020")
PATH = "finalpage/2010-04-25/123.PDF"


def entry(stamp, name, number):
    day = datetime.fromisoformat(stamp).replace(tzinfo=timezone.utc)
    path = f"finalpage/{day.date().isoformat()}/{number}.PDF"
    return ["000001", path, name, int(day.timestamp() * 1000), 54, "A1"]


def test_split_required_days_and_protect_organization():
    days, orgs = directory.target_days({"one": SUBJECT, "two": SUBJECT})
    assert orgs == {"000001": "A1"} and len(days["000001"]) == 550
    assert directory.ranges(days["000001"]) == [("20180418", "20191019")]
    with pytest.raises(DataQualityError):
        directory.target_days({"one": SUBJECT, "two": dict(SUBJECT, organization="A2")})
    with pytest.raises(DataQualityError):
        directory.target_days({"one": dict(SUBJECT, period="20191020")})


def test_use_prior_pages_only_once_and_request_only_real_gaps(monkeypatch, tmp_path):
    dates = "2018-05-02~2019-10-18"
    page = {("000001", dates, directory.PAIR): {1: [None, "A1"]}}
    monkeypatch.setattr(directory, "catalog", lambda path: page)
    monkeypatch.setattr(directory, "inspect", lambda *args: ([], {"abc": "123"}))
    found, receipts, spans, gaps = directory.schedule(tmp_path, {"one": SUBJECT})
    assert not found["000001"] and receipts == {"abc": "123"} and len(spans) == 1
    assert gaps == [["000001", "20180418", "20180501"], ["000001", "20191019", "20191019"]]
    page["000001", dates, directory.PAIR][1][1] = "different"
    with pytest.raises(DataQualityError):
        directory.schedule(tmp_path, {"one": SUBJECT})


def test_unique_prior_publication_only_and_separate_summary_role():
    annual = entry("20190302", "2018\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", 1)
    full = entry("20190302", "2018\u5e74\u5e74\u5ea6\u62a5\u544a", 2)
    same = entry("20191020", "2019\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", 3)
    stale = entry("20180417", "2017\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", 4)
    items = {r[1]: r for r in (annual, full, same, stale)}
    mapped, candidates = directory.choices({"one": SUBJECT}, {"000001": items})
    assert set(candidates) == {annual[1], full[1]} and not mapped["one"]["warnings"]
    assert candidates[annual[1]]["role"] == "summary" and candidates[full[1]]["role"] == "full"
    duplicate = entry("20190304", "2018\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", 5)
    items[duplicate[1]] = duplicate
    mapped, candidates = directory.choices({"one": SUBJECT}, {"000001": items})
    assert set(candidates) == {full[1]} and mapped["one"]["warnings"] == [["20181231", "summary", 2]]
    with pytest.raises(DataQualityError):
        directory.choices({"one": dict(SUBJECT, period="20180630")}, {"000001": items})


def test_stop_on_disagreeing_page_count_or_metadata(monkeypatch, tmp_path):
    def page(root, args, client):
        assert args["category"] == directory.PAIR
        file = tmp_path / "entries.json.gz"
        file.write_bytes(gzip.compress(json.dumps(dict(totalAnnouncement=2, announcements=[])).encode()))
        return file, "abc"

    monkeypatch.setattr(directory, "fetch_page", page)
    with pytest.raises(DataQualityError, match="count"):
        directory.history(tmp_path, "000001", "A1", "20190501", "20190504", None)
    r = entry("20190302", "2018\u5e74\u5e74\u5ea6\u62a5\u544a", 6)
    with pytest.raises(DataQualityError):
        directory.include({r[1]: r[:-1] + ["other"]}, [r], {directory.ordinal("20190302")})


def inventory(base, monkeypatch, scope="additional"):
    rows = {PATH: ["20091231", "000001", 10]}
    root = base / covers.COVERS
    root.mkdir()
    write_json(root / (scope + ".json"), rows)
    monkeypatch.setitem(covers.INVENTORY, scope, (1, 10, covers.pin(rows)))
    return root, rows


def file(root):
    target = root / "pdf" / "123.pdf"
    target.parent.mkdir(parents=True)
    body = b"%PDF-1.5\n%%EOF"
    target.write_bytes(body)
    write_json(target.with_suffix(".json"), dict(status=200, path=PATH, verified=True, nbytes=len(body),
               sha256=sha256(body).hexdigest(), received_at=datetime.now(timezone.utc).isoformat()))
    return target


def test_covers_only_keep_prior_fy_if_announced_in_window(tmp_path, monkeypatch):
    root, rows = inventory(tmp_path, monkeypatch)
    assert covers.manifest(tmp_path, "additional") == rows
    with pytest.raises(DataQualityError):
        originals.validate_manifest(rows, covers.INVENTORY["additional"])
    with pytest.raises(DataQualityError):
        covers.manifest(tmp_path, "unheld")
    with pytest.raises(DataQualityError):
        covers.verify(tmp_path, "server", fetch=True)
    with pytest.raises(DataQualityError):
        covers.verify(tmp_path, "previous", fetch=True)
    with pytest.raises(DataQualityError):
        covers.verify(tmp_path, "additional")
    write_json(root / "additional.json", {PATH: ["20100331", "000001", 10]})
    with pytest.raises(DataQualityError):
        covers.manifest(tmp_path, "additional")


def test_replay_checks_digests_and_per_file_limit(tmp_path, monkeypatch):
    root, _ = inventory(tmp_path, monkeypatch)
    source = file(root)
    data = {PATH: originals.observation(*covers.resolve(PATH, [root]))}
    with pytest.raises(DataQualityError):
        covers.verify(tmp_path, "additional")
    write_json(root / "additional-receipts.json", data)
    assert covers.verify(tmp_path, "additional")["proof"] == covers.pin(data)
    monkeypatch.setattr(covers, "MAXIMUM", len(source.read_bytes()) - 1)
    with pytest.raises(DataQualityError):
        covers.verify(tmp_path, "additional")
    monkeypatch.setattr(covers, "MAXIMUM", 10000)
    source.write_bytes(b"%PDF-1.6\n%%EOF")
    with pytest.raises(DataQualityError):
        covers.verify(tmp_path, "additional")


def test_reader_limit_and_change_during_extraction(tmp_path, monkeypatch):
    root, _ = inventory(tmp_path, monkeypatch)
    source = file(root)
    write_json(root / "additional-receipts.json", {PATH: originals.observation(*covers.resolve(PATH, [root]))})

    def extract(path, *, limit):
        assert limit == 10 and path == source
        source.write_bytes(b"%PDF-1.6\n%%EOF")

    monkeypatch.setattr(readers, "extract", extract)
    with pytest.raises(DataQualityError, match="during reading"):
        readers.read(tmp_path, "additional")
