from collections.abc import Callable
from datetime import date

import pytest

from pgmonthly.errors import SourceParseError
from pgmonthly.sources.news import ARCHIVE_URL, collect_news, parse_news_page

PAGE2_URL = "https://www.postgresql.org/about/newsarchive/-/20261118/"
RELEASE_URL = (
    "https://www.postgresql.org/about/news/"
    "postgresql-187-1712-1616-1520-1425-and-19-rc-2-released-3442/"
)


def test_parse_news_page_items(fixture_html: Callable[[str], str]) -> None:
    items, older = parse_news_page(fixture_html("news_page1.html"), ARCHIVE_URL)
    assert len(items) == 10
    first = items[0]
    assert first.title == "CERN PGDay 2027: Schedule Published"
    assert first.url == (
        "https://www.postgresql.org/about/news/cern-pgday-2027-schedule-published-3457/"
    )
    assert first.posted == date(2026, 12, 2)
    assert first.author == "Swiss PostgreSQL Users Group"
    assert first.categories == ["Community Conferences"]
    assert first.summary.startswith("Seven PostgreSQL talks, one track")
    assert older == PAGE2_URL


def test_parse_news_page_multiple_categories(
    fixture_html: Callable[[str], str],
) -> None:
    items, _ = parse_news_page(fixture_html("news_page2.html"), PAGE2_URL)
    release = next(item for item in items if item.url == RELEASE_URL)
    assert release.categories == ["PostgreSQL Project", "Security"]
    assert release.posted == date(2026, 11, 12)
    assert release.author == "PostgreSQL Global Development Group"


def test_parse_news_page_rejects_empty_page() -> None:
    with pytest.raises(SourceParseError, match="no news entries"):
        parse_news_page("<html><body></body></html>", ARCHIVE_URL)


@pytest.mark.parametrize("older_label", ["Older news...", "Older news"])
def test_collect_news_follows_pages_until_since(
    fixture_html: Callable[[str], str], older_label: str
) -> None:
    pages = {
        ARCHIVE_URL: fixture_html("news_page1.html").replace(
            "Older news...", older_label
        ),
        PAGE2_URL: fixture_html("news_page2.html"),
    }
    calls: list[str] = []

    def fake_fetch(url: str) -> str:
        calls.append(url)
        return pages[url]

    items = collect_news(fake_fetch, since=date(2026, 11, 10))
    urls = [item.url for item in items]
    assert calls == [ARCHIVE_URL, PAGE2_URL]
    assert len(urls) == len(set(urls)) == 19
    assert RELEASE_URL in urls
    assert [item.posted for item in items] == sorted(
        (item.posted for item in items), reverse=True
    )


def test_collect_news_rejects_archive_ending_before_since(
    fixture_html: Callable[[str], str],
) -> None:
    page = fixture_html("news_page1.html").replace(
        '<a class="btn btn-primary" href="/about/newsarchive/-/20261118/">'
        "Older news...</a>",
        "",
    )
    with pytest.raises(
        SourceParseError, match="archive ended before reaching 2026-11-10"
    ) as exc_info:
        collect_news({ARCHIVE_URL: page}.__getitem__, since=date(2026, 11, 10))
    assert exc_info.value.url == ARCHIVE_URL


def test_collect_news_stops_at_page_limit(
    fixture_html: Callable[[str], str],
) -> None:
    page = fixture_html("news_page1.html")

    with pytest.raises(SourceParseError, match="2 pages"):
        collect_news(lambda url: page, since=date(2000, 1, 1), max_pages=2)
