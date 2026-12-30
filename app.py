"""
PharmaTrack — Batch & Expiry Inventory Management System
A single-folder Streamlit + SQLite web application for pharmaceutical
batch tracking, expiry risk monitoring, bulk CSV imports, audit logging,
and stock lifecycle management.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# Configuration & Constants
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "inventory.db"

CATEGORIES = [
    "Antibiotics",
    "Analgesics",
    "Cardiovascular",
    "Vitamins",
    "Antacids",
    "Injectables",
]
CATEGORY_LOOKUP = {c.lower(): c for c in CATEGORIES}

DEFAULT_LOW_STOCK_THRESHOLD = 50
DEFAULT_WARNING_DAYS = 90
CRITICAL_DAYS = 30

STATUS_EXPIRED = "Expired"
STATUS_CRITICAL = "Critical (≤30d)"

AUDIT_ACTIONS = ["ADD", "UPDATE", "DELETE", "BULK_UPLOAD"]

REQUIRED_CSV_COLUMNS = [
    "batch_code",
    "medicine_name",
    "category",
    "manufacturer",
    "quantity",
    "unit_price",
    "manufacture_date",
    "expiry_date",
    "supplier",
]

CATEGORY_PALETTE = [
    "#0F4C81",  # Deep Corporate Blue
    "#0D9488",  # Healthcare Teal
    "#0284C7",  # Sky Clinical Blue
    "#14B8A6",  # Mint Teal
    "#3B82F6",  # Steel Blue
    "#0369A1",  # Cerulean
]

# ---------------------------------------------------------------------------
# Page Setup & Custom Corporate Healthcare Theme CSS
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="PharmaTrack — Batch & Expiry Inventory",
    page_icon="💊",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    /* Global background and typography */
    .stApp {
        background-color: #F4F7FB;
        font-family: "Inter", "Segoe UI", -apple-system, BlinkMacSystemFont, sans-serif;
    }

    /* Hide default Streamlit footer and reduce top padding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2.5rem;
        max-width: 1400px;
    }

    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0B3A63 0%, #0D4A75 55%, #0B5F66 100%);
        color: #FFFFFF;
        border-right: 1px solid rgba(255, 255, 255, 0.08);
    }
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown span,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stRadio label div p {
        color: #E6F0FA !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label {
        background: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 10px;
        padding: 0.55rem 0.85rem;
        margin-bottom: 0.45rem;
        transition: all 0.2s ease;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
        background: rgba(255, 255, 255, 0.15);
        border-color: rgba(255, 255, 255, 0.28);
    }
    section[data-testid="stSidebar"] hr {
        border-color: rgba(255, 255, 255, 0.16);
    }
    /* Sidebar Alert Settings expander */
    section[data-testid="stSidebar"] div[data-testid="stExpander"],
    section[data-testid="stSidebar"] details {
        background-color: rgba(255, 255, 255, 0.08) !important;
        border: 1px solid rgba(255, 255, 255, 0.18) !important;
        border-radius: 10px !important;
        overflow: hidden;
    }
    section[data-testid="stSidebar"] details summary {
        background-color: rgba(11, 58, 99, 0.35) !important;
        color: #FFFFFF !important;
        border-radius: 9px !important;
        padding: 0.6rem 0.75rem !important;
        transition: background-color 0.2s ease;
    }
    section[data-testid="stSidebar"] details summary:hover {
        background-color: rgba(255, 255, 255, 0.16) !important;
    }
    section[data-testid="stSidebar"] details[open] summary {
        border-bottom: 1px solid rgba(255, 255, 255, 0.14) !important;
        border-bottom-left-radius: 0 !important;
        border-bottom-right-radius: 0 !important;
    }
    section[data-testid="stSidebar"] details summary p,
    section[data-testid="stSidebar"] details summary span,
    section[data-testid="stSidebar"] details summary div {
        color: #FFFFFF !important;
        font-weight: 600 !important;
    }
    section[data-testid="stSidebar"] details summary svg,
    section[data-testid="stSidebar"] details summary svg path {
        color: #FFFFFF !important;
        fill: #FFFFFF !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stExpanderDetails"] {
        background-color: transparent !important;
        color: #E6F0FA !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stSlider"] p,
    section[data-testid="stSidebar"] div[data-testid="stSlider"] span {
        color: #E6F0FA !important;
    }

    /* Hero / page header banner */
    .pt-header {
        background: linear-gradient(135deg, #0B3A63 0%, #0E6B8A 60%, #0D9488 100%);
        color: #FFFFFF;
        padding: 1.35rem 1.75rem;
        border-radius: 14px;
        margin-bottom: 1.25rem;
        box-shadow: 0 6px 20px rgba(11, 58, 99, 0.12);
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 0.75rem;
    }
    .pt-header h1 {
        margin: 0;
        font-size: 1.65rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        color: #FFFFFF;
    }
    .pt-header p {
        margin: 0.25rem 0 0 0;
        font-size: 0.92rem;
        color: rgba(255, 255, 255, 0.86);
    }
    .pt-header-badge {
        background: rgba(255, 255, 255, 0.16);
        border: 1px solid rgba(255, 255, 255, 0.28);
        padding: 0.4rem 0.85rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        color: #FFFFFF;
        white-space: nowrap;
    }

    /* KPI cards */
    .kpi-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1.15rem 1.25rem;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        position: relative;
        overflow: hidden;
        height: 100%;
    }
    .kpi-card::before {
        content: "";
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 4px;
        background: var(--accent, #0F4C81);
    }
    .kpi-label {
        font-size: 0.78rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        color: #64748B;
        margin-bottom: 0.4rem;
    }
    .kpi-value {
        font-size: 1.75rem;
        font-weight: 700;
        color: #0F172A;
        line-height: 1.2;
        margin-bottom: 0.25rem;
    }
    .kpi-sub {
        font-size: 0.8rem;
        color: #64748B;
    }

    /* Section card wrapper */
    .pt-card {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1.1rem 1.25rem 0.8rem 1.25rem;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
        margin-bottom: 1rem;
    }
    .pt-section-title {
        font-size: 1.05rem;
        font-weight: 700;
        color: #0F172A;
        margin: 0 0 0.2rem 0;
    }
    .pt-section-sub {
        font-size: 0.82rem;
        color: #64748B;
        margin: 0 0 0.75rem 0;
    }

    /* Status legend pills */
    .status-pill {
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.76rem;
        font-weight: 600;
        margin-right: 0.4rem;
        margin-bottom: 0.3rem;
    }
    .pill-expired { background: #FEE2E2; color: #991B1B; border: 1px solid #FCA5A5; }
    .pill-critical { background: #FFEDD5; color: #9A3412; border: 1px solid #FDBA74; }
    .pill-warning { background: #FEF3C7; color: #92400E; border: 1px solid #FCD34D; }
    .pill-safe { background: #CCFBF1; color: #115E59; border: 1px solid #5EEAD4; }
    .pill-low { background: #EDE9FE; color: #5B21B6; border: 1px solid #C4B5FD; }

    /* Brand block in sidebar */
    .sidebar-brand {
        padding: 0.25rem 0 0.9rem 0;
        text-align: left;
    }
    .sidebar-brand-title {
        font-size: 1.4rem;
        font-weight: 800;
        color: #FFFFFF !important;
        letter-spacing: -0.02em;
        margin: 0;
    }
    .sidebar-brand-sub {
        font-size: 0.78rem;
        color: rgba(255, 255, 255, 0.78) !important;
        margin: 0.15rem 0 0 0;
    }

    /* Subtle styling for Streamlit form containers */
    div[data-testid="stForm"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 1.25rem 1.5rem;
        box-shadow: 0 2px 10px rgba(15, 23, 42, 0.04);
    }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Dynamic Status Helpers
# ---------------------------------------------------------------------------
def get_status_labels(warning_days: int) -> tuple[str, str, str, str]:
    """Return ordered status labels reflecting the live warning window."""
    warning_label = f"Warning (≤{warning_days}d)"
    safe_label = f"Safe (>{warning_days}d)"
    return STATUS_EXPIRED, STATUS_CRITICAL, warning_label, safe_label


def get_status_colors(warning_label: str, safe_label: str) -> dict[str, str]:
    """Return consistent clinical palette mapped to active status labels."""
    return {
        STATUS_EXPIRED: "#DC2626",   # Clinical Red
        STATUS_CRITICAL: "#EA580C",  # Alert Orange
        warning_label: "#D97706",    # Amber
        safe_label: "#0D9488",       # Healthcare Teal
    }


def classify_status(days_left: int, warning_days: int = DEFAULT_WARNING_DAYS) -> str:
    """Classify batch expiry status from remaining days and dynamic warning window."""
    _, _, warning_label, safe_label = get_status_labels(warning_days)
    if days_left < 0:
        return STATUS_EXPIRED
    if days_left <= CRITICAL_DAYS:
        return STATUS_CRITICAL
    if days_left <= warning_days:
        return warning_label
    return safe_label


# ---------------------------------------------------------------------------
# Database Layer (SQLite with Parameterized Queries)
# ---------------------------------------------------------------------------
def get_connection() -> sqlite3.Connection:
    """Create and return a SQLite connection with row access by column name."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _build_seed_records() -> list[tuple]:
    """
    Generate 25 realistic pharmaceutical batch records relative to today:
      - 4 batches already expired (< 0 days)
      - 6 batches expiring within 30 days (Critical)
      - 5 batches expiring in 31–90 days (Warning)
      - 10 batches safe (> 90 days)
    Includes several low-stock batches (< 50 units) to trigger stock alerts.
    """
    today = date.today()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def dates(mfg_days_ago: int, exp_offset_days: int) -> tuple[str, str]:
        mfg = (today - timedelta(days=mfg_days_ago)).isoformat()
        exp = (today + timedelta(days=exp_offset_days)).isoformat()
        return mfg, exp

    specs = [
        # --- 4 Expired batches (< 0 days) ---
        ("PT-AB-1001", "Amoxicillin 500mg Capsules", "Antibiotics", "Cipla Ltd.", 42, 85.50, 775, -45, "MedLine Distributors"),
        ("PT-AN-1002", "Ibuprofen 400mg Tablets", "Analgesics", "Abbott Healthcare", 18, 42.00, 750, -22, "Apollo Supply Chain"),
        ("PT-IN-1003", "Ceftriaxone 1g Injection", "Injectables", "Lupin Ltd.", 12, 165.00, 560, -11, "PharmaCore Logistics"),
        ("PT-AT-1004", "Pantoprazole 40mg Tablets", "Antacids", "Sun Pharma", 65, 96.00, 735, -3, "HealthBridge Wholesale"),

        # --- 6 Critical batches (0 to 30 days) ---
        ("PT-CV-2001", "Atorvastatin 10mg Tablets", "Cardiovascular", "Dr. Reddy's Laboratories", 28, 124.00, 725, 4, "PrimeMed Agencies"),
        ("PT-AB-2002", "Azithromycin 500mg Tablets", "Antibiotics", "Zydus Lifesciences", 95, 118.50, 540, 9, "MedLine Distributors"),
        ("PT-IN-2003", "Insulin Glargine 100 IU/mL", "Injectables", "Biocon Biologics", 34, 620.00, 355, 14, "PharmaCore Logistics"),
        ("PT-VT-2004", "Vitamin B12 Methylcobalamin", "Vitamins", "Mankind Pharma", 140, 74.00, 710, 19, "Apollo Supply Chain"),
        ("PT-AN-2005", "Diclofenac Sodium 50mg", "Analgesics", "Torrent Pharma", 48, 58.25, 700, 25, "HealthBridge Wholesale"),
        ("PT-AT-2006", "Omeprazole 20mg Capsules", "Antacids", "Alkem Laboratories", 110, 68.00, 695, 29, "PrimeMed Agencies"),

        # --- 5 Warning batches (31 to 90 days) ---
        ("PT-CV-3001", "Amlodipine 5mg Tablets", "Cardiovascular", "Cipla Ltd.", 210, 54.00, 690, 38, "MedLine Distributors"),
        ("PT-AB-3002", "Cefixime 200mg Tablets", "Antibiotics", "Glenmark Pharma", 130, 142.00, 675, 52, "Apollo Supply Chain"),
        ("PT-VT-3003", "Vitamin D3 60000 IU Sachets", "Vitamins", "Abbott Healthcare", 40, 112.00, 480, 67, "HealthBridge Wholesale"),
        ("PT-IN-3004", "Ondansetron 2mg/mL Injection", "Injectables", "Sun Pharma", 75, 88.00, 460, 79, "PharmaCore Logistics"),
        ("PT-AN-3005", "Paracetamol 650mg Tablets", "Analgesics", "Micro Labs Ltd.", 320, 32.50, 640, 88, "PrimeMed Agencies"),

        # --- 10 Safe batches (> 90 days) ---
        ("PT-CV-4001", "Losartan Potassium 50mg", "Cardiovascular", "Dr. Reddy's Laboratories", 240, 98.00, 600, 125, "Apollo Supply Chain"),
        ("PT-AB-4002", "Ciprofloxacin 500mg Tablets", "Antibiotics", "Lupin Ltd.", 185, 79.50, 560, 160, "MedLine Distributors"),
        ("PT-AT-4003", "Esomeprazole 40mg Capsules", "Antacids", "Torrent Pharma", 160, 134.00, 510, 210, "HealthBridge Wholesale"),
        ("PT-VT-4004", "Multivitamin & Zinc Tablets", "Vitamins", "Mankind Pharma", 410, 145.00, 480, 245, "PrimeMed Agencies"),
        ("PT-AN-4005", "Aceclofenac + Paracetamol", "Analgesics", "Alkem Laboratories", 275, 66.00, 420, 310, "MedLine Distributors"),
        ("PT-IN-4006", "Heparin Sodium 5000 IU/mL", "Injectables", "Zydus Lifesciences", 38, 290.00, 360, 365, "PharmaCore Logistics"),
        ("PT-CV-4007", "Metoprolol Succinate 25mg", "Cardiovascular", "Sun Pharma", 195, 110.00, 300, 420, "Apollo Supply Chain"),
        ("PT-AB-4008", "Doxycycline 100mg Capsules", "Antibiotics", "Cipla Ltd.", 260, 62.00, 240, 480, "HealthBridge Wholesale"),
        ("PT-AT-4009", "Antacid Oral Suspension 200mL", "Antacids", "Abbott Healthcare", 150, 115.00, 190, 540, "PrimeMed Agencies"),
        ("PT-VT-4010", "Ascorbic Acid (Vit C) 500mg", "Vitamins", "Glenmark Pharma", 350, 48.00, 120, 610, "MedLine Distributors"),
    ]

    records = []
    for code, name, cat, mfr, qty, price, mfg_ago, exp_off, supplier in specs:
        mfg_date, exp_date = dates(mfg_ago, exp_off)
        records.append((code, name, cat, mfr, qty, price, mfg_date, exp_date, supplier, now_str))
    return records


