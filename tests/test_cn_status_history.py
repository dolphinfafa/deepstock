"""Controls for the development status evidence reader."""
import json
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_status_history as h


def response(q, rows=None):
    return dict(request=q, status="0", columns=h.FIELDS, sdk_sha256=h.CLIENT,
                received_at="2026-12-26T12:40:00+00:00",
                rows=rows if rows is not None else [[q["start_date"], q["code"], "1", "0"]])


def test_request_has_no_prices_or_sealed_days():
    q, r = [h.query("600001.SH", d) for d in h.SPANS]
    assert q["fields"] == "date,code,tradestatus,isST" and q["code"] == "sh.600001"
    assert (q["end_date"], r["start_date"]) == ("2015-06-30", "2015-07-01")
    assert r["end_date"] == "2020-12-31"
    for code, span in [("300010.SZ", h.SPANS[0]), ("000001.SZ", ("20210101", "20210301"))]:
        with pytest.raises(DataQualityError):
            h.query(code, span)


def test_bad_call_and_ambiguous_rows_never_mean_no_warning():
    q = h.query("000001.SZ", h.SPANS[0])
    doc = response(q)
    row = doc["rows"][0]
    assert h.check(response(q, []), q) == {}
    assert h.check(response(q, [row[:2] + ["", None]]), q) == {"20100101": ("", None)}
    for changes in [dict(status="1"), dict(columns=h.FIELDS[::-1]), dict(received_at="2014-01-03"),
                    dict(request={}), dict(sdk_sha256=""), dict(rows=[row, row]),
                    dict(rows=[row[:2] + ["0", "2"]]), dict(rows=[row[:3]]),
                    dict(rows=[["2021-01-01", *row[1:]]]), dict(rows=[[row[0], "sz.000002", "1", "0"]])]:
        with pytest.raises(DataQualityError):
            h.check(dict(doc, **changes), q)


def set_free_space(monkeypatch, free):
    monkeypatch.setattr(h, "shutil", SimpleNamespace(disk_usage=lambda path: SimpleNamespace(free=free)))


def test_low_space_blocks_status_before_request(tmp_path, monkeypatch):
    set_free_space(monkeypatch, 12 * 2**30 - 1)
    with pytest.raises(DataQualityError, match="Insufficient free space"):
        h.read_record(tmp_path, h.query("000001.SZ", h.WHOLE), fetch=lambda req: pytest.fail("Unexpected request"))
    assert not (tmp_path / "native").exists()


def test_manifest_preserves_pilot_and_split_observations(tmp_path, monkeypatch):
    set_free_space(monkeypatch, 12 * 2**30)
    companies = ["000001.SZ", "600001.SH"]
    monkeypatch.setattr(h, "PROBE", companies[:1])
    q = h.query(companies[0], h.WHOLE)
    rows = [[span[0], q["code"], "1", "0"] for span in h.SPANS]
    h.read_record(tmp_path, q, fetch=lambda req: response(req, rows))
    h.collect(tmp_path, companies, 1, "a" * 40, response)
    m = h.manifest(tmp_path, companies, "development")
    assert len(m["responses"]) == 5 and not m["strategy_input_approved"]
    assert h.read_history(tmp_path, companies[0], m["responses"]) == {
        "20100101": ("1", "0"), "20150701": ("1", "0")}
    h.collect(tmp_path, companies, 1, "b" * 40, None)
    file = tmp_path / "manifests/development.json"
    assert json.loads(file.read_bytes())["commit"] == "a" * 40
    with pytest.raises(DataQualityError):
        h.manifest(tmp_path, companies[::-1], "development")
    (tmp_path / "native" / (h.pin(q) + ".json.gz")).write_bytes(b"changed")
    with pytest.raises(DataQualityError):
        h.read_record(tmp_path, q, m["responses"][h.pin(q)])


def test_truncation_or_different_pilot_stops_collection(tmp_path, monkeypatch):
    set_free_space(monkeypatch, 12 * 2**30)
    q = h.query("000001.SZ", h.SPANS[0])
    with pytest.raises(DataQualityError, match="pagination"):
        h.check(response(q, [["2010-01-01", q["code"], "0", "1"]] * 2000), q)
    monkeypatch.setattr(h, "PROBE", ("000001.SZ",))
    h.read_record(tmp_path, h.query("000001.SZ", h.WHOLE), fetch=response)
    with pytest.raises(DataQualityError, match="Different statuses"):
        h.collect(tmp_path, ["000001.SZ", "600001.SH"], 1, "a" * 40, response)
    assert not (tmp_path / "manifests").exists()
