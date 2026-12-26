"""Read fixed public PDFs only. An agency decision, a sponsor review and a trading day are different evidence."""
from copy import deepcopy

import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_listing_notices as cap
from scripts import report_cn_listing_inventory as inv


def test_older_public_paths_are_exactly_dated_and_scripts_are_not_readable():
    row = ["000123", "finalpage/2006-04-12/16882393.html", "notice", 0, 0, "g123", "20060412", "metadata"]
    assert inv.form(row) == "html" and cap.valid(row[1], [row[0], row[6], 0], "html") == "16882393"
    for invalid in ("finalpage/2006-04-12/16882393.js", "finalpage/2006-04-11/16882393.html",
                    "finalpage/2021-04-12/16882393.html", "https://anywhere.invalid/path.html",
                    "finalpage/2006-04-12/../16882393.html", "finalpage/2006-04-12/16882393.pdf"):
        row[1] = invalid
        assert inv.form(row) == "other"
        with pytest.raises(DataQualityError):
            cap.valid(row[1], [row[0], row[6], 0], "html")
    with pytest.raises(DataQualityError):
        cap.contents(b"<html><body>Access denied</body></html>", "html")
    with pytest.raises(DataQualityError):
        cap.contents(b"<html><body>No report</body></html>", "pdf")


def test_titles_keep_risk_notices_and_warnings_as_candidate_documents_only():
    for title in ("\u80a1\u7968\u6682\u505c\u4e0a\u5e02\u7684\u516c\u544a", "\u80a1\u7968\u53ef\u80fd\u7ec8\u6b62\u4e0a\u5e02\u7684\u98ce\u9669\u63d0\u793a\u516c\u544a", "\u9000\u5e02\u6574\u7406\u671f", "\u6062\u590d\u4e0a\u5e02\u516c\u544a\u4e66"):
        assert inv.classify(title) == "notice"
    assert inv.classify("\u5173\u4e8e\u516c\u53f8\u6062\u590d\u4e0a\u5e02\u7684\u6cd5\u5f8b\u610f\u89c1\u4e66") == "third"
    assert inv.classify("\u8463\u4e8b\u4f1a\u516c\u544a") == "context"
    assert inv.classify("\u5e74\u5ea6\u62a5\u544a\u6458\u8981") == "unrelated"
    day = "20110401"
    original = dict(a={"first": ["notice", "pdf", "on", "000001", day, 11, "original"],
                       "other": ["third", "pdf", "before", "000001", day, 10, "legal"],
                       "unknown": ["notice", "other", "before", "000001", day, 0, "unknown"]})
    original["b"] = deepcopy(original["a"])
    assert inv.registers(original) == dict(pdf={"first": ["000001", day, 11]}, html={})
    original["b"]["first"][4] = "20110520"
    with pytest.raises(DataQualityError):
        inv.registers(original)


def test_new_receipt_is_reused_and_checks_original_bytes(tmp_path, monkeypatch):
    calls = []

    def answer(req):
        calls.append(req.url)
        return httpx.Response(200, content=b"%PDF-1.5\nprobe\n%%EOF\n", request=req)

    monkeypatch.setattr(cap.time, "sleep", lambda delay: None)
    monkeypatch.setattr(cap, "RESERVE", 0)
    name = "finalpage/2007-05-07/123456.PDF"
    fields = ["000001", "20070507", 1]
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        entry = cap.receipt(tmp_path, name, fields, "pdf", client, 1024)
        assert cap.receipt(tmp_path, name, fields, "pdf") == entry
        assert cap.receipt(tmp_path, name, fields, "pdf", client, 1024) == entry and len(calls) == 1
        entry[0].write_bytes(b"%PDF-wrong%%EOF")
        with pytest.raises(DataQualityError):
            cap.receipt(tmp_path, name, fields, "pdf", client, 1024)
        assert len(calls) == 1


def test_http_denial_blocks_any_further_request(tmp_path, monkeypatch):
    calls = []

    def reject(req):
        calls.append(req.url)
        return httpx.Response(403, request=req)

    monkeypatch.setattr(cap.time, "sleep", lambda delay: None)
    monkeypatch.setattr(cap, "RESERVE", 0)
    with httpx.Client(transport=httpx.MockTransport(reject)) as client:
        for name in ("100", "101"):
            with pytest.raises(DataQualityError):
                cap.receipt(tmp_path, "finalpage/2015-03-16/" + name + ".PDF",
                            ["000001", "20150316", 1], "pdf", client, 1024)
        assert (tmp_path / "refused.json").is_file() and len(calls) == 1
