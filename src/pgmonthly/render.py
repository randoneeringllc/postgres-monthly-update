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
            f"- PostgreSQL {v.major} reaches end of life on {fmt_date(v.final_release)}"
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
