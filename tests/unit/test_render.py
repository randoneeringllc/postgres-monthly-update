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


def test_render_supported_version_with_eol_in_window() -> None:
    version = PG14.model_copy(update={"supported": True})
    report = REPORT.model_copy(
        update={"versions": [version], "eol_in_window": [version]}
    )
    lines = render_markdown(report).splitlines()
    assert "| 14 | 14.25 | Yes (EOL this window) | Nov 12, 2026 |" in lines


def test_render_earliest_next_minor_from_unordered_dates() -> None:
    roadmap = REPORT.roadmap.model_copy(
        update={"next_minors": [date(2027, 5, 13), date(2027, 2, 11)]}
    )
    report = REPORT.model_copy(update={"roadmap": roadmap})
    lines = render_markdown(report).splitlines()
    assert "- Next scheduled minor release: Feb 11, 2027" in lines


def test_fmt_date() -> None:
    assert fmt_date(date(2026, 12, 8)) == "Dec 8, 2026"
