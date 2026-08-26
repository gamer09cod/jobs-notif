"""Strategy interface and shared HTTP for job-board scrapers."""

from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from ..models import JobListing

try:
    import truststore

    truststore.inject_into_ssl()
except ImportError:
    pass

DEFAULT_USER_AGENT = (
    "unity-job-notifier/1.0 (personal job digest; not a commercial crawler)"
)
DEFAULT_REQUEST_TIMEOUT_SECONDS = 20.0


class BaseScraper(ABC):
    """One job board. Implementations may raise; the runner isolates failures.

    Use `get_text` for HTTP so every board shares timeouts, redirects, and a
    polite User-Agent.
    """

    request_timeout_seconds: float = DEFAULT_REQUEST_TIMEOUT_SECONDS

    @property
    def name(self) -> str:
        return type(self).__name__

    async def get_text(self, url: str, *, accept: str | None = None) -> str:
        """GET `url` and return the response body. Raises on HTTP errors."""

        headers = {"User-Agent": DEFAULT_USER_AGENT}
        if accept:
            headers["Accept"] = accept
        timeout = httpx.Timeout(self.request_timeout_seconds)
        async with httpx.AsyncClient(
            timeout=timeout,
            headers=headers,
            follow_redirects=True,
        ) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.text

    @abstractmethod
    async def fetch_jobs(self) -> list[JobListing]:
        """Return current listings from this source.

        HTTP, parse, and validation errors may be raised. `run_scrapers`
        catches them so one board cannot abort the rest of the pipeline.
        """
