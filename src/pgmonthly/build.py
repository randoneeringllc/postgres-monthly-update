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
