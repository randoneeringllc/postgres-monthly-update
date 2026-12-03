from collections.abc import Callable
from datetime import date

import pytest

from pgmonthly.errors import SourceParseError
from pgmonthly.sources.roadmap import parse_roadmap


def test_parse_roadmap(fixture_html: Callable[[str], str]) -> None:
    roadmap = parse_roadmap(fixture_html("roadmap.html"))
    assert roadmap.next_minors == [
        date(2027, 2, 11),
        date(2027, 5, 13),
        date(2027, 8, 12),
        date(2027, 11, 11),
    ]
    assert roadmap.next_major == "20"
    assert roadmap.next_major_target == "September 2027"


def test_parse_roadmap_rejects_missing_sections() -> None:
    with pytest.raises(SourceParseError, match="Upcoming minor releases"):
        parse_roadmap("<html><h2>Something else</h2></html>")
