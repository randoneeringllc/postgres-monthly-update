import pytest
from selectolax.lexbor import LexborHTMLParser

from pgmonthly.sources._html import absolute


@pytest.mark.parametrize(
    ("href", "expected"),
    [
        ("CVE-2026-1/", "https://www.postgresql.org/support/security/CVE-2026-1/"),
        ("/about/news/", "https://www.postgresql.org/about/news/"),
    ],
)
def test_absolute_resolves_href_against_page_url(href: str, expected: str) -> None:
    link = LexborHTMLParser(f'<a href="{href}">Link</a>').css_first("a")
    assert link is not None
    assert absolute(link, "https://www.postgresql.org/support/security/") == expected
