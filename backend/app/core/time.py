from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta, timezone

# India has no DST; a fixed offset avoids the Windows tzdata dependency.
IST = timezone(timedelta(hours=5, minutes=30), "IST")


def now_ist() -> datetime:
    return datetime.now(IST)


def today_ist() -> date:
    return now_ist().date()


def utcnow_naive() -> datetime:
    """Naive UTC timestamps stored in the database (SQLite cannot keep tz info)."""
    return datetime.now(UTC).replace(tzinfo=None)


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def parse_hhmm(value: str) -> time:
    hour, minute = value.strip().split(":")
    return time(int(hour), int(minute))


def close_datetime_ist(day: date, close_hhmm: str) -> datetime:
    return datetime.combine(day, parse_hhmm(close_hhmm), tzinfo=IST)


def parse_demo_at(value: str | None) -> datetime | None:
    """Parse an ISO timestamp for demo time overrides. Naive values are treated as IST."""
    if not value:
        return None
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)
    return dt.astimezone(IST)
