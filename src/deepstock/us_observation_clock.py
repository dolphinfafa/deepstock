"""Exchange clock for the order-free Windows observations."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import exchange_calendars as xcals
import pandas as pd


class PlanCutoffMissed(ValueError):
    """Prospective evidence cannot be created once the next session opens."""


def completed_session(now: datetime) -> pd.Timestamp:
    if now.utcoffset() is None:
        raise ValueError("A timezone-aware observation clock is required")
    day = now.astimezone(timezone.utc).date()
    calendar = xcals.get_calendar("XNYS", start=day - timedelta(days=15), end=day)
    return next(s for s in reversed(calendar.sessions) if calendar.session_close(s) < pd.Timestamp(now))


def expected_observation_date(as_of: date) -> str:
    """Resolve a dated governance decision at the Shanghai 07:30 task time."""
    run = datetime.combine(as_of, time(7, 30), ZoneInfo("Asia/Shanghai"))
    return completed_session(run).date().isoformat()


def require_before_next_open(day: str, now: datetime) -> None:
    end = date.fromisoformat(day) + timedelta(days=15)
    calendar = xcals.get_calendar("XNYS", start=day, end=end)
    following = calendar.next_session(pd.Timestamp(day))
    if pd.Timestamp(now) >= calendar.session_open(following):
        raise PlanCutoffMissed("Plan finished after next session open; no backdated prospective plan")


def require_current_session(day: str, now: datetime | None = None) -> None:
    now = now or datetime.now(timezone.utc)
    expected = completed_session(now).date().isoformat()
    if day != expected:
        raise ValueError(f"Expected completed XNYS session {expected}, received {day}")
    require_before_next_open(day, now)
