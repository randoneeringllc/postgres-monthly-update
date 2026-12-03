import json
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from pgmonthly.cli import generate, main, write_outputs
from pgmonthly.render import render_markdown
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
    original_json = json_path.read_bytes()
    assert json.loads(original_json)["schema_version"] == 1
    assert md_path.read_text().startswith("# Postgres Monthly Update: December 2026")
    hand_edit = "Editor's draft\n"
    md_path.write_text(hand_edit, encoding="utf-8")
    report.generated_at = datetime(2026, 12, 3, tzinfo=UTC)

    with pytest.raises(FileExistsError, match="--force"):
        write_outputs(report, tmp_path, "2026-12")
    assert md_path.read_text(encoding="utf-8") == hand_edit
    assert json_path.read_bytes() == original_json

    write_outputs(report, tmp_path, "2026-12", force=True)
    assert md_path.read_text(encoding="utf-8") == render_markdown(report)


def test_write_outputs_skips_json_when_markdown_write_fails(
    fake_fetch: Callable[[str], str], tmp_path: Path
) -> None:
    report = generate(
        fake_fetch, meeting_window(2026, 12), datetime(2026, 12, 2, tzinfo=UTC)
    )
    (tmp_path / "2026-12.md").mkdir()
    with pytest.raises(IsADirectoryError):
        write_outputs(report, tmp_path, "2026-12", force=True)
    assert not (tmp_path / "2026-12.json").exists()


def test_main_rejects_bad_month(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["2026-13"]) == 1
    assert "YYYY-MM" in capsys.readouterr().err
