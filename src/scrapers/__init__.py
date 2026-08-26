"""Job-board scrapers and the isolated runner that executes them."""

from .base import BaseScraper
from .mock_scraper import MockScraper
from .runner import run_scrapers
from .workwithindies import WorkWithIndiesScraper


def default_scrapers() -> list[BaseScraper]:
    """Scrapers enabled for a pipeline run."""

    return [WorkWithIndiesScraper()]


__all__ = [
    "BaseScraper",
    "MockScraper",
    "WorkWithIndiesScraper",
    "default_scrapers",
    "run_scrapers",
]
