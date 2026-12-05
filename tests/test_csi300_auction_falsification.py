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
