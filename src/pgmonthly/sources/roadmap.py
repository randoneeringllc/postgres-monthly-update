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
    minors = _section(tree, "Upcoming minor releases", "ul", url).css("li")
    if not minors:
        raise SourceParseError(url, "expected at least one upcoming minor release date")
    major = squash(_section(tree, "Next major release", "p", url).text())
    version = MAJOR_VERSION.search(major)
    target = MAJOR_TARGET.search(major)
    if version is None or target is None:
        raise SourceParseError(url, f"could not read next major from {major!r}")
    return Roadmap(
        next_minors=[_minor_date(li.text(), url) for li in minors],
        next_major=version.group(1),
        next_major_target=target.group(1).strip(),
    )
