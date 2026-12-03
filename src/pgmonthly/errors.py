class SourceParseError(Exception):
    def __init__(self, url: str, expectation: str) -> None:
        super().__init__(f"{url}: {expectation}")
        self.url = url
        self.expectation = expectation


class SourceFetchError(Exception):
    pass
