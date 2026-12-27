"""Coverage edges for the original C1 histories. No prices or external data required."""
from datetime import date, timedelta

import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_activity_history as evidence
from scripts.report_cn_turnover_windows import BASIC, HALT, POSITIVE


def sample():
    d = date(2017, 1, 1)
    days = [(d + timedelta(days=2 * i)).strftime("%Y%m%d") for i in range(280)]
    states = np.zeros(280, dtype=np.uint8)
    states[6:] = POSITIVE
    states[110:150] = HALT
    return days, states


@pytest.mark.parametrize("n", range(1, 10))
def test_prelisting_deficit_is_not_a_missing_quote(n):
    days, states = sample()
    states[6:10] = 0
    end = 259 - n
    states[269] = HALT
    result = evidence.immature(days, [end, 269], states, "A", days[10], days[end], n)
    assert result["sessions"] == 250 - n and result["pre_listing"] == n
    assert result["earliest_session"] == days[259] and result["next_cutoff"] == days[269]
    assert result["next_state"] == "confirmed_zero" and result["days_to_session"] == n
    assert states[:10].sum() == 0


def test_final_cutoff_and_final_session_are_different_boundaries():
    days, states = sample()
    r = evidence.immature(days, [250], states, "A", days[6], days[250], 5)
    assert not r["next_cutoff"] and r["earliest_session"] == days[255]
    r = evidence.immature(days[:251], [250], states[:251], "A", days[6], days[250], 5)
    assert not r["next_cutoff"] and not r["earliest_session"]


@pytest.mark.parametrize("case", ["relisted", "early", "off", "count", "recent", "no_session", "wrong_cut"])
def test_reject_missing_or_contradictory_grid(case):
    days, states = sample()
    if case == "relisted":
        states[219] = 0
    if case == "off":
        states[259] = 0
    if case == "early":
        states[4] = HALT
    if case == "recent":
        days = [(date(2019, 3, 1) + timedelta(days=i)).strftime("%Y%m%d") for i in range(len(days))]
    with pytest.raises(DataQualityError):
        evidence.immature(days, [251 if case == "wrong_cut" else 250, 269], states, "A",
                          "20170102" if case == "no_session" else days[6], days[250], 4 if case == "count" else 5)


def test_exercise_does_not_repair_the_total():
    pair = dict(day=evidence.LISTING, code=evidence.CODE, group="case", label="invalid", price=True, shares=True,
                first_fits4=True, same_rate=True, quantity_only=True, value=True, float_value=True)
    raw = [evidence.LISTING, evidence.CODE, BASIC, 0]
    assert evidence.check_exercise(raw, pair) == evidence.LISTING
    for k in ("price", "shares", "same_rate", "first_fits4", "value", "float_value", "quantity_only"):
        with pytest.raises(DataQualityError):
            evidence.check_exercise(raw, {**pair, k: False})
    for day in ("20200921", evidence.REFRESH):
        with pytest.raises(DataQualityError):
            evidence.check_exercise([day, *raw[1:]], dict(pair, day=day))
    assert raw[2] == BASIC


@pytest.mark.parametrize(("own", "unique", "label"), [(True, True, "unique"), (True, False, "shared"),
                                                     (False, False, "outside")])
def test_closing_diagnostics_need_exact_case_and_single_membership(own, unique, label):
    d, c = "20201023", "A"
    row = dict(side="case", day=d, code=c, secondary=dict(own=own, unique=unique))
    assert evidence.classify_rate(d, c, {}, {(d, c): row}) == ("closing", label)
    with pytest.raises(DataQualityError):
        evidence.classify_rate(d, c, {}, {(d, c): dict(row, side="peer")})
    with pytest.raises(DataQualityError):
        evidence.classify_rate(d, c, {}, {})
    old = next(iter(evidence.RATE_ONLY))
    assert evidence.classify_rate(*old, {}, {}) == ("earlier", "unresolved")
    with pytest.raises(DataQualityError):
        evidence.classify_rate(*old, {}, {old: row})


def test_share_issue_date_and_underlying_repeated_count():
    d, c = "20140416", "002563.SZ"
    with pytest.raises(DataQualityError):
        evidence.classify_rate(d, c, {}, {})
    key = (d, c)
    kind, basis = evidence.classify_rate(d, c, {key: "not_yet_public"}, {})
    assert (kind, basis) == ("restriction", "not_yet_public")
    source = {key: dict(kind=kind, basis=basis)}
    event = dict(day=d, code=c, age=0, remaining=20)
    row = dict(width=20, stop=d, issuer=c, events=[event])
    days = {d: 0, "20140509": 16}
    a = evidence.occurrences(row, source, days)
    later = dict(row, stop="20140509", events=[dict(event, age=16, remaining=4)])
    b = evidence.occurrences(later, source, days)
    r = evidence.exposure([a, b], source, 20)
    assert (r["windows"], r["occasions"], r["distinct"], r["at_cutoff"]) == (2, 2, 1, 1)
    assert not b["at_cutoff"] and r["max_reuse"] == 2
    for altered in (dict(row, events=[event, event]), dict(row, issuer="002862.SZ"),
                    dict(row, events=[]), dict(later, events=[dict(event, age=20, remaining=0)])):
        with pytest.raises(DataQualityError):
            evidence.occurrences(altered, source, days)
    with pytest.raises(DataQualityError):
        evidence.occurrences(later, source, {d: 0, "20140509": 20})
