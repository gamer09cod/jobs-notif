# Unity job notifier

ETL pipeline that scrapes Unity game-developer jobs, deduplicates them, and sends one batched HTML email.

## Setup

Python 3.11+ is required. On Windows, use the venv interpreter so the Microsoft Store `python` stub is not used.

```powershell
cd W:\jobs-notif
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env`:

```text
RESEND_API_KEY=
TARGET_EMAIL=you@example.com
FROM_EMAIL=Unity Jobs <alerts@example.com>
DATABASE_PATH=data/jobs.db
DRY_RUN=true
```

Keep `DRY_RUN=true` until Resend is configured. `TARGET_EMAIL` and `FROM_EMAIL` are still required.

## Run

From the repo root (so `.env` and `data/jobs.db` resolve correctly):

```powershell
.\.venv\Scripts\python.exe -m src.main
```

Flow: scrape → insert unseen jobs (`notified_at` NULL) → email the unnotified set → stamp `notified_at` after a real send.

Dry-run still renders the template and writes SQLite, but does not call Resend and does not mark jobs notified.

## Live email

1. Create an API key at [Resend](https://resend.com/api-keys).
2. For a first test, send from `Unity Jobs <onboarding@resend.dev>` to the email on your Resend account.
3. For ongoing mail, [verify a domain](https://resend.com/domains) and set `FROM_EMAIL` to an address on that domain.
4. Set `DRY_RUN=false` and run `python -m src.main` again.

A failed send leaves rows unnotified so the next run retries. Delete `data/jobs.db` to reset dedup state.

## Schedule (Windows)

This is a CLI, not a web app. Use Task Scheduler:

- Program: `W:\jobs-notif\.venv\Scripts\python.exe`
- Arguments: `-m src.main`
- Start in: `W:\jobs-notif`

Keep `data/jobs.db` on disk between runs or every listing looks new.

## Scrapers

| Scraper | Source |
| --- | --- |
| `WorkWithIndiesScraper` | Public RSS at `/careers/rss.xml`, filtered to Unity developer roles |
| `MockScraper` | Hardcoded listings for tests (not in the default run) |

`default_scrapers()` in `src/scrapers/__init__.py` is the registry. A failure in one scraper does not abort the others.

## Layout

```text
src/
  main.py                 Orchestrator
  config.py               Environment settings
  models.py               JobListing (id = sha256 of company|title)
  db/                     SQLite + repository
  scrapers/               BaseScraper, boards, isolated runner
  notifications/          Resend + Jinja digest
```
