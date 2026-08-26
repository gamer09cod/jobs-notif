"""Render and send a single batched job digest via Resend."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path

import resend
from jinja2 import Environment, FileSystemLoader, select_autoescape

from ..config import Settings
from ..models import JobListing

logger = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"


def digest_idempotency_key(jobs: Sequence[JobListing]) -> str:
    """Stable Resend idempotency key for this set of listing ids (max 256 chars)."""

    payload = ",".join(sorted(job.id for job in jobs))
    digest = sha256(payload.encode("utf-8")).hexdigest()
    return f"unity-jobs/{digest}"


def _plain_text_digest(jobs: Sequence[JobListing]) -> str:
    lines = [f"{len(jobs)} new Unity job" + ("" if len(jobs) == 1 else "s"), ""]
    for job in jobs:
        lines.extend(
            [
                job.title,
                f"{job.company} · {job.source}",
                str(job.url),
                "",
            ]
        )
    return "\n".join(lines).strip()


class EmailNotifier:
    """Compile the Jinja digest and deliver it through Resend (or skip on dry-run)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._env = Environment(
            loader=FileSystemLoader(_TEMPLATE_DIR),
            autoescape=select_autoescape(enabled_extensions=("html",)),
        )

    def render_digest(self, jobs: Sequence[JobListing]) -> str:
        template = self._env.get_template("email.html")
        return template.render(jobs=jobs, job_count=len(jobs))

    def send_job_digest(self, jobs: Sequence[JobListing]) -> None:
        """Send one HTML email for `jobs`. Raises if Resend is required and fails.

        Dry-run still renders the template so template errors surface, but does
        not call Resend and does not count as a successful notification.
        """

        if not jobs:
            raise ValueError("send_job_digest requires at least one job")

        html = self.render_digest(jobs)
        subject = (
            "1 new Unity job" if len(jobs) == 1 else f"{len(jobs)} new Unity jobs"
        )

        if self._settings.dry_run:
            logger.info(
                "DRY_RUN: skip Resend send to %s (%s jobs)",
                self._settings.target_email,
                len(jobs),
            )
            return

        api_key = self._settings.resend_api_key.strip()
        if not api_key:
            raise RuntimeError("RESEND_API_KEY is required when DRY_RUN is false")

        resend.api_key = api_key
        params: resend.Emails.SendParams = {
            "from": self._settings.from_email,
            "to": [self._settings.target_email],
            "subject": subject,
            "html": html,
            "text": _plain_text_digest(jobs),
        }
        options: resend.Emails.SendOptions = {
            "idempotency_key": digest_idempotency_key(jobs),
        }
        result = resend.Emails.send(params, options)
        email_id = result.get("id") if isinstance(result, dict) else None
        logger.info(
            "Sent digest to %s (%s jobs, resend id=%s)",
            self._settings.target_email,
            len(jobs),
            email_id,
        )
