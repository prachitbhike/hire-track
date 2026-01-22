"""Tests for the database layer."""

import pytest
from datetime import date, timedelta
from pathlib import Path
import tempfile

from src.storage import Database, Company, JobPosting, Signal, WeeklySnapshot, CandidateScore


@pytest.fixture
def temp_db():
    """Create a temporary database for testing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        db = Database(db_path)
        db.initialize()
        yield db
        db.close()


class TestDatabase:
    """Tests for Database class."""

    def test_initialize(self, temp_db):
        """Test database initialization."""
        stats = temp_db.get_stats()
        assert stats["total_companies"] == 0
        assert stats["total_postings"] == 0
        assert stats["total_signals"] == 0

    def test_upsert_company(self, temp_db):
        """Test company creation."""
        company = Company(
            name="Test Company",
            normalized_name="testcompany",
            website="https://test.com",
            source="hn"
        )

        company_id = temp_db.upsert_company(company)
        assert company_id > 0

        # Verify company was created
        retrieved = temp_db.get_company_by_id(company_id)
        assert retrieved is not None
        assert retrieved.name == "Test Company"
        assert retrieved.website == "https://test.com"

    def test_upsert_company_duplicate(self, temp_db):
        """Test that duplicate companies are updated, not duplicated."""
        company1 = Company(name="Test Company", normalized_name="testcompany", source="hn")
        id1 = temp_db.upsert_company(company1)

        company2 = Company(name="Test Company", normalized_name="testcompany", website="https://new.com", source="hn")
        id2 = temp_db.upsert_company(company2)

        assert id1 == id2

        # Should only have one company
        companies = temp_db.get_all_companies()
        assert len(companies) == 1

    def test_get_company_by_name(self, temp_db):
        """Test finding company by name."""
        company = Company(name="Unique Name", normalized_name="uniquename", source="hn")
        temp_db.upsert_company(company)

        retrieved = temp_db.get_company_by_name("unique name")  # Different case
        assert retrieved is not None
        assert retrieved.normalized_name == "uniquename"

    def test_insert_posting(self, temp_db):
        """Test job posting creation."""
        company = Company(name="Company", normalized_name="company", source="hn")
        company_id = temp_db.upsert_company(company)

        posting = JobPosting(
            company_id=company_id,
            title="Software Engineer",
            location="San Francisco",
            is_remote=True,
            scraped_date=date.today()
        )

        posting_id = temp_db.insert_posting(posting)
        assert posting_id is not None

        # Verify posting was created
        postings = temp_db.get_postings_for_company(company_id)
        assert len(postings) == 1
        assert postings[0].title == "Software Engineer"

    def test_insert_posting_duplicate(self, temp_db):
        """Test that duplicate postings are rejected."""
        company = Company(name="Company2", normalized_name="company2", source="hn")
        company_id = temp_db.upsert_company(company)

        posting = JobPosting(
            company_id=company_id,
            title="Engineer",
            scraped_date=date.today()
        )

        id1 = temp_db.insert_posting(posting)
        id2 = temp_db.insert_posting(posting)  # Duplicate

        assert id1 is not None
        assert id2 is None  # Should be rejected

    def test_get_postings_since_date(self, temp_db):
        """Test filtering postings by date."""
        company = Company(name="Company3", normalized_name="company3", source="hn")
        company_id = temp_db.upsert_company(company)

        # Add postings with different dates
        old_posting = JobPosting(
            company_id=company_id,
            title="Old Role",
            scraped_date=date.today() - timedelta(days=60)
        )
        new_posting = JobPosting(
            company_id=company_id,
            title="New Role",
            scraped_date=date.today()
        )

        temp_db.insert_posting(old_posting)
        temp_db.insert_posting(new_posting)

        # Get postings from last 30 days
        recent = temp_db.get_postings_for_company(company_id, since=date.today() - timedelta(days=30))
        assert len(recent) == 1
        assert recent[0].title == "New Role"

    def test_insert_signal(self, temp_db):
        """Test signal creation."""
        company = Company(name="Company4", normalized_name="company4", source="hn")
        company_id = temp_db.upsert_company(company)

        signal = Signal(
            company_id=company_id,
            signal_type="first_sales",
            confidence=0.9,
            detected_date=date.today(),
            details={"roles": ["sales"]}
        )

        signal_id = temp_db.insert_signal(signal)
        assert signal_id > 0

        # Verify signal was created
        signals = temp_db.get_signals_for_company(company_id)
        assert len(signals) == 1
        assert signals[0].signal_type == "first_sales"
        assert signals[0].details == {"roles": ["sales"]}

    def test_signal_exists(self, temp_db):
        """Test checking for existing signals."""
        company = Company(name="Company5", normalized_name="company5", source="hn")
        company_id = temp_db.upsert_company(company)

        # No signal yet
        assert temp_db.signal_exists(company_id, "first_sales") is False

        # Add signal
        signal = Signal(
            company_id=company_id,
            signal_type="first_sales",
            confidence=0.9,
            detected_date=date.today()
        )
        temp_db.insert_signal(signal)

        # Now should exist
        assert temp_db.signal_exists(company_id, "first_sales") is True
        assert temp_db.signal_exists(company_id, "first_marketing") is False

    def test_upsert_snapshot(self, temp_db):
        """Test weekly snapshot creation/update."""
        company = Company(name="Company6", normalized_name="company6", source="hn")
        company_id = temp_db.upsert_company(company)

        snapshot = WeeklySnapshot(
            company_id=company_id,
            week_start=date.today(),
            total_postings=5,
            engineering_postings=3,
            sales_postings=1,
            marketing_postings=1,
            leadership_postings=0
        )

        temp_db.upsert_snapshot(snapshot)

        # Verify snapshot
        snapshots = temp_db.get_snapshots_for_company(company_id)
        assert len(snapshots) == 1
        assert snapshots[0].total_postings == 5

        # Update snapshot
        snapshot.total_postings = 10
        temp_db.upsert_snapshot(snapshot)

        # Should still be one snapshot
        snapshots = temp_db.get_snapshots_for_company(company_id)
        assert len(snapshots) == 1
        assert snapshots[0].total_postings == 10

    def test_candidate_scores(self, temp_db):
        """Test candidate score operations."""
        company = Company(name="Company7", normalized_name="company7", source="hn")
        company_id = temp_db.upsert_company(company)

        score = CandidateScore(
            company_id=company_id,
            score_date=date.today(),
            total_score=25.5,
            signal_breakdown={"first_sales": {"contribution": 10}, "leadership_hire": {"contribution": 15.5}},
            rank=1
        )

        temp_db.upsert_candidate_score(score)

        # Get top candidates
        top = temp_db.get_top_candidates(limit=10)
        assert len(top) == 1
        assert top[0][0].total_score == 25.5
        assert top[0][1].name == "Company7"

    def test_get_stats(self, temp_db):
        """Test statistics retrieval."""
        # Add some data
        company = Company(name="StatsCo", normalized_name="statsco", source="hn")
        company_id = temp_db.upsert_company(company)

        posting = JobPosting(company_id=company_id, title="Role", scraped_date=date.today())
        temp_db.insert_posting(posting)

        signal = Signal(company_id=company_id, signal_type="test", confidence=0.5, detected_date=date.today())
        temp_db.insert_signal(signal)

        stats = temp_db.get_stats()
        assert stats["total_companies"] == 1
        assert stats["total_postings"] == 1
        assert stats["total_signals"] == 1
        assert stats["postings_last_week"] == 1
        assert stats["signals_last_week"] == 1
