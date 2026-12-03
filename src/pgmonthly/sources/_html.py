from urllib.parse import urljoin

from selectolax.lexbor import LexborNode

from pgmonthly.errors import SourceParseError

BASE_URL = "https://www.postgresql.org"


def squash(text: str) -> str:
    return " ".join(text.split())


def absolute(node: LexborNode, page_url: str) -> str:
    href = node.attributes.get("href")
    if not href:
        raise SourceParseError(page_url, f"expected href on <{node.tag}>")
    return urljoin(page_url, href)


def next_sibling_tag(node: LexborNode, tag: str) -> LexborNode | None:
    # Stop at the next h2 so a missing element never matches the next section.
    current = node.next
    while current is not None:
        if current.tag == tag:
            return current
        if current.tag == "h2":
            return None
        current = current.next
    return None
