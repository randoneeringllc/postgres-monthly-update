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

USER_AGENT = (
    "pgmonthly/0.1 (+https://github.com/randoneeringllc/postgres-monthly-update)"
)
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
    json_text = report.model_dump_json(indent=2) + "\n"
    md_text = render_markdown(report)
    out_dir.mkdir(parents=True, exist_ok=True)
    # The markdown draft gets hand edits, so never clobber it silently.
    try:
        with md_path.open("w" if force else "x", encoding="utf-8") as draft:
            draft.write(md_text)
    except FileExistsError as exc:
        raise FileExistsError(
            f"{md_path} exists; pass --force to overwrite it"
        ) from exc
    json_path.write_text(json_text, encoding="utf-8")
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
