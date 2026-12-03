# pgmonthly Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build `uv run pgmonthly YYYY-MM`, which pulls 4 postgresql.org pages and writes `updates/YYYY-MM.json` plus a markdown draft, and add a pi prompt that turns the JSON into a spoken summary.

**Architecture:** Each source module parses one page into Pydantic models.
`build.py` filters to the meeting window and assembles a `Report` with no I/O.
`render.py` turns the `Report` into markdown; `cli.py` wires fetch, build, render, and file output.

**Tech Stack:** Python 3.12+, uv, httpx, selectolax (lexbor backend), pydantic v2, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-02-pgmonthly-design.md`

## Global Constraints

- Manage everything with `uv`; run via `uv run`, never `.venv` paths.
- PEP 8, 88-char lines, Ruff for lint and format.
- Type hints on every parameter and return value.
- Single-line `#` comments only; no docstrings or multi-line string comments.
- Use `from selectolax.lexbor import LexborHTMLParser`; `selectolax.parser` raises ImportError in selectolax 1.x.
- No live network in the test suite; tests read `tests/fixtures/`.
- Commit messages use `type(subject): message`; every commit signed (`commit.gpgsign=true` is set).
- Never use em dashes in docs, comments, or output text.

## Spec Deviations (found while inspecting live HTML)

- `NewsItem.category: str` becomes `categories: list[str]`.
  Release posts carry 2 tags (`PostgreSQL Project`, `Security`).
- `Cve.announcement_url` is `str | None`; rows without an announcement link are excluded from `cves`.
- `pgmonthly` refuses to overwrite an existing `updates/YYYY-MM.md` unless `--force` is passed, so hand edits survive a rerun.

Task 8 updates the spec to match.

## File Map

| File | Responsibility |
|---|---|
| `pyproject.toml` | Project metadata, deps, ruff, pytest config |
| `src/pgmonthly/models.py` | Pydantic models and `SCHEMA_VERSION` |
| `src/pgmonthly/errors.py` | `SourceParseError`, `SourceFetchError` |
| `src/pgmonthly/window.py` | 2nd-Tuesday math, `parse_month`, `meeting_window` |
| `src/pgmonthly/sources/_html.py` | Shared HTML helpers and `BASE_URL` |
| `src/pgmonthly/sources/news.py` | News archive pages to `NewsItem` |
| `src/pgmonthly/sources/security.py` | Security table to `Cve` |
| `src/pgmonthly/sources/versioning.py` | Versioning table to `Version` |
| `src/pgmonthly/sources/roadmap.py` | Roadmap page to `Roadmap` |
| `src/pgmonthly/fetch.py` | `Fetch` type and httpx-backed fetcher |
| `src/pgmonthly/build.py` | `build_report` |
| `src/pgmonthly/render.py` | `render_markdown` |
| `src/pgmonthly/cli.py` | Argument parsing, `generate`, `write_outputs`, `main` |
| `tests/conftest.py` | `fixture_html` loader |
| `tests/unit/test_*.py` | One test file per module |
| `tests/fixtures/*.html` | Saved copies of the live pages |
| `.pi/prompts/monthly-summary.md` | `/monthly-summary YYYY-MM` agent prompt |

---

### Task 1: Scaffold, models, and window math

**Files:**
- Create: `pyproject.toml`, `.gitignore`
- Create: `src/pgmonthly/__init__.py`, `src/pgmonthly/models.py`, `src/pgmonthly/errors.py`, `src/pgmonthly/window.py`
- Create: `tests/__init__.py`, `tests/unit/__init__.py`, `tests/conftest.py`
- Test: `tests/unit/test_window.py`

**Interfaces:**
- Produces: all models in `models.py`, `SCHEMA_VERSION = 1`, `SourceParseError(url, expectation)`, `SourceFetchError(message)`, `second_tuesday(year, month) -> date`, `parse_month(value) -> tuple[int, int]`, `meeting_window(year, month, since=None, until=None) -> Window`, pytest fixture `fixture_html` returning `Callable[[str], str]`.

- [ ] **Step 1: Write project files**

`pyproject.toml`:

```toml
[project]
name = "pgmonthly"
version = "0.1.0"
description = "Monthly Postgres update draft for the pgUS Community Development Committee"
readme = "README.md"
requires-python = ">=3.12"
dependencies = [
    "httpx>=0.28",
    "pydantic>=2.10",
    "selectolax>=1.0",
]

[project.scripts]
pgmonthly = "pgmonthly.cli:main"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[dependency-groups]
dev = [
    "pytest>=8.3",
    "ruff>=0.8",
]

[tool.ruff]
line-length = 88
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B"]
ignore = ["E501"]  # ruff format owns line length; long literals stay readable

[tool.pytest.ini_options]
testpaths = ["tests"]
```

`.gitignore`:

```
.venv/
__pycache__/
.pytest_cache/
.ruff_cache/
```

`src/pgmonthly/__init__.py`, `tests/__init__.py`, `tests/unit/__init__.py`: empty files.

`src/pgmonthly/errors.py`:

```python
class SourceParseError(Exception):
    def __init__(self, url: str, expectation: str) -> None:
        super().__init__(f"{url}: {expectation}")
        self.url = url
        self.expectation = expectation


class SourceFetchError(Exception):
    pass
```

`src/pgmonthly/models.py`:

```python
from datetime import date, datetime

from pydantic import BaseModel

SCHEMA_VERSION = 1


class Window(BaseModel):
    since: date
    until: date
    meeting: date


class NewsItem(BaseModel):
    title: str
    url: str
    posted: date
    author: str
    categories: list[str]
    summary: str


class Cve(BaseModel):
    id: str
    url: str
    announcement_url: str | None
    affected: list[str]
    fixed_in: list[str]
    component: str
    cvss: float | None
    vector: str | None
    description: str


class Version(BaseModel):
    major: str
    current_minor: str
    supported: bool
    first_release: date
    final_release: date


class Roadmap(BaseModel):
    next_minors: list[date]
    next_major: str
    next_major_target: str


class Report(BaseModel):
    schema_version: int = SCHEMA_VERSION
    generated_at: datetime
    window: Window
    releases: list[NewsItem]
    cves: list[Cve]
    news: list[NewsItem]
    versions: list[Version]
    upcoming_eol: list[Version]
    eol_in_window: list[Version]
    roadmap: Roadmap
    minor_release_this_week: date | None
```

