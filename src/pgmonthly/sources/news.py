import re
from datetime import date

from selectolax.lexbor import LexborHTMLParser, LexborNode

from pgmonthly.errors import SourceParseError
from pgmonthly.fetch import Fetch
from pgmonthly.models import NewsItem
from pgmonthly.sources._html import BASE_URL, absolute, next_sibling_tag, squash

ARCHIVE_URL = f"{BASE_URL}/about/newsarchive/"
AUTHOR_PREFIX = re.compile(r"^Posted on\s+by\s+")
OLDER_ARCHIVE_PATH = re.compile(r"/about/newsarchive/-/\d{8}/")


def _teaser(date_div: LexborNode) -> str:
    # The teaser is a bare text node between the date div and "Read more".
    parts: list[str] = []
    node = date_div.next
    while node is not None and node.tag not in ("p", "h2"):
        if node.tag == "-text":
            parts.append(node.text())
        node = node.next
    return squash(" ".join(parts))


def _parse_item(heading: LexborNode, url: str) -> NewsItem:
    link = heading.css_first("a")
    date_div = next_sibling_tag(heading, "div")
    if link is None or date_div is None:
        raise SourceParseError(url, "expected h2.news with a link and a date div")
    posted = date_div.css_first("strong")
    if posted is None:
        raise SourceParseError(url, "expected <strong> posted date in news entry")
    try:
        posted_on = date.fromisoformat(posted.text().strip())
    except ValueError as exc:
        raise SourceParseError(url, f"bad posted date {posted.text()!r}") from exc
    return NewsItem(
        title=squash(link.text()),
        url=absolute(link, url),
        posted=posted_on,
        author=AUTHOR_PREFIX.sub("", squash(date_div.text(deep=False))),
        categories=[squash(b.text()) for b in date_div.css("span.badge")],
        summary=_teaser(date_div),
    )


def parse_news_page(html: str, url: str) -> tuple[list[NewsItem], str | None]:
    tree = LexborHTMLParser(html)
    headings = tree.css("h2.news")
    if not headings:
        raise SourceParseError(url, "found no news entries (h2.news)")
    items = [_parse_item(heading, url) for heading in headings]
    older = next(
        (
            a
            for a in tree.css("a[href]")
            if OLDER_ARCHIVE_PATH.fullmatch(a.attributes["href"] or "")
        ),
        None,
    )
    return items, absolute(older, url) if older is not None else None


def collect_news(fetch: Fetch, since: date, max_pages: int = 20) -> list[NewsItem]:
    url = ARCHIVE_URL
    seen: dict[str, NewsItem] = {}
    for _ in range(max_pages):
        items, older = parse_news_page(fetch(url), url)
        for item in items:
            seen.setdefault(item.url, item)
        if min(item.posted for item in items) < since:
            break
        if older is None:
            raise SourceParseError(
                url, f"archive ended before reaching {since.isoformat()}"
            )
        url = older
    else:
        raise SourceParseError(
            url, f"read {max_pages} pages without reaching {since.isoformat()}"
        )
    return sorted(seen.values(), key=lambda item: item.posted, reverse=True)
