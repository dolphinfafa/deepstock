"""Field contracts and recovery on synthetic provider envelopes."""
from datetime import date, timedelta
import json
import pytest
import httpx

from deepstock.data.cn_panel import Archive, FIELDS, Request, Transport, parse_response
from deepstock.data.store import DataQualityError
from scripts.capture_cn_panel_inputs import collect


def packet(req, rows=(), **extra):
    fields = FIELDS[req.api].split(",")
    data = {"fields": fields, "items": [[r.get(k) for k in fields] for r in rows], **extra}
    return json.dumps({"code": 0, "data": data}).encode()


def synthetic(req):
    params = req.params
    if req.api == "trade_cal":
        first = date.fromisoformat(params["start_date"])
        n = (date.fromisoformat(params["end_date"]) - first).days + 1
        return packet(req, [{"exchange": params["exchange"], "cal_date": (first + timedelta(days=i)).strftime("%Y%m%d"),
                             "is_open": int((first + timedelta(days=i)).weekday() < 5)} for i in range(n)])
    if req.api == "stock_basic":
        code = {"L": "600000.SH", "D": "000002.SZ"}.get(params["list_status"])
        return packet(req, [{"ts_code": code, "list_date": "20090101", "list_status": params["list_status"],
                             "exchange": "SSE" if code.endswith("SH") else "SZSE",
                             "delist_date": None if code.endswith("SH") else "20151210"}] if code else [])
    return packet(req, [{**params, "ts_code": "600000.SH"}])


def test_private_raw_round_trip_resume_and_damage(tmp_path):
    req = Request("daily", {"trade_date": "20151231"})
    live = Archive(tmp_path, synthetic)
    items, version = live.read(req)
    assert live.downloaded == 1 and items[0]["trade_date"] == "20151231"
    offline = Archive(tmp_path)
    assert offline.read(req) == (items, version)
    manifest = offline.store.get(version)
    assert manifest["preview_allowed"] is False and manifest["status"] == "evidence"
    assert manifest["quality"]["strategy_input_approved"] is False
    with pytest.raises(DataQualityError, match="blocked"):
        offline.store.resolve(version)
    with pytest.raises(DataQualityError, match="Uncaptured"):
        offline.read(Request("daily", {"trade_date": "20151130"}))
    dest = offline.store.verified_path(manifest, "raw")
    dest.write_bytes(b"damaged")
    with pytest.raises(DataQualityError, match="checksum"):
        live.read(req)
    assert live.downloaded == 1


def test_capture_raises_on_pagination_malformed_or_foreign_date():
    req = Request("daily_basic", {"trade_date": "20120131"})
    for payload in (packet(req), packet(req, [{"trade_date": "20120201"}]),
                    packet(req, [{"trade_date": "20120131"}], has_more=True), b"invalid",
                    b'{"code": 0, "data": {"fields": [], "items": []}}'):
        with pytest.raises(DataQualityError):
            parse_response(req, payload)
    assert parse_response(Request("suspend_d", req.params), packet(Request("suspend_d", req.params))) == []


def test_transport_never_follows_redirect_or_echoes_secrets():
    req = Request("daily", {"trade_date": "20120131"})
    seen = []
    def redirect(request):
        seen.append(request.url.host)
        return httpx.Response(307, headers={"Location": "https://other.invalid"})
    with httpx.Client(transport=httpx.MockTransport(redirect)) as client:
        with pytest.raises(DataQualityError, match="307"):
            Transport("fake-secret", client)(req)
    assert seen == ["api.tushare.pro"]
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="fake-secret"))) as client:
        with pytest.raises(DataQualityError, match="credential echo"):
            Transport("fake-secret", client)(req)
    with pytest.raises(DataQualityError) as error:
        parse_response(req, b'{"code": 40203, "msg": "fake-secret"}')
    assert "fake-secret" not in str(error.value)


def test_anchor_replay_has_pinned_manifest_and_no_strategy_admission(tmp_path):
    report = collect(Archive(tmp_path, synthetic), "development", "anchors", commit="a" * 40)
    assert report["complete"] and not report["strategy_input_approved"]
    assert report["mainland_listings"] == 2 and report["delisted"] == 1
    out = tmp_path / "manifests/development/anchors.json"
    original = out.read_bytes()
    again = collect(Archive(tmp_path), "development", "anchors", commit="b" * 40)
    assert again["downloaded"] == 0 and again["versions_sha256"] == report["versions_sha256"]
    assert out.read_bytes() == original


