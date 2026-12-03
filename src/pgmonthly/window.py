import calendar
import re
from datetime import date, timedelta

from pgmonthly.models import Window

MONTH_PATTERN = re.compile(r"^(\d{4})-(\d{2})$")


def second_tuesday(year: int, month: int) -> date:
    first = date(year, month, 1)
    offset = (calendar.TUESDAY - first.weekday()) % 7
    return first + timedelta(days=offset + 7)


def parse_month(value: str) -> tuple[int, int]:
    match = MONTH_PATTERN.fullmatch(value)
    if match is None or not 1 <= int(match.group(2)) <= 12:
        raise ValueError(f"month must be YYYY-MM with month 01-12, got {value!r}")
    return int(match.group(1)), int(match.group(2))


def meeting_window(
    year: int,
    month: int,
    since: date | None = None,
    until: date | None = None,
) -> Window:
    meeting = second_tuesday(year, month)
    prev_year, prev_month = (year - 1, 12) if month == 1 else (year, month - 1)
    window = Window(
        since=since or second_tuesday(prev_year, prev_month),
        until=until or meeting - timedelta(days=1),
        meeting=meeting,
    )
    if window.since > window.until:
        raise ValueError(f"since {window.since} is after until {window.until}")
    return window
