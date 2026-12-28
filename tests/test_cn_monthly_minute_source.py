"""Test the repository contract and development-only minute metadata without fetching."""
from datetime import datetime, timezone
from hashlib import sha1, sha256
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError


from scripts import cn_monthly_minute_source as source


DAY = "20120402"
SYMBOL = "600001.SH"
DATA = b"public test bytes"


def row(symbol=SYMBOL):
    return dict(rfilename=source.record_path(symbol), size=len(DATA), blobId="a"*40,
                lfs=dict(size=len(DATA), sha256=sha256(DATA).hexdigest()))


@pytest.mark.parametrize("identifier", ["600000", "000000.SZ.", "X23456.SZ", "600000.HK", "../SZ", "800000.BJ"])
def test_reject_wrong_symbol(identifier):
    with pytest.raises(DataQualityError):
        source.record_path(identifier)


def test_source_file_identity_and_path():
    record = row()
    assert source.target(record).endswith("/"+source.REVISION+"/data/stock_1m/SH/600001.parquet")
    assert source.integrity(DATA, record) == sha256(DATA).hexdigest()
    for body in (DATA[:3], b"X"+DATA[1:]):
        with pytest.raises(DataQualityError):
            source.integrity(body, record)
    with pytest.raises(DataQualityError):
        source.target(dict(record, rfilename="bad/file"))
    with pytest.raises(DataQualityError):
        source.target(dict(record, size=15*2**20))
    small = dict(rfilename="README.md", size=len(DATA), blobId=sha1(f"blob {len(DATA)}\0".encode()+DATA).hexdigest())
    assert source.integrity(DATA, small) == sha256(DATA).hexdigest()
    with pytest.raises(DataQualityError):
        source.integrity(DATA, dict(small, blobId="a"*40))


@pytest.mark.parametrize("url", [
    "https://huggingface.co/datasets/other", "https://us.aws.cdn.hf.co/other", "https://example.com/",
    "https://user@us.aws.cdn.hf.co/xet-bridge-us/file", "https://us.aws.cdn.hf.co.invalid/xet-bridge-us/file",
    "http://us.aws.cdn.hf.co/xet-bridge-us/file", "https://us.aws.cdn.hf.co/xet-bridge-us/file#unexpected",
])
def test_unknown_redirect(url):
    with pytest.raises(DataQualityError):
        source.redirect(url)


def test_fixed_routes():
    assert source.redirect("https://us.aws.cdn.hf.co/xet-bridge-us/file") == "us.aws.cdn.hf.co"
    link = "https://huggingface.co/api/resolve-cache/datasets/"+source.SOURCE+"/"+source.REVISION+"/readme"
    assert source.redirect(link) == "huggingface.co"


def test_checked_response_is_immutable_and_one_attempt(monkeypatch, tmp_path):
    import httpx

    record = row()
    monkeypatch.setattr(source.shutil, "disk_usage", lambda p: SimpleNamespace(free=13*2**30))
    def handle(request):
        assert str(request.url) == source.target(record)
        return httpx.Response(200, stream=httpx.ByteStream(DATA))
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        body, ref = source.retrieve(tmp_path, record, len(DATA), client)
        assert body == DATA and source.verify(tmp_path, record) == (body, ref)
        with pytest.raises(DataQualityError):
            source.retrieve(tmp_path, record, len(DATA), client)
    (source.folder(tmp_path, record) / "source.bin").write_bytes(b"damaged")
    with pytest.raises(DataQualityError):
        source.verify(tmp_path, record)


@pytest.mark.parametrize("status", [302, 403, 429, 500])
def test_refusal_or_wrong_link_never_followed(tmp_path, monkeypatch, status):
    import httpx

    record = row()
    seen = []
    monkeypatch.setattr(source.shutil, "disk_usage", lambda p: SimpleNamespace(free=13*2**30))
    def fail(request):
        seen.append(request.url)
        return httpx.Response(status, headers={"location": "https://us.aws.cdn.hf.co/xet-bridge-us/file"})
    with httpx.Client(transport=httpx.MockTransport(fail)) as client:
        with pytest.raises(DataQualityError):
            source.retrieve(tmp_path, record, len(DATA), client)
    assert len(seen) == 1 and not (source.folder(tmp_path, record) / "receipt.json").exists()


def test_prior_dates_only_and_calendar_boundaries():
    records = source.dates_filter(["20100101", "20201231"])
    assert records[1][1][2] == datetime(2021, 1, 1) and records[1][1][1] == "<"
    assert all(k == "timestamp" for pair in records for k, _, _ in pair)
    for data in ([], ["20091231"], ["20210101"], ["20201231", DAY], [DAY, DAY]):
        with pytest.raises(DataQualityError):
            source.dates_filter(data)


@pytest.mark.parametrize("h,m,ss", [(9, 29, 0), (11, 31, 0), (12, 59, 0), (15, 1, 0), (9, 30, 1)])
def test_clock_precision(h, m, ss):
    with pytest.raises(DataQualityError):
        source.minute(datetime(2012, 2, 1, h, m, ss))
    with pytest.raises(DataQualityError):
        source.minute(datetime(2012, 2, 1, 9, 30, tzinfo=timezone.utc))
    assert source.minute(datetime(2012, 2, 1, 13, 0)) == 780


def test_different_grid_types_and_metadata_only():
    grid = [(t, 100 if t == 630 else 0) for t in source.CLOCK]
    result = source.summary(SYMBOL, DAY, grid)
    assert result["grid"] == "complete" and result["rows"] == 241 and result["activity"] == 1
    assert result["first"] == result["last"] == 630 and result["positive"] == hex(1 << 60)
    assert result["total"] == source.pin([SYMBOL, DAY, 100])
    assert "volume" not in result and "close" not in result and "open" not in result
    for data, tag in ((grid[:-1], "partial"), (grid+[grid[-1]], "duplicate"), (grid[::-1], "unordered"),
                      ([(780, 0)], "other"), ([], "missing")):
        assert source.summary(SYMBOL, DAY, data)["grid"] == tag
    with pytest.raises(DataQualityError):
        source.summary(SYMBOL, DAY, [(570, -1)])


def test_verification_only_chunks_reconstruct():
    rows = [dict(observations=[1]*n) for n in [10, 200, 11, 12]]
    source_packet = dict(records=rows, stage=2)
    chunks = list(source.parts(source_packet))
    assert [len(r["records"]) for r in chunks] == [2, 2]
    meta = source.split(source_packet)
    assert meta["proof"] == source.pin(source_packet) and meta["ordered"] == [source.pin(r) for r in chunks]
