"""Time helpers. Delivery rules use IST; storage uses UTC."""

from datetime import UTC, date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), "IST")


def utcnow() -> datetime:
    return datetime.now(UTC)


def now_ist() -> datetime:
    return datetime.now(IST)


def today_ist() -> date:
    return now_ist().date()


def aware(value: datetime | None) -> datetime | None:
    """SQLite drops tzinfo; PostgreSQL keeps it."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value
