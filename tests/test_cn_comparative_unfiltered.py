"""No new lookups for archived company dates, altered pagination or unrelated filings."""
import gzip
from hashlib import sha256
import json
from types import SimpleNamespace

import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_comparative_unfiltered as archive
from scripts import report_cn_comparative_unfiltered as check


C, D, ORG = "000123", "20181210", "org123"


def test_two_periods_one_day_with_all_indices_retained():
    case = dict(symbol=C + ".SZ", period="20180331", reported=D, cutoff="20181228")
    result = archive.grouped([case, dict(case, period="20180630"), dict(case, cutoff="20190131")])
    assert result == {(C, D): [0, 1, 2]}
    with pytest.raises(DataQualityError):
        archive.grouped([dict(case, cutoff=D)])


@pytest.mark.parametrize("size,index,actual", [(0, 1, 0), (30, 1, 30), (31, 2, 1), (3000, 100, 30)])
def test_pages_complete_and_same_size(size, index, actual):
    body = dict(totalAnnouncement=size, announcements=[{}] * actual)
    assert len(archive.check_page(body, index, size)) == actual
    for data, idx, n in ((body, index, size + 1), (body, index + 1, size),
                         (dict(body, announcements=[{}] * (actual + 1)), index, size)):
        with pytest.raises(DataQualityError):
            archive.check_page(data, idx, n)


@pytest.mark.parametrize("old", [False, True])
def test_old_and_new_receipts_preserve_distinct_hash_semantics(tmp_path, old):
    args = archive.params(C, ORG, D, D, 1)
    raw = b'{"totalAnnouncement":0}'
    packed = gzip.compress(raw, mtime=0)
    stem = archive.pin(args)
    file = tmp_path / (stem + ".json")
    body = file.with_name(file.name + ".gz")
    body.write_bytes(packed)
    observed = "2026-12-25T21:10:52+00:00"
    meta = dict(url=archive.API, params=args, http=200, sha256=sha256(raw if old else packed).hexdigest())
    if old:
        meta["captured"] = observed
    else:
        meta.update(received_at=observed, response=sha256(raw).hexdigest())
    file.write_text(json.dumps(meta), encoding="ascii")
    expected = archive.pin(meta) if old else None
    assert archive.read(file, args, expected) == (json.loads(raw), archive.pin(meta))
    with pytest.raises(DataQualityError):
        archive.read(file, dict(args, pageNum="2"), expected)
    body.write_bytes(gzip.compress(raw + b" ", mtime=0))
    with pytest.raises(DataQualityError):
        archive.read(file, args, expected)


def test_every_matching_periodic_announcement_has_to_be_identical():
    row = [C, "p.pdf", "title", 42, 600, ORG, D, "dated"]
    original = {row[1]: row[:6]}
    assert archive.compare(original, [row], C, ORG, D) == {"p.pdf": archive.pin(row[:6])}
    for changes in ([], [row, row], [[*row[:4], 599, *row[5:]]], [[*row[:5], "other", *row[6:]]]):
        with pytest.raises(DataQualityError):
            archive.compare(original, changes, C, ORG, D)


def test_footprint_detects_orphaned_files_and_refusals(tmp_path):
    folder = tmp_path / "directory"
    folder.mkdir()
    item = folder / "a.json"
    item.touch()
    with pytest.raises(DataQualityError):
        check.footprint(tmp_path)
    (folder / "a.json.gz").write_bytes(b"test")
    assert check.footprint(tmp_path) == ({"a"}, 4)
    (tmp_path / "refused.json").touch()
    with pytest.raises(DataQualityError):
        check.footprint(tmp_path)


def test_transport_restricted_to_exact_next_page_without_network(tmp_path, monkeypatch):
    free = SimpleNamespace(free=0)
    monkeypatch.setattr(check.shutil, "disk_usage", lambda _: free)
    call = check.guard(tmp_path, [[C, ORG, D]])
    args = archive.params(C, ORG, D, D, 1)
    first = httpx.Request("POST", archive.API, data=args)
    with pytest.raises(DataQualityError):
        call(first)
    free.free = 100 * 2**30
    for replacement in (dict(category="other"), dict(pageNum="2"), dict(stock=C + ",oth"),
                        dict(searchkey="extra"), dict(seDate="2018-12-10~2018-12-11")):
        with pytest.raises(DataQualityError):
            call(httpx.Request("POST", archive.API, data=args | replacement))
    for request in (httpx.Request("GET", archive.API), httpx.Request("POST", archive.API + "/", data=args),
                    httpx.Request("POST", archive.API, content=first.content + b"&category=")):
        with pytest.raises(DataQualityError):
            call(request)
    call(first)
    with pytest.raises(DataQualityError):
        call(first)
    folder = tmp_path / "directory"
    folder.mkdir()
    for ext in (".json", ".json.gz"):
        (folder / (archive.pin(args) + ext)).touch()
    call(httpx.Request("POST", archive.API, data=dict(args, pageNum="2")))


def test_two_periods_and_three_uses_do_not_triple_document_count():
    row = [C, "p.pdf", "title", 42, 600, ORG, D, "dated"]
    original = {row[1]: row[:6]}
    issues = [dict(period=p, reported=D) for p in ("20180331", "20180630", "20180630")]
    entry = check.inspect_day(C, ORG, D, [row], original, [0, 1, 2], issues)
    result = check.describe([entry], issues)
    assert [result[k]["periodic"] for k in ("per_entry", "per_day", "per_period", "per_use")] == [1, 1, 2, 3]
    assert result["documents"] == 1
    with pytest.raises(DataQualityError):
        check.inspect_day(C, ORG, D, [row], original, [1, 1], issues)


def test_unknown_non_pdf_never_used_as_a_filing():
    item = [C, "finalpage/2018-12-10/cninfo12345.js", "board", 1544400000000, 1, ORG, D, "metadata"]
    with pytest.raises(DataQualityError):
        check.inspect_day(C, ORG, D, [item], {}, [0], [dict(period="20180930", reported=D)])


def test_earlier_conditional_file_needs_an_exact_title_and_period():
    path = sorted(check.ADDITIONS)[0]
    period, code, size = check.ADDITIONS[path]
    day = path[10:20].replace("-", "")
    row = [code, path, "title", 0, size, ORG, day, "dated"]
    source = {path: row[:6]}
    request = dict(period=period, reported=day, conditional=[path])
    data = check.inspect_day(code, ORG, day, [row], source, [0], [request])
    assert data["entries"][path][-1] == {period: "conditional"}
    with pytest.raises(DataQualityError):
        check.inspect_day(code, ORG, day, [row], source, [0], [dict(request, conditional=[])])
