from datetime import UTC, date, datetime

from pgmonthly.build import build_report
from pgmonthly.models import Cve, NewsItem, Report, Roadmap, Version, Window

WINDOW = Window(
    since=date(2026, 11, 10), until=date(2026, 12, 7), meeting=date(2026, 12, 8)
)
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
    feb = Window(
        since=date(2027, 1, 12), until=date(2027, 2, 8), meeting=date(2027, 2, 9)
    )
    assert build(window=feb).minor_release_this_week == date(2027, 2, 11)


def test_report_metadata() -> None:
    report = build()
    assert report.schema_version == 1
    assert report.generated_at == GENERATED
    assert report.window == WINDOW
    assert report.roadmap == ROADMAP
