"""Original-host rosters and immutable dual-reader evidence."""
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_other_readings as read

PATH = "finalpage/2019-01-02/123456.PDF"
FILE = ["000001", "20181231", "20190102", "a"*64]


def evidence():
    return dict(name="Name", native=[[2, "summary_pair", "a"*64, None, None]],
                table=dict(tables=dict(t=dict(issuer="Name", title="Title", printed=["b"*64, "c"*64]))))


def test_no_issuer_or_text_in_transfer():
    public = read.scrub(evidence())
    assert public["name"] == public["table"]["tables"]["t"]["issuer"] == read.pin("Name")
    assert not any(v in json.dumps(public) for v in ("Name", "Title"))
    for field in ("native", "printed"):
        raw = evidence()
        if field == "native":
            raw["native"][0][2] = "100.00"
        else:
            raw["table"]["tables"]["t"]["printed"][0] = "100.00"
        with pytest.raises(DataQualityError, match="Unhashed"):
            read.scrub(raw)


def test_no_reuse_across_hosts_or_changed_receipts(tmp_path, monkeypatch):
    calls = []
    def inspect(area, paths, path, record, **kwargs):
        calls.append(path)
        return dict(source=record[3], complete=False)
    monkeypatch.setattr(read, "read_one", inspect)
    monkeypatch.setattr(read, "resolve", lambda *args: ("path", FILE[3]))
    for host in ("server", "server", "quantitative"):
        assert not read.single(tmp_path, host, PATH, FILE, [], save=True)["complete"]
    assert calls == [PATH, PATH]
    monkeypatch.setattr(read, "resolve", lambda *args: ("path", "0"*64))
    with pytest.raises(DataQualityError, match="no longer"):
        read.single(tmp_path, "server", PATH, FILE, [])
    path, = (tmp_path / read.FOLDER / "review" / "server").glob("*.json.gz")
    data = json.loads(gzip.decompress(path.read_bytes()))
    data["record"]["complete"] = True
    path.write_bytes(gzip.compress(json.dumps(data).encode()))
    with pytest.raises(DataQualityError, match="Changed"):
        read.single(tmp_path, "server", PATH, FILE, [])


def test_bad_dates_and_unavailable_originals(tmp_path):
    for position, unexpected in ((1, "20190102"), (2, "20190103"), (3, "text"), (0, "0001")):
        row = FILE.copy()
        row[position] = unexpected
        with pytest.raises(DataQualityError, match="assignment"):
            read.read_one(tmp_path, [], PATH, row)
    with pytest.raises(DataQualityError, match="receipt"):
        read.read_one(tmp_path, [], PATH, FILE)


def test_failed_or_incomplete_native_reader_never_attempts_table(tmp_path, monkeypatch):
    monkeypatch.setattr(read, "resolve", lambda *args: ("path", FILE[3]))
    monkeypatch.setattr(read, "digest", lambda path: FILE[3])
    data = dict(readers=read.VERSIONS, pages=dict(pdfium=["page"], pypdf=[]), issues=dict(pdfium=[], pypdf=[]))
    monkeypatch.setattr(read, "extract", lambda path: data)
    result = read.read_one(tmp_path, [], PATH, FILE)
    assert not result["complete"] and result["sizes"]["pypdf"] == 0
    data["pages"]["pypdf"] = ["page"]
    data["issues"]["pdfium"] = [1]
    assert not read.read_one(tmp_path, [], PATH, FILE)["complete"]


def test_deterministic_balanced_partition_without_overlaps(tmp_path, monkeypatch):
    files = {str(n): [*FILE[:3], f"{n:08x}" + "a"*56] for n in range(11)}
    monkeypatch.setattr(read, "single", lambda base, host, path, entry, paths, **kw: entry[3])
    first, second = [read.audit(tmp_path, "server", files, shard=n) for n in (0, 1)]
    assert not first.keys() & second.keys()
    assert {**first, **second} == read.audit(tmp_path, "server", files)
    for shard, parts in ((2, 2), (0, 5), (-1, 2)):
        with pytest.raises(DataQualityError, match="partition"):
            read.audit(tmp_path, "server", files, shard=shard, partitions=parts)


def test_dispatch_binds_host_and_digest(tmp_path, monkeypatch):
    sample = dict(missing={}, reports={PATH: [*FILE[:3], 3]}, held={PATH: [FILE[3], 10, ["server"]]})
    monkeypatch.setattr(read, "load", lambda *args: sample)
    monkeypatch.setattr(read, "ADDITIONAL", read.pin({}))
    packet = dict(host="server", source=read.CONFIRMED, files={PATH: FILE}, **read.SAFETY)
    monkeypatch.setattr(read, "EARLIER", {"server": read.pin(packet)})
    assert read.dispatch(tmp_path)["registered"] == {"server": 1}
    sample["held"][PATH][-1].append("quantitative")
    with pytest.raises(DataQualityError, match="ownership"):
        read.dispatch(tmp_path)
    with pytest.raises(DataQualityError, match="dispatch"):
        read.report(tmp_path, "dispatch", refresh=True)
