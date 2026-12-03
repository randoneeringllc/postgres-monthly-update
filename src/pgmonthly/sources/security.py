from selectolax.lexbor import LexborHTMLParser, LexborNode

from pgmonthly.errors import SourceParseError
from pgmonthly.models import Cve
from pgmonthly.sources._html import BASE_URL, absolute, squash

SECURITY_URL = f"{BASE_URL}/support/security/"


def _split(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def _parse_row(cells: list[LexborNode], url: str) -> Cve:
    links = cells[0].css("a")
    cve_link = next((a for a in links if a.text().strip().startswith("CVE-")), None)
    if cve_link is None:
        raise SourceParseError(url, "expected CVE link in first column")
    announcement = next((a for a in links if a.text().strip() == "Announcement"), None)
    score = cells[3].css_first("a")
    cvss = None
    if score is not None:
        text = score.text().strip()
        try:
            cvss = float(text)
        except ValueError as exc:
            raise SourceParseError(url, f"bad CVSS score {text!r}") from exc
        if not 0.0 <= cvss <= 10.0:
            raise SourceParseError(url, f"bad CVSS score {text!r}")
    vector = cells[3].css_first("span.cvssvector")
    return Cve(
        id=squash(cve_link.text()),
        url=absolute(cve_link, url),
        announcement_url=absolute(announcement, url)
        if announcement is not None
        else None,
        affected=_split(cells[1].text()),
        fixed_in=_split(cells[2].text()),
        component=squash(cells[3].text(deep=False)),
        cvss=cvss,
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