`tests/conftest.py`:

```python
from collections.abc import Callable
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_html() -> Callable[[str], str]:
    def load(name: str) -> str:
        return (FIXTURES / name).read_text(encoding="utf-8")

    return load
```

- [ ] **Step 2: Sync the environment**

Run: `uv sync`
Expected: creates `uv.lock` and `.venv`, installs httpx, pydantic, selectolax, pytest, ruff.

- [ ] **Step 3: Write the failing window tests**

`tests/unit/test_window.py`:

```python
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
    window = meeting_window(
        2026, 12, since=date(2026, 11, 1), until=date(2026, 11, 30)
    )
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


@pytest.mark.parametrize("value", ["2026-13", "2026-00", "202612", "Dec 2026"])
def test_parse_month_invalid(value: str) -> None:
    with pytest.raises(ValueError, match="YYYY-MM"):
        parse_month(value)
```

- [ ] **Step 4: Run tests to verify they fail**

Run: `uv run pytest tests/unit/test_window.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'pgmonthly.window'`

- [ ] **Step 5: Implement `src/pgmonthly/window.py`**

```python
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
    match = MONTH_PATTERN.match(value)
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
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `uv run pytest tests/unit/test_window.py -v && uv run ruff check . && uv run ruff format --check .`
Expected: all PASS, ruff clean.

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml uv.lock .gitignore src tests
git commit -m "feat(window): scaffold project with models and meeting window math"
```

---

### Task 2: Fixtures and news archive parser

**Files:**
- Create: `tests/fixtures/news_page1.html`, `tests/fixtures/news_page2.html`
- Create: `src/pgmonthly/sources/__init__.py` (empty), `src/pgmonthly/sources/_html.py`, `src/pgmonthly/sources/news.py`, `src/pgmonthly/fetch.py`
- Test: `tests/unit/test_news.py`

**Interfaces:**
- Consumes: `NewsItem`, `SourceParseError`.
- Produces: `BASE_URL`, `absolute(node, page_url) -> str`, `squash(text) -> str`, `next_sibling_tag(node, tag) -> Node | None`, `Fetch = Callable[[str], str]`, `make_fetch(client) -> Fetch`, `ARCHIVE_URL`, `parse_news_page(html, url) -> tuple[list[NewsItem], str | None]`, `collect_news(fetch, since, max_pages=20) -> list[NewsItem]`.

- [ ] **Step 1: Save fixtures**

```bash
mkdir -p tests/fixtures
curl --silent --show-error --fail -o tests/fixtures/news_page1.html https://www.postgresql.org/about/newsarchive/
curl --silent --show-error --fail -o tests/fixtures/news_page2.html https://www.postgresql.org/about/newsarchive/-/20261118/
```

Expected: page 1 has 10 `h2.news` entries from 2026-12-02 back to 2026-11-18, and its "Older news..." link points to `/about/newsarchive/-/20261118/`.
Page 2 runs 2026-11-18 to 2026-11-09 and includes `postgresql-187-1712-1616-1520-1425-and-19-rc-2-released-3442`.
If the live site has moved on, fetch the archive page whose range covers those items and keep these filenames.

- [ ] **Step 2: Write the failing tests**

`tests/unit/test_news.py`:

```python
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
        "https://www.postgresql.org/about/news/"
        "cern-pgday-2027-schedule-published-3457/"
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


def test_collect_news_follows_pages_until_since(
    fixture_html: Callable[[str], str],
) -> None:
    pages = {
        ARCHIVE_URL: fixture_html("news_page1.html"),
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


def test_collect_news_stops_at_page_limit(
    fixture_html: Callable[[str], str],
) -> None:
    page = fixture_html("news_page1.html")

    with pytest.raises(SourceParseError, match="2 pages"):
        collect_news(lambda url: page, since=date(2000, 1, 1), max_pages=2)
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/unit/test_news.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'pgmonthly.sources'`

- [ ] **Step 4: Implement helpers, fetcher, and news parser**

`src/pgmonthly/sources/_html.py`:

```python
from urllib.parse import urljoin

from selectolax.lexbor import LexborNode

from pgmonthly.errors import SourceParseError

BASE_URL = "https://www.postgresql.org"


def squash(text: str) -> str:
    return " ".join(text.split())


def absolute(node: LexborNode, page_url: str) -> str:
    href = node.attributes.get("href")
    if not href:
        raise SourceParseError(page_url, f"expected href on <{node.tag}>")
    return urljoin(BASE_URL, href)


def next_sibling_tag(node: LexborNode, tag: str) -> LexborNode | None:
    # Stop at the next h2 so a missing element never matches the next section.
    current = node.next
    while current is not None:
        if current.tag == tag:
            return current
        if current.tag == "h2":
            return None
        current = current.next
    return None
```

`src/pgmonthly/fetch.py`:

```python
from collections.abc import Callable

import httpx

from pgmonthly.errors import SourceFetchError

Fetch = Callable[[str], str]


def make_fetch(client: httpx.Client) -> Fetch:
    def fetch(url: str) -> str:
        try:
            response = client.get(url)
        except httpx.HTTPError as exc:
            raise SourceFetchError(f"GET {url} failed: {exc}") from exc
        if response.status_code != 200:
            raise SourceFetchError(f"GET {url} returned HTTP {response.status_code}")
        return response.text

    return fetch
```

`src/pgmonthly/sources/news.py`:

```python
import re
from datetime import date

from selectolax.lexbor import LexborHTMLParser, LexborNode

from pgmonthly.errors import SourceParseError
from pgmonthly.fetch import Fetch
from pgmonthly.models import NewsItem
from pgmonthly.sources._html import BASE_URL, absolute, next_sibling_tag, squash

ARCHIVE_URL = f"{BASE_URL}/about/newsarchive/"
AUTHOR_PREFIX = re.compile(r"^Posted on\s+by\s+")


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
        (a for a in tree.css("a.btn") if a.text().strip() == "Older news..."),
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
        if older is None or min(item.posted for item in items) < since:
            break
        url = older
    else:
        raise SourceParseError(
            url, f"read {max_pages} pages without reaching {since.isoformat()}"
        )
    return sorted(seen.values(), key=lambda item: item.posted, reverse=True)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/unit/test_news.py -v && uv run ruff check . && uv run ruff format --check .`
