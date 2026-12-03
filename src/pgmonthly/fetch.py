from collections.abc import Callable

import httpx

from pgmonthly.errors import SourceFetchError

Fetch = Callable[[str], str]


def make_fetch(client: httpx.Client) -> Fetch:
    def fetch(url: str) -> str:
        try:
            response = client.get(url)
        except httpx.HTTPError as exc:
            raise SourceFetchError(f"GET {url} failed: {exc}") from exc
        if response.status_code != 200:
            raise SourceFetchError(f"GET {url} returned HTTP {response.status_code}")
        return response.text

    return fetch
