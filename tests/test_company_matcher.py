"""Tests for company matching."""

import pytest
from pathlib import Path
import tempfile

from src.storage import Database
from src.processing.company_matcher import CompanyMatcher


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
def matcher(temp_db):
    return CompanyMatcher(temp_db)


class TestCompanyMatcher:
    """Tests for CompanyMatcher."""

    def test_normalize_name_basic(self, matcher):
        """Test basic name normalization."""
        # Note: "Corp" is stripped as a suffix
        assert matcher.normalize_name("Acme Corp") == "acme"
        assert matcher.normalize_name("  Acme Corp  ") == "acme"
        assert matcher.normalize_name("ACME CORP") == "acme"
        # Test name without suffix
        assert matcher.normalize_name("Acme") == "acme"
        assert matcher.normalize_name("AcmeXYZ") == "acmexyz"

    def test_normalize_name_with_suffixes(self, matcher):
        """Test normalization removes common suffixes."""
        assert matcher.normalize_name("Acme Inc.") == "acme"
        assert matcher.normalize_name("Acme LLC") == "acme"
        assert matcher.normalize_name("Acme Ltd") == "acme"
        assert matcher.normalize_name("Acme Corp.") == "acme"

    def test_normalize_name_with_yc_batch(self, matcher):
        """Test normalization removes YC batch info."""
        assert matcher.normalize_name("Startup (YC W24)") == "startup"
        assert matcher.normalize_name("Startup (YC S23)") == "startup"

    def test_normalize_name_special_chars(self, matcher):
        """Test normalization handles special characters."""
        # Note: "Corp" and "Co" are stripped as suffixes
        assert matcher.normalize_name("Acme-Corp") == "acme"
        assert matcher.normalize_name("Acme.io") == "acmeio"
        assert matcher.normalize_name("Acme & Co") == "acme"
        # Test without suffix stripping
        assert matcher.normalize_name("Acme-Tech") == "acmetech"

    def test_find_or_create_new(self, matcher, temp_db):
        """Test creating a new company."""
        company_id = matcher.find_or_create("New Company", website="https://new.com")

        assert company_id > 0

        # Verify in database
        company = temp_db.get_company_by_id(company_id)
        assert company is not None
        assert company.name == "New Company"
        assert company.website == "https://new.com"

    def test_find_or_create_existing(self, matcher, temp_db):
        """Test finding an existing company."""
        # Create first
        id1 = matcher.find_or_create("Existing Company")

        # Find again (different case/spacing)
        id2 = matcher.find_or_create("EXISTING  COMPANY")

        assert id1 == id2

    def test_find_or_create_cache(self, matcher):
        """Test that cache is used."""
        id1 = matcher.find_or_create("Cached Company")
        matcher.find_or_create("Cached Company")  # Should use cache

        assert "cachedcompany" in matcher._cache
        assert matcher._cache["cachedcompany"] == id1

    def test_find_or_create_empty_name(self, matcher):
        """Test handling of empty name."""
        company_id = matcher.find_or_create("")
        assert company_id == -1

        company_id = matcher.find_or_create("   ")
        assert company_id == -1

    def test_clear_cache(self, matcher):
        """Test cache clearing."""
        matcher.find_or_create("Company A")
        matcher.find_or_create("Company B")

        assert len(matcher._cache) == 2

        matcher.clear_cache()
        assert len(matcher._cache) == 0

    def test_calculate_similarity(self, matcher):
        """Test string similarity calculation."""
        # Identical strings
        assert matcher._calculate_similarity("acme", "acme") == 1.0

        # Similar strings
        similarity = matcher._calculate_similarity("acme", "acmecorp")
        assert 0 < similarity < 1

        # Very different strings
        similarity = matcher._calculate_similarity("abc", "xyz")
        assert similarity < 0.5

        # Empty strings
        assert matcher._calculate_similarity("", "") == 0.0
        assert matcher._calculate_similarity("acme", "") == 0.0

    def test_get_similar_companies(self, matcher, temp_db):
        """Test finding similar companies."""
        # Add some companies
        matcher.find_or_create("Acme Corp")
        matcher.find_or_create("Acme Inc")
        matcher.find_or_create("Totally Different")

        similar = matcher.get_similar_companies("Acme", threshold=0.5)

        # Should find Acme variants
        similar_names = [c.name for c in similar]
        assert any("Acme" in name for name in similar_names)

    def test_different_sources(self, matcher, temp_db):
        """Test companies from different sources."""
        id1 = matcher.find_or_create("Multi Source Co", source="hn")

        # Same company from different source should match
        id2 = matcher.find_or_create("Multi Source Co", source="hnhiring")

        assert id1 == id2

        # Verify source is from first creation
        company = temp_db.get_company_by_id(id1)
        assert company.source == "hn"
