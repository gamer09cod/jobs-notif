"""Orchestrate scrape → persist unseen jobs → send one digest → mark notified."""

from __future__ import annotations

import asyncio
import logging
import sys

from .config import get_settings
from .db import JobRepository, session_scope, setup_database
from .notifications import EmailNotifier
from .scrapers import default_scrapers, run_scrapers

logger = logging.getLogger(__name__)


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


async def run_pipeline() -> None:
    """Run one ETL pass. Emails the unnotified set, including leftovers from a failed send."""

    settings = get_settings()
    _, session_factory = setup_database(settings.database_path)
    notifier = EmailNotifier(settings)

    listings = await run_scrapers(default_scrapers())
    logger.info("Scraped %s listings", len(listings))

    with session_scope(session_factory) as session:
        repo = JobRepository(session)
        new_jobs = repo.filter_new(listings)
        inserted = repo.bulk_save(new_jobs)
        logger.info(
            "Inserted %s new listings (%s unseen this fetch)",
            inserted,
            len(new_jobs),
        )

    with session_scope(session_factory) as session:
        repo = JobRepository(session)
        pending = repo.list_unnotified()
        if not pending:
            logger.info("No unnotified listings; skipping email")
            return

        logger.info("Sending digest for %s listings", len(pending))
        notifier.send_job_digest(pending)
        if settings.dry_run:
            logger.info("DRY_RUN: leaving listings unnotified")
            return

        marked = repo.mark_notified([job.id for job in pending])
        logger.info("Marked %s listings as notified", marked)


def main() -> None:
    _configure_logging()
    try:
        asyncio.run(run_pipeline())
    except Exception:
        logger.exception("Pipeline failed")
        sys.exit(1)


if __name__ == "__main__":
    main()