Expected: all PASS, ruff clean.

- [ ] **Step 6: Commit**

```bash
git add src/pgmonthly/sources src/pgmonthly/fetch.py tests/fixtures tests/unit/test_news.py
git commit -m "feat(news): parse paginated postgresql.org news archive"
```

---

### Task 3: Security parser

**Files:**
- Create: `tests/fixtures/security.html`, `src/pgmonthly/sources/security.py`
- Test: `tests/unit/test_security.py`

**Interfaces:**
- Consumes: `Cve`, `SourceParseError`, `BASE_URL`, `absolute`, `squash`.
- Produces: `SECURITY_URL`, `parse_security(html, url=SECURITY_URL) -> list[Cve]`.

- [ ] **Step 1: Save fixture**

```bash
curl --silent --show-error --fail -o tests/fixtures/security.html https://www.postgresql.org/support/security/
```

Expected: first table row is `CVE-2026-120154`, CVSS 4.3, affected `18, 17, 16, 15`.

- [ ] **Step 2: Write the failing tests**

`tests/unit/test_security.py`:

```python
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
        "PostgreSQL INSERT ... ON CONFLICT can read rows despite row security "
        "policies"
    )


def test_parse_security_reads_all_rows(fixture_html: Callable[[str], str]) -> None:
    cves = parse_security(fixture_html("security.html"))
    assert len(cves) > 50
    assert len({cve.id for cve in cves}) == len(cves)
    assert max(cve.cvss or 0.0 for cve in cves) >= 8.8


def test_parse_security_rejects_missing_table() -> None:
    with pytest.raises(SourceParseError, match="CVE table"):
        parse_security("<html><body><p>moved</p></body></html>")


def test_parse_security_rejects_wrong_column_count() -> None:
    html = "<table><tbody><tr><td>a</td><td>b</td></tr></tbody></table>"
    with pytest.raises(SourceParseError, match="5 columns"):
        parse_security(html)
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/unit/test_security.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'pgmonthly.sources.security'`

- [ ] **Step 4: Implement `src/pgmonthly/sources/security.py`**

```python
from selectolax.lexbor import LexborHTMLParser, LexborNode

from pgmonthly.errors import SourceParseError
from pgmonthly.models import Cve
from pgmonthly.sources._html import BASE_URL, absolute, squash

SECURITY_URL = f"{BASE_URL}/support/security/"


def _split(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def _parse_row(cells: list[LexborNode], url: str) -> Cve:
    links = cells[0].css("a")
    if not links:
        raise SourceParseError(url, "expected CVE link in first column")
    announcement = next((a for a in links if a.text().strip() == "Announcement"), None)
    score = cells[3].css_first("a")
    vector = cells[3].css_first("span.cvssvector")
    return Cve(
        id=squash(links[0].text()),
        url=absolute(links[0], url),
        announcement_url=absolute(announcement, url) if announcement is not None else None,
        affected=_split(cells[1].text()),
        fixed_in=_split(cells[2].text()),
        component=squash(cells[3].text(deep=False)),
        cvss=float(score.text().strip()) if score is not None else None,
        vector=squash(vector.text()) if vector is not None else None,
        description=squash(cells[4].text(deep=False)),
    )


def parse_security(html: str, url: str = SECURITY_URL) -> list[Cve]:
    table = LexborHTMLParser(html).css_first("table")
    if table is None:
        raise SourceParseError(url, "expected a CVE table")
    rows = table.css("tbody tr")
    if not rows:
        raise SourceParseError(url, "expected at least one CVE table row")
    cves: list[Cve] = []
    for row in rows:
        cells = row.css("td")
        if len(cells) != 5:
            raise SourceParseError(
                url, f"expected 5 columns per CVE row, found {len(cells)}"
            )
        cves.append(_parse_row(cells, url))
    return cves
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/unit/test_security.py -v && uv run ruff check . && uv run ruff format --check .`
Expected: all PASS, ruff clean.

- [ ] **Step 6: Commit**

```bash
git add src/pgmonthly/sources/security.py tests/fixtures/security.html tests/unit/test_security.py
git commit -m "feat(security): parse postgresql.org CVE table"
```

---

### Task 4: Versioning and roadmap parsers

**Files:**
- Create: `tests/fixtures/versioning.html`, `tests/fixtures/roadmap.html`
- Create: `src/pgmonthly/sources/versioning.py`, `src/pgmonthly/sources/roadmap.py`
- Test: `tests/unit/test_versioning.py`, `tests/unit/test_roadmap.py`

**Interfaces:**
- Consumes: `Version`, `Roadmap`, `SourceParseError`, `BASE_URL`, `squash`, `next_sibling_tag`.
- Produces: `VERSIONING_URL`, `parse_versioning(html, url=VERSIONING_URL) -> list[Version]`, `ROADMAP_URL`, `parse_roadmap(html, url=ROADMAP_URL) -> Roadmap`.

- [ ] **Step 1: Save fixtures**

```bash
curl --silent --show-error --fail -o tests/fixtures/versioning.html https://www.postgresql.org/support/versioning/
curl --silent --show-error --fail -o tests/fixtures/roadmap.html https://www.postgresql.org/developer/roadmap/
```

- [ ] **Step 2: Write the failing tests**

`tests/unit/test_versioning.py`:

```python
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
```

`tests/unit/test_roadmap.py`:

```python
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
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `uv run pytest tests/unit/test_versioning.py tests/unit/test_roadmap.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 4: Implement both parsers**

`src/pgmonthly/sources/versioning.py`:

