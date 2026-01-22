"""Configuration management for Hire Track."""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Paths
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "hire_track.db"

# Email settings
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
EMAIL_RECIPIENTS = [e.strip() for e in os.getenv("EMAIL_RECIPIENTS", "").split(",") if e.strip()]

# Scraping settings
HN_API_RATE_LIMIT = float(os.getenv("HN_API_RATE_LIMIT", "1.0"))
SCRAPE_MONTHS_BACK = int(os.getenv("SCRAPE_MONTHS_BACK", "3"))
HN_API_BASE_URL = "https://hacker-news.firebaseio.com/v0"

# Dashboard
DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", "8501"))

# Signal weights
SIGNAL_WEIGHTS = {
    "first_sales": 10,
    "first_marketing": 10,
    "leadership_hire": 9,
    "senior_surge": 7,
    "first_non_tech": 6,
    "posting_growth": 6,
    "customer_success": 6,
    "recruiter_hire": 4,
}
