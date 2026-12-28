"""Synthetic checks for the development-only US inventory reader."""
from collections import Counter

import pytest

from scripts.report_us_inventory_fields import calendar, count_month, fields


def row(day):
    return dict(date=day, symbol="A", adjusted_close="1", close="501", volume="2", open="1")


def test_calendar_includes_warmup_but_no_holdout():
    days, ends = calendar()
    assert days[0] == "2014-01-02"
    assert days[ends[0]] == "2015-01-30"
    assert days[ends[-1]] == days[-1] == "2024-12-31"
    assert len(ends) == 120
    assert len(days) == 2768


def test_fields_discard_outside_before_validation_and_refuse_bad_identity():
    allowed = {"2024-12-31"}
    rows = [row("2024-12-31"), {"date": "2025-01-02"}]
    assert fields(rows, "A", allowed)[0] == allowed
    with pytest.raises(ValueError):
        fields(rows * 2, "A", allowed)
    with pytest.raises(ValueError):
        fields(rows, "B", allowed)


def aggregate(rows, next_end=254):
    counts = Counter()
    days = list(range(255))
    count_month(counts, days, 252, fields(rows, "A", set(days)), next_end)
    return counts


def test_forward_fields_cannot_filter_month_end_or_pad_missing_quotes():
    rows = [row(i) for i in range(255)]
    final = aggregate(rows, None)
    assert final["joint"] == final["over_500"] == 1
    assert final["over_1000"] == final["paired"] == 0
    late = aggregate(rows[:253] + [rows[254]])
    assert late["joint"] == late["paired"] == 1
    assert late["next_open"] == late["no_open_through_month"] == 0
    assert aggregate(rows[:253])["no_open_through_month"] == 1
    gap = aggregate(rows[:254])
    assert gap["missing_next_close_after_open"] == gap["next_open"] == 1


def test_strict_lookbacks_and_positive_finite_values():
    rows = [row(i) for i in range(255)]
    rows[0]["adjusted_close"] = "NaN"
    counts = aggregate(rows)
    assert counts["adjusted_126"] == 1
    assert counts["joint"] == counts["adjusted_253"] == 0
    rows[0] = row(0)
    rows[233]["volume"] = "0"
    assert aggregate(rows)["joint"] == 0
    rows[233] = row(233)
    rows[232]["volume"] = "0"
    assert aggregate(rows)["joint"] == 1
    rows[252]["close"] = "inf"
    assert aggregate(rows)["joint"] == 0


def test_etf_start_set_keeps_incomplete_file_and_rejects_drift(tmp_path, monkeypatch):
    import gzip
    import hashlib
    import json
    from scripts import report_us_inventory_fields as reader

    prices = tmp_path / "prices"
    prices.mkdir()
    days = [str(i) for i in range(254)]
    records = []
    for j, symbol in enumerate(["SPY"] + [f"X{i}" for i in range(11)]):
        header = "date,symbol,adjusted_close,close,volume,open\n"
        subset = days[1:] if j == 1 else days[:-1] if j == 2 else days
        data = header + "".join(f"{d},{symbol},10,10,1,10\n" for d in subset)
        payload = gzip.compress(data.encode())
        (prices / f"{symbol}.csv.gz").write_bytes(payload)
        records.append({"symbol": symbol, "sha256": hashlib.sha256(payload).hexdigest()})
    manifest = json.dumps({"records": records}).encode()
    (tmp_path / "manifest.json").write_bytes(manifest)
    monkeypatch.setattr(reader, "BENCHMARKS", tmp_path)
    monkeypatch.setattr(reader, "ETF_MANIFEST", hashlib.sha256(manifest).hexdigest())
    stats = reader.etf_coverage(days, [252, 253])
    assert stats["initial_sector_files"] == 10
    assert stats["initial_full_files"] == 9
    assert stats["all_files_common_sessions"] == 252
    assert stats["all_files_complete_windows"] == 0
    (prices / "SPY.csv.gz").write_bytes(b"changed")
    with pytest.raises(ValueError, match="inventory mismatch"):
        reader.etf_coverage(days, [252, 253])
