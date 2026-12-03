# postgres-monthly-update

A repo to compile a monthly update for the pgUS Community Development Committee.
Meetings fall on the 2nd Tuesday of each month.

## Generate a draft

```bash
uv sync
uv run pgmonthly 2026-12
```

- Writes `updates/2026-12.json` (agent contract) and `updates/2026-12.md` (draft).
- Default window runs from the previous meeting to the day before this one.
- Override with `--since YYYY-MM-DD` and `--until YYYY-MM-DD`.
- Refuses to overwrite an existing draft; pass `--force` to regenerate.

## Agent summary

In pi, run `/monthly-summary 2026-12`.
It reads `updates/2026-12.json` and writes `updates/2026-12-summary.md`, a 1-2 minute talk track.

## Sources

| Page | Used for |
|---|---|
| [News archive](https://www.postgresql.org/about/newsarchive/) | Releases, community news |
| [Security](https://www.postgresql.org/support/security/) | CVEs |
| [Versioning](https://www.postgresql.org/support/versioning/) | Supported versions, EOL dates |
| [Roadmap](https://www.postgresql.org/developer/roadmap/) | Next minor and major releases |

## Development

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
```
