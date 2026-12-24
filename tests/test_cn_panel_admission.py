"""Synthetic PIT and market-status checks. No historical signal or book is evaluated."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.asof import Fundamentals
from deepstock.research.portfolio.fundamentals import EARNINGS_TTM, earnings_vintages
from deepstock.research.portfolio.adapters.cn import exchange_symbol, status_history, normalize_session
from deepstock.research.portfolio.adapters.cn_coverage import annual_index, income_details, name_details
from scripts import report_cn_opening_checks as opening


SYMBOL = "600000.SH"


def income(period, announced, value, **changes):
    return {"ts_code": SYMBOL, "report_type": "1", "end_date": period,
            "ann_date": announced, "f_ann_date": announced, "n_income_attr_p": value, **changes}


def test_registration_precedes_admission_and_is_pinned():
    config = Path(__file__).parents[1] / "config/cn_monthly_c1_v1.json"
    raw = config.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == "d8a742a4d235eeada40a65a46e6b3e070242f241958f1d16e19b9a6ef452b81f"
    policy = json.loads(raw)
    assert policy["windows"]["holdout_locked"] is True
    assert policy["book"]["capital_cny"] == 200000 and policy["variants"]["primary"] == "combined"
    assert policy["null"]["draws"] == 1000 and policy["admission"]["unknown_blocks_admission"]


def test_ttm_preserves_vintages_of_every_component_and_intraday_cutoff():
    initial = income("20191231", "20200330", 100)
    rows = [income("20190331", "20190428", 23), initial, initial,
            income("20200331", "20200410", 30, ann_date="20200406"),
            income("20190331", "20200512", 20), income("20191231", "20200602", 95),
            income("20200630", "20200729", 64), income("20190630", "20200801", 45),
            income("20190630", "20200805", None)]
    records, stats = earnings_vintages(SYMBOL, list(reversed(rows)), "20201231")
    store = Fundamentals(pd.DataFrame(records))
    def profit(day):
        return store.as_of(EARNINGS_TTM, pd.Timestamp(day).replace(hour=15))[SYMBOL]
    assert stats["identical_duplicates"] == 1
    assert profit("2020-04-10") == 100 and profit("2020-04-11") == 107
    assert profit("2020-05-12") == 107 and profit("2020-05-13") == 110
    assert profit("2020-06-03") == 105
    assert np.isnan(profit("2020-07-30"))
    assert profit("2020-08-02") == 114 and np.isnan(profit("2020-08-06"))


def test_ttm_never_infers_publication_or_silently_uses_an_ambiguous_statement():
    rows = [income("20191231", None, 120, ann_date="20200111"),
            income("20191231", "20200112", 130, report_type="2"),
            income("20191231", "20210104", 200)]
    result, stats = earnings_vintages(SYMBOL, rows, "20201231")
    assert not result and stats["missing_actual"] == stats["outside_window"] == stats["other_type"] == 1
    a = income("20191231", "20200410", 120)
    records, stats = earnings_vintages(SYMBOL, [a, {**a, "n_income_attr_p": 122}], "20201231")
    assert stats["conflicting_vintages"] == 1 and np.isnan(records[0]["value"])
    for bad in ({"ts_code": "000001.SZ"}, {"end_date": "20191301"}, {"n_income_attr_p": float("inf")},
                {"f_ann_date": "20191010"}):
        with pytest.raises(DataQualityError):
            earnings_vintages(SYMBOL, [{**a, **bad}], "20201231")


def test_st_history_requires_an_effective_and_public_interval():
    days = ["20110103", "20110104", "20110105", "20110106", "20110107", "20110110"]
    def dated(name, start, end, announced):
        return {"ts_code": SYMBOL, "name": name, "start_date": start, "end_date": end, "ann_date": announced}
    rows = [dated("Normal", "20100101", "20110103", "20091230"),
            dated(" S*ST Name", "20110104", "20110106", "20110104"),
            dated("Normal", "20110106", "20110107", "20101230"),
            dated("Normal", "20110110", None, None)]
    st, known = status_history(SYMBOL, days, rows)
    assert known.tolist() == [True, False, True, False, True, False]
    assert st.tolist() == [False, False, True, False, False, False]
    assert not status_history(SYMBOL, days, [])[1].any()
    assert not status_history(SYMBOL, days, [dated("ST", None, None, "20100101")])[1].any()


def native():
    day = "20150112"
    base = {"ts_code": SYMBOL, "trade_date": day}
    return day, {
        "daily": [dict(base, open=10, close=9.8, high=10, low=9, vol=250, amount=245)],
        "daily_basic": [dict(base, total_mv=100, circ_mv=90, turnover_rate=1.2)],
        "adj_factor": [dict(base, adj_factor=1.25)],
        "stk_limit": [dict(base, up_limit=10, down_limit=8.20)],
        "suspend_d": []}


def test_market_units_and_observed_price_limits():
    day, data = native()
    fields, audit = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert fields["volume"][0] == 25000 and fields["amount"][0] == 245000
    assert fields["total_mcap"][0] == 1000000 and fields["float_mcap"][0] == 900000
    assert fields["turnover"][0] == pytest.approx(0.012) and fields["adj"][0] == 1.25
    assert fields["limit_up_open"][0] and not fields["limit_down_open"][0]
    assert audit["quoted"] == 1 and not audit["missing_limits"]
    data["stk_limit"].clear()
    _, audit = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert audit["missing_limits"] == 1


def test_opening_check_accounts_for_overlaps_without_admitting_fields():
    day, data = native()
    data["stk_limit"][0]["up_limit"] = 9.9
    data["suspend_d"].append(dict(ts_code=SYMBOL, trade_date=day, suspend_type="S", suspend_timing=None))
    stats, mature = opening.inspect_day(day, [SYMBOL], ["20140112"], np.array([True]), data)
    assert stats["withheld_opens"] == stats["outside_limits"] == stats["both"] == stats["either"] == 1
    assert not stats["listing_date"] and mature == {(SYMBOL, day)}
    stats, mature = opening.inspect_day(day, [SYMBOL], [day], np.array([True]), data)
    assert stats["listing_date"] == 1 and not mature
    with pytest.raises(DataQualityError, match="anniversary"):
        opening.inspect_day(day, [SYMBOL], ["20140113"], np.array([True]), data)
    assert data["daily"][0]["open"] == 10 and data["stk_limit"][0]["up_limit"] == 9.9
    data["stk_limit"].clear()
    with pytest.raises(DataQualityError, match="Unreconciled"):
        opening.inspect_day(day, [SYMBOL], [day], np.array([True]), data)


def test_reviewed_opening_disclosures_are_date_specific_and_separate_same_day(tmp_path, monkeypatch):
    notices = opening.reviewed_notices()
    assert {(s, d) for (s, d), p in notices.items() if d == p} == {
        ("000509.SZ", "20140114"), ("000520.SZ", "20151218")}
    restores = {(r["symbol"], r["stop_exclusive"])
                for r in opening.merge(opening.disclosures(), opening.supplement()) if r["stop_type"] == "resumption"}
    observed = set(notices)
    assert opening.match_notices(observed, notices, restores) == {
        "matched": 58, "symbols": 57, "sessions": 42, "on_restoration": 43,
        "earlier_publication": 56, "same_day_publication": 2}
    observed.remove(("000509.SZ", "20140114"))
    observed.add(("000509.SZ", "20140109"))
    with pytest.raises(DataQualityError, match="do not match"):
        opening.match_notices(observed, notices, restores)
    path = tmp_path / "changed.csv"
    path.write_bytes(opening.NOTICES.read_bytes().replace(b"20140114", b"20140109"))
    monkeypatch.setattr(opening, "NOTICES", path)
    with pytest.raises(DataQualityError, match="Unreviewed"):
        opening.reviewed_notices()


def test_opening_checks_only_label_dated_development_calendar_slots():
    days = pd.bdate_range("2011-12-20", "2020-12-31").strftime("%Y%m%d").tolist()
    slots = opening.calendar_slots(days)
    assert Counter(slots.values()) == {"month_end": 108, "first_session": 108, "sessions_2_to_5": 432}
    assert slots[days.index("20111230")] == "month_end"
    assert slots[days.index("20120102")] == "first_session"
    assert slots[days.index("20120106")] == "sessions_2_to_5"
    assert days.index("20120109") not in slots
    for changed in (days[20:], days + ["20210101"], days[:-21], days[::-1]):
        with pytest.raises(DataQualityError):
            opening.calendar_slots(changed)


@pytest.mark.parametrize("timing,reason", [
    (None, "halt_quote_conflict"), ("09:30-10:00", "delayed_open"), ("9:30-10:30", "delayed_open"),
    ("09:15:00-09:45:00", "delayed_open"), ("10:15-10:00", "unknown_halt_timing"),
    ("unknown", "unknown_halt_timing"), ("09:30-99:30", "unknown_halt_timing"),
])
def test_daily_first_print_cannot_fill_an_uncertain_or_delayed_open(timing, reason):
    day, data = native()
    data["suspend_d"].append(dict(ts_code=SYMBOL, trade_date=day, suspend_type="S", suspend_timing=timing))
    f, counts = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert counts[reason] == 1 and np.isnan(f["open"][0]) and not f["limit_up_open"][0]
    assert f["close"][0] == 9.8 and f["volume"][0] == 25000 and data["daily"][0]["open"] == 10
    assert not f["suspended"][0] and f["turnover"][0] > 0


def test_a_later_intraday_halt_does_not_erase_an_observed_open():
    day, data = native()
    data["suspend_d"].append(dict(ts_code=SYMBOL, trade_date=day, suspend_type="S", suspend_timing="09:59-10:09"))
    f, counts = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert f["open"][0] == 10 and f["limit_up_open"][0] and not counts["delayed_open"]
    data["suspend_d"].append(dict(ts_code=SYMBOL, trade_date=day, suspend_type="S", suspend_timing=None))
    data["suspend_d"].append(dict(ts_code=SYMBOL, trade_date=day, suspend_type="R", suspend_timing=None))
    f, counts = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert counts["unknown_halt_timing"] and np.isnan(f["open"][0])


def test_absence_does_not_imply_a_halt_or_zero_turnover_and_no_forward_fill():
    day, data = native()
    data["daily"].clear()
    fields, audit = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert audit["unexplained_absence"] == 1
    assert np.isnan(fields["turnover"][0]) and np.isnan(fields["close"][0])
    data["suspend_d"].append(dict(ts_code=SYMBOL, trade_date=day, suspend_type="S", suspend_timing=None))
    fields, audit = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert fields["turnover"][0] == 0 and np.isnan(fields["open"][0])
    assert audit["confirmed_halt"] == 1 and not audit["unexplained_absence"]
    data["suspend_d"][0]["suspend_timing"] = "10:00:00"
    _, audit = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert audit["unexplained_absence"] == 1


def test_ambiguous_join_invalid_units_and_historical_master_gaps_block():
    day, data = native()
    _, audit = normalize_session(day, ["000001.SZ"], np.array([True]), data)
    assert audit["outside_master"] == 1
    _, audit = normalize_session(day, [SYMBOL], np.array([False]), data)
    assert audit["outside_lifetime"] == 1
    data["daily_basic"][0]["circ_mv"] = -1
    fields, audit = normalize_session(day, [SYMBOL], np.array([True]), data)
    assert audit["invalid_basic"] == 1 and np.isnan(fields["float_mcap"][0])
    data["adj_factor"].append(data["adj_factor"][0])
    with pytest.raises(DataQualityError, match="duplicate"):
        normalize_session(day, [SYMBOL], np.array([True]), data)


@pytest.mark.parametrize("old,current,effective", [
    ("000022.SZ", "001872.SZ", "20181226"),
    ("000043.SZ", "001914.SZ", "20191216"),
])
def test_code_change_requires_documented_date_and_identical_overlapping_records(old, current, effective):
    day, data = native()
    assert exchange_symbol(current, day) == old
    assert exchange_symbol(current, effective) == current
    for source, rows in data.items():
        for row in rows:
            row["ts_code"] = old if source == "stk_limit" else current
    data["daily"].append({**data["daily"][0], "ts_code": old})
    f, audit = normalize_session(day, [current], np.array([True]), data)
    assert f["limit_up_open"][0] and audit["matched_alias_pairs"] == 1
    assert audit["quoted"] == 1 and audit["outside_master"] == 0 and audit["missing_limits"] == 0
    with pytest.raises(DataQualityError, match="Both sides"):
        normalize_session(day, [old, current], np.array([True, True]), data)
    data["daily"][1]["close"] = 9.7
    with pytest.raises(DataQualityError, match="duplicate"):
        normalize_session(day, [current], np.array([True]), data)
    data["daily"].pop()
    for rows in data.values():
        for row in rows:
            row["trade_date"] = effective
    f, audit = normalize_session(effective, [current], np.array([True]), data)
    assert audit["obsolete_code"] == 1 and audit["missing_limits"] == 1
    assert not f["limit_known"][0]


def test_vintage_conflicts_affect_only_visible_components_until_a_public_revision():
    rows = [income("20190331", "20190420", 20), income("20191231", "20200320", 80),
            income("20200331", "20200415", 30),
            income("20190331", "20200430", 21, update_flag="0"),
            income("20190331", "20200430", 25, update_flag="1"),
            income("20190331", "20200630", 28),
            income("20180331", "20200701", 7), income("20180331", "20200701", 8)]
    records, stats = earnings_vintages(SYMBOL, rows, "20201231")
    assert stats["conflicting_vintages"] == 2 and stats["conflicts_with_both_update_flags"] == 1
    days = ["20190131", "20190430", "20200430", "20200529", "20200630", "20200731", "20200831"]
    monthly = defaultdict(Counter)
    counts = income_details(days, (0, 6), records, range(len(days)), monthly)
    assert counts == {"income_at_cutoff_not_yet_available": 1, "income_at_cutoff_incomplete": 1,
                      "income_at_cutoff_conflicting_input": 2, "income_at_cutoff_available": 2}
    assert [k for k, d in monthly.items() if d["income_conflicting_input"]] == ["20200529", "20200630"]
    assert records[-1]["value"] == 82 and not records[-1]["conflicting_input"]
    assert not income_details(days, (0, 6), records, {}, defaultdict(Counter))


def test_unknown_st_explanations_partition_all_days_but_never_clear_a_blocker():
    days = ["20110131", "20120131", "20120229", "20120330", "20120430", "20120531"]
    rows = [{"ts_code": SYMBOL, "name": "Issuer", "start_date": day, "end_date": day, "ann_date": ann}
            for day, ann in zip(days, [days[0], days[1], None, "20120402", "20120429"])]
    rows.append({**rows[-1], "name": "*ST Issuer"})
    _, known = status_history(SYMBOL, days, rows)
    monthly = defaultdict(Counter)
    counts = name_details(days, days[0], (0, 6), rows, known, {0, 1, 5}, monthly)
    assert counts["unknown_st_listing_day"] == 1 and counts["unknown_st_at_cutoff_after_year"] == 2
    assert counts["unknown_st_reason_same_day_notice"] == 2 and not known.any()
    assert all(counts["unknown_st_reason_" + k] == 1
               for k in ("missing_notice", "future_notice", "overlap", "uncovered"))
    assert monthly[days[0]] == {"unknown_st": 1} and monthly[days[1]]["unknown_st_after_year"] == 1
    sealed = defaultdict(Counter)
    assert name_details(days, days[0], (1, 3), rows, known, {}, sealed, invalid=True) == {
        "unknown_st_reason_invalid_history": 2}
    assert not sealed


def test_late_annual_diagnostics_cannot_repair_an_earlier_quarter():
    rows = [income("20190331", "20190430", 10), income("20200331", "20200420", 15),
            income("20191231", "20200630", 40, ann_date="20200331"),
            income("20201231", "20210301", 50, ann_date="20201231")]
    records, _ = earnings_vintages(SYMBOL, rows, "20201231")
    dates = ["20200430", "20200630", "20200731"]
    annual = annual_index(rows, "20201231")
    assert set(annual) == {2019} and np.isnan(records[1]["value"])
    assert records[1]["missing_inputs"] == ("prior_annual",)
    counts = income_details(dates, (0, 3), records, range(3), defaultdict(Counter),
                            listed="20180430", annual=annual)
    assert counts["prior_annual_earlier_nominal_date"] == counts["prior_annual_later_in_window"] == 2
    assert counts["incomplete_after_year_prior_annual"] == 2 and counts["income_after_year_available"] == 1
    assert counts["prior_annual_absent_in_window"] == 0
    early = income_details(dates, (0, 2), records[:2], range(2), defaultdict(Counter),
                           listed="20180430", annual=annual_index(rows, "20200531"))
    assert early["prior_annual_absent_in_window"] == 2 and not early["prior_annual_later_in_window"]
