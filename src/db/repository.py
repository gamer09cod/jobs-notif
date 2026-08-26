"""Database operations for job listing deduplication and notify state."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime, timezone
from typing import TypeVar

from sqlalchemy import select, update
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from ..models import JobListing
from .database import JobListingRecord

_IN_CHUNK_SIZE = 500
_T = TypeVar("_T")


def _chunks(items: Sequence[_T], size: int) -> Iterable[Sequence[_T]]:
    for start in range(0, len(items), size):
        yield items[start : start + size]


class JobRepository:
    """Read/write access to `job_listings` for one SQLAlchemy session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def filter_new(self, listings: Sequence[JobListing]) -> list[JobListing]:
        """Return listings whose identity hash is not already in the database.

        Also drops duplicates within `listings` itself, preserving first-seen
        order. Does not write.
        """

        if not listings:
            return []

        unique_in_batch: list[JobListing] = []
        batch_ids: set[str] = set()
        for listing in listings:
            if listing.id in batch_ids:
                continue
            batch_ids.add(listing.id)
            unique_in_batch.append(listing)

        existing_ids = self._existing_ids([listing.id for listing in unique_in_batch])
        return [listing for listing in unique_in_batch if listing.id not in existing_ids]

    def bulk_save(self, listings: Sequence[JobListing]) -> int:
        """Insert listings with `notified_at` NULL.

        Uses SQLite `ON CONFLICT DO NOTHING` so a concurrent or repeated
        insert of the same `id` is a no-op instead of an error.
        Returns the number of rows SQLite reports as inserted.
        """

        if not listings:
            return 0

        inserted = 0
        for chunk in _chunks(list(listings), _IN_CHUNK_SIZE):
            payload = [
                {
                    "id": listing.id,
                    "title": listing.title,
                    "company": listing.company,
                    "url": str(listing.url),
                    "published_at": listing.published_at,
                    "source": listing.source,
                    "notified_at": None,
                }
                for listing in chunk
            ]
            stmt = (
                sqlite_insert(JobListingRecord)
                .values(payload)
                .on_conflict_do_nothing(index_elements=["id"])
            )
            result = self._session.execute(stmt)
            if result.rowcount and result.rowcount > 0:
                inserted += result.rowcount
        return inserted

    def list_unnotified(self) -> list[JobListing]:
        """Return persisted jobs that have not yet been included in a successful send."""

        rows = self._session.scalars(
            select(JobListingRecord)
            .where(JobListingRecord.notified_at.is_(None))
            .order_by(JobListingRecord.published_at.asc(), JobListingRecord.id.asc())
        ).all()
        return [self._to_listing(row) for row in rows]

    def mark_notified(
        self,
        job_ids: Sequence[str],
        notified_at: datetime | None = None,
    ) -> int:
        """Stamp `notified_at` on rows that are still unsent. Returns rows updated."""

        if not job_ids:
            return 0

        when = notified_at or datetime.now(timezone.utc)
        updated = 0
        for chunk in _chunks(list(job_ids), _IN_CHUNK_SIZE):
            result = self._session.execute(
                update(JobListingRecord)
                .where(JobListingRecord.id.in_(chunk))
                .where(JobListingRecord.notified_at.is_(None))
                .values(notified_at=when)
            )
            if result.rowcount and result.rowcount > 0:
                updated += result.rowcount
        return updated

    def _existing_ids(self, ids: Sequence[str]) -> set[str]:
        found: set[str] = set()
        for chunk in _chunks(list(ids), _IN_CHUNK_SIZE):
            found.update(
                self._session.scalars(
                    select(JobListingRecord.id).where(JobListingRecord.id.in_(chunk))
                ).all()
            )
        return found

    @staticmethod
    def _to_listing(row: JobListingRecord) -> JobListing:
        return JobListing(
            title=row.title,
            company=row.company,
            url=row.url,
            published_at=row.published_at,
            source=row.source,
        )
