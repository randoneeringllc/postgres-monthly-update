---
description: Write the spoken pgUS monthly Postgres summary from updates/YYYY-MM.json
argument-hint: "<YYYY-MM>"
---
Write the Postgres update talk track for the pgUS Community Development Committee meeting for $1.

1. Read `updates/$1.json`.
   If it does not exist, stop and tell me to run `uv run pgmonthly $1` first.
2. If `schema_version` is not 1, stop and report the version you found.
3. Write `updates/$1-summary.md`:
   - Title: `# Postgres Update: <Month YYYY>` from `window.meeting`.
   - A talk track of about 250 words, readable aloud in 1-2 minutes.
   - Then a `## Links` list with every URL you mentioned.
4. Cover, in this order, skipping empty items:
   - CVEs with `cvss` >= 7.0: count, top score, affected majors, the fixed minor versions to upgrade to.
   - Releases in `releases`.
   - `eol_in_window`, `upcoming_eol`, and `minor_release_this_week`.
   - Next scheduled minor and next major from `roadmap`.
   - 2-3 items from `news` most relevant to a US user group: open CFPs with deadlines, volunteer calls, US events.
5. Rules:
   - Use only facts and URLs from the JSON.
     If something is missing, say so; never fill gaps.
   - Plain spoken sentences, no tables.
     No em dashes.
   - Dates as `Dec 8, 2026`.
