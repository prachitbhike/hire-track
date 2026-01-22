"""Parser for extracting structured data from job posts."""

import html
import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ParsedPost:
    """Structured data extracted from a job post."""
    company_name: str = ""
    roles: list[str] = field(default_factory=list)
    location: Optional[str] = None
    is_remote: bool = False
    website: Optional[str] = None
    description: str = ""
    raw_text: str = ""


class PostParser:
    """Extract structured data from raw job posts."""

    # Common HN format: Company | Location | Role | Details
    PIPE_PATTERN = re.compile(r"^([^|<]+)\|")

    # URL patterns
    URL_PATTERN = re.compile(r'https?://[^\s<>"\']+', re.IGNORECASE)
    DOMAIN_PATTERN = re.compile(r'https?://(?:www\.)?([^/\s]+)', re.IGNORECASE)

    # Remote indicators
    REMOTE_PATTERNS = [
        re.compile(r"\bremote\b", re.IGNORECASE),
        re.compile(r"\bfully[\s-]?remote\b", re.IGNORECASE),
        re.compile(r"\bwork[\s-]?from[\s-]?home\b", re.IGNORECASE),
        re.compile(r"\bwfh\b", re.IGNORECASE),
        re.compile(r"\bdistributed\b", re.IGNORECASE),
    ]

    # Location patterns
    LOCATION_PATTERN = re.compile(
        r"\b((?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?),?\s*(?:CA|NY|TX|WA|MA|CO|IL|GA|FL|NC|PA|OH|AZ|NV|OR|VA|MD|MN|WI|TN|MO|IN|MI|SC|AL|LA|KY|OK|CT|UT|IA|AR|MS|KS|NM|NE|ID|WV|HI|NH|ME|MT|RI|DE|SD|ND|AK|VT|WY|DC))\b"
        r"|\b(San Francisco|New York|Los Angeles|Seattle|Austin|Boston|Chicago|Denver|Atlanta|Miami|Portland|Remote)\b",
        re.IGNORECASE
    )

    # Role title patterns
    ROLE_PATTERNS = {
        "engineering": [
            re.compile(r"\b(?:software|backend|frontend|full[\s-]?stack|mobile|ios|android|devops|sre|platform|infrastructure|data|ml|machine learning|ai)\s*engineer", re.IGNORECASE),
            re.compile(r"\b(?:developer|programmer|coder)\b", re.IGNORECASE),
            re.compile(r"\b(?:engineering manager|tech lead|cto|vp engineering)\b", re.IGNORECASE),
        ],
        "senior_engineering": [
            re.compile(r"\b(?:senior|sr\.?|staff|principal|lead|distinguished)\s+(?:software|backend|frontend|full[\s-]?stack)?\s*engineer", re.IGNORECASE),
            re.compile(r"\bstaff\s+engineer\b", re.IGNORECASE),
            re.compile(r"\bprincipal\s+engineer\b", re.IGNORECASE),
        ],
        "sales": [
            re.compile(r"\b(?:sales|account\s+executive|ae|sdr|bdr|business\s+development)\b", re.IGNORECASE),
            re.compile(r"\bsales\s+(?:manager|director|rep|representative)\b", re.IGNORECASE),
        ],
        "marketing": [
            re.compile(r"\bmarketing\b", re.IGNORECASE),
            re.compile(r"\b(?:growth|demand\s+gen|content|brand|product\s+marketing)\b", re.IGNORECASE),
            re.compile(r"\bcmo\b", re.IGNORECASE),
        ],
        "leadership": [
            re.compile(r"\b(?:vp|vice\s+president)\s+(?:of\s+)?", re.IGNORECASE),
            re.compile(r"\bhead\s+of\s+", re.IGNORECASE),
            re.compile(r"\bdirector\s+of\s+", re.IGNORECASE),
            re.compile(r"\bc[a-z]o\b", re.IGNORECASE),  # CTO, CEO, CFO, etc.
            re.compile(r"\bchief\s+", re.IGNORECASE),
        ],
        "customer_success": [
            re.compile(r"\bcustomer\s+success\b", re.IGNORECASE),
            re.compile(r"\bcustomer\s+support\b", re.IGNORECASE),
            re.compile(r"\baccount\s+manager\b", re.IGNORECASE),
        ],
        "recruiting": [
            re.compile(r"\brecruiter\b", re.IGNORECASE),
            re.compile(r"\btalent\s+(?:acquisition|manager)\b", re.IGNORECASE),
            re.compile(r"\bhr\b|\bhuman\s+resources\b", re.IGNORECASE),
            re.compile(r"\bpeople\s+ops\b", re.IGNORECASE),
        ],
        "product": [
            re.compile(r"\bproduct\s+manager\b", re.IGNORECASE),
            re.compile(r"\bpm\b", re.IGNORECASE),
            re.compile(r"\bproduct\s+designer\b", re.IGNORECASE),
        ],
        "design": [
            re.compile(r"\bdesigner\b", re.IGNORECASE),
            re.compile(r"\bux\b|\bui\b", re.IGNORECASE),
        ],
        "operations": [
            re.compile(r"\boperations\b", re.IGNORECASE),
            re.compile(r"\bops\b", re.IGNORECASE),
            re.compile(r"\boffice\s+manager\b", re.IGNORECASE),
        ],
        "finance": [
            re.compile(r"\bfinance\b", re.IGNORECASE),
            re.compile(r"\baccountant\b", re.IGNORECASE),
            re.compile(r"\bcfo\b", re.IGNORECASE),
        ],
    }

    def _clean_html(self, text: str) -> str:
        """Remove HTML tags and decode entities."""
        text = html.unescape(text)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _extract_company_name(self, text: str) -> str:
        """Extract company name from the post."""
        # Try pipe-delimited format first
        match = self.PIPE_PATTERN.match(text)
        if match:
            name = match.group(1).strip()
            # Clean up common suffixes
            name = re.sub(r"\s*\(.*?\)\s*$", "", name)
            name = re.sub(r"\s*-\s*.*$", "", name)
            if len(name) > 2 and len(name) < 100:
                return name

        # Try first line approach
        first_line = text.split("\n")[0].strip()
        first_line = re.sub(r"\s*\|.*$", "", first_line)
        first_line = re.sub(r"\s*\(.*?\)\s*$", "", first_line)
        first_line = re.sub(r"\s*-\s*.*$", "", first_line)

        if len(first_line) > 2 and len(first_line) < 100:
            return first_line

        # Try to find company name from URL
        urls = self.URL_PATTERN.findall(text)
        for url in urls:
            domain_match = self.DOMAIN_PATTERN.match(url)
            if domain_match:
                domain = domain_match.group(1)
                # Skip common job boards and services
                if not any(skip in domain.lower() for skip in
                          ["greenhouse", "lever", "workable", "linkedin", "indeed",
                           "ycombinator", "github", "google", "twitter"]):
                    # Extract company name from domain
                    name = domain.split(".")[0]
                    if len(name) > 2:
                        return name.title()

        return ""

    def _extract_website(self, text: str) -> Optional[str]:
        """Extract company website."""
        urls = self.URL_PATTERN.findall(text)
        for url in urls:
            # Prefer non-job-board URLs
            if not any(skip in url.lower() for skip in
                      ["greenhouse", "lever", "workable", "linkedin", "indeed"]):
                return url
        return urls[0] if urls else None

    def _extract_location(self, text: str) -> Optional[str]:
        """Extract location from the post."""
        match = self.LOCATION_PATTERN.search(text)
        if match:
            return match.group(1) or match.group(2)
        return None

    def _is_remote(self, text: str) -> bool:
        """Check if the job is remote-friendly."""
        return any(pattern.search(text) for pattern in self.REMOTE_PATTERNS)

    def _extract_roles(self, text: str) -> list[str]:
        """Extract role categories from the post."""
        roles = set()
        for category, patterns in self.ROLE_PATTERNS.items():
            for pattern in patterns:
                if pattern.search(text):
                    roles.add(category)
                    break
        return list(roles)

    def parse(self, raw_text: str) -> ParsedPost:
        """Parse a raw job post into structured data."""
        cleaned = self._clean_html(raw_text)

        return ParsedPost(
            company_name=self._extract_company_name(cleaned),
            roles=self._extract_roles(cleaned),
            location=self._extract_location(cleaned),
            is_remote=self._is_remote(cleaned),
            website=self._extract_website(cleaned),
            description=cleaned[:500],  # First 500 chars as summary
            raw_text=raw_text
        )

    def classify_role(self, title: str) -> list[str]:
        """Classify a single role title."""
        categories = []
        for category, patterns in self.ROLE_PATTERNS.items():
            for pattern in patterns:
                if pattern.search(title):
                    categories.append(category)
                    break
        return categories if categories else ["other"]
