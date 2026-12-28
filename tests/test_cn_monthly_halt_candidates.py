import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_halt_candidates as review


@pytest.mark.parametrize("heading,reason", [
    ("ambiguous", "memo_conflict"), ("opening_hour", "heading_only"), ("first_hour", "heading_only"),
    ("one_hour", "duration_only"), ("duration", "duration_only"), ("no_halt_row", "no_complete_time"),
    ("resumed_1030", "no_complete_time"), (None, "no_complete_time"),
])
def test_cannot_infer_an_open_from_notice_heading(heading, reason):
    kind, value = review.candidate("blank_single", [], [], False, [], False, heading)
    assert kind == reason and value is None


def test_preserve_issuer_and_calendar_conflicts():
    assert review.candidate("blank_pair", [], [], True, [], False, "duration") == ("issuer_hour", review.FIRST)
    calendar = [[34560, 36960]]
    issuer = [[35160, 36960]]
    assert review.candidate("blank_single", [], calendar, False, issuer, True, None) == ("period_conflict", None)
    assert review.candidate("blank_single", [], [], True, [], False, "ambiguous") == ("memo_conflict", None)
    assert review.candidate("open_end", [], calendar, False, [], False, None) == ("open_end", None)


def test_all_periods_must_be_corroborated():
    raw = [[34200, 37860], [37860, 53820]]
    with pytest.raises(DataQualityError):
        review.candidate("multiple", raw, [], False, [], False, None)
    assert review.candidate("multiple", raw, raw, False, [], False, None) == ("daily_calendar", raw)
    assert review.candidate("multiple", raw, [], False, raw, False, None) == ("unsigned_copy", raw)
    assert review.candidate("multiple", raw, raw, False, raw, True, None) == ("exchange_reproduction", raw)
    assert review.candidate("multiple", raw, raw[:1], False, [], False, None) == ("period_conflict", None)
    assert review.candidate("blank_single", [], raw, False, [], False, None) == ("calendar_only", raw)


@pytest.mark.parametrize("bad", [[], [[34203, 37800]], [[34200, 37800], [37740, 39240]], [[37800, 34200]],
                                 [[34200, 54060]], [[34200.0, 37800]]])
def test_minutes_never_round_implicitly(bad):
    with pytest.raises(DataQualityError):
        review.periods(bad)


def test_diagnostic_lookup_never_releases_price(monkeypatch):
    s, day = "002703.SZ", "20121102"
    row = dict(symbol=s, day=day, category="period_conflict", opening_withheld=True)
    data = dict(scope="retrospective", unit="seconds_since_midnight", candidate_precision="minute", records=[row])
    monkeypatch.setattr(review, "PROOF", review.pin(data))
    assert review.lookup(data, s, day)["record"] == row
    omitted = review.lookup(data, s, "20121031")
    assert omitted["record"] is None and not omitted["strategy_input_approved"]
    row["opening_withheld"] = False
    with pytest.raises(DataQualityError):
        review.lookup(data, s, day)
    monkeypatch.setattr(review, "PROOF", review.pin(data))
    with pytest.raises(DataQualityError):
        review.lookup(data, s, day)
