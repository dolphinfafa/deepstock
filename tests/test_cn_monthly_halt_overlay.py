import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_halt_overlay as overlay


def record(**items):
    row = dict(symbol="600000.SH", day="20120703", category="duration_only", slot="month_end",
               candidate_seconds=None, opening_withheld=True, historical_delivery_verified=False,
               evidence=dict(notice=[]))
    row.update(items)
    return row


def supplement(row, **items):
    x = dict(symbol=row["symbol"], day=row["day"], slot=row["slot"], prior=overlay.pin(row),
             opening_withheld=True, periods=overlay.minutes([[34200, 37800]]), assessment="dated_body")
    x.update(items)
    return x


@pytest.mark.parametrize("start,precision,expected", [
    (34200, False, "opening_minute"), (34200, True, "exact_open"),
    (34204, True, "opening_seconds"), (34260, False, "later"),
])
def test_notice_precision_survives_rounding(start, precision, expected):
    values = [dict(start=start, end=37800, start_seconds=precision, end_seconds=False)]
    entry = record(category="exchange_reproduction", candidate_seconds=[[start-start % 60, 37800]],
                   evidence=dict(notice=values))
    _, result = overlay.overlay(entry, None)
    assert result == values and overlay.location(result) == expected


@pytest.mark.parametrize("bad", [
    dict(periods=overlay.minutes([[34200, 37800], [36000, 38040]])), dict(assessment="duration"),
    dict(opening_withheld=False), dict(prior="different"), dict(day="20120101"),
    dict(periods=overlay.minutes([[34205, 37800]])),
])
def test_reject_different_or_partial_evidence(bad):
    r = record()
    with pytest.raises(DataQualityError):
        overlay.overlay(r, supplement(r, **bad))


def test_known_period_conflict_cannot_be_overwritten():
    r = record(symbol="600455.SH", category="period_conflict")
    with pytest.raises(DataQualityError):
        overlay.overlay(r, supplement(r))
    kept = supplement(r, periods=[], assessment="conflict")
    assert overlay.overlay(r, kept) == ("conflict", [])


def test_only_fill_a_missing_bound_and_preserve_old():
    before = record()
    s = supplement(before)
    assert overlay.overlay(before, s) == ("dated_body", s["periods"])
    assert not before["candidate_seconds"]
    with pytest.raises(DataQualityError):
        overlay.overlay(record(candidate_seconds=[[34200, 37800]]), s)


def test_stored_alternatives_keep_exact_and_rounded_separate():
    dated = [dict(start=34574, end=36960, start_seconds=True, end_seconds=False)]
    r = record(symbol="600455.SH", evidence=dict(parsed=[], calendar=[[34560, 36960]], notice=dated))
    result = overlay.alternatives(r, dict(first=577, second=None), {"positive": "0x80"}, None)
    assert result["notice"]["primary"]["interior"][0]["end_free"] == 14
    assert result["calendar"]["primary"]["interior"][0]["end_free"] == 0


def test_lookup_and_storage_are_separate(tmp_path):
    with pytest.raises(DataQualityError):
        overlay.report(tmp_path, symbol="000001.SZ", day="20120703", save=True)
    with pytest.raises(DataQualityError):
        overlay.report(tmp_path, day="20120703")


def test_off_calendar_residual_has_no_inferred_bound():
    entry = record(slot="outside")
    kind, periods = overlay.overlay(entry, None)
    assert kind == "duration_only" and overlay.location(periods) == "unknown"
