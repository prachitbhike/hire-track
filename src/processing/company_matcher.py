"""Company matching and deduplication."""

import re
from typing import Optional

from ..storage import Database, Company


class CompanyMatcher:
    """Match and deduplicate companies across posts."""

    # Common suffixes to strip for matching
    SUFFIXES = [
        r"\s*inc\.?$",
        r"\s*llc\.?$",
        r"\s*ltd\.?$",
        r"\s*corp\.?$",
        r"\s*co\.?$",
        r"\s*\(yc\s*[wsf]?\d*\)$",  # YC batch info
        r"\s*\(hiring\)$",
        r"\s*\(remote\)$",
    ]

    def __init__(self, db: Database):
        self.db = db
        self._cache: dict[str, int] = {}  # normalized_name -> company_id

    def normalize_name(self, name: str) -> str:
        """Normalize company name for matching."""
        name = name.lower().strip()

        # Remove common suffixes
        for suffix in self.SUFFIXES:
            name = re.sub(suffix, "", name, flags=re.IGNORECASE)

        # Remove special characters
        name = re.sub(r"[^a-z0-9]", "", name)

        return name

    def find_or_create(self, name: str, website: Optional[str] = None, source: str = "hn") -> int:
        """Find existing company or create new one, return company ID."""
        if not name:
            return -1

        normalized = self.normalize_name(name)
        if not normalized:
            return -1

        # Check cache first
        if normalized in self._cache:
            return self._cache[normalized]

        # Check database
        existing = self.db.get_company_by_name(normalized)
        if existing:
            self._cache[normalized] = existing.id
            return existing.id

        # Create new company
        company = Company(
            name=name,
            normalized_name=normalized,
            website=website,
            source=source
        )
        company_id = self.db.upsert_company(company)
        self._cache[normalized] = company_id
        return company_id

    def clear_cache(self):
        """Clear the company cache."""
        self._cache.clear()

    def get_similar_companies(self, name: str, threshold: float = 0.8) -> list[Company]:
        """Find companies with similar names (for manual review)."""
        normalized = self.normalize_name(name)
        companies = self.db.get_all_companies()

        similar = []
        for company in companies:
            similarity = self._calculate_similarity(normalized, company.normalized_name)
            if similarity >= threshold:
                similar.append(company)

        return similar

    def _calculate_similarity(self, s1: str, s2: str) -> float:
        """Calculate similarity between two strings using Jaccard index on character n-grams."""
        if not s1 or not s2:
            return 0.0

        n = 2  # bigrams
        ngrams1 = set(s1[i:i+n] for i in range(len(s1) - n + 1))
        ngrams2 = set(s2[i:i+n] for i in range(len(s2) - n + 1))

        if not ngrams1 or not ngrams2:
            return 1.0 if s1 == s2 else 0.0

        intersection = len(ngrams1 & ngrams2)
        union = len(ngrams1 | ngrams2)

        return intersection / union if union > 0 else 0.0
