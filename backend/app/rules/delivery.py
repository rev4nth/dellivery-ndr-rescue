"""Re-attempt window: today to 3 days ahead in IST, no Sundays, three slots."""

from datetime import date, datetime, timedelta
from enum import StrEnum

from app.core.clock import now_ist

MAX_DAYS_AHEAD = 3
SUNDAY = 6


class Slot(StrEnum):
    MORNING = "morning"
    AFTERNOON = "afternoon"
    EVENING = "evening"


# Same-day only. The source pack names the slots but not their hours, so these cut-offs are an
# assumption that exists solely to avoid booking a slot that has already ended today.
SLOT_END_HOUR = {Slot.MORNING: 12, Slot.AFTERNOON: 16, Slot.EVENING: 20}


class DateProblem(StrEnum):
    SUNDAY = "sunday"
    PAST = "past"
    TOO_FAR = "too_far"
    SLOT_OVER = "slot_over"


def check_date(day: date, slot: str | None = None, now: datetime | None = None) -> str | None:
    now = now or now_ist()
    today = now.date()
    if day < today:
        return DateProblem.PAST
    if day > today + timedelta(days=MAX_DAYS_AHEAD):
        return DateProblem.TOO_FAR
    if day.weekday() == SUNDAY:
        return DateProblem.SUNDAY
    if day == today:
        last = SLOT_END_HOUR[Slot(slot)] if slot else SLOT_END_HOUR[Slot.EVENING]
        if now.hour >= last:
            return DateProblem.SLOT_OVER
    return None


def allowed_dates(now: datetime | None = None) -> list[date]:
    now = now or now_ist()
    days = [now.date() + timedelta(days=offset) for offset in range(MAX_DAYS_AHEAD + 1)]
    return [day for day in days if check_date(day, None, now) is None]
