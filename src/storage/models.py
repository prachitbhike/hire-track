"""Data models for Hire Track."""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional
import json


@dataclass
class Company:
    """Represents a company being tracked."""
    id: Optional[int] = None
    name: str = ""
    normalized_name: str = ""
    website: Optional[str] = None
    first_seen_date: Optional[date] = None
    last_seen_date: Optional[date] = None
    source: str = "hn"

    def normalize(self) -> str:
        """Generate normalized name for matching."""
        return self.name.lower().strip().replace(" ", "").replace("-", "").replace(".", "")


@dataclass
class JobPosting:
    """Represents a job posting."""
    id: Optional[int] = None
    company_id: Optional[int] = None
    title: str = ""
    description: Optional[str] = None
    location: Optional[str] = None
    is_remote: bool = False
    source_url: Optional[str] = None
    scraped_date: Optional[date] = None
    raw_text: Optional[str] = None


@dataclass
class Signal:
    """Represents a detected Series A signal."""
    id: Optional[int] = None
    company_id: Optional[int] = None
    signal_type: str = ""
    confidence: float = 0.0
    detected_date: Optional[date] = None
    details: dict = field(default_factory=dict)

    def details_json(self) -> str:
        return json.dumps(self.details)

    @staticmethod
    def from_details_json(json_str: str) -> dict:
        return json.loads(json_str) if json_str else {}


@dataclass
class WeeklySnapshot:
    """Weekly snapshot for trend analysis."""
    id: Optional[int] = None
    company_id: Optional[int] = None
    week_start: Optional[date] = None
    total_postings: int = 0
    engineering_postings: int = 0
    sales_postings: int = 0
    marketing_postings: int = 0
    leadership_postings: int = 0


@dataclass
class CandidateScore:
    """Series A candidate score."""
    id: Optional[int] = None
    company_id: Optional[int] = None
    score_date: Optional[date] = None
    total_score: float = 0.0
    signal_breakdown: dict = field(default_factory=dict)
    rank: int = 0

    def breakdown_json(self) -> str:
        return json.dumps(self.signal_breakdown)

    @staticmethod
    def from_breakdown_json(json_str: str) -> dict:
        return json.loads(json_str) if json_str else {}
