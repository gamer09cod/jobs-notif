"""Pydantic schemas for job listings ingested by the pipeline."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from hashlib import sha256

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_identity_text(value: str) -> str:
    """Lowercase, trim, and collapse internal whitespace for stable hashing."""

    return _WHITESPACE_RE.sub(" ", value.strip().lower())


def compute_listing_id(company: str, title: str) -> str:
    """Return a SHA-256 hex digest of `normalized(company)|normalized(title)`.

    A delimiter is required so adjacent company/title pairs cannot collide
    (e.g. "Unity Labs" + "Engineer" vs "Unity" + "Labs Engineer").
    """

    payload = f"{normalize_identity_text(company)}|{normalize_identity_text(title)}"
    return sha256(payload.encode("utf-8")).hexdigest()


class JobListing(BaseModel):
    """A single Unity-related job posting from one scraper source.

    `id` is derived from company + title and is never taken from input, so
    rotating job URLs do not create duplicates.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str = Field(
        default="",
        description="SHA-256 of normalized company|title; always recomputed.",
    )
    title: str
    company: str
    url: HttpUrl
    published_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str

    @model_validator(mode="after")
    def assign_stable_id(self) -> JobListing:
        """Overwrite `id` so callers cannot supply a competing key."""

        self.id = compute_listing_id(self.company, self.title)
        return self

    @field_validator("title", "company", "source")
    @classmethod
    def require_non_empty(cls, value: str) -> str:
        if not value:
            raise ValueError("must not be empty")
        return value

    @field_validator("published_at", mode="before")
    @classmethod
    def default_published_at(cls, value: datetime | str | None) -> datetime | str:
        if value is None:
            return datetime.now(timezone.utc)
        return value

    @field_validator("published_at")
    @classmethod
    def ensure_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