def init_db() -> None:
    """Create batches and audit_logs tables if missing; seed 25 batches when empty."""
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS batches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                batch_code TEXT UNIQUE NOT NULL,
                medicine_name TEXT NOT NULL,
                category TEXT NOT NULL,
                manufacturer TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                manufacture_date TEXT NOT NULL,
                expiry_date TEXT NOT NULL,
                supplier TEXT NOT NULL,
                last_updated TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                action TEXT NOT NULL,
                batch_code TEXT NOT NULL,
                details TEXT NOT NULL
            )
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0]
        if count == 0:
            conn.executemany(
                """
                INSERT INTO batches (
                    batch_code, medicine_name, category, manufacturer,
                    quantity, unit_price, manufacture_date, expiry_date,
                    supplier, last_updated
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _build_seed_records(),
            )
        conn.commit()


def log_audit_event(
    action: str,
    batch_code: str,
    details: str,
    conn: Optional[sqlite3.Connection] = None,
) -> None:
    """Record an activity entry in audit_logs using a parameterized SQL query."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if conn is not None:
        conn.execute(
            """
            INSERT INTO audit_logs (timestamp, action, batch_code, details)
            VALUES (?, ?, ?, ?)
            """,
            (timestamp, action, batch_code, details),
        )
    else:
        with get_connection() as local_conn:
            local_conn.execute(
                """
                INSERT INTO audit_logs (timestamp, action, batch_code, details)
                VALUES (?, ?, ?, ?)
                """,
                (timestamp, action, batch_code, details),
            )
            local_conn.commit()
    load_audit_logs.clear()


@st.cache_data(ttl=60, show_spinner=False)
def load_batches() -> pd.DataFrame:
    """Fetch raw batch records from SQLite."""
    with get_connection() as conn:
        df = pd.read_sql_query(
            """
            SELECT id, batch_code, medicine_name, category, manufacturer,
                   quantity, unit_price, manufacture_date, expiry_date,
                   supplier, last_updated
            FROM batches
            ORDER BY expiry_date ASC, batch_code ASC
            """,
            conn,
        )
    return df


def enrich_batches(
    df_raw: pd.DataFrame,
    warning_days: int,
    low_stock_threshold: int,
) -> pd.DataFrame:
    """Attach computed expiry, valuation, and stock-flag columns using live thresholds."""
    if df_raw.empty:
        return df_raw.copy()

    df = df_raw.copy()
    today = pd.Timestamp(date.today())
    exp_dates = pd.to_datetime(df["expiry_date"], errors="coerce")
    df["days_left"] = (exp_dates - today).dt.days.fillna(0).astype(int)
    df["status"] = df["days_left"].apply(lambda d: classify_status(d, warning_days))
    df["total_value"] = (df["quantity"] * df["unit_price"]).round(2)
    df["stock_flag"] = df["quantity"].apply(
        lambda q: "Low Stock" if q < low_stock_threshold else "In Stock"
    )
    return df


@st.cache_data(ttl=60, show_spinner=False)
def load_audit_logs() -> pd.DataFrame:
    """Fetch chronological audit log entries (newest first)."""
    with get_connection() as conn:
        df = pd.read_sql_query(
            """
            SELECT id, timestamp, action, batch_code, details
            FROM audit_logs
            ORDER BY id DESC
            """,
            conn,
        )
    return df


def batch_code_exists(batch_code: str) -> bool:
    """Check whether a batch code already exists (case-insensitive)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM batches WHERE LOWER(batch_code) = LOWER(?)",
            (batch_code.strip(),),
        ).fetchone()
    return row is not None


def get_existing_batch_codes_lower() -> set[str]:
    """Return a set of all existing batch codes in lowercase."""
    with get_connection() as conn:
        rows = conn.execute("SELECT batch_code FROM batches").fetchall()
    return {str(r["batch_code"]).strip().lower() for r in rows}


def insert_batch(
    batch_code: str,
    medicine_name: str,
    category: str,
    manufacturer: str,
    quantity: int,
    unit_price: float,
    manufacture_date: str,
    expiry_date: str,
    supplier: str,
) -> None:
    """Insert a new pharmaceutical batch and log an ADD audit entry."""
    clean_code = batch_code.strip().upper()
    clean_name = medicine_name.strip()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO batches (
                batch_code, medicine_name, category, manufacturer,
                quantity, unit_price, manufacture_date, expiry_date,
                supplier, last_updated
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                clean_code,
                clean_name,
                category,
                manufacturer.strip(),
                int(quantity),
                round(float(unit_price), 2),
                manufacture_date,
                expiry_date,
                supplier.strip(),
                now_str,
            ),
        )
        log_audit_event(
            action="ADD",
            batch_code=clean_code,
            details=(
                f"Added {clean_name} ({category}) | Qty: {int(quantity)} | "
                f"Unit Price: ₹{float(unit_price):,.2f} | Expiry: {expiry_date}"
            ),
            conn=conn,
        )
        conn.commit()
    load_batches.clear()


def bulk_insert_batches(
    valid_rows: list[tuple],
    filename: str,
    skipped_duplicates: int,
    invalid_count: int,
) -> None:
    """Insert validated CSV batch rows in one transaction and record BULK_UPLOAD."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    records = [(*row, now_str) for row in valid_rows]
    with get_connection() as conn:
        if records:
            conn.executemany(
                """
                INSERT INTO batches (
                    batch_code, medicine_name, category, manufacturer,
                    quantity, unit_price, manufacture_date, expiry_date,
                    supplier, last_updated
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                records,
            )
        codes_preview = ", ".join(r[0] for r in valid_rows[:5])
        if len(valid_rows) > 5:
            codes_preview += f", +{len(valid_rows) - 5} more"
        batch_label = f"{len(valid_rows)} BATCHES" if valid_rows else "NONE"
        details = (
            f"File: {filename} | Inserted: {len(valid_rows)} | "
            f"Duplicates Skipped: {skipped_duplicates} | Invalid Rows: {invalid_count}"
        )
        if codes_preview:
            details += f" | Codes: {codes_preview}"
        log_audit_event(
            action="BULK_UPLOAD",
            batch_code=batch_label,
            details=details,
            conn=conn,
        )
        conn.commit()
    load_batches.clear()


def update_batch(
    batch_code: str,
    quantity: int,
    unit_price: float,
    expiry_date: str,
) -> None:
    """Update stock quantity, unit price, and expiry date; log an UPDATE audit entry."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        old_row = conn.execute(
            "SELECT medicine_name, quantity, unit_price, expiry_date FROM batches WHERE batch_code = ?",
            (batch_code,),
        ).fetchone()
        conn.execute(
            """
            UPDATE batches
            SET quantity = ?, unit_price = ?, expiry_date = ?, last_updated = ?
            WHERE batch_code = ?
            """,
            (int(quantity), round(float(unit_price), 2), expiry_date, now_str, batch_code),
        )
        if old_row:
            changes = []
            if int(old_row["quantity"]) != int(quantity):
                changes.append(f"Qty: {int(old_row['quantity'])} → {int(quantity)}")
            if round(float(old_row["unit_price"]), 2) != round(float(unit_price), 2):
                changes.append(
                    f"Price: ₹{float(old_row['unit_price']):,.2f} → ₹{float(unit_price):,.2f}"
                )
            if str(old_row["expiry_date"]) != str(expiry_date):
                changes.append(f"Expiry: {old_row['expiry_date']} → {expiry_date}")
            change_summary = " | ".join(changes) if changes else "No field values changed"
            details = f"{old_row['medicine_name']} — {change_summary}"
        else:
            details = f"Updated Qty: {int(quantity)} | Price: ₹{float(unit_price):,.2f} | Expiry: {expiry_date}"

        log_audit_event(
            action="UPDATE",
            batch_code=batch_code,
            details=details,
            conn=conn,
        )
        conn.commit()
    load_batches.clear()


def delete_batch(batch_code: str) -> None:
    """Delete a batch record by its unique batch code and log a DELETE audit entry."""
    with get_connection() as conn:
        old_row = conn.execute(
            "SELECT medicine_name, category, quantity FROM batches WHERE batch_code = ?",
            (batch_code,),
        ).fetchone()
        conn.execute("DELETE FROM batches WHERE batch_code = ?", (batch_code,))
        if old_row:
            details = (
                f"Deleted {old_row['medicine_name']} ({old_row['category']}) | "
                f"Final Qty: {int(old_row['quantity'])}"
            )
        else:
            details = "Deleted batch record"
        log_audit_event(
            action="DELETE",
            batch_code=batch_code,
            details=details,
            conn=conn,
        )
        conn.commit()
    load_batches.clear()


def build_sample_csv() -> bytes:
    """Build a downloadable sample CSV template for Bulk CSV Upload."""
    today = date.today()
    sample_df = pd.DataFrame(
        [
            {
                "batch_code": "PT-AB-9001",
                "medicine_name": "Amoxicillin + Clavulanate 625mg",
                "category": "Antibiotics",
                "manufacturer": "Cipla Ltd.",
                "quantity": 120,
                "unit_price": 148.50,
                "manufacture_date": (today - timedelta(days=45)).isoformat(),
                "expiry_date": (today + timedelta(days=320)).isoformat(),
                "supplier": "MedLine Distributors",
            },
            {
                "batch_code": "PT-VT-9002",
                "medicine_name": "Folic Acid 5mg Tablets",
                "category": "Vitamins",
                "manufacturer": "Sun Pharma",
                "quantity": 250,
                "unit_price": 34.00,
                "manufacture_date": (today - timedelta(days=30)).isoformat(),
                "expiry_date": (today + timedelta(days=420)).isoformat(),
                "supplier": "Apollo Supply Chain",
            },
        ]
    )
    return sample_df.to_csv(index=False).encode("utf-8")


def validate_bulk_csv(
    upload_df: pd.DataFrame,
    existing_codes_lower: set[str],
) -> tuple[list[tuple], list[dict]]:
    """
    Validate an uploaded DataFrame for bulk batch import.
    Returns (valid_rows_for_insert, skipped_or_invalid_report).
    """
    valid_rows: list[tuple] = []
    issues: list[dict] = []
    seen_in_file: set[str] = set()

    for idx, row in upload_df.iterrows():
        row_num = int(idx) + 2  # Account for 1-based Excel/CSV row with header
        row_errors: list[str] = []
        issue_type = "Invalid"

        raw_code = "" if pd.isna(row.get("batch_code")) else str(row.get("batch_code")).strip()
        code_upper = raw_code.upper()
        code_lower = raw_code.lower()

        if not raw_code:
            row_errors.append("Missing batch_code")
        elif code_lower in existing_codes_lower:
            row_errors.append("Duplicate batch_code already exists in database")
            issue_type = "Duplicate"
        elif code_lower in seen_in_file:
            row_errors.append("Duplicate batch_code within uploaded CSV")
            issue_type = "Duplicate"

        medicine_name = "" if pd.isna(row.get("medicine_name")) else str(row.get("medicine_name")).strip()
        if not medicine_name:
            row_errors.append("Missing medicine_name")

        raw_category = "" if pd.isna(row.get("category")) else str(row.get("category")).strip()
        canonical_category = CATEGORY_LOOKUP.get(raw_category.lower())
        if not raw_category:
            row_errors.append("Missing category")
        elif canonical_category is None:
            row_errors.append(
                f"Invalid category '{raw_category}' (allowed: {', '.join(CATEGORIES)})"
            )

        manufacturer = "" if pd.isna(row.get("manufacturer")) else str(row.get("manufacturer")).strip()
        if not manufacturer:
            row_errors.append("Missing manufacturer")

        supplier = "" if pd.isna(row.get("supplier")) else str(row.get("supplier")).strip()
        if not supplier:
            row_errors.append("Missing supplier")

        # Quantity validation (> 0 integer)
        qty_val: Optional[int] = None
        raw_qty = row.get("quantity")
        if pd.isna(raw_qty) or str(raw_qty).strip() == "":
            row_errors.append("Missing quantity")
        else:
            try:
                parsed_float = float(str(raw_qty).strip())
                if not parsed_float.is_integer() or int(parsed_float) <= 0:
                    row_errors.append("quantity must be a whole number greater than 0")
                else:
                    qty_val = int(parsed_float)
            except ValueError:
                row_errors.append(f"quantity '{raw_qty}' is not a valid integer")

        # Unit price validation (> 0 float)
        price_val: Optional[float] = None
        raw_price = row.get("unit_price")
        if pd.isna(raw_price) or str(raw_price).strip() == "":
            row_errors.append("Missing unit_price")
        else:
            try:
                parsed_price = float(str(raw_price).strip())
                if parsed_price <= 0:
                    row_errors.append("unit_price must be greater than 0")
                else:
                    price_val = round(parsed_price, 2)
            except ValueError:
                row_errors.append(f"unit_price '{raw_price}' is not a valid number")

        # Date validation (expiry_date > manufacture_date)
        mfg_dt: Optional[date] = None
        exp_dt: Optional[date] = None
        raw_mfg = row.get("manufacture_date")
        raw_exp = row.get("expiry_date")

        if pd.isna(raw_mfg) or str(raw_mfg).strip() == "":
            row_errors.append("Missing manufacture_date")
        else:
            parsed_mfg = pd.to_datetime(str(raw_mfg).strip(), errors="coerce")
            if pd.isna(parsed_mfg):
                row_errors.append(f"Invalid manufacture_date '{raw_mfg}' (use YYYY-MM-DD)")
            else:
                mfg_dt = parsed_mfg.date()

        if pd.isna(raw_exp) or str(raw_exp).strip() == "":
            row_errors.append("Missing expiry_date")
        else:
            parsed_exp = pd.to_datetime(str(raw_exp).strip(), errors="coerce")
            if pd.isna(parsed_exp):
                row_errors.append(f"Invalid expiry_date '{raw_exp}' (use YYYY-MM-DD)")
            else:
                exp_dt = parsed_exp.date()

        if mfg_dt is not None and exp_dt is not None and exp_dt <= mfg_dt:
            row_errors.append("expiry_date must be strictly after manufacture_date")

        if row_errors:
            issues.append(
                {
                    "CSV Row": row_num,
                    "Batch Code": code_upper or "(empty)",
                    "Type": issue_type,
                    "Reason": "; ".join(row_errors),
                }
            )
        else:
            seen_in_file.add(code_lower)
            valid_rows.append(
                (
                    code_upper,
                    medicine_name,
                    canonical_category,
                    manufacturer,
                    qty_val,
                    price_val,
                    mfg_dt.isoformat(),
                    exp_dt.isoformat(),
                    supplier,
                )
            )

    return valid_rows, issues


def format_inr(value: float) -> str:
    """Format a number in Indian Rupee (INR) grouping, e.g., ₹1,23,456.78."""
    neg = value < 0
    value = abs(value)
    integer_part, decimal_part = f"{value:.2f}".split(".")
    if len(integer_part) > 3:
        last_three = integer_part[-3:]
        rest = integer_part[:-3]
        groups = []
        while len(rest) > 2:
            groups.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.insert(0, rest)
        formatted_int = ",".join(groups) + "," + last_three
    else:
        formatted_int = integer_part
    prefix = "-₹" if neg else "₹"
    return f"{prefix}{formatted_int}.{decimal_part}"


def make_status_styler(warning_label: str, safe_label: str):
    """Build a cell styler function matching active status labels."""
    def _style(val: str) -> str:
        if val == STATUS_EXPIRED:
            return "background-color: #FEE2E2; color: #991B1B; font-weight: 700;"
        if val == STATUS_CRITICAL:
            return "background-color: #FFEDD5; color: #9A3412; font-weight: 700;"
        if val == warning_label:
            return "background-color: #FEF3C7; color: #92400E; font-weight: 600;"
        if val == safe_label:
            return "background-color: #CCFBF1; color: #115E59; font-weight: 600;"
        return ""
    return _style


def make_stock_styler(low_stock_threshold: int):
    """Build a cell styler function highlighting quantities below threshold."""
    def _style(val: int) -> str:
        if val < low_stock_threshold:
            return "background-color: #EDE9FE; color: #5B21B6; font-weight: 700;"
        return ""
    return _style


def style_action_cell(val: str) -> str:
    """Return CSS styles for Audit Log action badges."""
    if val == "ADD":
        return "background-color: #CCFBF1; color: #115E59; font-weight: 700;"
    if val == "UPDATE":
        return "background-color: #DBEAFE; color: #1E40AF; font-weight: 700;"
    if val == "DELETE":
        return "background-color: #FEE2E2; color: #991B1B; font-weight: 700;"
    if val == "BULK_UPLOAD":
        return "background-color: #FEF3C7; color: #92400E; font-weight: 700;"
    return ""


def render_header(title: str, subtitle: str, badge_text: Optional[str] = None) -> None:
    """Render a consistent corporate healthcare header banner."""
    badge_html = (
        f'<div class="pt-header-badge">{badge_text}</div>' if badge_text else ""
    )
    st.markdown(
        f"""
        <div class="pt-header">
            <div>
                <h1>{title}</h1>
                <p>{subtitle}</p>
            </div>
            {badge_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi_card(label: str, value: str, subtext: str, accent: str) -> str:
    """Generate HTML for a single KPI metric card."""
    return f"""
    <div class="kpi-card" style="--accent: {accent};">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{value}</div>
        <div class="kpi-sub">{subtext}</div>
    </div>
    """


# ---------------------------------------------------------------------------
# Initialize Database on Startup
# ---------------------------------------------------------------------------
init_db()
df_raw = load_batches()

# ---------------------------------------------------------------------------
# Sidebar Navigation & Dynamic Alert Settings
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        """
        <div class="sidebar-brand">
            <div class="sidebar-brand-title">💊 PharmaTrack</div>
            <div class="sidebar-brand-sub">Batch &amp; Expiry Inventory System</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    page = st.radio(
        "Navigation",
        options=[
            "Dashboard",
            "Inventory Table",
            "Add New Batch",
            "Manage & Update",
            "Audit Log",
        ],
        label_visibility="collapsed",
    )

    st.divider()

    with st.expander("Alert Settings", expanded=False):
        low_stock_threshold = st.slider(
            "Low Stock Threshold (units)",
            min_value=10,
            max_value=200,
            value=DEFAULT_LOW_STOCK_THRESHOLD,
            step=10,
        )
        warning_days = st.slider(
            "Warning Expiry Window (days)",
            min_value=45,
            max_value=180,
            value=DEFAULT_WARNING_DAYS,
            step=15,
        )

    # Compute dynamic labels, colors, and enriched inventory DataFrame
    _, _, STATUS_WARNING, STATUS_SAFE = get_status_labels(warning_days)
    STATUS_ORDER = [STATUS_EXPIRED, STATUS_CRITICAL, STATUS_WARNING, STATUS_SAFE]
    STATUS_COLORS = get_status_colors(STATUS_WARNING, STATUS_SAFE)
    style_status_cell = make_status_styler(STATUS_WARNING, STATUS_SAFE)
    style_stock_cell = make_stock_styler(low_stock_threshold)

    df_all = enrich_batches(df_raw, warning_days, low_stock_threshold)

    st.markdown("<div style='height: 0.55rem;'></div>", unsafe_allow_html=True)

    # Quick live snapshot in sidebar
    if not df_all.empty:
        n_exp = int((df_all["status"] == STATUS_EXPIRED).sum())
        n_crit = int((df_all["status"] == STATUS_CRITICAL).sum())
        n_warn = int((df_all["status"] == STATUS_WARNING).sum())
        n_low = int((df_all["quantity"] < low_stock_threshold).sum())
        st.markdown(
            f"""
            <div style="background: rgba(255,255,255,0.08); border-radius: 10px; padding: 0.75rem 0.9rem; font-size: 0.82rem;">
                <div style="font-weight: 700; margin-bottom: 0.45rem; color: #FFFFFF;">Live Alerts Snapshot</div>
                <div style="margin-bottom: 0.25rem;">🔴 Expired: <strong>{n_exp}</strong></div>
                <div style="margin-bottom: 0.25rem;">🟠 Critical (≤{CRITICAL_DAYS}d): <strong>{n_crit}</strong></div>
                <div style="margin-bottom: 0.25rem;">🟡 Warning (≤{warning_days}d): <strong>{n_warn}</strong></div>
                <div>🟣 Low Stock (&lt;{low_stock_threshold}): <strong>{n_low}</strong></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div style="margin-top: 1.25rem; font-size: 0.74rem; color: rgba(255,255,255,0.68);">
            <div>📅 Reference Date: <strong>{date.today().strftime('%d %b %Y')}</strong></div>
            <div style="margin-top: 0.2rem;">🗄️ Engine: SQLite (Local Persistent)</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# PAGE 1: DASHBOARD
# ---------------------------------------------------------------------------
if page == "Dashboard":
    render_header(
        "Executive Inventory Dashboard",
        "Real-time overview of pharmaceutical batch health, expiry risk, and stock valuation.",
        f"{len(df_all)} Active Records",
    )

    if df_all.empty:
        st.info("No inventory records found. Navigate to **Add New Batch** to get started.")
        st.stop()

    total_batches = len(df_all)
    total_units = int(df_all["quantity"].sum())
    total_value = float(df_all["total_value"].sum())
    expiring_soon_df = df_all[df_all["status"].isin([STATUS_CRITICAL, STATUS_WARNING])]
    expiring_soon_count = len(expiring_soon_df)
    expired_count = int((df_all["status"] == STATUS_EXPIRED).sum())
    low_stock_count = int((df_all["quantity"] < low_stock_threshold).sum())
    alerts_total = int(
        ((df_all["status"] == STATUS_EXPIRED) | (df_all["quantity"] < low_stock_threshold)).sum()
    )

    # 4 KPI Cards
    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        st.markdown(
            kpi_card(
                "Total Batches",
                f"{total_batches}",
                f"{total_units:,} total units across {df_all['category'].nunique()} categories",
                "#0F4C81",
            ),
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            kpi_card(
                "Total Inventory Value",
                format_inr(total_value),
                "Current stock valuation (INR)",
                "#0D9488",
            ),
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            kpi_card(
                f"Expiring Soon (≤ {warning_days} Days)",
                f"{expiring_soon_count}",
                f"{int((df_all['status'] == STATUS_CRITICAL).sum())} Critical · {int((df_all['status'] == STATUS_WARNING).sum())} Warning",
                "#D97706",
            ),
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            kpi_card(
                "Expired / Low Stock Alerts",
                f"{alerts_total}",
                f"{expired_count} Expired · {low_stock_count} Low Stock (<{low_stock_threshold})",
                "#DC2626",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 1.15rem;'></div>", unsafe_allow_html=True)

    # Interactive Plotly Charts Row
    chart_left, chart_right = st.columns([1.35, 1], gap="medium")

    with chart_left:
        st.markdown(
            """
            <div class="pt-card">
                <div class="pt-section-title">Stock Quantity by Category</div>
                <div class="pt-section-sub">Total unit count across therapeutic classifications</div>
            """,
            unsafe_allow_html=True,
        )
        cat_summary = (
            df_all.groupby("category", as_index=False)
            .agg(total_qty=("quantity", "sum"), batches=("id", "count"), value=("total_value", "sum"))
            .sort_values("total_qty", ascending=False)
        )
        fig_bar = px.bar(
            cat_summary,
            x="category",
            y="total_qty",
            text="total_qty",
            color="category",
            color_discrete_sequence=CATEGORY_PALETTE,
            custom_data=["batches", "value"],
            labels={"category": "Category", "total_qty": "Units in Stock"},
        )
        fig_bar.update_traces(
            textposition="outside",
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Total Units: %{y:,}<br>"
                "Batches: %{customdata[0]}<br>"
                "Value: ₹%{customdata[1]:,.2f}<extra></extra>"
            ),
        )
        fig_bar.update_layout(
            showlegend=False,
            height=380,
            margin=dict(l=16, r=16, t=18, b=24),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis=dict(title="", showgrid=False, tickfont=dict(size=12, color="#334155")),
            yaxis=dict(
                title="Units",
                gridcolor="#E2E8F0",
                zeroline=False,
                tickfont=dict(size=11, color="#475569"),
            ),
        )
        st.plotly_chart(fig_bar, width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

    with chart_right:
        st.markdown(
            f"""
            <div class="pt-card">
                <div class="pt-section-title">Batch Expiry Status Breakdown</div>
                <div class="pt-section-sub">Distribution using active {warning_days}-day warning window</div>
            """,
            unsafe_allow_html=True,
        )
        status_counts = (
            df_all["status"]
            .value_counts()
            .reindex(STATUS_ORDER, fill_value=0)
            .reset_index()
        )
        status_counts.columns = ["status", "count"]

        fig_pie = go.Figure(
            data=[
                go.Pie(
                    labels=status_counts["status"],
                    values=status_counts["count"],
                    hole=0.54,
                    marker=dict(
                        colors=[STATUS_COLORS[s] for s in status_counts["status"]],
                        line=dict(color="#FFFFFF", width=2),
                    ),
                    textinfo="value+percent",
                    textposition="outside",
                    hovertemplate="<b>%{label}</b><br>Batches: %{value}<br>Share: %{percent}<extra></extra>",
                )
            ]
        )
        fig_pie.update_layout(
            height=380,
            margin=dict(l=16, r=16, t=28, b=90),
            paper_bgcolor="rgba(0,0,0,0)",
            legend=dict(
                orientation="h",
                yanchor="top",
                y=-0.18,
                xanchor="center",
                x=0.5,
                font=dict(size=11, color="#334155"),
            ),
            annotations=[
                dict(
                    text=f"<b>{total_batches}</b><br><span style='font-size:11px;color:#64748B;'>Batches</span>",
                    x=0.5,
                    y=0.5,
                    font_size=18,
                    showarrow=False,
                    font=dict(color="#0F172A"),
                )
            ],
        )
        st.plotly_chart(fig_pie, width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

    # Action Required Table (Expired, Critical, or Low Stock batches)
    action_df = df_all[
        df_all["status"].isin([STATUS_EXPIRED, STATUS_CRITICAL])
        | (df_all["quantity"] < low_stock_threshold)
    ].copy()
    action_df = action_df.sort_values(["days_left", "quantity"], ascending=[True, True])

    st.markdown(
        f"""
        <div class="pt-card">
            <div class="pt-section-title">🚨 Action Required — Expired, Critical &amp; Low Stock Batches</div>
            <div class="pt-section-sub">
                Immediate review needed for <strong>{len(action_df)}</strong> batch(es) past expiry, expiring within {CRITICAL_DAYS} days,
                or below <strong>{low_stock_threshold}</strong> units.
                Value at risk: <strong>{format_inr(float(action_df['total_value'].sum()))}</strong>
            </div>
        """,
        unsafe_allow_html=True,
    )

    if action_df.empty:
        st.success(
            f"All batches are beyond the {CRITICAL_DAYS}-day critical threshold and above {low_stock_threshold} units."
        )
    else:
        display_action = action_df[
            [
                "batch_code",
                "medicine_name",
                "category",
                "quantity",
                "stock_flag",
                "unit_price",
                "total_value",
                "expiry_date",
                "days_left",
                "status",
                "supplier",
            ]
        ].rename(
            columns={
                "batch_code": "Batch Code",
                "medicine_name": "Medicine Name",
                "category": "Category",
                "quantity": "Qty",
                "stock_flag": "Stock Level",
                "unit_price": "Unit Price (₹)",
                "total_value": "Value (₹)",
                "expiry_date": "Expiry Date",
                "days_left": "Days Left",
                "status": "Status",
                "supplier": "Supplier",
            }
        )
        styled_action = (
            display_action.style.map(style_status_cell, subset=["Status"])
            .map(style_stock_cell, subset=["Qty"])
            .format(
                {
                    "Unit Price (₹)": "₹{:,.2f}",
                    "Value (₹)": "₹{:,.2f}",
                    "Qty": "{:,}",
                    "Days Left": "{:+d}",
                }
            )
        )
        st.dataframe(styled_action, width="stretch", hide_index=True)

    st.markdown("</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# PAGE 2: INVENTORY TABLE
# ---------------------------------------------------------------------------
elif page == "Inventory Table":
    render_header(
        "Complete Batch Inventory",
        "Search, filter, inspect computed shelf-life statuses, and export customized CSV reports.",
        "Live SQLite View",
    )

    if df_all.empty:
        st.info("No batches found in the database.")
        st.stop()

    # Filter bar
    with st.container():
        f1, f2, f3, f4 = st.columns([2.1, 1.2, 1.2, 1.0], gap="small")
        with f1:
            search_query = st.text_input(
                "Search Medicine Name or Batch Code",
                placeholder="e.g., Amoxicillin or PT-AB-1001",
            )
        with f2:
            cat_options = ["All Categories"] + sorted(df_all["category"].unique().tolist())
            selected_category = st.selectbox("Category", cat_options)
        with f3:
            status_options = ["All Statuses"] + STATUS_ORDER
            selected_status = st.selectbox("Expiry Status", status_options)
        with f4:
            low_stock_only = st.checkbox(
                f"Low Stock (<{low_stock_threshold})", value=False
            )

    filtered = df_all.copy()
    if search_query.strip():
        q = search_query.strip().lower()
        mask = (
            filtered["medicine_name"].str.lower().str.contains(q, na=False)
            | filtered["batch_code"].str.lower().str.contains(q, na=False)
            | filtered["manufacturer"].str.lower().str.contains(q, na=False)
        )
        filtered = filtered[mask]

    if selected_category != "All Categories":
        filtered = filtered[filtered["category"] == selected_category]

    if selected_status != "All Statuses":
        filtered = filtered[filtered["status"] == selected_status]

    if low_stock_only:
        filtered = filtered[filtered["quantity"] < low_stock_threshold]

    # Status legend + summary + CSV download
    m1, m2 = st.columns([2.2, 1], vertical_alignment="center")
    with m1:
        st.markdown(
            f"""
            <div style="margin: 0.35rem 0 0.5rem 0;">
                <span class="status-pill pill-expired">Expired (&lt;0d)</span>
                <span class="status-pill pill-critical">Critical (≤{CRITICAL_DAYS}d)</span>
                <span class="status-pill pill-warning">Warning (≤{warning_days}d)</span>
                <span class="status-pill pill-safe">Safe (&gt;{warning_days}d)</span>
                <span class="status-pill pill-low">Low Stock (&lt;{low_stock_threshold})</span>
            </div>
            <div style="font-size: 0.85rem; color: #475569; margin-bottom: 0.6rem;">
                Showing <strong>{len(filtered)}</strong> of <strong>{len(df_all)}</strong> batches
                &nbsp;·&nbsp; Filtered Value: <strong>{format_inr(float(filtered['total_value'].sum()))}</strong>
                &nbsp;·&nbsp; Units: <strong>{int(filtered['quantity'].sum()):,}</strong>
            </div>
            """,
            unsafe_allow_html=True,
        )

    export_df = filtered[
        [
            "batch_code",
            "medicine_name",
            "category",
            "manufacturer",
            "quantity",
            "unit_price",
            "total_value",
            "manufacture_date",
            "expiry_date",
            "days_left",
            "status",
            "supplier",
            "last_updated",
        ]
    ].rename(
        columns={
            "batch_code": "Batch Code",
            "medicine_name": "Medicine Name",
            "category": "Category",
            "manufacturer": "Manufacturer",
            "quantity": "Quantity",
            "unit_price": "Unit Price (INR)",
            "total_value": "Total Value (INR)",
            "manufacture_date": "Manufacture Date",
            "expiry_date": "Expiry Date",
            "days_left": "Days Left",
            "status": "Status",
            "supplier": "Supplier",
            "last_updated": "Last Updated",
        }
    )

    with m2:
        csv_bytes = export_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Download Filtered CSV Report",
            data=csv_bytes,
            file_name=f"pharmatrack_inventory_{date.today().isoformat()}.csv",
            mime="text/csv",
            width="stretch",
            disabled=export_df.empty,
        )

    if export_df.empty:
        st.warning("No records match your current search and filter criteria.")
    else:
        styled_inv = (
            export_df.style.map(style_status_cell, subset=["Status"])
            .map(style_stock_cell, subset=["Quantity"])
            .format(
                {
                    "Unit Price (INR)": "₹{:,.2f}",
                    "Total Value (INR)": "₹{:,.2f}",
                    "Quantity": "{:,}",
                    "Days Left": "{:+d}",
                }
            )
        )
        st.dataframe(
            styled_inv,
            width="stretch",
            hide_index=True,
            height=540,
        )


# ---------------------------------------------------------------------------
# PAGE 3: ADD NEW BATCH (Single Entry & Bulk CSV Upload)
# ---------------------------------------------------------------------------
elif page == "Add New Batch":
    render_header(
        "Register New Pharmaceutical Batch",
        "Add verified individual batches or import multiple records at once via validated CSV upload.",
        "Data Entry & Import",
    )

    tab_single, tab_bulk = st.tabs(["Single Entry", "Bulk CSV Upload"])

    # --- TAB 1: Single Entry ---
    with tab_single:
        with st.form("add_batch_form", clear_on_submit=True):
            st.markdown("##### Batch Identification & Classification")
            col1, col2, col3 = st.columns(3)
            with col1:
                batch_code = st.text_input(
                    "Batch Code *",
                    placeholder="e.g., PT-AB-5001",
                    help="Must be unique. Automatically converted to uppercase.",
                )
            with col2:
                medicine_name = st.text_input(
                    "Medicine Name *",
                    placeholder="e.g., Amoxicillin + Clavulanate 625mg",
                )
            with col3:
                category = st.selectbox("Category *", options=CATEGORIES)

            st.markdown("##### Stock, Pricing & Supply Chain")
            col4, col5, col6 = st.columns(3)
            with col4:
                manufacturer = st.text_input(
                    "Manufacturer *",
                    placeholder="e.g., Cipla Ltd.",
                )
            with col5:
                supplier = st.text_input(
                    "Supplier *",
                    placeholder="e.g., MedLine Distributors",
                )
            with col6:
                quantity = st.number_input(
                    "Stock Quantity (Units) *",
                    min_value=0,
                    step=1,
                    value=100,
                    help="Must be greater than 0.",
                )

            st.markdown("##### Valuation & Dates")
            col7, col8, col9 = st.columns(3)
            with col7:
                unit_price = st.number_input(
                    "Unit Price (INR ₹) *",
                    min_value=0.0,
                    step=0.5,
                    value=75.0,
                    format="%.2f",
                )
            with col8:
                mfg_date = st.date_input(
                    "Manufacture Date *",
                    value=date.today() - timedelta(days=30),
                )
            with col9:
                exp_date = st.date_input(
                    "Expiry Date *",
                    value=date.today() + timedelta(days=365),
                )

            st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)
            submitted = st.form_submit_button(
                "➕ Add Batch to Inventory",
                type="primary",
                width="stretch",
            )

        if submitted:
            errors = []
            if not batch_code.strip():
                errors.append("Batch Code is required.")
            elif batch_code_exists(batch_code):
                errors.append(
                    f"Batch Code **{batch_code.strip().upper()}** already exists. Please use a unique code."
                )
            if not medicine_name.strip():
                errors.append("Medicine Name is required.")
            if not manufacturer.strip():
                errors.append("Manufacturer is required.")
            if not supplier.strip():
                errors.append("Supplier is required.")
            if quantity <= 0:
                errors.append("Stock Quantity must be greater than 0.")
            if unit_price <= 0:
                errors.append("Unit Price must be greater than 0.")
            if exp_date <= mfg_date:
                errors.append("Expiry Date must be strictly after the Manufacture Date.")

            if errors:
                for err in errors:
                    st.error(err)
            else:
                try:
                    insert_batch(
                        batch_code=batch_code,
                        medicine_name=medicine_name,
                        category=category,
                        manufacturer=manufacturer,
                        quantity=int(quantity),
                        unit_price=float(unit_price),
                        manufacture_date=mfg_date.isoformat(),
                        expiry_date=exp_date.isoformat(),
                        supplier=supplier,
                    )
                    days_remaining = (exp_date - date.today()).days
                    st.toast(
                        f"Batch {batch_code.strip().upper()} added successfully!",
                        icon="✅",
                    )
                    st.success(
                        f"**Batch `{batch_code.strip().upper()}`** ({medicine_name.strip()}) has been saved to `inventory.db` "
                        f"and logged in **Audit Log** — Status: **{classify_status(days_remaining, warning_days)}** ({days_remaining:+d} days)."
                    )
                except sqlite3.IntegrityError:
                    st.error("A batch with that Batch Code already exists.")

    # --- TAB 2: Bulk CSV Upload ---
    with tab_bulk:
        st.markdown(
            f"""
            <div class="pt-card">
                <div class="pt-section-title">Bulk CSV Batch Import</div>
                <div class="pt-section-sub" style="margin-bottom:0.4rem;">
                    Upload a CSV file matching the required schema. Valid rows are inserted into SQLite, duplicates and invalid rows are safely skipped with a detailed report, and every import is recorded in the <strong>Audit Log</strong>.
                </div>
                <div style="font-size:0.8rem; color:#475569;">
                    <strong>Required columns:</strong> <code>{', '.join(REQUIRED_CSV_COLUMNS)}</code><br/>
                    <strong>Allowed categories:</strong> {', '.join(CATEGORIES)} &nbsp;·&nbsp;
                    <strong>Date format:</strong> <code>YYYY-MM-DD</code>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.download_button(
            label="📥 Download Sample CSV Template",
            data=build_sample_csv(),
            file_name="pharmatrack_bulk_upload_template.csv",
            mime="text/csv",
            width="stretch",
        )

        st.markdown("<div style='height: 0.4rem;'></div>", unsafe_allow_html=True)

        uploaded_file = st.file_uploader(
            "Upload CSV File",
            type=["csv"],
            help="Select a UTF-8 CSV file with the required columns.",
        )

        if uploaded_file is not None:
            try:
                upload_df = pd.read_csv(uploaded_file)
                upload_df.columns = [str(c).strip().lower() for c in upload_df.columns]
            except Exception as exc:
                st.error(f"Could not read CSV file: {exc}")
                st.stop()

            missing_cols = [c for c in REQUIRED_CSV_COLUMNS if c not in upload_df.columns]
            if missing_cols:
                st.error(
                    f"Missing required column(s): **{', '.join(missing_cols)}**. "
                    "Please download the sample template and ensure all required columns are present."
                )
            elif upload_df.empty:
                st.warning("The uploaded CSV contains no data rows.")
            else:
                existing_codes = get_existing_batch_codes_lower()
                valid_rows, issues = validate_bulk_csv(upload_df, existing_codes)
                dup_count = sum(1 for i in issues if i["Type"] == "Duplicate")
                inv_count = sum(1 for i in issues if i["Type"] == "Invalid")

                # Validation preview metrics
                v1, v2, v3, v4 = st.columns(4)
                v1.metric("Total Rows Read", len(upload_df))
                v2.metric("Valid (Ready)", len(valid_rows))
                v3.metric("Duplicates Skipped", dup_count)
                v4.metric("Invalid Rows", inv_count)

                if issues:
                    with st.expander(
                        f"View Skipped / Invalid Rows Report ({len(issues)})", expanded=True
                    ):
                        st.dataframe(
                            pd.DataFrame(issues),
                            width="stretch",
                            hide_index=True,
                        )

                if valid_rows:
                    preview_df = pd.DataFrame(
                        valid_rows,
                        columns=REQUIRED_CSV_COLUMNS,
                    )
                    with st.expander(
                        f"Preview Valid Rows to Import ({len(valid_rows)})", expanded=False
                    ):
                        st.dataframe(preview_df, width="stretch", hide_index=True)

                if st.button(
                    f"🚀 Import {len(valid_rows)} Valid Batch(es)",
                    type="primary",
                    disabled=len(valid_rows) == 0,
                    width="stretch",
                ):
                    try:
                        bulk_insert_batches(
                            valid_rows=valid_rows,
                            filename=uploaded_file.name,
                            skipped_duplicates=dup_count,
                            invalid_count=inv_count,
                        )
                        st.toast(
                            f"Imported {len(valid_rows)} batch(es) from {uploaded_file.name}!",
                            icon="✅",
                        )
                        st.success(
                            f"**Bulk Import Complete** (`{uploaded_file.name}`): "
                            f"Inserted **{len(valid_rows)}** valid batch(es), skipped **{dup_count}** duplicate(s), "
                            f"and rejected **{inv_count}** invalid row(s). Logged under **BULK_UPLOAD** in **Audit Log**."
                        )
                    except sqlite3.IntegrityError as exc:
                        st.error(f"Database integrity error during import: {exc}")


# ---------------------------------------------------------------------------
# PAGE 4: MANAGE & UPDATE
# ---------------------------------------------------------------------------
elif page == "Manage & Update":
    render_header(
        "Manage & Update Existing Batches",
        "Adjust stock quantities, update unit pricing or expiry dates, or retire obsolete batch records.",
        "Record Control",
    )

    if df_all.empty:
        st.info("No batches available to manage. Add a batch first.")
        st.stop()

    batch_codes = df_all["batch_code"].tolist()
    label_map = {
        row["batch_code"]: f"{row['batch_code']}  —  {row['medicine_name']} ({row['status']})"
        for _, row in df_all.iterrows()
    }

    selected_code = st.selectbox(
        "Select Batch by Batch Code",
        options=batch_codes,
        format_func=lambda code: label_map[code],
    )

    record = df_all[df_all["batch_code"] == selected_code].iloc[0]

    # Current batch details card
    st.markdown(
        f"""
        <div class="pt-card">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                <div>
                    <div class="pt-section-title">{record['medicine_name']}</div>
                    <div class="pt-section-sub" style="margin-bottom:0;">
                        Batch Code: <strong>{record['batch_code']}</strong> &nbsp;·&nbsp;
                        Category: <strong>{record['category']}</strong> &nbsp;·&nbsp;
                        Manufacturer: <strong>{record['manufacturer']}</strong> &nbsp;·&nbsp;
                        Supplier: <strong>{record['supplier']}</strong>
                    </div>
                </div>
                <div style="text-align:right;">
                    <div style="font-size:0.82rem; color:#475569;">Current Valuation</div>
                    <div style="font-size:1.25rem; font-weight:700; color:#0F4C81;">{format_inr(float(record['total_value']))}</div>
                </div>
            </div>
            <div style="margin-top:0.65rem; font-size:0.82rem; color:#64748B;">
                Mfg Date: <strong>{record['manufacture_date']}</strong> &nbsp;·&nbsp;
                Expiry Date: <strong>{record['expiry_date']}</strong> &nbsp;·&nbsp;
                Days Left: <strong>{int(record['days_left']):+d}</strong> &nbsp;·&nbsp;
                Status: <strong>{record['status']}</strong> &nbsp;·&nbsp;
                Last Updated: <strong>{record['last_updated']}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_upd, col_del = st.columns([1.45, 1], gap="large")

    # Update Form
    with col_upd:
        st.markdown("#### Update Batch Details")
        current_mfg = date.fromisoformat(str(record["manufacture_date"]))
        current_exp = date.fromisoformat(str(record["expiry_date"]))

        with st.form(f"update_form_{selected_code}"):
            new_qty = st.number_input(
                "Stock Quantity (Units)",
                min_value=0,
                step=1,
                value=int(record["quantity"]),
            )
            new_price = st.number_input(
                "Unit Price (INR ₹)",
                min_value=0.01,
                step=0.5,
                value=float(record["unit_price"]),
                format="%.2f",
            )
            new_exp = st.date_input(
                "Expiry Date",
                value=current_exp,
            )

            update_clicked = st.form_submit_button(
                "💾 Save Changes",
                type="primary",
                width="stretch",
            )

        if update_clicked:
            if new_qty < 0:
                st.error("Stock Quantity cannot be negative.")
            elif new_exp <= current_mfg:
                st.error(
                    f"Expiry Date must be after the Manufacture Date ({current_mfg.isoformat()})."
                )
            else:
                update_batch(
                    batch_code=selected_code,
                    quantity=int(new_qty),
                    unit_price=float(new_price),
                    expiry_date=new_exp.isoformat(),
                )
                st.toast(f"Updated {selected_code} successfully!", icon="💾")
                st.success(f"Batch **`{selected_code}`** updated and logged.")
                st.rerun()

    # Delete Section with confirmation checkbox
    with col_del:
        st.markdown("#### Delete Batch Record")
        st.markdown(
            """
            <div class="pt-card" style="border-color: #FCA5A5; background: #FEF2F2;">
                <div style="font-size:0.88rem; color:#991B1B; font-weight:600; margin-bottom:0.3rem;">
                    Permanent Removal
                </div>
                <div style="font-size:0.82rem; color:#7F1D1D;">
                    Deleting a batch permanently removes it from the SQLite database
                    and records the removal in the Audit Log. This action cannot be undone.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        confirm_delete = st.checkbox(
            f"I confirm I want to permanently delete batch {selected_code}",
            key=f"confirm_del_{selected_code}",
        )
        if st.button(
            "🗑️ Delete Batch",
            type="secondary",
            disabled=not confirm_delete,
            width="stretch",
        ):
            delete_batch(selected_code)
            st.toast(f"Deleted batch {selected_code}.", icon="🗑️")
            st.rerun()


# ---------------------------------------------------------------------------
# PAGE 5: AUDIT LOG
# ---------------------------------------------------------------------------
elif page == "Audit Log":
    render_header(
        "System Audit & Activity Log",
        "Chronological trace of every add, update, delete, and bulk CSV upload recorded in SQLite.",
        "Compliance Trail",
    )

    df_logs = load_audit_logs()

    if df_logs.empty:
        st.info(
            "No audit events recorded yet. Perform an **Add**, **Bulk CSV Upload**, **Update**, or **Delete** action to populate the activity log."
        )
        st.stop()

    # Summary KPI cards for audit counts
    a1, a2, a3, a4 = st.columns(4, gap="medium")
    with a1:
        st.markdown(
            kpi_card("Total Events", f"{len(df_logs)}", "All logged actions", "#0F4C81"),
            unsafe_allow_html=True,
        )
    with a2:
        st.markdown(
            kpi_card(
                "Add / Bulk Uploads",
                f"{int(df_logs['action'].isin(['ADD', 'BULK_UPLOAD']).sum())}",
                f"{int((df_logs['action'] == 'ADD').sum())} Single · {int((df_logs['action'] == 'BULK_UPLOAD').sum())} Bulk",
                "#0D9488",
            ),
            unsafe_allow_html=True,
        )
    with a3:
        st.markdown(
            kpi_card(
                "Updates",
                f"{int((df_logs['action'] == 'UPDATE').sum())}",
                "Stock, price, or expiry edits",
                "#0284C7",
            ),
            unsafe_allow_html=True,
        )
    with a4:
        st.markdown(
            kpi_card(
                "Deletions",
                f"{int((df_logs['action'] == 'DELETE').sum())}",
                "Permanently removed batches",
                "#DC2626",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    # Filter & export row
    lf1, lf2, lf3 = st.columns([1.2, 2.0, 1.1], vertical_alignment="bottom")
    with lf1:
        action_filter = st.selectbox(
            "Filter by Action Type",
            options=["All Actions"] + AUDIT_ACTIONS,
        )
    with lf2:
        log_search = st.text_input(
            "Search Batch Code or Details",
            placeholder="e.g., PT-AB-1001 or filename",
        )

    filtered_logs = df_logs.copy()
    if action_filter != "All Actions":
        filtered_logs = filtered_logs[filtered_logs["action"] == action_filter]
    if log_search.strip():
        q = log_search.strip().lower()
        filtered_logs = filtered_logs[
            filtered_logs["batch_code"].str.lower().str.contains(q, na=False)
            | filtered_logs["details"].str.lower().str.contains(q, na=False)
        ]

    export_logs = filtered_logs.rename(
        columns={
            "id": "Log ID",
            "timestamp": "Timestamp",
            "action": "Action",
            "batch_code": "Batch Code",
            "details": "Details",
        }
    )

    with lf3:
        st.download_button(
            label="📥 Download Audit Log CSV",
            data=export_logs.to_csv(index=False).encode("utf-8"),
            file_name=f"pharmatrack_audit_log_{date.today().isoformat()}.csv",
            mime="text/csv",
            width="stretch",
            disabled=export_logs.empty,
        )

    st.markdown(
        f"<div style='font-size:0.84rem; color:#475569; margin:0.45rem 0 0.5rem 0;'>"
        f"Showing <strong>{len(export_logs)}</strong> of <strong>{len(df_logs)}</strong> audit entries (newest first)</div>",
        unsafe_allow_html=True,
    )

    if export_logs.empty:
        st.warning("No audit entries match the current filter.")
    else:
        styled_logs = export_logs.style.map(style_action_cell, subset=["Action"])
        st.dataframe(
            styled_logs,
            width="stretch",
            hide_index=True,
            height=480,
        )
