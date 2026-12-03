# pgmonthly Design

Date: 2026-12-02
Status: Approved; implemented per docs/superpowers/plans/2026-12-02-pgmonthly.md

## Goal

Produce a monthly Postgres update for the pgUS Community Development Committee meeting.
Output is a 1-2 minute talk track plus links to paste into meeting chat.

## Decisions

| Topic | Decision |
|---|---|
| Approach | Python script builds a mechanical draft; human trims and commits |
| Agent summary | Pi prompt template reads the same JSON the script writes |
| Window | Meeting to meeting, computed from 2nd Tuesday; `--since` / `--until` override |
| Output | Committed markdown only; no Drive export |

## Sources

| Source | URL | Parsed into |
|---|---|---|
| News archive | `https://www.postgresql.org/about/newsarchive/` (paginated via `/about/newsarchive/-/YYYYMMDD/`) | `NewsItem` |
| Security | `https://www.postgresql.org/support/security/` | `Cve` |
| Versioning | `https://www.postgresql.org/support/versioning/` | `Version` |
| Roadmap | `https://www.postgresql.org/developer/roadmap/` | `Roadmap` |

`/news.rss` is not used.
It only carries the latest ~10 items, which misses releases early in the window.
The HTML archive also exposes each item's category.

## Layout

```
pyproject.toml
src/pgmonthly/
  cli.py            # uv run pgmonthly YYYY-MM [--since DATE --until DATE]
  window.py         # 2nd-Tuesday math -> Window
  models.py         # Pydantic models
  sources/
    news.py         # archive pages -> list[NewsItem]
    security.py     # security table -> list[Cve]
    versioning.py   # versioning table -> list[Version]
    roadmap.py      # roadmap page -> Roadmap
  build.py          # pure: parsed data + Window -> Report
  render.py         # pure: Report -> markdown
tests/
  unit/
  fixtures/         # saved copies of the 4 pages
updates/
  YYYY-MM.json      # Report, the agent contract
  YYYY-MM.md        # mechanical draft
  YYYY-MM-summary.md  # agent output (optional)
.pi/prompts/monthly-summary.md
```

Dependencies: `httpx`, `selectolax`, `pydantic`.
Dev: `pytest`, `ruff`.
Managed with `uv`.

## Window

- Meeting date is the 2nd Tuesday of the target month.
- `until` is the day before the meeting.
- `since` is the 2nd Tuesday of the prior month.
- Example: `2026-12` gives meeting 2026-12-08, window 2026-11-10 to 2026-12-07.
- `--since` and `--until` override either bound.
- Minor releases land on the 2nd Thursday of Feb, May, Aug, Nov.
  Those meetings preview the release; the following meeting recaps it.

## Data Model

```python
class Window:     since: date, until: date, meeting: date
class NewsItem:   title: str, url: str, posted: date, author: str,
                  categories: list[str], summary: str
class Cve:        id: str, url: str, announcement_url: str | None,
                  affected: list[str], fixed_in: list[str], component: str,
                  cvss: float | None, vector: str | None, description: str
class Version:    major: str, current_minor: str, supported: bool,
                  first_release: date, final_release: date
class Roadmap:    next_minors: list[date], next_major: str,
                  next_major_target: str
class Report:     schema_version: int, generated_at: datetime, window: Window,
                  releases: list[NewsItem], cves: list[Cve],
                  news: list[NewsItem], versions: list[Version],
                  upcoming_eol: list[Version], eol_in_window: list[Version],
                  roadmap: Roadmap, minor_release_this_week: date | None
```

Build rules:

- `releases`: news in window whose `categories` contains `PostgreSQL Project`.
- `cves`: CVEs whose `announcement_url` matches a news item posted in window.
  The security page has no per-CVE date, so the announcement is the date source.
- `news`: all other news in window.
- `versions`: supported versions plus any with `final_release` in window.
- `upcoming_eol`: supported versions with `final_release` within 12 months of the meeting.
- `eol_in_window`: versions with `final_release` inside the window.
- `minor_release_this_week`: first `next_minors` date from meeting day through meeting day + 7 days, inclusive, else null.
- `schema_version` starts at 1.

## Markdown Draft

`updates/YYYY-MM.md` sections, in order:

1. Header: month, meeting date, window.
2. Releases: date and linked title.
3. Security: table of CVE, CVSS, affected, fixed in, description; sorted by CVSS desc.
4. Supported Versions: version, current minor, EOL date; EOL-in-window rows marked.
5. Heads Up: EOL in window, upcoming EOL, minor release this week, next minor, next major.
6. Other News: grouped by category; title, date, link, 1-line summary.
7. Links for Chat: flat list of every URL above.

## Agent Summary

`.pi/prompts/monthly-summary.md`, invoked as `/monthly-summary YYYY-MM`.

- Read `updates/YYYY-MM.json`; stop if `schema_version` is not 1.
- Write `updates/YYYY-MM-summary.md`: about 250 words, readable aloud in 1-2 minutes.
- Priority: CVEs with CVSS >= 7.0, releases, EOL warnings, then 2-3 community items for a US user-group audience.
- Use only facts and URLs from the JSON.
  Missing data gets stated as missing.

## Error Handling

- Each parser raises `SourceParseError` with the URL and expectation when it finds no rows or an unexpected column count.
- HTTP failures raise with URL and status.
- JSON and markdown are written only after a full build.
- Refuses to overwrite an existing `updates/YYYY-MM.md` unless `--force` is passed.
- Markdown is written first with exclusive create unless `--force` is passed; JSON is written only after the markdown succeeds.

## Testing

- Parser tests against saved fixtures in `tests/fixtures/`.
- Table-driven window tests: 2nd Tuesday, year rollover, overrides.
- `build` filter tests with hand-built inputs.
- `render` snapshot test.
- No live network in the test suite.

## Out of Scope

- Google Drive or docx/PDF export.
- Direct LLM API calls from the script.
- Scheduling (cron, CI).
