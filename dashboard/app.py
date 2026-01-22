"""Streamlit dashboard for Hire Track."""

import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
import pandas as pd
from datetime import date, timedelta

from src.storage import Database
from src.config import SIGNAL_WEIGHTS

# Page config
st.set_page_config(
    page_title="Hire Track - Series A Candidate Tracker",
    page_icon="📈",
    layout="wide"
)

# Initialize database
@st.cache_resource
def get_db():
    db = Database()
    db.initialize()
    return db

db = get_db()


def format_signal_type(signal_type: str) -> str:
    """Format signal type for display."""
    return signal_type.replace("_", " ").title()


def get_signal_color(signal_type: str) -> str:
    """Get color for signal type based on weight."""
    weight = SIGNAL_WEIGHTS.get(signal_type, 1)
    if weight >= 9:
        return "green"
    elif weight >= 6:
        return "orange"
    return "blue"


# Sidebar navigation
st.sidebar.title("Hire Track")
st.sidebar.markdown("Series A Candidate Tracker")

page = st.sidebar.radio(
    "Navigation",
    ["Overview", "Company Details", "Signals", "Trends", "Data Explorer"]
)

# Get statistics
stats = db.get_stats()

# Overview page
if page == "Overview":
    st.title("Series A Candidate Tracker")

    # Stats row
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Companies Tracked", stats["total_companies"])
    with col2:
        st.metric("Total Postings", stats["total_postings"])
    with col3:
        st.metric("Postings This Week", stats["postings_last_week"])
    with col4:
        st.metric("Signals This Week", stats["signals_last_week"])

    st.markdown("---")

    # Top candidates
    st.header("Top Series A Candidates")

    top_candidates = db.get_top_candidates(limit=20)

    if top_candidates:
        candidates_data = []
        for score, company in top_candidates:
            signals = list(score.signal_breakdown.keys())
            signals_str = ", ".join(format_signal_type(s) for s in signals[:3])

            candidates_data.append({
                "Rank": score.rank,
                "Company": company.name,
                "Score": score.total_score,
                "Signals": signals_str,
                "First Seen": company.first_seen_date.isoformat() if company.first_seen_date else "",
                "Last Seen": company.last_seen_date.isoformat() if company.last_seen_date else "",
                "company_id": company.id
            })

        df = pd.DataFrame(candidates_data)

        # Display as interactive table
        st.dataframe(
            df[["Rank", "Company", "Score", "Signals", "First Seen", "Last Seen"]],
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No candidates found. Run the scraper to collect data.")

    # Recent signals
    st.header("Recent Signals")
    recent_signals = db.get_recent_signals(days=7)

    if recent_signals:
        signals_data = []
        for signal, company in recent_signals:
            signals_data.append({
                "Company": company.name,
                "Signal": format_signal_type(signal.signal_type),
                "Confidence": f"{signal.confidence * 100:.0f}%",
                "Date": signal.detected_date.isoformat() if signal.detected_date else "",
                "Weight": SIGNAL_WEIGHTS.get(signal.signal_type, 1)
            })

        df = pd.DataFrame(signals_data)
        st.dataframe(df[["Company", "Signal", "Confidence", "Date"]], use_container_width=True, hide_index=True)
    else:
        st.info("No signals detected this week.")

# Company Details page
elif page == "Company Details":
    st.title("Company Details")

    companies = db.get_all_companies()
    company_names = {c.name: c.id for c in companies}

    if company_names:
        selected_company = st.selectbox("Select Company", list(company_names.keys()))
        company_id = company_names[selected_company]
        company = db.get_company_by_id(company_id)

        if company:
            col1, col2 = st.columns(2)
            with col1:
                st.subheader("Company Info")
                st.write(f"**Name:** {company.name}")
                st.write(f"**Website:** {company.website or 'N/A'}")
                st.write(f"**Source:** {company.source}")
                st.write(f"**First Seen:** {company.first_seen_date}")
                st.write(f"**Last Seen:** {company.last_seen_date}")

            with col2:
                # Get score
                candidates = db.get_top_candidates(limit=1000)
                for score, c in candidates:
                    if c.id == company_id:
                        st.subheader("Series A Score")
                        st.metric("Score", score.total_score, delta=None)
                        st.write(f"**Rank:** #{score.rank}")
                        break

            # Signals
            st.subheader("Detected Signals")
            signals = db.get_signals_for_company(company_id)
            if signals:
                for signal in signals:
                    color = get_signal_color(signal.signal_type)
                    st.markdown(f":{color}[**{format_signal_type(signal.signal_type)}**] - "
                               f"Confidence: {signal.confidence * 100:.0f}% | "
                               f"Detected: {signal.detected_date}")
            else:
                st.info("No signals detected for this company.")

            # Job postings
            st.subheader("Job Postings")
            postings = db.get_postings_for_company(company_id)
            if postings:
                postings_data = [{
                    "Title": p.title,
                    "Location": p.location or "N/A",
                    "Remote": "Yes" if p.is_remote else "No",
                    "Date": p.scraped_date.isoformat() if p.scraped_date else ""
                } for p in postings[:20]]
                st.dataframe(pd.DataFrame(postings_data), use_container_width=True, hide_index=True)
            else:
                st.info("No job postings recorded.")

            # Trend chart
            st.subheader("Posting Trend")
            snapshots = db.get_snapshots_for_company(company_id, weeks=12)
            if snapshots:
                chart_data = pd.DataFrame([{
                    "Week": s.week_start.isoformat() if s.week_start else "",
                    "Total": s.total_postings,
                    "Engineering": s.engineering_postings,
                    "Sales": s.sales_postings,
                    "Marketing": s.marketing_postings
                } for s in snapshots])
                st.line_chart(chart_data.set_index("Week"))
            else:
                st.info("Not enough data for trend analysis.")
    else:
        st.info("No companies in database. Run the scraper first.")

# Signals page
elif page == "Signals":
    st.title("All Signals")

    # Filter by signal type
    signal_types = list(SIGNAL_WEIGHTS.keys())
    selected_types = st.multiselect(
        "Filter by Signal Type",
        signal_types,
        default=signal_types,
        format_func=format_signal_type
    )

    # Filter by date range
    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", date.today() - timedelta(days=30))
    with col2:
        end_date = st.date_input("End Date", date.today())

    # Get all signals
    all_signals = db.get_recent_signals(days=(date.today() - start_date).days + 1)

    # Filter
    filtered_signals = [
        (s, c) for s, c in all_signals
        if s.signal_type in selected_types
        and s.detected_date and start_date <= s.detected_date <= end_date
    ]

    if filtered_signals:
        # Group by signal type
        st.subheader(f"Found {len(filtered_signals)} signals")

        for signal_type in selected_types:
            type_signals = [(s, c) for s, c in filtered_signals if s.signal_type == signal_type]
            if type_signals:
                weight = SIGNAL_WEIGHTS.get(signal_type, 1)
                st.markdown(f"### {format_signal_type(signal_type)} (Weight: {weight})")

                data = [{
                    "Company": c.name,
                    "Confidence": f"{s.confidence * 100:.0f}%",
                    "Date": s.detected_date.isoformat() if s.detected_date else ""
                } for s, c in type_signals]
                st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    else:
        st.info("No signals found for the selected filters.")

# Trends page
elif page == "Trends":
    st.title("Hiring Trends")

    st.subheader("Score Changes")
    st.write("Track how company scores change over time.")

    companies = db.get_all_companies()
    company_names = {c.name: c.id for c in companies}

    if company_names:
        selected_companies = st.multiselect(
            "Select Companies to Compare",
            list(company_names.keys()),
            default=list(company_names.keys())[:5]
        )

        if selected_companies:
            # Get score history for selected companies
            all_data = []
            for name in selected_companies:
                company_id = company_names[name]
                scores = db.get_score_history(company_id, weeks=12)
                for score in scores:
                    all_data.append({
                        "Company": name,
                        "Date": score.score_date.isoformat() if score.score_date else "",
                        "Score": score.total_score
                    })

            if all_data:
                df = pd.DataFrame(all_data)
                # Pivot for chart
                pivot_df = df.pivot(index="Date", columns="Company", values="Score")
                st.line_chart(pivot_df)
            else:
                st.info("No score history available.")
    else:
        st.info("No companies in database.")

    # Signal distribution
    st.subheader("Signal Distribution")
    all_signals = db.get_recent_signals(days=90)
    if all_signals:
        signal_counts = {}
        for signal, _ in all_signals:
            signal_type = format_signal_type(signal.signal_type)
            signal_counts[signal_type] = signal_counts.get(signal_type, 0) + 1

        df = pd.DataFrame(list(signal_counts.items()), columns=["Signal Type", "Count"])
        st.bar_chart(df.set_index("Signal Type"))
    else:
        st.info("No signals in the last 90 days.")

# Data Explorer page
elif page == "Data Explorer":
    st.title("Data Explorer")

    st.subheader("Recent Job Postings")

    days_back = st.slider("Days to look back", 7, 90, 30)
    postings = db.get_recent_postings(days=days_back)

    if postings:
        st.write(f"Found {len(postings)} postings in the last {days_back} days")

        # Search filter
        search = st.text_input("Search (company or role)")

        filtered_postings = postings
        if search:
            search_lower = search.lower()
            filtered_postings = [
                (p, c) for p, c in postings
                if search_lower in c.name.lower() or search_lower in p.title.lower()
            ]

        data = [{
            "Company": c.name,
            "Role": p.title[:50],
            "Location": p.location or "N/A",
            "Remote": "Yes" if p.is_remote else "No",
            "Date": p.scraped_date.isoformat() if p.scraped_date else ""
        } for p, c in filtered_postings[:100]]

        st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
    else:
        st.info("No postings found.")

    # Database stats
    st.subheader("Database Statistics")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Companies", stats["total_companies"])
    with col2:
        st.metric("Postings", stats["total_postings"])
    with col3:
        st.metric("Signals", stats["total_signals"])

# Footer
st.sidebar.markdown("---")
st.sidebar.caption("Hire Track v1.0")
st.sidebar.caption("Series A Candidate Tracker")
