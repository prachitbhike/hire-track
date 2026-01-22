#!/usr/bin/env python3
"""Main entry point for the Hire Track scraper."""

import argparse
import logging
import sys
from datetime import date
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scrapers import HNScraper, HNHiringScraper
from src.processing import PostParser, CompanyMatcher, SignalDetector
from src.storage import Database, JobPosting
from src.config import SCRAPE_MONTHS_BACK


def setup_logging(verbose: bool = False):
    """Configure logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )


def run_scraper(dry_run: bool = False, months: int = SCRAPE_MONTHS_BACK, source: str = "all"):
    """Run the scraping pipeline."""
    logger = logging.getLogger(__name__)

    # Initialize database
    db = Database()
    db.initialize()

    # Initialize components
    parser = PostParser()
    matcher = CompanyMatcher(db)

    scrapers = []
    if source in ("all", "hn"):
        scrapers.append(HNScraper())
    if source in ("all", "hnhiring"):
        scrapers.append(HNHiringScraper())

    total_posts = 0
    total_companies = 0
    total_new_postings = 0

    for scraper in scrapers:
        logger.info(f"Starting {scraper.get_source_name()} scraper")

        try:
            posts = scraper.get_recent_posts(months_back=months)
            logger.info(f"Fetched {len(posts)} posts from {scraper.get_source_name()}")
            total_posts += len(posts)

            if dry_run:
                # Just show sample data
                for post in posts[:5]:
                    parsed = parser.parse(post.raw_text)
                    logger.info(f"Sample: {parsed.company_name} | Roles: {parsed.roles}")
                continue

            # Process posts
            for post in posts:
                parsed = parser.parse(post.raw_text)

                if not parsed.company_name:
                    continue

                # Find or create company
                company_id = matcher.find_or_create(
                    parsed.company_name,
                    website=parsed.website,
                    source=scraper.get_source_name()
                )

                if company_id < 0:
                    continue

                total_companies += 1

                # Create job posting for each detected role
                roles = parsed.roles or ["general"]
                for role in roles:
                    posting = JobPosting(
                        company_id=company_id,
                        title=role,
                        description=parsed.description,
                        location=parsed.location,
                        is_remote=parsed.is_remote,
                        source_url=post.source_url,
                        scraped_date=date.fromisoformat(post.posted_date) if post.posted_date else date.today(),
                        raw_text=post.raw_text
                    )

                    posting_id = db.insert_posting(posting)
                    if posting_id:
                        total_new_postings += 1

        except Exception as e:
            logger.error(f"Error with {scraper.get_source_name()}: {e}")
            continue

    if dry_run:
        logger.info("Dry run complete. No data was saved.")
        return

    logger.info(f"Scraping complete. Posts: {total_posts}, Companies: {total_companies}, New postings: {total_new_postings}")

    # Run signal detection
    logger.info("Running signal detection...")
    signal_detector = SignalDetector(db)
    signal_detector.process_all_companies()

    # Final stats
    stats = db.get_stats()
    logger.info(f"Final stats - Companies: {stats['total_companies']}, "
               f"Postings: {stats['total_postings']}, Signals: {stats['total_signals']}")

    db.close()


def main():
    parser = argparse.ArgumentParser(description="Hire Track Scraper")
    parser.add_argument("--dry-run", action="store_true",
                       help="Fetch data but don't save to database")
    parser.add_argument("--months", type=int, default=SCRAPE_MONTHS_BACK,
                       help=f"Number of months to look back (default: {SCRAPE_MONTHS_BACK})")
    parser.add_argument("--source", choices=["all", "hn", "hnhiring"], default="all",
                       help="Data source to scrape (default: all)")
    parser.add_argument("-v", "--verbose", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    setup_logging(args.verbose)
    run_scraper(dry_run=args.dry_run, months=args.months, source=args.source)


if __name__ == "__main__":
    main()
