"""Base scraper interface."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class RawJobPost:
    """Raw job post data from scraping."""
    source: str
    source_id: str
    raw_text: str
    posted_date: Optional[str] = None
    source_url: Optional[str] = None


class BaseScraper(ABC):
    """Abstract base class for job scrapers."""

    @abstractmethod
    def get_recent_posts(self, months_back: int = 1) -> list[RawJobPost]:
        """Fetch recent job posts."""
        pass

    @abstractmethod
    def get_source_name(self) -> str:
        """Return the source name."""
        pass
