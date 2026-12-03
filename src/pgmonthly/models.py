from datetime import date, datetime

from pydantic import BaseModel

SCHEMA_VERSION = 1


class Window(BaseModel):
    since: date
    until: date
    meeting: date


class NewsItem(BaseModel):
    title: str
    url: str
    posted: date
    author: str
    categories: list[str]
    summary: str


class Cve(BaseModel):
    id: str
    url: str
    announcement_url: str | None
    affected: list[str]
    fixed_in: list[str]
    component: str
    cvss: float | None
    vector: str | None
    description: str


class Version(BaseModel):
    major: str
    current_minor: str
    supported: bool
    first_release: date
    final_release: date


class Roadmap(BaseModel):
    next_minors: list[date]
    next_major: str
    next_major_target: str


class Report(BaseModel):
    schema_version: int = SCHEMA_VERSION
    generated_at: datetime
    window: Window
    releases: list[NewsItem]
    cves: list[Cve]
    news: list[NewsItem]
    versions: list[Version]
    upcoming_eol: list[Version]
    eol_in_window: list[Version]
    roadmap: Roadmap
    minor_release_this_week: date | None
