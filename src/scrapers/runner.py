"""Run scrapers concurrently and keep going when one board fails."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence

from ..models import JobListing
from .base import BaseScraper

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_SECONDS = 30.0


async def _fetch_one(
    scraper: BaseScraper,
    timeout_seconds: float,
) -> list[JobListing]:
    """Fetch listings from a single scraper, converting failures into an empty list."""

    try:
        async with asyncio.timeout(timeout_seconds):
            jobs = await scraper.fetch_jobs()
    except TimeoutError:
        logger.exception(
            "Scraper %s timed out after %.1fs",
            scraper.name,
            timeout_seconds,
        )
        return []
    except Exception:
        logger.exception("Scraper %s failed", scraper.name)
        return []

    if not isinstance(jobs, list):
        logger.error(
            "Scraper %s returned %s, expected list",
            scraper.name,
            type(jobs).__name__,
        )
        return []

    valid: list[JobListing] = []
    for index, job in enumerate(jobs):
        if isinstance(job, JobListing):
            valid.append(job)
        else:
            logger.warning(
                "Scraper %s skipped item %s with type %s",
                scraper.name,
                index,
                type(job).__name__,
            )
    return valid


async def run_scrapers(
    scrapers: Sequence[BaseScraper],
    *,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> list[JobListing]:
    """Run all scrapers and concatenate successful results.

    Each scraper is bounded by `timeout_seconds`. Exceptions, timeouts, and
    malformed return values are logged; they do not propagate.
    """

    if not scrapers:
        return []

    results = await asyncio.gather(
        *(_fetch_one(scraper, timeout_seconds) for scraper in scrapers),
        return_exceptions=True,
    )

    listings: list[JobListing] = []
    for scraper, result in zip(scrapers, results, strict=True):
        if isinstance(result, BaseException):
            logger.error("Scraper %s failed in runner", scraper.name, exc_info=result)
            continue
        listings.extend(result)
    return listings
