"""Static listings used to exercise the pipeline without hitting a live board."""

from __future__ import annotations

from datetime import datetime, timezone

from ..models import JobListing
from .base import BaseScraper


class MockScraper(BaseScraper):
    """Returns a handful of hardcoded Unity roles."""

    @property
    def name(self) -> str:
        return "mock"

    async def fetch_jobs(self) -> list[JobListing]:
        published = datetime(2026, 8, 12, 9, 0, tzinfo=timezone.utc)
        return [
            JobListing(
                title="Senior Unity Gameplay Engineer",
                company="Moonwell Games",
                url="https://jobs.example.com/moonwell/senior-unity-gameplay-engineer",
                published_at=published,
                source=self.name,
            ),
            JobListing(
                title="Unity Technical Artist",
                company="Northstar Interactive",
                url="https://jobs.example.com/northstar/unity-technical-artist",
                published_at=published,
                source=self.name,
            ),
            JobListing(
                title="Multiplayer Unity Engineer",
                company="Harbor Byte",
                url="https://jobs.example.com/harbor-byte/multiplayer-unity-engineer",
                published_at=published,
                source=self.name,
            ),
        ]
