from collections.abc import Callable
from datetime import date

import pytest

from pgmonthly.errors import SourceParseError
from pgmonthly.sources.versioning import parse_versioning


def test_parse_versioning(fixture_html: Callable[[str], str]) -> None:
    versions = parse_versioning(fixture_html("versioning.html"))
    assert len(versions) == 30
    latest = versions[0]
    assert latest.major == "19"
    assert latest.current_minor == "19.0"
    assert latest.supported is True
    assert latest.first_release == date(2026, 11, 19)
    assert latest.final_release == date(2031, 11, 19)
    pg14 = next(v for v in versions if v.major == "14")
    assert pg14.supported is False
    assert pg14.current_minor == "14.25"
    assert pg14.final_release == date(2026, 11, 12)
    assert [v.major for v in versions if v.supported] == ["19", "18", "17", "16", "15"]


def test_parse_versioning_rejects_empty_supported_cell() -> None:
    html = (
        "<table><tbody><tr><td>19</td><td>19.0</td><td></td>"
        "<td>November 19, 2026</td><td>November 19, 2031</td></tr></tbody></table>"
    )
    with pytest.raises(SourceParseError, match="Supported"):
        parse_versioning(html)


def test_parse_versioning_rejects_bad_date() -> None:
    html = (
        "<table><tbody><tr><td>19</td><td>19.0</td><td>Yes</td>"
        "<td>someday</td><td>November 19, 2031</td></tr></tbody></table>"
    )
    with pytest.raises(SourceParseError, match="someday"):
        parse_versioning(html)


def test_parse_versioning_rejects_missing_table() -> None:
    with pytest.raises(SourceParseError, match="versions table"):
        parse_versioning("<html></html>")
