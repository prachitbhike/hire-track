# Hire Track - Series A Candidate Tracker

A Python application that scrapes startup job boards weekly, detects signals indicating seed-to-Series-A transition, and surfaces promising candidates via a web dashboard and email digest.

## Features

- **Data Collection**: Scrapes Hacker News "Who's Hiring" threads and hnhiring.com
- **Signal Detection**: Identifies Series A transition indicators:
  - First sales/BD hire (high signal)
  - First marketing hire (high signal)
  - VP/Head of X leadership roles (high signal)
  - Senior engineer surge (medium signal)
  - First non-tech hire (medium signal)
  - Posting growth (medium signal)
  - Customer success hire (medium signal)
  - Recruiter/HR hire (low signal)
- **Scoring System**: Ranks companies based on detected signals
- **Web Dashboard**: Interactive Streamlit dashboard to explore data
- **Email Digest**: Weekly summary of top candidates and new signals

## Installation

```bash
# Clone the repository
cd hire-track

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file and configure
cp .env.example .env
# Edit .env with your settings
```

## Configuration

Edit `.env` with your settings:

```
# Email settings (for weekly digest)
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=app-specific-password
EMAIL_RECIPIENTS=you@example.com

# Scraping settings
HN_API_RATE_LIMIT=1.0  # seconds between requests
SCRAPE_MONTHS_BACK=3   # months of history to maintain

# Dashboard
DASHBOARD_PORT=8501
```

## Usage

### Initialize Database

```bash
python scripts/setup_db.py
```

### Run Scraper

```bash
# Full scrape
python scripts/run_scraper.py

# Dry run (fetch but don't save)
python scripts/run_scraper.py --dry-run

# Scrape specific source
python scripts/run_scraper.py --source hn

# Specify months to look back
python scripts/run_scraper.py --months 2

# Verbose logging
python scripts/run_scraper.py -v
```

### Start Dashboard

```bash
streamlit run dashboard/app.py
```

The dashboard will be available at `http://localhost:8501`

### Send Email Digest

```bash
# Send to configured recipients
python scripts/send_digest.py

# Preview without sending
python scripts/send_digest.py --preview

# Send to specific address
python scripts/send_digest.py --to test@example.com
```

### Run Tests

```bash
pytest tests/ -v
```

## Cron Setup

To run automatically, add to crontab (`crontab -e`):

```bash
# Run scraper every Sunday at 2am
0 2 * * 0 cd /path/to/hire-track && /path/to/venv/bin/python scripts/run_scraper.py

# Send email digest every Monday at 8am
0 8 * * 1 cd /path/to/hire-track && /path/to/venv/bin/python scripts/send_digest.py
```

## Project Structure

```
hire-track/
├── src/
│   ├── scrapers/          # Data collection
│   │   ├── base.py        # Abstract scraper interface
│   │   ├── hn_scraper.py  # HN API scraper
│   │   └── hnhiring_scraper.py
│   ├── processing/        # Data processing
│   │   ├── parser.py      # Extract company/roles from posts
│   │   ├── company_matcher.py  # Dedupe companies
│   │   └── signal_detector.py  # Identify Series A signals
│   ├── storage/           # Database layer
│   │   ├── database.py    # SQLite operations
│   │   └── models.py      # Data models
│   ├── notifications/     # Output layer
│   │   └── email_digest.py
│   └── config.py          # Configuration
├── dashboard/
│   └── app.py             # Streamlit dashboard
├── scripts/
│   ├── setup_db.py        # Initialize database
│   ├── run_scraper.py     # Main scraper entry point
│   └── send_digest.py     # Send email digest
├── data/
│   └── hire_track.db      # SQLite database
├── tests/
│   ├── test_parser.py
│   ├── test_signal_detector.py
│   ├── test_database.py
│   └── test_company_matcher.py
├── requirements.txt
├── .env.example
└── README.md
```

## Signal Weights

| Signal | Weight | Description |
|--------|--------|-------------|
| first_sales | 10 | First sales/BD hire - classic GTM signal |
| first_marketing | 10 | First marketing hire - GTM preparation |
| leadership_hire | 9 | VP/Head of X roles - growth stage |
| senior_surge | 7 | 3+ senior hires in 30 days |
| first_non_tech | 6 | Diversifying beyond engineering |
| posting_growth | 6 | 2x+ month-over-month increase |
| customer_success | 6 | Indicates real customers |
| recruiter_hire | 4 | Scaling hiring process |

## Dashboard Pages

1. **Overview**: Top candidates with scores, recent signals, key metrics
2. **Company Details**: Deep dive into individual companies
3. **Signals**: All detected signals, filterable by type and date
4. **Trends**: Score changes over time, signal distribution
5. **Data Explorer**: Browse raw job postings

## Future Enhancements

- Wellfound integration
- Company enrichment (Crunchbase, PitchBook)
- ML-based role classification
- Slack/Discord notifications
- Historical funding correlation analysis

## License

MIT
