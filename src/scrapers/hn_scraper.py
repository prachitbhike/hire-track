"""Hacker News 'Who's Hiring' scraper."""

import logging
import re
import time
from datetime import datetime
from typing import Optional

import requests

from .base import BaseScraper, RawJobPost
from ..config import HN_API_BASE_URL, HN_API_RATE_LIMIT

logger = logging.getLogger(__name__)


class HNScraper(BaseScraper):
    """Scraper for HN 'Who's Hiring' threads."""

    WHOISHIRING_USER = "whoishiring"
    HIRING_PATTERN = re.compile(r"who.?s\s+hiring", re.IGNORECASE)

    def __init__(self, rate_limit: float = HN_API_RATE_LIMIT):
        self.rate_limit = rate_limit
        self.session = requests.Session()
        self._last_request_time = 0

    def _rate_limited_get(self, url: str) -> dict:
        """Make a rate-limited GET request."""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)

        response = self.session.get(url, timeout=30)
        self._last_request_time = time.time()
        response.raise_for_status()
        return response.json()

    def get_source_name(self) -> str:
        return "hn"

    def _get_user_submissions(self, username: str) -> list[int]:
        """Get submission IDs for a user."""
        url = f"{HN_API_BASE_URL}/user/{username}.json"
        data = self._rate_limited_get(url)
        if data and "submitted" in data:
            return data["submitted"]
        return []

    def _get_item(self, item_id: int) -> Optional[dict]:
        """Get an item by ID."""
        url = f"{HN_API_BASE_URL}/item/{item_id}.json"
        try:
            return self._rate_limited_get(url)
        except Exception as e:
            logger.warning(f"Failed to fetch item {item_id}: {e}")
            return None

    def _is_hiring_thread(self, item: dict) -> bool:
        """Check if item is a 'Who's Hiring' thread."""
        if item.get("type") != "story":
            return False
        title = item.get("title", "")
        return bool(self.HIRING_PATTERN.search(title)) and "freelancer" not in title.lower()

    def _get_thread_month(self, item: dict) -> Optional[datetime]:
        """Extract month from thread title or timestamp."""
        title = item.get("title", "")
        # Try to parse month from title like "Ask HN: Who is hiring? (January 2024)"
        month_pattern = re.compile(
            r"\((\w+)\s+(\d{4})\)",
            re.IGNORECASE
        )
        match = month_pattern.search(title)
        if match:
            month_name, year = match.groups()
            try:
                return datetime.strptime(f"{month_name} {year}", "%B %Y")
            except ValueError:
                pass

        # Fallback to item timestamp
        if "time" in item:
            return datetime.fromtimestamp(item["time"])
        return None

    def get_hiring_threads(self, months_back: int = 3) -> list[dict]:
        """Get recent 'Who's Hiring' threads."""
        logger.info(f"Fetching hiring threads from past {months_back} months")
        submissions = self._get_user_submissions(self.WHOISHIRING_USER)

        threads = []
        cutoff = datetime.now().replace(day=1)
        for _ in range(months_back):
            cutoff = cutoff.replace(month=cutoff.month - 1 if cutoff.month > 1 else 12,
                                   year=cutoff.year if cutoff.month > 1 else cutoff.year - 1)

        for item_id in submissions[:50]:  # Check recent submissions
            item = self._get_item(item_id)
            if not item:
                continue

            if not self._is_hiring_thread(item):
                continue

            thread_date = self._get_thread_month(item)
            if thread_date and thread_date >= cutoff:
                threads.append(item)
                logger.info(f"Found hiring thread: {item.get('title')}")

            if len(threads) >= months_back:
                break

        return threads

    def get_thread_comments(self, thread_id: int) -> list[dict]:
        """Get all top-level comments (job posts) from a thread."""
        thread = self._get_item(thread_id)
        if not thread or "kids" not in thread:
            return []

        comments = []
        comment_ids = thread["kids"]
        logger.info(f"Fetching {len(comment_ids)} comments from thread {thread_id}")

        for i, comment_id in enumerate(comment_ids):
            if i > 0 and i % 50 == 0:
                logger.info(f"Progress: {i}/{len(comment_ids)} comments")

            comment = self._get_item(comment_id)
            if comment and comment.get("type") == "comment" and not comment.get("deleted"):
                comments.append(comment)

        return comments

    def get_recent_posts(self, months_back: int = 1) -> list[RawJobPost]:
        """Get recent job posts from HN 'Who's Hiring' threads."""
        posts = []
        threads = self.get_hiring_threads(months_back)

        for thread in threads:
            thread_id = thread["id"]
            thread_date = self._get_thread_month(thread)
            date_str = thread_date.strftime("%Y-%m-%d") if thread_date else None

            comments = self.get_thread_comments(thread_id)
            logger.info(f"Processing {len(comments)} posts from {thread.get('title')}")

            for comment in comments:
                text = comment.get("text", "")
                if not text:
                    continue

                posts.append(RawJobPost(
                    source="hn",
                    source_id=str(comment["id"]),
                    raw_text=text,
                    posted_date=date_str,
                    source_url=f"https://news.ycombinator.com/item?id={comment['id']}"
                ))

        logger.info(f"Total posts scraped: {len(posts)}")
        return posts
