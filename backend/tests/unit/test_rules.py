from datetime import date, datetime

import pytest

from app.core.clock import IST
from app.rules.address import missing_address_parts, pincode_format_ok, resolve_city
from app.rules.delivery import allowed_dates, check_date

FRIDAY_NOON = datetime(2026, 12, 25, 13, 0, tzinfo=IST)


@pytest.mark.parametrize(
    ("day", "slot", "problem"),
    [
        (25, "evening", None),
        (25, "morning", "slot_over"),
        (26, "morning", None),
        (27, "morning", "sunday"),
        (28, "evening", None),
        (29, "evening", "too_far"),
        (24, "evening", "past"),
    ],
)
def test_reattempt_window(day, slot, problem) -> None:
    assert check_date(date(2026, 12, day), slot, FRIDAY_NOON) == problem


def test_allowed_dates_skip_sunday() -> None:
    assert [d.day for d in allowed_dates(FRIDAY_NOON)] == [25, 26, 28]


def test_address_rules() -> None:
    assert not pincode_format_ok("40002") and not pincode_format_ok("012345")
    assert missing_address_parts({"line1": "Gandhi Nagar"}) == ["line1", "landmark", "pincode"]
    assert resolve_city("400021", None, "Pune") == "Mumbai"
