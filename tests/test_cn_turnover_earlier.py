"""Closing regime, source isolation and publication boundaries of the five earlier comparisons."""
from decimal import Decimal
import json

import httpx
import pytest

from deepstock.data.store import DataQualityError, DataStore
from scripts import capture_cn_turnover_earlier as capture
from scripts import report_cn_turnover_earlier as review
from scripts.capture_cn_turnover_auction import parse


@pytest.mark.parametrize(("day", "code", "allowed"), [
    ("20060630", "002357.SZ", False), ("20060701", "002357.SZ", True),
    ("20130809", "002357.SZ", True), ("20141027", "600023.SH", False),
    ("20180819", "600023.SH", False), ("20180820", "600023.SH", True),
    ("20190520", "601828.SH", True), ("20190520", "601828.BJ", False)
])
def test_exchange_mechanism(day, code, allowed):
    assert capture.available(day, code) == allowed


def test_closed_request_list_and_no_retries():
    req = capture.Earlier(capture.API, dict(ts_code="002357.SZ", trade_date="20130715"))
    assert req.body["fields"] == "ts_code,trade_date,close,vol,amount"
    with pytest.raises(DataQualityError):
        capture.Earlier(capture.API, dict(ts_code="600023.SH", trade_date="20141027")).body
    with pytest.raises(DataQualityError):
        capture.sample([["20130715", "capitalization", "002357.SZ", "002358.SZ"]])
    hook = capture.Once()
    hook.pending = True
    req = httpx.Request("POST", "https://api.tushare.pro")
    hook.authorize(req)
    with pytest.raises(DataQualityError):
        hook.authorize(req)
    for verb, url in (("GET", str(req.url)), ("POST", "https://example.org/")):
        hook.pending = True
        with pytest.raises(DataQualityError):
            hook.authorize(httpx.Request(verb, url))


def test_receipt_cannot_change_scope(tmp_path, monkeypatch):
    import scripts.capture_cn_turnover_auction as original

    monkeypatch.setattr(original.shutil, "disk_usage", lambda root: type("D", (), {"free": 20 * 2**30}))
    req = capture.Earlier(capture.API, dict(ts_code="002357.SZ", trade_date="20130715"))
    body = json.dumps(dict(code=0, data=dict(fields=capture.COLUMNS, items=[["002357.SZ", "20130715", 5, 0, 0]]))).encode()
    assert parse(body, req)["vol"] == 0
    store = DataStore(tmp_path)
    row, version = capture.evidence(tmp_path, store, req, lambda _: body, scope=capture.THREE)
    assert row["amount"] == 0
    assert capture.evidence(tmp_path, store, req, scope=capture.THREE)[1] == version
    with pytest.raises(DataQualityError):
        capture.evidence(tmp_path, store, req)


def observe(q, amount, *, missing=False):
    r = ["20130715", "capitalization", "002357.SZ", "case", 0, 100, 10000, 20000, 500, 10000]
    info = dict(trade_date=r[0], ts_code=r[2], free_share=1, turnover_rate_f=1, close=5)
    auction = None if missing else dict(trade_date=r[0], ts_code=r[2], close=5, vol=q, amount=amount)
    return review.observation(r, ["5.00", "100", "1.000000"], info, {(r[0], r[2]): auction})


def test_zero_partial_and_missing_are_not_identical():
    assert observe(0, 0, missing=True)["status"] == "empty"
    assert observe(None, 0)["status"] == "partial"
    zero = observe(0, 0)
    assert zero["status"] == "reported_zero" and "less_primary" not in zero and zero["price_match"]
    measured = observe(10, 50)
    assert measured["status"] == "measured" and measured["amount"]["exact"]
    assert measured["primary"]["state"] == "inside" and measured["less_secondary"]["state"] == "below"
    for q, amt in [(0, 5), (1, 0), (101, 505), (Decimal("0.2"), 10), (2, -1)]:
        with pytest.raises(DataQualityError):
            observe(q, amt)


def test_joint_quantity_and_independent_denominator_checks():
    assert review.compare_qty(1, 1000000, 1, 1000000, 2)["state"] == "disjoint"
    assert review.compare_qty(2, 1000000, 1, 1000000, 1)["state"] == "above"
    assert review.compare_qty(1, 2000000, 1, 2000000, 1)["tie"]
    with pytest.raises(DataQualityError):
        review.compare_qty(-1, 1, 1, 1, 1)
    r = review.issue_check("20140529", "600109", 1, 1294071702, 1294071702, 1, 1)
    assert r["total_same"] and r["float_same"] and not r["official_fits"] and r["implied"] == "below"
    with pytest.raises(DataQualityError):
        review.issue_check("20141121", "600109", 1, 1294071702, 1294071702, 1, 1)


def test_issuer_and_conversion_dates_do_not_collapse():
    key = "64078974"
    c, release, conversion, table = review.PAGES[key]
    d, ref, fl, total, start = review.SUBJECTS[c]
    pages = [""] * 25
    pages[0] = "\u4ee3\u7801:" + c
    pages[conversion - 1] = "\u8f6c\u80a1\u671f\u9650" + review.printed(start) + "\u81f3"
    pages[table[0] - 1] = review.printed(ref) + f"\u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u4efd{fl:,}\u80a1\u4efd\u603b\u6570{total:,}"
    doc = dict(pages=dict(pdfium=pages, pypdf=pages.copy()), issues=dict(pdfium=[], pypdf=[]))
    x = review.verify_document(doc, key, c, release)
    assert release == d and not x["earlier"] and x["first_conversion"] > d
    with pytest.raises(DataQualityError):
        review.verify_document(doc, key, c, "20140528")
    doc["pages"]["pypdf"][0] += "x"
    with pytest.raises(DataQualityError):
        review.verify_document(doc, key, c, release)


def test_refresh_entry_point_preserves_defaults(monkeypatch, tmp_path, capsys):
    def report(base, *, save, refresh):
        return dict(base=str(base), save=save, refresh=refresh)

    monkeypatch.setattr(review, "report", report)
    review.main(["--base", str(tmp_path)])
    assert json.loads(capsys.readouterr().out) == dict(base=str(tmp_path), save=False, refresh=False)
    review.main(["--base", str(tmp_path), "--refresh", "--save"])
    assert json.loads(capsys.readouterr().out) == dict(base=str(tmp_path), save=True, refresh=True)