```python
from datetime import date, datetime

from selectolax.lexbor import LexborHTMLParser

from pgmonthly.errors import SourceParseError
from pgmonthly.models import Version
from pgmonthly.sources._html import BASE_URL, squash

VERSIONING_URL = f"{BASE_URL}/support/versioning/"


def _long_date(text: str, url: str) -> date:
    try:
        return datetime.strptime(squash(text), "%B %d, %Y").date()
    except ValueError as exc:
        raise SourceParseError(url, f"expected 'Month D, YYYY', got {text!r}") from exc


def parse_versioning(html: str, url: str = VERSIONING_URL) -> list[Version]:
    table = LexborHTMLParser(html).css_first("table")
    if table is None:
        raise SourceParseError(url, "expected a versions table")
    versions: list[Version] = []
    for row in table.css("tbody tr"):
        cells = [squash(cell.text()) for cell in row.css("td")]
        if len(cells) != 5:
            raise SourceParseError(
                url, f"expected 5 columns per version row, found {len(cells)}"
            )
        versions.append(
            Version(
                major=cells[0],
                current_minor=cells[1],
                supported=cells[2] == "Yes",
                first_release=_long_date(cells[3], url),
                final_release=_long_date(cells[4], url),
            )
        )
    if not versions:
        raise SourceParseError(url, "expected at least one version row")
    return versions
```

`src/pgmonthly/sources/roadmap.py`:

```python
import re
from datetime import date, datetime

from selectolax.lexbor import LexborHTMLParser, LexborNode

from pgmonthly.errors import SourceParseError
from pgmonthly.models import Roadmap
from pgmonthly.sources._html import BASE_URL, next_sibling_tag, squash

ROADMAP_URL = f"{BASE_URL}/developer/roadmap/"
ORDINAL = re.compile(r"(\d+)(st|nd|rd|th)")
MAJOR_VERSION = re.compile(r"planned to be the (\S+) release")
MAJOR_TARGET = re.compile(r"planned for ([^.]+)\.")


def _section(tree: LexborHTMLParser, title: str, tag: str, url: str) -> LexborNode:
    for heading in tree.css("h2"):
        if squash(heading.text()) == title:
            node = next_sibling_tag(heading, tag)
            if node is not None:
                return node
    raise SourceParseError(url, f"expected <{tag}> after h2 {title!r}")


def _minor_date(text: str, url: str) -> date:
    cleaned = ORDINAL.sub(r"\1", squash(text))
    try:
        return datetime.strptime(cleaned, "%B %d, %Y").date()
    except ValueError as exc:
        raise SourceParseError(url, f"bad minor release date {text!r}") from exc


def parse_roadmap(html: str, url: str = ROADMAP_URL) -> Roadmap:
    tree = LexborHTMLParser(html)
    minors = _section(tree, "Upcoming minor releases", "ul", url)
    major = squash(_section(tree, "Next major release", "p", url).text())
    version = MAJOR_VERSION.search(major)
    target = MAJOR_TARGET.search(major)
    if version is None or target is None:
        raise SourceParseError(url, f"could not read next major from {major!r}")
    return Roadmap(
        next_minors=[_minor_date(li.text(), url) for li in minors.css("li")],
        next_major=version.group(1),
        next_major_target=target.group(1).strip(),
    )
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/unit -v && uv run ruff check . && uv run ruff format --check .`
Expected: all PASS, ruff clean.

- [ ] **Step 6: Commit**

```bash
git add src/pgmonthly/sources/versioning.py src/pgmonthly/sources/roadmap.py tests/fixtures/versioning.html tests/fixtures/roadmap.html tests/unit/test_versioning.py tests/unit/test_roadmap.py
git commit -m "feat(sources): parse versioning table and release roadmap"
```

---

### Task 5: Build the report

**Files:**
- Create: `src/pgmonthly/build.py`
- Test: `tests/unit/test_build.py`

**Interfaces:**
- Consumes: all models.
- Produces: `PROJECT_CATEGORY = "PostgreSQL Project"`, `build_report(window, news, cves, versions, roadmap, generated_at) -> Report`.

- [ ] **Step 1: Write the failing tests**

`tests/unit/test_build.py`:

```python
from datetime import UTC, date, datetime

from pgmonthly.build import build_report
from pgmonthly.models import Cve, NewsItem, Report, Roadmap, Version, Window

WINDOW = Window(since=date(2026, 11, 10), until=date(2026, 12, 7), meeting=date(2026, 12, 8))
GENERATED = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)


def news(slug: str, posted: date, categories: list[str]) -> NewsItem:
    return NewsItem(
        title=slug,
        url=f"https://example.test/{slug}/",
        posted=posted,
        author="author",
        categories=categories,
        summary="summary",
    )


def cve(cve_id: str, announcement: str | None, cvss: float | None) -> Cve:
    return Cve(
        id=cve_id,
        url=f"https://example.test/{cve_id}/",
        announcement_url=announcement,
        affected=["18"],
        fixed_in=["18.7"],
        component="core server",
        cvss=cvss,
        vector=None,
        description=f"{cve_id} description",
    )


def version(major: str, supported: bool, final: date) -> Version:
    return Version(
        major=major,
        current_minor=f"{major}.1",
        supported=supported,
        first_release=date(2020, 1, 1),
        final_release=final,
    )


ROADMAP = Roadmap(
    next_minors=[date(2027, 2, 11), date(2027, 5, 13)],
    next_major="20",
    next_major_target="September 2027",
)

NEWS = [
    news("release", date(2026, 11, 12), ["PostgreSQL Project", "Security"]),
    news("conf", date(2026, 11, 23), ["Community Conferences"]),
    news("too-old", date(2026, 11, 9), ["PostgreSQL Project"]),
    news("too-new", date(2026, 12, 8), ["Community"]),
]
CVES = [
    cve("CVE-low", "https://example.test/release/", 4.3),
    cve("CVE-high", "https://example.test/release/", 8.8),
    cve("CVE-none", "https://example.test/release/", None),
    cve("CVE-old", "https://example.test/too-old/", 9.0),
    cve("CVE-orphan", None, 9.9),
]
VERSIONS = [
    version("19", True, date(2031, 11, 19)),
    version("15", True, date(2027, 11, 11)),
    version("16", True, date(2028, 11, 9)),
    version("14", False, date(2026, 11, 12)),
    version("13", False, date(2025, 11, 13)),
]


def build(window: Window = WINDOW, roadmap: Roadmap = ROADMAP) -> Report:
    return build_report(window, NEWS, CVES, VERSIONS, roadmap, GENERATED)


def test_releases_and_news_split_by_category_within_window() -> None:
    report = build()
    assert [item.title for item in report.releases] == ["release"]
    assert [item.title for item in report.news] == ["conf"]


def test_cves_matched_by_announcement_and_sorted_by_cvss() -> None:
    report = build()
    assert [c.id for c in report.cves] == ["CVE-high", "CVE-low", "CVE-none"]


def test_versions_include_supported_and_eol_in_window() -> None:
    report = build()
    assert [v.major for v in report.versions] == ["19", "15", "16", "14"]
    assert [v.major for v in report.eol_in_window] == ["14"]
    assert [v.major for v in report.upcoming_eol] == ["15"]


def test_minor_release_this_week() -> None:
    assert build().minor_release_this_week is None
    feb = Window(since=date(2027, 1, 12), until=date(2027, 2, 8), meeting=date(2027, 2, 9))
    assert build(window=feb).minor_release_this_week == date(2027, 2, 11)


def test_report_metadata() -> None:
    report = build()
    assert report.schema_version == 1
    assert report.generated_at == GENERATED
    assert report.window == WINDOW
    assert report.roadmap == ROADMAP
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/test_build.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'pgmonthly.build'`

