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
        if cells[2] not in {"Yes", "No"}:
            raise SourceParseError(
                url,
                f"expected Supported 'Yes' or 'No' for version {cells[0]}, got {cells[2]!r}",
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
