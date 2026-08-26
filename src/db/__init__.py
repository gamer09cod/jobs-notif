"""SQLite persistence for job listings."""

from .database import JobListingRecord, session_scope, setup_database
from .repository import JobRepository

__all__ = [
    "JobListingRecord",
    "JobRepository",
    "session_scope",
    "setup_database",
]