- [ ] **Step 3: Implement `src/pgmonthly/build.py`**

```python
from datetime import date, datetime, timedelta

from pgmonthly.models import Cve, NewsItem, Report, Roadmap, Version, Window

PROJECT_CATEGORY = "PostgreSQL Project"
EOL_HORIZON_YEARS = 1
RELEASE_LOOKAHEAD = timedelta(days=7)


def _in_window(day: date, window: Window) -> bool:
    return window.since <= day <= window.until


def build_report(
    window: Window,
    news: list[NewsItem],
    cves: list[Cve],
    versions: list[Version],
    roadmap: Roadmap,
    generated_at: datetime,
) -> Report:
    in_window = [item for item in news if _in_window(item.posted, window)]
    announcement_urls = {item.url for item in in_window}
    window_cves = [cve for cve in cves if cve.announcement_url in announcement_urls]
    eol_in_window = [v for v in versions if _in_window(v.final_release, window)]
    # Meetings fall on days 8-14, so adding a year never hits Feb 29.
    horizon = window.meeting.replace(year=window.meeting.year + EOL_HORIZON_YEARS)
    return Report(
        generated_at=generated_at,
        window=window,
        releases=[i for i in in_window if PROJECT_CATEGORY in i.categories],
        cves=sorted(window_cves, key=lambda cve: cve.cvss or 0.0, reverse=True),
        news=[i for i in in_window if PROJECT_CATEGORY not in i.categories],
        versions=[v for v in versions if v.supported or v in eol_in_window],
        upcoming_eol=[
            v
            for v in versions
            if v.supported and window.meeting <= v.final_release <= horizon
        ],
        eol_in_window=eol_in_window,
        roadmap=roadmap,
        minor_release_this_week=next(
            (
                day
                for day in roadmap.next_minors
                if window.meeting <= day <= window.meeting + RELEASE_LOOKAHEAD
            ),
            None,
        ),
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/test_build.py -v && uv run ruff check . && uv run ruff format --check .`
Expected: all PASS, ruff clean. Run `uv run ruff format .` first if only formatting differs.

- [ ] **Step 5: Commit**

```bash
git add src/pgmonthly/build.py tests/unit/test_build.py
git commit -m "feat(build): assemble windowed monthly report"
```

---

### Task 6: Render the markdown draft

**Files:**
- Create: `src/pgmonthly/render.py`
- Test: `tests/unit/test_render.py`

**Interfaces:**
- Consumes: `Report` and nested models.
- Produces: `render_markdown(report) -> str`, `fmt_date(day) -> str` (`"Dec 8, 2026"`).

- [ ] **Step 1: Write the failing snapshot test**

`tests/unit/test_render.py`:

