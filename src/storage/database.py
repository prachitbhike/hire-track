"""SQLite database layer for Hire Track."""

import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Optional
import json

from .models import Company, JobPosting, Signal, WeeklySnapshot, CandidateScore
from ..config import DB_PATH, DATA_DIR


class Database:
    """SQLite database manager."""

    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path or DB_PATH
        self._ensure_data_dir()
        self._connection: Optional[sqlite3.Connection] = None

    def _ensure_data_dir(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)

    @property
    def connection(self) -> sqlite3.Connection:
        if self._connection is None:
            self._connection = sqlite3.connect(self.db_path)
            self._connection.row_factory = sqlite3.Row
        return self._connection

    def close(self):
        if self._connection:
            self._connection.close()
            self._connection = None

    def initialize(self):
        """Create database tables."""
        cursor = self.connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS companies (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                normalized_name TEXT NOT NULL,
                website TEXT,
                first_seen_date DATE,
                last_seen_date DATE,
                source TEXT,
                UNIQUE(normalized_name)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS job_postings (
                id INTEGER PRIMARY KEY,
                company_id INTEGER REFERENCES companies(id),
                title TEXT NOT NULL,
                description TEXT,
                location TEXT,
                is_remote BOOLEAN,
                source_url TEXT,
                scraped_date DATE,
                raw_text TEXT,
                UNIQUE(company_id, title, scraped_date)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS signals (
                id INTEGER PRIMARY KEY,
                company_id INTEGER REFERENCES companies(id),
                signal_type TEXT NOT NULL,
                confidence REAL,
                detected_date DATE,
                details TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS weekly_snapshots (
                id INTEGER PRIMARY KEY,
                company_id INTEGER REFERENCES companies(id),
                week_start DATE,
                total_postings INTEGER,
                engineering_postings INTEGER,
                sales_postings INTEGER,
                marketing_postings INTEGER,
                leadership_postings INTEGER,
                UNIQUE(company_id, week_start)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS candidate_scores (
                id INTEGER PRIMARY KEY,
                company_id INTEGER REFERENCES companies(id),
                score_date DATE,
                total_score REAL,
                signal_breakdown TEXT,
                rank INTEGER,
                UNIQUE(company_id, score_date)
            )
        """)

        # Create indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_companies_normalized ON companies(normalized_name)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_postings_company ON job_postings(company_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_postings_date ON job_postings(scraped_date)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_signals_company ON signals(company_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_snapshots_company ON weekly_snapshots(company_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_scores_date ON candidate_scores(score_date)")

        self.connection.commit()

    # Company methods
    def upsert_company(self, company: Company) -> int:
        """Insert or update a company, return its ID."""
        cursor = self.connection.cursor()
        normalized = company.normalize() if not company.normalized_name else company.normalized_name
        today = date.today().isoformat()

        cursor.execute("""
            INSERT INTO companies (name, normalized_name, website, first_seen_date, last_seen_date, source)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(normalized_name) DO UPDATE SET
                last_seen_date = excluded.last_seen_date,
                website = COALESCE(excluded.website, companies.website)
            RETURNING id
        """, (company.name, normalized, company.website, today, today, company.source))

        result = cursor.fetchone()
        self.connection.commit()
        return result[0]

    def get_company_by_name(self, name: str) -> Optional[Company]:
        """Find company by normalized name."""
        normalized = name.lower().strip().replace(" ", "").replace("-", "").replace(".", "")
        cursor = self.connection.cursor()
        cursor.execute("SELECT * FROM companies WHERE normalized_name = ?", (normalized,))
        row = cursor.fetchone()
        if row:
            return Company(
                id=row["id"],
                name=row["name"],
                normalized_name=row["normalized_name"],
                website=row["website"],
                first_seen_date=datetime.fromisoformat(row["first_seen_date"]).date() if row["first_seen_date"] else None,
                last_seen_date=datetime.fromisoformat(row["last_seen_date"]).date() if row["last_seen_date"] else None,
                source=row["source"]
            )
        return None

    def get_company_by_id(self, company_id: int) -> Optional[Company]:
        """Get company by ID."""
        cursor = self.connection.cursor()
        cursor.execute("SELECT * FROM companies WHERE id = ?", (company_id,))
        row = cursor.fetchone()
        if row:
            return Company(
                id=row["id"],
                name=row["name"],
                normalized_name=row["normalized_name"],
                website=row["website"],
                first_seen_date=datetime.fromisoformat(row["first_seen_date"]).date() if row["first_seen_date"] else None,
                last_seen_date=datetime.fromisoformat(row["last_seen_date"]).date() if row["last_seen_date"] else None,
                source=row["source"]
            )
        return None

    def get_all_companies(self) -> list[Company]:
        """Get all companies."""
        cursor = self.connection.cursor()
        cursor.execute("SELECT * FROM companies ORDER BY last_seen_date DESC")
        companies = []
        for row in cursor.fetchall():
            companies.append(Company(
                id=row["id"],
                name=row["name"],
                normalized_name=row["normalized_name"],
                website=row["website"],
                first_seen_date=datetime.fromisoformat(row["first_seen_date"]).date() if row["first_seen_date"] else None,
                last_seen_date=datetime.fromisoformat(row["last_seen_date"]).date() if row["last_seen_date"] else None,
                source=row["source"]
            ))
        return companies

    # Job posting methods
    def insert_posting(self, posting: JobPosting) -> Optional[int]:
        """Insert a job posting, return ID or None if duplicate."""
        cursor = self.connection.cursor()
        try:
            cursor.execute("""
                INSERT INTO job_postings (company_id, title, description, location, is_remote, source_url, scraped_date, raw_text)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                RETURNING id
            """, (
                posting.company_id,
                posting.title,
                posting.description,
                posting.location,
                posting.is_remote,
                posting.source_url,
                posting.scraped_date.isoformat() if posting.scraped_date else date.today().isoformat(),
                posting.raw_text
            ))
            result = cursor.fetchone()
            self.connection.commit()
            return result[0] if result else None
        except sqlite3.IntegrityError:
            return None

    def get_postings_for_company(self, company_id: int, since: Optional[date] = None) -> list[JobPosting]:
        """Get job postings for a company."""
        cursor = self.connection.cursor()
        if since:
            cursor.execute("""
                SELECT * FROM job_postings
                WHERE company_id = ? AND scraped_date >= ?
                ORDER BY scraped_date DESC
            """, (company_id, since.isoformat()))
        else:
            cursor.execute("""
                SELECT * FROM job_postings
                WHERE company_id = ?
                ORDER BY scraped_date DESC
            """, (company_id,))

        postings = []
        for row in cursor.fetchall():
            postings.append(JobPosting(
                id=row["id"],
                company_id=row["company_id"],
                title=row["title"],
                description=row["description"],
                location=row["location"],
                is_remote=bool(row["is_remote"]),
                source_url=row["source_url"],
                scraped_date=datetime.fromisoformat(row["scraped_date"]).date() if row["scraped_date"] else None,
                raw_text=row["raw_text"]
            ))
        return postings

    def get_recent_postings(self, days: int = 30) -> list[tuple[JobPosting, Company]]:
        """Get recent postings with company info."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT jp.*, c.name as company_name, c.website as company_website
            FROM job_postings jp
            JOIN companies c ON jp.company_id = c.id
            WHERE jp.scraped_date >= date('now', ?)
            ORDER BY jp.scraped_date DESC
        """, (f"-{days} days",))

        results = []
        for row in cursor.fetchall():
            posting = JobPosting(
                id=row["id"],
                company_id=row["company_id"],
                title=row["title"],
                description=row["description"],
                location=row["location"],
                is_remote=bool(row["is_remote"]),
                source_url=row["source_url"],
                scraped_date=datetime.fromisoformat(row["scraped_date"]).date() if row["scraped_date"] else None,
                raw_text=row["raw_text"]
            )
            company = Company(
                id=row["company_id"],
                name=row["company_name"],
                website=row["company_website"]
            )
            results.append((posting, company))
        return results

    # Signal methods
    def insert_signal(self, signal: Signal) -> int:
        """Insert a signal."""
        cursor = self.connection.cursor()
        cursor.execute("""
            INSERT INTO signals (company_id, signal_type, confidence, detected_date, details)
            VALUES (?, ?, ?, ?, ?)
            RETURNING id
        """, (
            signal.company_id,
            signal.signal_type,
            signal.confidence,
            signal.detected_date.isoformat() if signal.detected_date else date.today().isoformat(),
            signal.details_json()
        ))
        result = cursor.fetchone()
        self.connection.commit()
        return result[0]

    def get_signals_for_company(self, company_id: int) -> list[Signal]:
        """Get signals for a company."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT * FROM signals WHERE company_id = ?
            ORDER BY detected_date DESC
        """, (company_id,))

        signals = []
        for row in cursor.fetchall():
            signals.append(Signal(
                id=row["id"],
                company_id=row["company_id"],
                signal_type=row["signal_type"],
                confidence=row["confidence"],
                detected_date=datetime.fromisoformat(row["detected_date"]).date() if row["detected_date"] else None,
                details=Signal.from_details_json(row["details"])
            ))
        return signals

    def get_recent_signals(self, days: int = 7) -> list[tuple[Signal, Company]]:
        """Get recent signals with company info."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT s.*, c.name as company_name, c.website as company_website
            FROM signals s
            JOIN companies c ON s.company_id = c.id
            WHERE s.detected_date >= date('now', ?)
            ORDER BY s.detected_date DESC, s.confidence DESC
        """, (f"-{days} days",))

        results = []
        for row in cursor.fetchall():
            signal = Signal(
                id=row["id"],
                company_id=row["company_id"],
                signal_type=row["signal_type"],
                confidence=row["confidence"],
                detected_date=datetime.fromisoformat(row["detected_date"]).date() if row["detected_date"] else None,
                details=Signal.from_details_json(row["details"])
            )
            company = Company(
                id=row["company_id"],
                name=row["company_name"],
                website=row["company_website"]
            )
            results.append((signal, company))
        return results

    def signal_exists(self, company_id: int, signal_type: str, within_days: int = 30) -> bool:
        """Check if a similar signal was already detected recently."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM signals
            WHERE company_id = ? AND signal_type = ? AND detected_date >= date('now', ?)
        """, (company_id, signal_type, f"-{within_days} days"))
        return cursor.fetchone()[0] > 0

    # Snapshot methods
    def upsert_snapshot(self, snapshot: WeeklySnapshot):
        """Insert or update a weekly snapshot."""
        cursor = self.connection.cursor()
        cursor.execute("""
            INSERT INTO weekly_snapshots (company_id, week_start, total_postings, engineering_postings,
                                         sales_postings, marketing_postings, leadership_postings)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(company_id, week_start) DO UPDATE SET
                total_postings = excluded.total_postings,
                engineering_postings = excluded.engineering_postings,
                sales_postings = excluded.sales_postings,
                marketing_postings = excluded.marketing_postings,
                leadership_postings = excluded.leadership_postings
        """, (
            snapshot.company_id,
            snapshot.week_start.isoformat() if snapshot.week_start else date.today().isoformat(),
            snapshot.total_postings,
            snapshot.engineering_postings,
            snapshot.sales_postings,
            snapshot.marketing_postings,
            snapshot.leadership_postings
        ))
        self.connection.commit()

    def get_snapshots_for_company(self, company_id: int, weeks: int = 12) -> list[WeeklySnapshot]:
        """Get weekly snapshots for a company."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT * FROM weekly_snapshots
            WHERE company_id = ? AND week_start >= date('now', ?)
            ORDER BY week_start ASC
        """, (company_id, f"-{weeks * 7} days"))

        snapshots = []
        for row in cursor.fetchall():
            snapshots.append(WeeklySnapshot(
                id=row["id"],
                company_id=row["company_id"],
                week_start=datetime.fromisoformat(row["week_start"]).date() if row["week_start"] else None,
                total_postings=row["total_postings"],
                engineering_postings=row["engineering_postings"],
                sales_postings=row["sales_postings"],
                marketing_postings=row["marketing_postings"],
                leadership_postings=row["leadership_postings"]
            ))
        return snapshots

    # Candidate score methods
    def upsert_candidate_score(self, score: CandidateScore):
        """Insert or update a candidate score."""
        cursor = self.connection.cursor()
        cursor.execute("""
            INSERT INTO candidate_scores (company_id, score_date, total_score, signal_breakdown, rank)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(company_id, score_date) DO UPDATE SET
                total_score = excluded.total_score,
                signal_breakdown = excluded.signal_breakdown,
                rank = excluded.rank
        """, (
            score.company_id,
            score.score_date.isoformat() if score.score_date else date.today().isoformat(),
            score.total_score,
            score.breakdown_json(),
            score.rank
        ))
        self.connection.commit()

    def get_top_candidates(self, score_date: Optional[date] = None, limit: int = 20) -> list[tuple[CandidateScore, Company]]:
        """Get top candidates by score."""
        cursor = self.connection.cursor()
        if score_date:
            cursor.execute("""
                SELECT cs.*, c.name as company_name, c.website as company_website,
                       c.first_seen_date, c.last_seen_date
                FROM candidate_scores cs
                JOIN companies c ON cs.company_id = c.id
                WHERE cs.score_date = ?
                ORDER BY cs.total_score DESC
                LIMIT ?
            """, (score_date.isoformat(), limit))
        else:
            cursor.execute("""
                SELECT cs.*, c.name as company_name, c.website as company_website,
                       c.first_seen_date, c.last_seen_date
                FROM candidate_scores cs
                JOIN companies c ON cs.company_id = c.id
                WHERE cs.score_date = (SELECT MAX(score_date) FROM candidate_scores)
                ORDER BY cs.total_score DESC
                LIMIT ?
            """, (limit,))

        results = []
        for row in cursor.fetchall():
            score = CandidateScore(
                id=row["id"],
                company_id=row["company_id"],
                score_date=datetime.fromisoformat(row["score_date"]).date() if row["score_date"] else None,
                total_score=row["total_score"],
                signal_breakdown=CandidateScore.from_breakdown_json(row["signal_breakdown"]),
                rank=row["rank"]
            )
            company = Company(
                id=row["company_id"],
                name=row["company_name"],
                website=row["company_website"],
                first_seen_date=datetime.fromisoformat(row["first_seen_date"]).date() if row["first_seen_date"] else None,
                last_seen_date=datetime.fromisoformat(row["last_seen_date"]).date() if row["last_seen_date"] else None
            )
            results.append((score, company))
        return results

    def get_score_history(self, company_id: int, weeks: int = 12) -> list[CandidateScore]:
        """Get score history for a company."""
        cursor = self.connection.cursor()
        cursor.execute("""
            SELECT * FROM candidate_scores
            WHERE company_id = ? AND score_date >= date('now', ?)
            ORDER BY score_date ASC
        """, (company_id, f"-{weeks * 7} days"))

        scores = []
        for row in cursor.fetchall():
            scores.append(CandidateScore(
                id=row["id"],
                company_id=row["company_id"],
                score_date=datetime.fromisoformat(row["score_date"]).date() if row["score_date"] else None,
                total_score=row["total_score"],
                signal_breakdown=CandidateScore.from_breakdown_json(row["signal_breakdown"]),
                rank=row["rank"]
            ))
        return scores

    # Statistics
    def get_stats(self) -> dict:
        """Get database statistics."""
        cursor = self.connection.cursor()
        stats = {}

        cursor.execute("SELECT COUNT(*) FROM companies")
        stats["total_companies"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM job_postings")
        stats["total_postings"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM signals")
        stats["total_signals"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM job_postings WHERE scraped_date >= date('now', '-7 days')")
        stats["postings_last_week"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM signals WHERE detected_date >= date('now', '-7 days')")
        stats["signals_last_week"] = cursor.fetchone()[0]

        return stats