def test_low_free_space_stops_before_network(tmp_path):
    archive = Archive(tmp_path, lambda r: pytest.fail("Unexpected request"), min_free_bytes=10**25)
    with pytest.raises(DataQualityError, match="space"):
        archive.read(Request("daily", {"trade_date": "20120131"}))


def test_admission_is_aggregate_and_refuses_manifest_or_native_drift(tmp_path):
    from scripts.report_cn_panel_admission import audit

    def feed(req):
        if req.api == "suspend_d":
            return packet(req)
        return synthetic(req)

    collect(Archive(tmp_path, feed), "development", "anchors", commit="a" * 40)
    report = audit(tmp_path, "development", "anchors", commit="b" * 40)
    assert report["coverage_status"] == "blocked" and report["blockers"]["invalid_bar"] == 4
    assert report["coverage"]["sessions_checked"] == 4 and report["verified_versions"] == 28
    assert report["development_cutoffs_checked"] == 108
    assert report["coverage"]["unknown_st_at_cutoff"] == 108
    assert len(report["development_monthly_gaps"]) == 108
    assert all(g["unknown_st"] == 1 for g in report["development_monthly_gaps"].values())
    assert report["strategy_input_approved"] is report["returns_evaluated"] is False
    assert report["holdout_locked"] and "600000.SH" not in json.dumps(report)
    with pytest.raises(DataQualityError, match="scope"):
        audit(tmp_path, "sealed", "anchors", commit="a" * 40)
    manifest = tmp_path / "manifests/development/anchors.json"
    original = manifest.read_bytes()
    content = json.loads(original)
    content["versions"].popitem()
    manifest.write_text(json.dumps(content), encoding="utf-8")
    with pytest.raises(DataQualityError, match="manifest"):
        audit(tmp_path, "development", "anchors", commit="b" * 40)
    manifest.write_bytes(original)
    next((tmp_path / "native/daily").glob("*.gz")).write_bytes(b"changed")
    with pytest.raises(DataQualityError, match="receipt"):
        audit(tmp_path, "development", "anchors", commit="b" * 40)


def test_sealed_issuer_coverage_has_no_cutoff_or_performance_output(tmp_path):
    from scripts.report_cn_panel_admission import audit

    def feed(req):
        if req.api in ("income", "namechange"):
            return packet(req)
        return synthetic(req)

    collect(Archive(tmp_path, feed), "sealed", "issuers", commit="e" * 40)
    result = audit(tmp_path, "sealed", "issuers", commit="a" * 40)
    assert result["development_cutoffs_checked"] == 0 and result["development_monthly_gaps"] == {}
    assert result["holdout_locked"] and not result["returns_evaluated"] and not result["strategy_input_approved"]
    assert not any("cutoff" in key for key in result["coverage"])
    assert result["blockers"]["unknown_st"] == result["coverage"]["unknown_st_reason_uncovered"] > 0


def test_rejected_income_history_remains_in_both_denominators(tmp_path):
    from scripts.report_cn_panel_admission import audit

    def feed(req):
        if req.api == "namechange":
            return packet(req)
        if req.api == "income":
            code = req.params["ts_code"]
            return packet(req, [{"ts_code": code, "report_type": "1", "end_date": period,
                                 "n_income_attr_p": 10, "f_ann_date": "20110401"}
                                for period in ("20100831", "20101231")])
        return synthetic(req)

    collect(Archive(tmp_path, feed), "development", "issuers", commit="a" * 40)
    report = audit(tmp_path, "development", "issuers", commit="b" * 40)
    c = report["coverage"]
    assert report["blockers"]["invalid_income"] == 2
    assert c["income_rows_received"] == c["rows_in_invalid_histories"] == 4
    assert c["income_cutoff_slots"] == c["income_at_cutoff_invalid_history"] > 0
    assert report["coverage_status"] == "blocked" and not report["returns_evaluated"]
    json.dumps(report, allow_nan=False)