```python
from datetime import UTC, date, datetime

from pgmonthly.models import Cve, NewsItem, Report, Roadmap, Version, Window
from pgmonthly.render import fmt_date, render_markdown

RELEASE = NewsItem(
    title="PostgreSQL 18.7 Released!",
    url="https://example.test/release/",
    posted=date(2026, 11, 12),
    author="PGDG",
    categories=["PostgreSQL Project", "Security"],
    summary="Update release.",
)
CONF = NewsItem(
    title="PGConf.dev 2027 CFP",
    url="https://example.test/conf/",
    posted=date(2026, 11, 23),
    author="Slonik Events",
    categories=["Community Conferences"],
    summary="CFP open through Jan 12.",
)
VOLUNTEERS = NewsItem(
    title="CoC Committee Volunteers",
    url="https://example.test/coc/",
    posted=date(2026, 11, 26),
    author="CoC",
    categories=["Community"],
    summary="Up to 3 volunteers.",
)
CVE = Cve(
    id="CVE-2026-1",
    url="https://example.test/cve-1/",
    announcement_url="https://example.test/release/",
    affected=["18", "17"],
    fixed_in=["18.7", "17.12"],
    component="core server",
    cvss=8.8,
    vector="AV:N",
    description="plpgsql | type confusion",
)
PG19 = Version(
    major="19",
    current_minor="19.0",
    supported=True,
    first_release=date(2026, 11, 19),
    final_release=date(2031, 11, 19),
)
PG15 = Version(
    major="15",
    current_minor="15.20",
    supported=True,
    first_release=date(2022, 10, 13),
    final_release=date(2027, 11, 11),
)
PG14 = Version(
    major="14",
    current_minor="14.25",
    supported=False,
    first_release=date(2021, 9, 30),
    final_release=date(2026, 11, 12),
)
REPORT = Report(
    generated_at=datetime(2026, 12, 2, 12, 0, tzinfo=UTC),
    window=Window(
        since=date(2026, 11, 10), until=date(2026, 12, 7), meeting=date(2026, 12, 8)
    ),
    releases=[RELEASE],
    cves=[CVE],
    news=[VOLUNTEERS, CONF],
    versions=[PG19, PG15, PG14],
    upcoming_eol=[PG15],
    eol_in_window=[PG14],
    roadmap=Roadmap(
        next_minors=[date(2027, 2, 11), date(2027, 5, 13)],
        next_major="20",
        next_major_target="September 2027",
    ),
    minor_release_this_week=None,
)

EXPECTED = """# Postgres Monthly Update: December 2026

- Meeting: Tue Dec 8, 2026
- Window: Nov 10, 2026 to Dec 7, 2026

## Releases

- Nov 12, 2026: [PostgreSQL 18.7 Released!](https://example.test/release/)

## Security

| CVE | CVSS | Affected | Fixed in | Description |
|---|---|---|---|---|
| [CVE-2026-1](https://example.test/cve-1/) | 8.8 | 18, 17 | 18.7, 17.12 | plpgsql \\| type confusion |

## Supported Versions

| Version | Current minor | Supported | EOL |
|---|---|---|---|
| 19 | 19.0 | Yes | Nov 19, 2031 |
| 15 | 15.20 | Yes | Nov 11, 2027 |
| 14 | 14.25 | No (EOL this window) | Nov 12, 2026 |

## Heads Up

- PostgreSQL 14 reached end of life on Nov 12, 2026 (final minor: 14.25)
- PostgreSQL 15 reaches end of life on Nov 11, 2027
- Next scheduled minor release: Feb 11, 2027
- Next major release: PostgreSQL 20, planned for September 2027

## Other News

### Community

- Nov 26, 2026: [CoC Committee Volunteers](https://example.test/coc/): Up to 3 volunteers.

### Community Conferences

- Nov 23, 2026: [PGConf.dev 2027 CFP](https://example.test/conf/): CFP open through Jan 12.

## Links for Chat

- https://example.test/release/
- https://example.test/cve-1/
- https://example.test/coc/
- https://example.test/conf/
"""


def test_render_markdown_snapshot() -> None:
    assert render_markdown(REPORT) == EXPECTED


def test_render_empty_sections_and_release_this_week() -> None:
    report = REPORT.model_copy(
        update={
            "releases": [],
            "cves": [],
            "news": [],
            "eol_in_window": [],
            "upcoming_eol": [],
            "minor_release_this_week": date(2027, 2, 11),
        }
    )
    output = render_markdown(report)
    assert "## Releases\n\nNone this window.\n" in output
    assert "## Security\n\nNo CVEs announced this window.\n" in output
    assert "## Other News\n\nNone this window.\n" in output
    assert "- Minor release scheduled this week: Feb 11, 2027\n" in output


def test_fmt_date() -> None:
    assert fmt_date(date(2026, 12, 8)) == "Dec 8, 2026"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/test_render.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'pgmonthly.render'`

- [ ] **Step 3: Implement `src/pgmonthly/render.py`**

```python
from datetime import date

from pgmonthly.models import NewsItem, Report

CATEGORY_ORDER = [
    "Community",
    "Usergroups",
    "Community Conferences",
    "Other Conferences",
    "Security",
    "PWN",
    "Related Open Source",
    "Related Proprietary",
]
NONE_LINE = "None this window."


def fmt_date(day: date) -> str:
    return f"{day:%b} {day.day}, {day.year}"


def _cell(text: str) -> str:
    return text.replace("|", "\\|")


def _header(report: Report) -> list[str]:
    window = report.window
    return [
        f"# Postgres Monthly Update: {window.meeting:%B %Y}",
        "",
        f"- Meeting: {window.meeting:%a} {fmt_date(window.meeting)}",
        f"- Window: {fmt_date(window.since)} to {fmt_date(window.until)}",
    ]


def _releases(report: Report) -> list[str]:
    lines = ["## Releases", ""]
    if not report.releases:
        return [*lines, NONE_LINE]
    return lines + [
        f"- {fmt_date(item.posted)}: [{item.title}]({item.url})"
        for item in report.releases
    ]


def _security(report: Report) -> list[str]:
    lines = ["## Security", ""]
    if not report.cves:
        return [*lines, "No CVEs announced this window."]
    lines += [
        "| CVE | CVSS | Affected | Fixed in | Description |",
        "|---|---|---|---|---|",
    ]
    for cve in report.cves:
        score = f"{cve.cvss:.1f}" if cve.cvss is not None else "n/a"
        lines.append(
            f"| [{cve.id}]({cve.url}) | {score} | {', '.join(cve.affected)} "
            f"| {', '.join(cve.fixed_in)} | {_cell(cve.description)} |"
        )
    return lines


def _versions(report: Report) -> list[str]:
    lines = [
        "## Supported Versions",
        "",
        "| Version | Current minor | Supported | EOL |",
        "|---|---|---|---|",
    ]
    for v in report.versions:
        if v.supported:
            status = "Yes"
        elif v in report.eol_in_window:
            status = "No (EOL this window)"
        else:
            status = "No"
        lines.append(
            f"| {v.major} | {v.current_minor} | {status} "
            f"| {fmt_date(v.final_release)} |"
        )
    return lines


def _heads_up(report: Report) -> list[str]:
    lines = ["## Heads Up", ""]
    for v in report.eol_in_window:
        lines.append(
            f"- PostgreSQL {v.major} reached end of life on "
            f"{fmt_date(v.final_release)} (final minor: {v.current_minor})"
        )
    for v in report.upcoming_eol:
        lines.append(
            f"- PostgreSQL {v.major} reaches end of life on "
            f"{fmt_date(v.final_release)}"
        )
    if report.minor_release_this_week is not None:
        lines.append(
            "- Minor release scheduled this week: "
            f"{fmt_date(report.minor_release_this_week)}"
        )
    upcoming = [d for d in report.roadmap.next_minors if d >= report.window.meeting]
    if upcoming:
        lines.append(f"- Next scheduled minor release: {fmt_date(upcoming[0])}")
    lines.append(
        f"- Next major release: PostgreSQL {report.roadmap.next_major}, "
        f"planned for {report.roadmap.next_major_target}"
    )
    return lines


def _category_rank(category: str) -> int:
    if category in CATEGORY_ORDER:
        return CATEGORY_ORDER.index(category)
    return len(CATEGORY_ORDER)


def _other_news(report: Report) -> list[str]:
    lines = ["## Other News", ""]
    if not report.news:
        return [*lines, NONE_LINE]
    groups: dict[str, list[NewsItem]] = {}
    for item in report.news:
        category = item.categories[0] if item.categories else "Uncategorized"
        groups.setdefault(category, []).append(item)
    for category in sorted(groups, key=lambda c: (_category_rank(c), c)):
        lines += [f"### {category}", ""]
        lines += [
            f"- {fmt_date(item.posted)}: [{item.title}]({item.url}): {item.summary}"
            for item in groups[category]
        ]
        lines.append("")
    return lines[:-1]


def _links(report: Report) -> list[str]:
    urls = [item.url for item in report.releases]
    urls += [cve.url for cve in report.cves]
    urls += [item.url for item in report.news]
    return ["## Links for Chat", ""] + [f"- {url}" for url in dict.fromkeys(urls)]


def render_markdown(report: Report) -> str:
    sections = [
        _header(report),
        _releases(report),
        _security(report),
        _versions(report),
        _heads_up(report),
        _other_news(report),
        _links(report),
    ]
    return "\n\n".join("\n".join(section) for section in sections) + "\n"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/unit/test_render.py -v && uv run ruff check . && uv run ruff format --check .`
