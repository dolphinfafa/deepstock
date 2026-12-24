"""EDGAR business days, SEC public times and XNYS decision-session assignment.

All rules here are deterministic and use no network. EDGAR follows regular
observed federal holidays plus documented one-off full-day closures. XNYS
sessions, early closes and exchange holidays come from exchange_calendars.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from functools import lru_cache
from zoneinfo import ZoneInfo

import exchange_calendars as xcals
import pandas as pd

NEW_YORK = ZoneInfo("America/New_York")
DECISION_CUTOFF = time(9, 0)
AFTER_HOURS_8K = time(17, 30)
NEXT_DAY_DISSEMINATION = time(6, 0)
CALENDAR_START = "2014-01-02"

# Source notices and archive evidence in docs/research/sec-edgar-calendar-20261225.md.
# Keep these dates explicit. Christmas Eve can be a filing day in other years.
EDGAR_SPECIAL_CLOSURES = frozenset({
    date(2014, 12, 26),
    date(2018, 12, 5),
    date(2018, 12, 24),
    date(2019, 12, 24),
    date(2020, 12, 24),
    date(2024, 12, 24),
    date(2025, 1, 9),
    date(2025, 12, 24),
    date(2025, 12, 26),
    date(2026, 12, 24),
})


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (n - 1))


def _last_weekday(year: int, month: int, weekday: int) -> date:
    following = date(year + (month == 12), month % 12 + 1, 1)
    last = following - timedelta(days=1)
    return last - timedelta(days=(last.weekday() - weekday) % 7)


def _observed(day: date) -> date:
    if day.weekday() == 5:
        return day - timedelta(days=1)
    if day.weekday() == 6:
        return day + timedelta(days=1)
    return day


def _holidays_by_rule(year: int) -> set[date]:
    days = {
        _observed(date(year, 1, 1)),
        _nth_weekday(year, 1, 0, 3),   # Birthday of Martin Luther King, Jr.
        _nth_weekday(year, 2, 0, 3),   # Washington's Birthday
        _last_weekday(year, 5, 0),     # Memorial Day
        _observed(date(year, 7, 4)),
        _nth_weekday(year, 9, 0, 1),   # Labor Day
        _nth_weekday(year, 10, 0, 2),  # Columbus Day
        _observed(date(year, 11, 11)),
        _nth_weekday(year, 11, 3, 4),  # Thanksgiving Day
        _observed(date(year, 12, 25)),
    }
    if year >= 2021:
        days.add(_observed(date(year, 6, 19)))
    return days


@lru_cache(maxsize=None)
def federal_holidays(year: int) -> frozenset[date]:
    """Observed US federal holidays falling in ``year``.

    New Year's Day on a Saturday is observed on the prior Friday, which falls
    in the previous calendar year, so adjacent years are evaluated as well.
    """
    candidates = _holidays_by_rule(year - 1) | _holidays_by_rule(year) | _holidays_by_rule(year + 1)
    return frozenset(day for day in candidates if day.year == year)


def is_regular_federal_workday(day: date) -> bool:
    """Baseline weekdays for archive checks, before one-off closures."""
    return day.weekday() < 5 and day not in federal_holidays(day.year)


def is_edgar_business_day(day: date) -> bool:
    return is_regular_federal_workday(day) and day not in EDGAR_SPECIAL_CLOSURES


def next_edgar_business_day(day: date) -> date:
    day += timedelta(days=1)
    while not is_edgar_business_day(day):
        day += timedelta(days=1)
    return day


def edgar_business_days_between(earlier: date, later: date) -> int:
    """Number of EDGAR business days in (earlier, later]."""
    if later <= earlier:
        return 0
    count, day = 0, earlier
    while day < later:
        day += timedelta(days=1)
        count += is_edgar_business_day(day)
    return count


def parse_acceptance(raw: str) -> datetime:
    """Parse SEC ACCEPTANCE-DATETIME (YYYYMMDDHHMMSS, US Eastern) to aware UTC."""
    text = str(raw or "").strip()
    if len(text) != 14 or not text.isdigit():
        raise ValueError("ACCEPTANCE-DATETIME must be 14 digits")
    local = datetime.strptime(text, "%Y%m%d%H%M%S").replace(tzinfo=NEW_YORK)
    return local.astimezone(timezone.utc)


def is_8k_family(form: str | None) -> bool:
    return str(form or "").upper().startswith("8-K")


def sec_public_at(acceptance_utc: datetime, form: str | None) -> datetime:
    """Time the filing is publicly disseminated by EDGAR.

    An 8-K accepted after 17:30 ET (or on a non-EDGAR business day) is treated
    as public at 06:00 ET on the next EDGAR business day. Other forms use the
    acceptance time.
    """
    local = acceptance_utc.astimezone(NEW_YORK)
    if not is_8k_family(form):
        return acceptance_utc
    if is_edgar_business_day(local.date()) and local.time() <= AFTER_HOURS_8K:
        return acceptance_utc
    day = next_edgar_business_day(local.date())
    return datetime.combine(day, NEXT_DAY_DISSEMINATION, NEW_YORK).astimezone(timezone.utc)


@lru_cache(maxsize=1)
def xnys():
    return xcals.get_calendar("XNYS", start=CALENDAR_START)


def is_xnys_session(day: date) -> bool:
    return bool(xnys().is_session(pd.Timestamp(day)))


def decision_cutoff(session: date) -> datetime:
    return datetime.combine(session, DECISION_CUTOFF, NEW_YORK).astimezone(timezone.utc)


def session_close(session: date) -> datetime:
    return xnys().session_close(pd.Timestamp(session)).to_pydatetime().astimezone(timezone.utc)


def previous_session(session: date) -> date:
    return xnys().previous_session(pd.Timestamp(session)).date()


def next_session(session: date) -> date:
    return xnys().next_session(pd.Timestamp(session)).date()


def assign_session(available_at: datetime) -> tuple[date, date, str]:
    """Return (decision session S, previous session P, overnight|intraday).

    S is the first XNYS session whose 09:00 ET cutoff is strictly after the
    availability time. The timing is overnight when availability is at or
    after the actual (possibly early) close of P, otherwise intraday.
    """
    if available_at.tzinfo is None:
        raise ValueError("Availability time must be timezone-aware")
    cal = xnys()
    local_day = available_at.astimezone(NEW_YORK).date()
    session = cal.date_to_session(pd.Timestamp(local_day), direction="next").date()
    while decision_cutoff(session) <= available_at:
        session = next_session(session)
    prior = previous_session(session)
    timing = "overnight" if available_at >= session_close(prior) else "intraday"
    return session, prior, timing


def sessions_between(start: date, end: date) -> list[date]:
    return [value.date() for value in xnys().sessions_in_range(pd.Timestamp(start), pd.Timestamp(end))]


def et_window(day: date, start: time, end: time) -> tuple[datetime, datetime]:
    return (datetime.combine(day, start, NEW_YORK).astimezone(timezone.utc),
            datetime.combine(day, end, NEW_YORK).astimezone(timezone.utc))
