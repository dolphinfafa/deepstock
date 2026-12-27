"""NYSE second bins and suffix diagnostics must never substitute for real identifiers."""
from datetime import datetime, timedelta

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_halt_coverage as coverage

T = datetime.fromisoformat("2026-12-07T10:00:00-05:00")


def printed(symbol="EX", end="10:05:00"):
    return coverage.read_row(["2026-12-07", "10:00:00", symbol, "", "NYSE", "LULD Pause",
                              "2026-12-07" if end else "", end], "NYSE", {"2026-12-07"})


def feed(symbol="EX", offset=50):
    stamp = (T + timedelta(microseconds=offset)).isoformat()
    return dict(symbol=symbol, stamp=stamp)


@pytest.mark.parametrize(("delta", "outcome"), [
    (-1, "unpaired"), (0, "strict"), (1, "strict"), (999999, "strict"), (1000000, "unpaired")
])
def test_only_the_displayed_second_counts(delta, outcome):
    groups, unused = coverage.associate([printed()], {"a": feed(offset=delta)})
    assert groups[0]["kind"] == outcome
    assert unused == (["a"] if outcome == "unpaired" else [])


def test_exchange_versions_not_deduplicated_away():
    groups, unused = coverage.associate([printed(), printed(end="")], {"a": feed()})
    assert not unused and len(groups) == 1 and groups[0]["rows"] == [0, 1]
    with pytest.raises(DataQualityError):
        coverage.associate([printed()], {"a": feed(), "b": feed(offset=80)})


@pytest.mark.parametrize(("public", "other", "schemes"), [
    ("EX PRI", "EX-I", ["integrated"]), ("EX PRI", "EX$I", ["act"]), ("EX PRI", "EXpI", ["cqs"]),
    ("EX WS", "EX.W", ["act"]), ("EX U", "EX.U", ["cqs", "act"]), ("EX U", "EX=", ["integrated"])
])
def test_review_only_secondary_not_strict(public, other, schemes):
    rows, unused = coverage.associate([printed(public)], {"f": feed(other)})
    assert not unused and rows[0]["kind"] == "diagnostic" and rows[0]["strict"] == []
    assert rows[0]["alternatives"] == {"f": schemes}
    wrong, _ = coverage.associate([printed(public)], {"f": feed(other, 1000000)})
    assert wrong[0]["kind"] == "unpaired"


@pytest.mark.parametrize("ticker", ["EX PR", "EX  PRI", "Ex PRI", "EX I", "EX-U", "EXW", "EX."])
def test_no_generic_identifier_harmonization(ticker):
    assert not coverage.spellings(ticker)


def test_competing_spellings_or_raw_match_remain_distinct():
    candidates = {"a": feed("EX-I"), "b": feed("EX$I")}
    groups, unused = coverage.associate([printed("EX PRI")], candidates)
    assert groups[0]["kind"] == "unpaired" and unused == ["a", "b"]
    groups, unused = coverage.associate([printed("EX-I"), printed("EX PRI")], {"a": feed("EX-I")})
    assert groups[0]["kind"] == "strict" and groups[1]["kind"] == "unpaired" and not unused


def test_validated_venue_and_complete_schedule_columns():
    row = ["2026-12-07", "10:00:00", "EX", "", "NYSE", "LULD Pause", "2026-12-07", "10:03:00"]
    def read(x):
        return coverage.read_row(x, "NYSE", {row[0]})
    for n, v in ((0, "2026-12-25"), (1, "10:00:00.100"), (2, " EX"), (4, "NYSE Arca"), (6, ""), (7, "")):
        bad = row.copy()
        bad[n] = v
        with pytest.raises(DataQualityError):
            read(bad)
    assert read(row[:6] + [coverage.FOLLOW] * 2)["kind"] == "subsequent"


def test_poll_radius_inclusive_and_half_session_exact_close():
    edge = timedelta(minutes=2)
    result = coverage.coverage(T, [T - edge, T, T + edge])
    assert result == dict(before=2, after=2, nearby=3, hours="regular")
    assert coverage.window(T.replace(day=24, hour=13)) == "post"
    assert coverage.window(T.replace(day=24, hour=12, minute=59)) == "regular"
    assert coverage.window(T.replace(hour=20)) == "outside"
    assert coverage.window(T.replace(hour=4)) == "pre"


def test_original_reason_and_later_schedule_are_different_fields():
    def change(n, code, trade):
        return [n, (T + timedelta(minutes=n)).isoformat(), code, None, None, None, None, trade, "id"]
    item = printed()
    versions = [change(1, "M", None), change(2, "M", item["end"]), change(3, "D", None)]
    stats = coverage.checked_schedules([coverage.schedule(item, versions)])
    assert stats["any_exact"] == stats["initial_reason"] == stats["forecast_first"] == 1
    assert stats["initial"] == stats["final_second"] == stats["final_reason"] == 0
    assert stats["final_missing"] == 1


def test_earlier_feed_only_uses_state_strictly_before_new_time():
    earlier = (T - timedelta(minutes=5)).isoformat()
    versions = [[1, earlier, "T1", None, None, None, None, None, "a"],
                [2, T.isoformat(), "T3", None, None, None, None, earlier, "b"]]
    sample = {"k": dict(symbol="EX", stamp=earlier, versions=versions)}
    older, = coverage.compare_earlier(printed(), sample)
    assert older["prior"] and older["status"] == "no_schedule"
    assert not coverage.compare_earlier(printed("EX.A"), sample)