Expected: all PASS, ruff clean.
If the snapshot fails, diff the output against `EXPECTED` and fix the renderer, not the expectation, unless the expectation contradicts the spec.

- [ ] **Step 5: Commit**

```bash
git add src/pgmonthly/render.py tests/unit/test_render.py
git commit -m "feat(render): render monthly report as markdown draft"
```

---

### Task 7: CLI wiring

**Files:**
- Create: `src/pgmonthly/cli.py`
- Test: `tests/unit/test_cli.py`

**Interfaces:**
- Consumes: `Fetch`, `make_fetch`, `collect_news`, `parse_security`, `SECURITY_URL`, `parse_versioning`, `VERSIONING_URL`, `parse_roadmap`, `ROADMAP_URL`, `build_report`, `render_markdown`, `meeting_window`, `parse_month`.
- Produces: `generate(fetch, window, generated_at) -> Report`, `write_outputs(report, out_dir, month, force=False) -> tuple[Path, Path]`, `main(argv=None) -> int`.

- [ ] **Step 1: Write the failing tests**

`tests/unit/test_cli.py`:

```python
import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from pgmonthly.cli import generate, main, write_outputs
from pgmonthly.sources.news import ARCHIVE_URL
from pgmonthly.sources.roadmap import ROADMAP_URL
from pgmonthly.sources.security import SECURITY_URL
from pgmonthly.sources.versioning import VERSIONING_URL
from pgmonthly.window import meeting_window

PAGE2_URL = "https://www.postgresql.org/about/newsarchive/-/20261118/"


@pytest.fixture
def fake_fetch(fixture_html: Callable[[str], str]) -> Callable[[str], str]:
    pages = {
        ARCHIVE_URL: fixture_html("news_page1.html"),
        PAGE2_URL: fixture_html("news_page2.html"),
        SECURITY_URL: fixture_html("security.html"),
        VERSIONING_URL: fixture_html("versioning.html"),
        ROADMAP_URL: fixture_html("roadmap.html"),
    }
    return lambda url: pages[url]


def test_generate_december_2026(fake_fetch: Callable[[str], str]) -> None:
    report = generate(
        fake_fetch, meeting_window(2026, 12), datetime(2026, 12, 2, tzinfo=UTC)
    )
    assert [r.title for r in report.releases] == [
        "PostgreSQL 19 Released!",
        "PostgreSQL 18.7, 17.12, 16.16, 15.20, 14.25, and 19 RC 2 Released!",
    ]
    assert report.cves
    assert report.cves[0].cvss == 8.8
    assert [v.major for v in report.eol_in_window] == ["14"]
    assert [v.major for v in report.upcoming_eol] == ["15"]
    assert report.roadmap.next_major == "20"
    assert all(n.posted >= date(2026, 11, 10) for n in report.news)


def test_write_outputs_and_refuses_overwrite(
    fake_fetch: Callable[[str], str], tmp_path: Path
) -> None:
    report = generate(
        fake_fetch, meeting_window(2026, 12), datetime(2026, 12, 2, tzinfo=UTC)
    )
    json_path, md_path = write_outputs(report, tmp_path, "2026-12")
    assert json.loads(json_path.read_text())["schema_version"] == 1
    assert md_path.read_text().startswith("# Postgres Monthly Update: December 2026")
    with pytest.raises(FileExistsError, match="--force"):
        write_outputs(report, tmp_path, "2026-12")
    write_outputs(report, tmp_path, "2026-12", force=True)


def test_main_rejects_bad_month(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["2026-13"]) == 1
    assert "YYYY-MM" in capsys.readouterr().err
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/unit/test_cli.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'pgmonthly.cli'`

- [ ] **Step 3: Implement `src/pgmonthly/cli.py`**

