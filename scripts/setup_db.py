#!/usr/bin/env python3
"""Initialize the Hire Track database."""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.storage import Database
from src.config import DB_PATH


def main():
    print(f"Initializing database at {DB_PATH}")

    db = Database()
    db.initialize()

    print("Database initialized successfully!")
    print("\nTables created:")
    print("  - companies")
    print("  - job_postings")
    print("  - signals")
    print("  - weekly_snapshots")
    print("  - candidate_scores")

    stats = db.get_stats()
    print(f"\nCurrent stats:")
    print(f"  - Companies: {stats['total_companies']}")
    print(f"  - Postings: {stats['total_postings']}")
    print(f"  - Signals: {stats['total_signals']}")

    db.close()


if __name__ == "__main__":
    main()
