"""hnhiring.com scraper (secondary source)."""

import logging
import re
from datetime import datetime
from typing import Optional

import requests
from bs4 import BeautifulSoup

from .base import BaseScraper, RawJobPost

logger = logging.getLogger(__name__)


class HNHiringScraper(BaseScraper):
    """Scraper for hnhiring.com (aggregates HN job posts)."""

    BASE_URL = "https://hnhiring.com"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "HireTrack/1.0 (Series A Candidate Tracker)"
        })

    def get_source_name(self) -> str:
        return "hnhiring"

    def _get_month_urls(self, months_back: int) -> list[tuple[str, datetime]]:
        """Generate URLs for recent months."""
        urls = []
        now = datetime.now()

        for i in range(months_back):
            month = now.month - i
            year = now.year
            while month <= 0:
                month += 12
                year -= 1

            # hnhiring.com format: /YYYY-MM
            date_obj = datetime(year, month, 1)
            url = f"{self.BASE_URL}/{year}-{month:02d}"
            urls.append((url, date_obj))

        return urls

    def _parse_page(self, url: str, month_date: datetime) -> list[RawJobPost]:
        """Parse a month's page."""
        posts = []

        try:
            response = self.session.get(url, timeout=30)
            if response.status_code == 404:
                logger.warning(f"Page not found: {url}")
                return posts
            response.raise_for_status()
        except Exception as e:
            logger.error(f"Failed to fetch {url}: {e}")
            return posts

        soup = BeautifulSoup(response.text, "html.parser")

        # Find job entries (structure may vary)
        job_entries = soup.find_all("div", class_=re.compile(r"job|posting|entry", re.I))
        if not job_entries:
            # Try alternative selectors
            job_entries = soup.find_all("article")
        if not job_entries:
            job_entries = soup.find_all("li", class_=re.compile(r"job|posting", re.I))

        date_str = month_date.strftime("%Y-%m-%d")

        for entry in job_entries:
            text = entry.get_text(separator=" ", strip=True)
            if len(text) < 50:  # Skip very short entries
                continue

            # Try to extract HN link
            hn_link = None
            for link in entry.find_all("a", href=True):
                if "news.ycombinator.com" in link["href"]:
                    hn_link = link["href"]
                    break

            # Extract source ID from HN link if available
            source_id = ""
            if hn_link:
                match = re.search(r"id=(\d+)", hn_link)
                if match:
                    source_id = match.group(1)
            else:
                source_id = f"hnhiring-{hash(text[:100]) % 100000}"

            posts.append(RawJobPost(
                source="hnhiring",
                source_id=source_id,
                raw_text=text,
                posted_date=date_str,
                source_url=hn_link or url
            ))

        return posts

    def get_recent_posts(self, months_back: int = 1) -> list[RawJobPost]:
        """Get recent job posts from hnhiring.com."""
        posts = []
        month_urls = self._get_month_urls(months_back)

        for url, month_date in month_urls:
            logger.info(f"Fetching {url}")
            month_posts = self._parse_page(url, month_date)
            posts.extend(month_posts)
            logger.info(f"Found {len(month_posts)} posts for {month_date.strftime('%B %Y')}")

        logger.info(f"Total posts from hnhiring.com: {len(posts)}")
        return posts