```python
import argparse
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import httpx

from pgmonthly.build import build_report
from pgmonthly.errors import SourceFetchError, SourceParseError
from pgmonthly.fetch import Fetch, make_fetch
from pgmonthly.models import Report, Window
from pgmonthly.render import render_markdown
from pgmonthly.sources.news import collect_news
from pgmonthly.sources.roadmap import ROADMAP_URL, parse_roadmap
from pgmonthly.sources.security import SECURITY_URL, parse_security
from pgmonthly.sources.versioning import VERSIONING_URL, parse_versioning
from pgmonthly.window import meeting_window, parse_month

USER_AGENT = "pgmonthly/0.1 (+https://github.com/randoneeringllc/postgres-monthly-update)"
HTTP_TIMEOUT_SECONDS = 30.0


def generate(fetch: Fetch, window: Window, generated_at: datetime) -> Report:
    return build_report(
        window=window,
        news=collect_news(fetch, window.since),
        cves=parse_security(fetch(SECURITY_URL)),
        versions=parse_versioning(fetch(VERSIONING_URL)),
        roadmap=parse_roadmap(fetch(ROADMAP_URL)),
        generated_at=generated_at,
    )


def write_outputs(
    report: Report, out_dir: Path, month: str, force: bool = False
) -> tuple[Path, Path]:
    json_path = out_dir / f"{month}.json"
    md_path = out_dir / f"{month}.md"
    # The markdown draft gets hand edits, so never clobber it silently.
    if md_path.exists() and not force:
        raise FileExistsError(f"{md_path} exists; pass --force to overwrite it")
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pgmonthly",
        description="Build the monthly Postgres update draft for pgUS.",
    )
    parser.add_argument("month", help="meeting month as YYYY-MM")
    parser.add_argument("--since", type=date.fromisoformat, help="window start")
    parser.add_argument("--until", type=date.fromisoformat, help="window end")
    parser.add_argument("--out-dir", type=Path, default=Path("updates"))
    parser.add_argument("--force", action="store_true", help="overwrite the draft")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        year, month = parse_month(args.month)
        window = meeting_window(year, month, args.since, args.until)
        with httpx.Client(
            timeout=HTTP_TIMEOUT_SECONDS,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        ) as client:
            report = generate(make_fetch(client), window, datetime.now(UTC))
        paths = write_outputs(report, args.out_dir, args.month, args.force)
    except (ValueError, FileExistsError, SourceFetchError, SourceParseError) as exc:
        print(f"pgmonthly: {exc}", file=sys.stderr)
        return 1
    for path in paths:
        print(path)
    return 0
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest -v && uv run ruff check . && uv run ruff format --check .`
Expected: all PASS, ruff clean.

- [ ] **Step 5: Commit**

```bash
git add src/pgmonthly/cli.py tests/unit/test_cli.py
git commit -m "feat(cli): wire fetch, build, and render into pgmonthly command"
```

---

### Task 8: Agent prompt, docs, and first live run

**Files:**
- Create: `.pi/prompts/monthly-summary.md`
- Modify: `README.md`, `docs/superpowers/specs/2026-12-02-pgmonthly-design.md`
- Create (generated): `updates/2026-12.json`, `updates/2026-12.md`

**Interfaces:**
- Consumes: `updates/YYYY-MM.json` with `schema_version` 1.

- [ ] **Step 1: Write `.pi/prompts/monthly-summary.md`**

```markdown
---
description: Write the spoken pgUS monthly Postgres summary from updates/YYYY-MM.json
argument-hint: "<YYYY-MM>"
---
Write the Postgres update talk track for the pgUS Community Development Committee meeting for $1.

1. Read `updates/$1.json`.
   If it does not exist, stop and tell me to run `uv run pgmonthly $1` first.
2. If `schema_version` is not 1, stop and report the version you found.
3. Write `updates/$1-summary.md`:
   - Title: `# Postgres Update: <Month YYYY>` from `window.meeting`.
   - A talk track of about 250 words, readable aloud in 1-2 minutes.
   - Then a `## Links` list with every URL you mentioned.
4. Cover, in this order, skipping empty items:
   - CVEs with `cvss` >= 7.0: count, top score, affected majors, the fixed minor versions to upgrade to.
   - Releases in `releases`.
   - `eol_in_window`, `upcoming_eol`, and `minor_release_this_week`.
   - Next scheduled minor and next major from `roadmap`.
   - 2-3 items from `news` most relevant to a US user group: open CFPs with deadlines, volunteer calls, US events.
5. Rules:
   - Use only facts and URLs from the JSON. If something is missing, say so; never fill gaps.
   - Plain spoken sentences, no tables. No em dashes.
   - Dates as `Dec 8, 2026`.
```

- [ ] **Step 2: Update `README.md`**

~~~markdown
# postgres-monthly-update

A repo to compile a monthly update for the pgUS Community Development Committee.
Meetings fall on the 2nd Tuesday of each month.

## Generate a draft

```bash
uv sync
uv run pgmonthly 2026-12
```

- Writes `updates/2026-12.json` (agent contract) and `updates/2026-12.md` (draft).
- Default window runs from the previous meeting to the day before this one.
- Override with `--since YYYY-MM-DD` and `--until YYYY-MM-DD`.
- Refuses to overwrite an existing draft; pass `--force` to regenerate.

## Agent summary

In pi, run `/monthly-summary 2026-12`.
It reads `updates/2026-12.json` and writes `updates/2026-12-summary.md`, a 1-2 minute talk track.

## Sources

| Page | Used for |
|---|---|
| [News archive](https://www.postgresql.org/about/newsarchive/) | Releases, community news |
| [Security](https://www.postgresql.org/support/security/) | CVEs |
| [Versioning](https://www.postgresql.org/support/versioning/) | Supported versions, EOL dates |
| [Roadmap](https://www.postgresql.org/developer/roadmap/) | Next minor and major releases |

## Development

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
```
~~~

- [ ] **Step 3: Update the spec for the deviations**

In `docs/superpowers/specs/2026-12-02-pgmonthly-design.md`:
- `NewsItem`: replace `category: str` with `categories: list[str]`.
- `Cve`: change `announcement_url: str` to `announcement_url: str | None`.
- Build rules: `releases` is news whose `categories` contains `PostgreSQL Project`.
- Error Handling: add "Refuses to overwrite an existing `updates/YYYY-MM.md` unless `--force` is passed."
- Status line: `Approved; implemented per docs/superpowers/plans/2026-12-02-pgmonthly.md`.

- [ ] **Step 4: Run the full suite**

Run: `uv run pytest -v && uv run ruff check . && uv run ruff format --check .`
Expected: all PASS, ruff clean.

- [ ] **Step 5: Live run for December 2026**

Run: `uv run pgmonthly 2026-12`
Expected: prints `updates/2026-12.json` and `updates/2026-12.md`, exit 0.
Check the draft lists the Nov 12 minor release and Nov 19 PG 19 release, CVEs sorted with 8.8 first, PG 14 EOL in window, PG 15 upcoming EOL, next minor Feb 11, 2027.

- [ ] **Step 6: Commit**

```bash
git add .pi/prompts/monthly-summary.md README.md docs/superpowers/specs/2026-12-02-pgmonthly-design.md updates/2026-12.json updates/2026-12.md
git commit -m "feat(prompt): add monthly-summary prompt, docs, and December 2026 draft"
```
