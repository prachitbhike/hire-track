"""Tests for signal detection."""

import pytest
from datetime import date, timedelta
from pathlib import Path
import tempfile

from src.storage import Database, Company, JobPosting
from src.processing.signal_detector import SignalDetector


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = Database(db_path)
        db.initialize()
        yield db
        db.close()


@pytest.fixture
def detector(temp_db):
    return SignalDetector(temp_db)


class TestSignalDetector:
    """Tests for SignalDetector."""

    def test_first_sales_signal(self, temp_db, detector):
        """Test detection of first sales hire signal."""
        # Create a company
        company = Company(name="TestCo", normalized_name="testco", source="hn")
        company_id = temp_db.upsert_company(company)

        # Add engineering posting first
        eng_posting = JobPosting(
            company_id=company_id,
            title="engineering",
            scraped_date=date.today() - timedelta(days=30)
        )
        temp_db.insert_posting(eng_posting)

        # Add sales posting
        sales_posting = JobPosting(
            company_id=company_id,
            title="sales",
            scraped_date=date.today()
        )
        temp_db.insert_posting(sales_posting)

        # Detect signals
        signals = detector.detect_signals_for_company(company_id)

        # Should detect first sales hire
        signal_types = [s.signal_type for s in signals]
        assert "first_sales" in signal_types or "first_non_tech" in signal_types

    def test_first_marketing_signal(self, temp_db, detector):
        """Test detection of first marketing hire signal."""
        company = Company(name="TestCo2", normalized_name="testco2", source="hn")
        company_id = temp_db.upsert_company(company)

        # Add engineering posting first
        eng_posting = JobPosting(
            company_id=company_id,
            title="engineering",
            scraped_date=date.today() - timedelta(days=30)
        )
        temp_db.insert_posting(eng_posting)

        # Add marketing posting
        marketing_posting = JobPosting(
            company_id=company_id,
            title="marketing",
            scraped_date=date.today()
        )
        temp_db.insert_posting(marketing_posting)

        signals = detector.detect_signals_for_company(company_id)
        signal_types = [s.signal_type for s in signals]
        assert "first_marketing" in signal_types or "first_non_tech" in signal_types

    def test_leadership_hire_signal(self, temp_db, detector):
        """Test detection of leadership hire signal."""
        company = Company(name="TestCo3", normalized_name="testco3", source="hn")
        company_id = temp_db.upsert_company(company)

        # Add leadership posting with a title that matches leadership patterns
        leadership_posting = JobPosting(
            company_id=company_id,
            title="VP of Engineering",  # Use actual leadership title
            scraped_date=date.today()
        )
        temp_db.insert_posting(leadership_posting)

        signals = detector.detect_signals_for_company(company_id)
        signal_types = [s.signal_type for s in signals]
        assert "leadership_hire" in signal_types

    def test_no_duplicate_signals(self, temp_db, detector):
        """Test that duplicate signals are not created."""
        company = Company(name="TestCo4", normalized_name="testco4", source="hn")
        company_id = temp_db.upsert_company(company)

        # Add sales posting
        sales_posting = JobPosting(
            company_id=company_id,
            title="sales",
            scraped_date=date.today()
        )
        temp_db.insert_posting(sales_posting)

        # Detect signals twice
        signals1 = detector.detect_signals_for_company(company_id)
        for s in signals1:
            temp_db.insert_signal(s)

        signals2 = detector.detect_signals_for_company(company_id)

        # Second run should not produce duplicate first_sales signal
        first_sales_signals = [s for s in signals2 if s.signal_type == "first_sales"]
        assert len(first_sales_signals) == 0

    def test_weekly_snapshot_generation(self, temp_db, detector):
        """Test weekly snapshot generation."""
        company = Company(name="TestCo5", normalized_name="testco5", source="hn")
        company_id = temp_db.upsert_company(company)

        today = date.today()
        week_start = today - timedelta(days=today.weekday())

        # Add various postings with titles that match the parser patterns
        postings = [
            JobPosting(company_id=company_id, title="Software Engineer", scraped_date=week_start),
            JobPosting(company_id=company_id, title="Backend Developer", scraped_date=week_start + timedelta(days=1)),
            JobPosting(company_id=company_id, title="Account Executive", scraped_date=week_start + timedelta(days=2)),
        ]
        for p in postings:
            temp_db.insert_posting(p)

        snapshot = detector.generate_weekly_snapshot(company_id, week_start)

        assert snapshot.total_postings == 3
        assert snapshot.engineering_postings == 2
        assert snapshot.sales_postings == 1

    def test_candidate_score_calculation(self, temp_db, detector):
        """Test candidate score calculation."""
        company = Company(name="TestCo6", normalized_name="testco6", source="hn")
        company_id = temp_db.upsert_company(company)

        # Add postings to trigger signals
        postings = [
            JobPosting(company_id=company_id, title="engineering", scraped_date=date.today() - timedelta(days=30)),
            JobPosting(company_id=company_id, title="sales", scraped_date=date.today()),
            JobPosting(company_id=company_id, title="marketing", scraped_date=date.today()),
        ]
        for p in postings:
            temp_db.insert_posting(p)

        # Detect and save signals
        signals = detector.detect_signals_for_company(company_id)
        for s in signals:
            temp_db.insert_signal(s)

        # Calculate score
        score = detector.calculate_candidate_score(company_id)

        assert score.total_score > 0
        assert len(score.signal_breakdown) > 0

    def test_empty_company(self, temp_db, detector):
        """Test handling of company with no postings."""
        company = Company(name="EmptyCo", normalized_name="emptyco", source="hn")
        company_id = temp_db.upsert_company(company)

        signals = detector.detect_signals_for_company(company_id)
        assert len(signals) == 0

        score = detector.calculate_candidate_score(company_id)
        assert score.total_score == 0
