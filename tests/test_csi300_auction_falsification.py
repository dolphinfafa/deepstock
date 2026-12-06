import pandas as pd

from scripts.run_csi300_auction_falsification import depth_summary, registration


def test_depth_counts_actual_common_valid_sessions():
    spec = {"symbols": ["600519.SH", "601318.SH"], "start": "2026-09-01",
            "end": "2026-09-30", "minimum_sessions": 2}
    rows = []
    for code in spec["symbols"]:
        for day in ("2026-09-01", "2026-09-02"):
            rows.append(dict(symbol=code,
                             time=pd.Timestamp(day + " 09:31", tz="Asia/Shanghai").value // 1_000_000,
                             open=10., high=11., low=9., close=10., volume=100., amount=100000.))
    frame = pd.DataFrame(rows)
    assert depth_summary(frame, spec)["depth_gate"] == "pass"
    frame.loc[3, "amount"] = 1000000.
    result = depth_summary(frame, spec)
    assert result["symbols"]["601318.SH"]["returned_sessions"] == 2
    assert result["common_exact_valid_0931_sessions"] == 1
    assert result["depth_gate"] == "pass"
    assert depth_summary(frame.iloc[:3], spec)["depth_gate"] == "fail"


def test_locked_registration():
    cfg = registration()
    assert cfg["depth"]["minimum_sessions"] == 500
    assert cfg["random_seeds"] == {"first": 1, "last": 1000}


def test_auction_overlap_uses_exact_label_and_one_lot_rounding():
    from scripts.compare_csi300_e1_auction import compare_day

    day = "2026-09-23"
    time = pd.Timestamp(day + " 09:30", tz="Asia/Shanghai").value // 1_000_000
    reference = pd.DataFrame({"symbol": ["600519.SH", "000001.SZ"], "price": [10., 12.], "vol": [10101., 10000.]})
    frame = pd.DataFrame({"symbol": ["600519.SH", "000001.SZ", "600519.SH"],
                          "time": [time, time, time + 60000],
                          "close": [10.01, 12.02, 10.], "volume": [100., 101., 101.]})
    assert compare_day(frame, reference, day) == {
        "reference_rows": 2, "matched_rows": 2, "price_matches": 1, "volume_matches": 1,
    }


def test_stage_a_coverage_counts_exact_vwap_valid_members():
    from scripts.check_csi300_e1_minute_quality import minute_quality

    day = "2026-09-23"
    stamp = pd.Timestamp(day + " 09:31", tz="Asia/Shanghai").value // 1_000_000
    frame = pd.DataFrame([
        dict(symbol="600519.SH", time=stamp, open=10., high=11., low=9., close=10., volume=100., amount=100000.),
        dict(symbol="000001.SZ", time=stamp, open=10., high=11., low=9., close=10., volume=100., amount=130000.),
        dict(symbol="601318.SH", time=stamp + 60000, open=10., high=11., low=9., close=10., volume=100., amount=100000.),
    ])
    assert minute_quality(frame, day, frame.symbol) == {
        "expected_members": 3, "structurally_valid_0931": 2,
        "exact_0931_coverage": 1 / 3, "vwap_in_range": 1,
    }


def test_capital_strict_prior_announcement_and_relative_tolerance():
    from scripts.check_csi300_e1_capital import compare_capital

    def stamp(day):
        return pd.Timestamp(day, tz="Asia/Shanghai").value // 1_000_000

    def record(ann, effective, shares):
        return {"m_anntime": stamp(ann) if ann else None,
                "m_timetag": stamp(effective), "circulating_capital": shares}

    rows = [record("2026-01-01", "2026-01-01", 1005),
            record("2026-01-03", "2026-01-02", 2000),
            record("2026-01-02", "2026-01-04", 3000),
            record(None, "2026-01-02", 4000)]
    data = {"600519.SH": rows}
    reference = {"symbols": ["600519.SH"], "reference": [
        {"symbol": "600519.SH", "signal_date": "2026-01-03", "circulating_shares": 1000},
        {"symbol": "600519.SH", "signal_date": "2026-01-01", "circulating_shares": 1000}]}
    rules = {"relative_error_max": 0.005, "minimum_announcement_date_fraction": 0.99,
             "minimum_match_fraction": 0.99}
    result = compare_capital(data, {"600519.SH": list(reversed(rows))}, reference, rules)
    assert result["matched_rows"] == 1
    assert result["missing_prior_record"] == 1
    assert result["announcement_date_fraction"] == 0.75
    assert result["fresh_repeat_identical"]
    assert not result["gates"]["announcement_date_fraction"]
    assert not result["gates"]["circulating_shares_equivalence"]
    result = compare_capital(data, {"600519.SH": rows[:-1]}, reference, rules)
    assert not result["fresh_repeat_identical"]


def test_capital_rejects_conflicting_latest_records_and_empty_constituents():
    from scripts.check_csi300_e1_capital import compare_capital

    stamp = pd.Timestamp("2026-01-01", tz="Asia/Shanghai").value // 1_000_000
    row = {"m_anntime": stamp, "m_timetag": stamp, "circulating_capital": 1000}
    data = {"600519.SH": [row, dict(row, circulating_capital=1001)], "000001.SZ": []}
    reference = {"symbols": list(data), "reference": [
        {"symbol": symbol, "signal_date": "2026-01-02", "circulating_shares": 1000}
        for symbol in data]}
    rules = {"relative_error_max": 0.005, "minimum_announcement_date_fraction": 0.99,
             "minimum_match_fraction": 0.99}
    result = compare_capital(data, data, reference, rules)
    assert result["matched_rows"] == 0
    assert result["ambiguous_prior_record"] == 1
    assert result["missing_prior_record"] == 1
    assert not result["gates"]["all_constituents_returned"]
