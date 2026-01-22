"""Signal detection for Series A transition indicators."""

import logging
from datetime import date, timedelta
from typing import Optional

from ..storage import Database, Signal, WeeklySnapshot, CandidateScore
from ..config import SIGNAL_WEIGHTS

logger = logging.getLogger(__name__)


class SignalDetector:
    """Detect Series A transition signals from hiring patterns."""

    # Role categories for signal detection
    SALES_ROLES = {"sales"}
    MARKETING_ROLES = {"marketing"}
    LEADERSHIP_ROLES = {"leadership"}
    SENIOR_ROLES = {"senior_engineering"}
    CUSTOMER_SUCCESS_ROLES = {"customer_success"}
    RECRUITING_ROLES = {"recruiting"}
    NON_TECH_ROLES = {"sales", "marketing", "customer_success", "recruiting", "operations", "finance"}
    TECH_ROLES = {"engineering", "senior_engineering", "product", "design"}

    def __init__(self, db: Database):
        self.db = db

    def detect_signals_for_company(self, company_id: int) -> list[Signal]:
        """Detect all signals for a company based on historical data."""
        signals = []

        # Get company's posting history
        postings = self.db.get_postings_for_company(company_id)
        if not postings:
            return signals

        # Build role history by date
        role_history = self._build_role_history(postings)

        # Detect various signals
        signals.extend(self._detect_first_role_signals(company_id, role_history))
        signals.extend(self._detect_senior_surge(company_id, role_history))
        signals.extend(self._detect_posting_growth(company_id))

        return signals

    def _build_role_history(self, postings) -> dict[date, set[str]]:
        """Build a map of dates to role categories."""
        history = {}
        from .parser import PostParser
        parser = PostParser()

        for posting in postings:
            d = posting.scraped_date or date.today()
            if d not in history:
                history[d] = set()

            # Classify the posting's roles
            roles = parser.classify_role(posting.title)
            history[d].update(roles)

        return history

    def _get_historical_roles(self, role_history: dict[date, set[str]], before_date: date) -> set[str]:
        """Get all roles seen before a given date."""
        roles = set()
        for d, day_roles in role_history.items():
            if d < before_date:
                roles.update(day_roles)
        return roles

    def _detect_first_role_signals(self, company_id: int, role_history: dict[date, set[str]]) -> list[Signal]:
        """Detect first-time role category signals."""
        signals = []

        # Sort dates
        sorted_dates = sorted(role_history.keys())
        if not sorted_dates:
            return signals

        for current_date in sorted_dates:
            historical_roles = self._get_historical_roles(role_history, current_date)
            current_roles = role_history[current_date]

            # Check for first sales hire
            if (self.SALES_ROLES & current_roles) and not (self.SALES_ROLES & historical_roles):
                if not self.db.signal_exists(company_id, "first_sales"):
                    signals.append(Signal(
                        company_id=company_id,
                        signal_type="first_sales",
                        confidence=0.9,
                        detected_date=current_date,
                        details={"roles": list(self.SALES_ROLES & current_roles)}
                    ))

            # Check for first marketing hire
            if (self.MARKETING_ROLES & current_roles) and not (self.MARKETING_ROLES & historical_roles):
                if not self.db.signal_exists(company_id, "first_marketing"):
                    signals.append(Signal(
                        company_id=company_id,
                        signal_type="first_marketing",
                        confidence=0.9,
                        detected_date=current_date,
                        details={"roles": list(self.MARKETING_ROLES & current_roles)}
                    ))

            # Check for first leadership hire
            if (self.LEADERSHIP_ROLES & current_roles) and not (self.LEADERSHIP_ROLES & historical_roles):
                if not self.db.signal_exists(company_id, "leadership_hire"):
                    signals.append(Signal(
                        company_id=company_id,
                        signal_type="leadership_hire",
                        confidence=0.85,
                        detected_date=current_date,
                        details={"roles": list(self.LEADERSHIP_ROLES & current_roles)}
                    ))

            # Check for first customer success hire
            if (self.CUSTOMER_SUCCESS_ROLES & current_roles) and not (self.CUSTOMER_SUCCESS_ROLES & historical_roles):
                if not self.db.signal_exists(company_id, "customer_success"):
                    signals.append(Signal(
                        company_id=company_id,
                        signal_type="customer_success",
                        confidence=0.7,
                        detected_date=current_date,
                        details={"roles": list(self.CUSTOMER_SUCCESS_ROLES & current_roles)}
                    ))

            # Check for first recruiter hire
            if (self.RECRUITING_ROLES & current_roles) and not (self.RECRUITING_ROLES & historical_roles):
                if not self.db.signal_exists(company_id, "recruiter_hire"):
                    signals.append(Signal(
                        company_id=company_id,
                        signal_type="recruiter_hire",
                        confidence=0.6,
                        detected_date=current_date,
                        details={"roles": list(self.RECRUITING_ROLES & current_roles)}
                    ))

            # Check for first non-tech hire (company diversifying)
            if (self.NON_TECH_ROLES & current_roles) and not (self.NON_TECH_ROLES & historical_roles):
                # Only if they had tech roles before
                if self.TECH_ROLES & historical_roles:
                    if not self.db.signal_exists(company_id, "first_non_tech"):
                        signals.append(Signal(
                            company_id=company_id,
                            signal_type="first_non_tech",
                            confidence=0.75,
                            detected_date=current_date,
                            details={"roles": list(self.NON_TECH_ROLES & current_roles)}
                        ))

        return signals

    def _detect_senior_surge(self, company_id: int, role_history: dict[date, set[str]]) -> list[Signal]:
        """Detect surge in senior engineering hires."""
        signals = []

        # Count senior roles in 30-day windows
        sorted_dates = sorted(role_history.keys())
        if len(sorted_dates) < 2:
            return signals

        # Look for windows with 3+ senior hires
        window_days = 30
        for i, start_date in enumerate(sorted_dates):
            end_date = start_date + timedelta(days=window_days)
            senior_count = 0

            for d in sorted_dates[i:]:
                if d > end_date:
                    break
                if self.SENIOR_ROLES & role_history[d]:
                    senior_count += 1

            if senior_count >= 3:
                if not self.db.signal_exists(company_id, "senior_surge"):
                    signals.append(Signal(
                        company_id=company_id,
                        signal_type="senior_surge",
                        confidence=0.8,
                        detected_date=start_date,
                        details={"count": senior_count, "window_days": window_days}
                    ))
                break  # Only report first occurrence

        return signals

    def _detect_posting_growth(self, company_id: int) -> list[Signal]:
        """Detect significant growth in job postings."""
        signals = []

        snapshots = self.db.get_snapshots_for_company(company_id, weeks=8)
        if len(snapshots) < 2:
            return signals

        # Compare recent weeks to older weeks
        recent = snapshots[-1] if snapshots else None
        older = snapshots[0] if len(snapshots) > 1 else None

        if recent and older and older.total_postings > 0:
            growth_ratio = recent.total_postings / older.total_postings
            if growth_ratio >= 2.0:  # 2x or more growth
                if not self.db.signal_exists(company_id, "posting_growth"):
                    signals.append(Signal(
                        company_id=company_id,
                        signal_type="posting_growth",
                        confidence=0.7,
                        detected_date=date.today(),
                        details={
                            "growth_ratio": round(growth_ratio, 2),
                            "old_count": older.total_postings,
                            "new_count": recent.total_postings
                        }
                    ))

        return signals

    def generate_weekly_snapshot(self, company_id: int, week_start: date) -> WeeklySnapshot:
        """Generate a weekly snapshot for a company."""
        # Get postings for the week
        week_end = week_start + timedelta(days=7)
        postings = self.db.get_postings_for_company(company_id, since=week_start)
        postings = [p for p in postings if p.scraped_date and p.scraped_date < week_end]

        from .parser import PostParser
        parser = PostParser()

        snapshot = WeeklySnapshot(
            company_id=company_id,
            week_start=week_start,
            total_postings=0,
            engineering_postings=0,
            sales_postings=0,
            marketing_postings=0,
            leadership_postings=0
        )

        for posting in postings:
            snapshot.total_postings += 1
            roles = parser.classify_role(posting.title)

            if "engineering" in roles or "senior_engineering" in roles:
                snapshot.engineering_postings += 1
            if "sales" in roles:
                snapshot.sales_postings += 1
            if "marketing" in roles:
                snapshot.marketing_postings += 1
            if "leadership" in roles:
                snapshot.leadership_postings += 1

        return snapshot

    def calculate_candidate_score(self, company_id: int) -> CandidateScore:
        """Calculate Series A candidate score for a company."""
        signals = self.db.get_signals_for_company(company_id)

        score = 0.0
        breakdown = {}

        for signal in signals:
            weight = SIGNAL_WEIGHTS.get(signal.signal_type, 1)
            signal_score = weight * signal.confidence
            score += signal_score
            breakdown[signal.signal_type] = {
                "weight": weight,
                "confidence": signal.confidence,
                "contribution": signal_score
            }

        return CandidateScore(
            company_id=company_id,
            score_date=date.today(),
            total_score=round(score, 2),
            signal_breakdown=breakdown
        )

    def process_all_companies(self):
        """Run signal detection and scoring for all companies."""
        companies = self.db.get_all_companies()
        logger.info(f"Processing signals for {len(companies)} companies")

        for company in companies:
            # Detect new signals
            signals = self.detect_signals_for_company(company.id)
            for signal in signals:
                self.db.insert_signal(signal)
                logger.info(f"New signal: {company.name} - {signal.signal_type}")

            # Generate weekly snapshot
            today = date.today()
            week_start = today - timedelta(days=today.weekday())  # Monday of current week
            snapshot = self.generate_weekly_snapshot(company.id, week_start)
            self.db.upsert_snapshot(snapshot)

            # Calculate and save score
            score = self.calculate_candidate_score(company.id)
            self.db.upsert_candidate_score(score)

        # Update rankings
        self._update_rankings()

    def _update_rankings(self):
        """Update rank field for all candidate scores."""
        candidates = self.db.get_top_candidates(limit=1000)
        for rank, (score, company) in enumerate(candidates, 1):
            score.rank = rank
            self.db.upsert_candidate_score(score)
