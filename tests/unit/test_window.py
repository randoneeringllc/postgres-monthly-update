from datetime import date

import pytest

from pgmonthly.window import meeting_window, parse_month, second_tuesday


@pytest.mark.parametrize(
    ("year", "month", "expected"),
    [
        (2026, 9, date(2026, 9, 8)),
        (2026, 10, date(2026, 10, 13)),
        (2026, 11, date(2026, 11, 10)),
        (2026, 12, date(2026, 12, 8)),
        (2027, 1, date(2027, 1, 12)),
        (2027, 2, date(2027, 2, 9)),
    ],
)
def test_second_tuesday(year: int, month: int, expected: date) -> None:
    assert second_tuesday(year, month) == expected


@pytest.mark.parametrize(
    ("year", "month", "since", "until", "meeting"),
    [
        (2026, 12, date(2026, 11, 10), date(2026, 12, 7), date(2026, 12, 8)),
        (2027, 1, date(2026, 12, 8), date(2027, 1, 11), date(2027, 1, 12)),
        (2026, 11, date(2026, 10, 13), date(2026, 11, 9), date(2026, 11, 10)),
    ],
)
def test_meeting_window_defaults(
    year: int, month: int, since: date, until: date, meeting: date
) -> None:
    window = meeting_window(year, month)
    assert (window.since, window.until, window.meeting) == (since, until, meeting)


def test_meeting_window_overrides() -> None:
    window = meeting_window(2026, 12, since=date(2026, 11, 1), until=date(2026, 11, 30))
    assert window.since == date(2026, 11, 1)
    assert window.until == date(2026, 11, 30)
    assert window.meeting == date(2026, 12, 8)


def test_meeting_window_rejects_inverted_range() -> None:
    with pytest.raises(ValueError, match="after until"):
        meeting_window(2026, 12, since=date(2026, 12, 5), until=date(2026, 12, 1))


@pytest.mark.parametrize(
    ("value", "expected"),
    [("2026-12", (2026, 12)), ("2027-01", (2027, 1))],
)
def test_parse_month_valid(value: str, expected: tuple[int, int]) -> None:
    assert parse_month(value) == expected


@pytest.mark.parametrize(
    "value", ["2026-13", "2026-00", "202612", "Dec 2026", "2026-12\n"]
)
def test_parse_month_invalid(value: str) -> None:
    with pytest.raises(ValueError, match="YYYY-MM"):
        parse_month(value)
