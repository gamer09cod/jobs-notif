"""Work With Indies scraper using the public careers RSS feed."""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from xml.etree.ElementTree import ParseError

from pydantic import ValidationError

from ..models import JobListing
from .base import BaseScraper

logger = logging.getLogger(__name__)

RSS_URL = "https://www.workwithindies.com/careers/rss.xml"

_TITLE_RE = re.compile(
    r"^(?P<company>.+?)\s+is hiring an?\s+(?P<title>.+?)\s+to work from\s+.+$",
    re.IGNORECASE,
)
_UNITY_RE = re.compile(r"\bunity\b", re.IGNORECASE)
_DEV_TITLE_RE = re.compile(
    r"\b(programmer|developer|engineer|gameplay|technical artist)\b",
    re.IGNORECASE,
)


def _parse_pub_date(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    return parsed


def _is_unity_dev_role(title: str, description: str) -> bool:
    """Keep Unity-related developer roles; drop art/marketing even if Unity is mentioned."""

    if not _UNITY_RE.search(f"{title}\n{description}"):
        return False
    return bool(_DEV_TITLE_RE.search(title) or "[Programming]" in description)


def parse_rss(xml_text: str, *, source: str) -> list[JobListing]:
    """Parse a Work With Indies RSS document into Unity `JobListing`s.

    Exposed for tests; skips malformed items instead of failing the feed.
    """

    try:
        root = ET.fromstring(xml_text)
    except ParseError as exc:
        raise ValueError("Work With Indies RSS is not valid XML") from exc

    listings: list[JobListing] = []
    skipped_unrelated = 0
    skipped_bad = 0

    for item in root.findall("./channel/item"):
        raw_title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        description = (item.findtext("description") or "").strip()
        match = _TITLE_RE.match(raw_title)
        if match is None or not link:
            skipped_bad += 1
            logger.warning("Skipped RSS item with unparseable title: %s", raw_title)
            continue

        company = match.group("company").strip()
        title = match.group("title").strip()
        if not _is_unity_dev_role(title, description):
            skipped_unrelated += 1
            continue

        try:
            listings.append(
                JobListing(
                    title=title,
                    company=company,
                    url=link,
                    published_at=_parse_pub_date(item.findtext("pubDate")),
                    source=source,
                )
            )
        except ValidationError:
            skipped_bad += 1
            logger.warning("Skipped RSS item that failed schema validation: %s", raw_title)

    logger.info(
        "Work With Indies RSS: kept %s Unity listings (skipped %s unrelated, %s bad)",
        len(listings),
        skipped_unrelated,
        skipped_bad,
    )
    return listings


class WorkWithIndiesScraper(BaseScraper):
    """Fetch indie Unity roles from the Work With Indies careers RSS feed."""

    @property
    def name(self) -> str:
        return "workwithindies"

    async def fetch_jobs(self) -> list[JobListing]:
        xml_text = await self.get_text(
            RSS_URL,
            accept="application/rss+xml, application/xml, text/xml;q=0.9",
        )
        return parse_rss(xml_text, source=self.name)
