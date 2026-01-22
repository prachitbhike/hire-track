#!/usr/bin/env python3
"""Send the weekly email digest."""

import argparse
import logging
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.notifications import EmailDigest, send_weekly_digest
from src.storage import Database


def setup_logging(verbose: bool = False):
    """Configure logging."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )


def main():
    parser = argparse.ArgumentParser(description="Send Hire Track Weekly Digest")
    parser.add_argument("--preview", action="store_true",
                       help="Generate and display HTML without sending")
    parser.add_argument("--to", type=str,
                       help="Override recipient email address")
    parser.add_argument("-v", "--verbose", action="store_true",
                       help="Enable verbose logging")

    args = parser.parse_args()

    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)

    db = Database()
    db.initialize()
    digest = EmailDigest(db)

    if args.preview:
        html = digest.generate_html()
        print(html)
        print("\n--- Preview mode: Email not sent ---")
        return

    recipients = [args.to] if args.to else None
    success = digest.send(recipients)

    if success:
        logger.info("Digest sent successfully!")
    else:
        logger.error("Failed to send digest. Check configuration.")
        sys.exit(1)


if __name__ == "__main__":
    main()
