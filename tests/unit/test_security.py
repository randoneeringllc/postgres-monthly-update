from collections.abc import Callable

import pytest

from pgmonthly.errors import SourceParseError
from pgmonthly.sources.security import parse_security

ANNOUNCEMENT = (
    "https://www.postgresql.org/about/news/"
    "postgresql-187-1712-1616-1520-1425-and-19-rc-2-released-3442/"
)


def test_parse_security_first_row(fixture_html: Callable[[str], str]) -> None:
    cves = parse_security(fixture_html("security.html"))
    first = cves[0]
    assert first.id == "CVE-2026-120154"
    assert first.url == "https://www.postgresql.org/support/security/CVE-2026-120154/"
    assert first.announcement_url == ANNOUNCEMENT
    assert first.affected == ["18", "17", "16", "15"]
    assert first.fixed_in == ["18.7", "17.12", "16.16", "15.20"]
    assert first.component == "core server"
    assert first.cvss == 4.3
    assert first.vector == "AV:N/AC:L/PR:L/UI:N/S:U/C:L/I:N/A:N"
    assert first.description == (
        "PostgreSQL INSERT ... ON CONFLICT can read rows despite row security policies"
    )


def test_parse_security_reads_all_rows(fixture_html: Callable[[str], str]) -> None:
    cves = parse_security(fixture_html("security.html"))
    assert len(cves) > 50
    assert len({cve.id for cve in cves}) == len(cves)
    assert max(cve.cvss or 0.0 for cve in cves) >= 8.8


@pytest.mark.parametrize("score", ["NaN", "11"])
def test_parse_security_rejects_invalid_numeric_cvss(
    fixture_html: Callable[[str], str], score: str
) -> None:
    url = "https://example.org/support/security/"
    html = fixture_html("security.html").replace(">4.3</a>", f">{score}</a>", 1)
    with pytest.raises(SourceParseError, match=f"bad CVSS score '{score}'") as exc_info:
        parse_security(html, url)
    assert exc_info.value.url == url


def test_parse_security_rejects_missing_table() -> None:
    with pytest.raises(SourceParseError, match="CVE table"):
        parse_security("<html><body><p>moved</p></body></html>")


def test_parse_security_rejects_wrong_column_count() -> None:
    html = "<table><tbody><tr><td>a</td><td>b</td></tr></tbody></table>"
    with pytest.raises(SourceParseError, match="5 columns"):
        parse_security(html)


def test_parse_security_rejects_announcement_without_cve_link() -> None:
    html = (
        '<table><tbody><tr><td><a href="/news/">Announcement</a></td>'
        "<td>18</td><td>18.7</td><td>core server</td><td>description</td>"
        "</tr></tbody></table>"
    )
    with pytest.raises(SourceParseError, match="expected CVE link in first column"):
        parse_security(html)


def test_parse_security_rejects_bad_cvss_score() -> None:
    html = (
        '<table><tbody><tr><td><a href="/cve/">CVE-2026-1234</a></td>'
        '<td>18</td><td>18.7</td><td><a href="/score/">N/A</a></td>'
        "<td>description</td></tr></tbody></table>"
    )
    with pytest.raises(SourceParseError, match="bad CVSS score 'N/A'") as exc_info:
        parse_security(html)
    assert isinstance(exc_info.value.__cause__, ValueError)
