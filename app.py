"""
PharmaTrack — Batch & Expiry Inventory Management System
A single-folder Streamlit + SQLite web application for pharmaceutical
batch tracking, expiry risk monitoring, and stock lifecycle management.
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

LOW_STOCK_THRESHOLD = 50
CRITICAL_DAYS = 30
WARNING_DAYS = 90

STATUS_EXPIRED = "Expired"
STATUS_CRITICAL = "Critical (≤30d)"
STATUS_WARNING = "Warning (≤90d)"
STATUS_SAFE = "Safe (>90d)"
STATUS_ORDER = [STATUS_EXPIRED, STATUS_CRITICAL, STATUS_WARNING, STATUS_SAFE]

STATUS_COLORS = {
    STATUS_EXPIRED: "#DC2626",   # Clinical Red
    STATUS_CRITICAL: "#EA580C",  # Alert Orange
    STATUS_WARNING: "#D97706",   # Amber
    STATUS_SAFE: "#0D9488",      # Healthcare Teal
}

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
    """Create the batches table if missing and seed 25 records when empty."""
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


def classify_status(days_left: int) -> str:
    """Classify batch expiry status from remaining days."""
    if days_left < 0:
        return STATUS_EXPIRED
    if days_left <= CRITICAL_DAYS:
        return STATUS_CRITICAL
    if days_left <= WARNING_DAYS:
        return STATUS_WARNING
    return STATUS_SAFE


@st.cache_data(ttl=60, show_spinner=False)
def load_batches() -> pd.DataFrame:
    """Fetch all batches from SQLite and enrich with computed columns."""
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

    if df.empty:
        return df

    today = pd.Timestamp(date.today())
    exp_dates = pd.to_datetime(df["expiry_date"], errors="coerce")
    df["days_left"] = (exp_dates - today).dt.days.fillna(0).astype(int)
    df["status"] = df["days_left"].apply(classify_status)
    df["total_value"] = (df["quantity"] * df["unit_price"]).round(2)
    df["stock_flag"] = df["quantity"].apply(
        lambda q: "Low Stock" if q < LOW_STOCK_THRESHOLD else "In Stock"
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
    """Insert a new pharmaceutical batch using a parameterized query."""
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
                batch_code.strip().upper(),
                medicine_name.strip(),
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
        conn.commit()
    load_batches.clear()


def update_batch(
    batch_code: str,
    quantity: int,
    unit_price: float,
    expiry_date: str,
) -> None:
    """Update stock quantity, unit price, and expiry date for a batch."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE batches
            SET quantity = ?, unit_price = ?, expiry_date = ?, last_updated = ?
            WHERE batch_code = ?
            """,
            (int(quantity), round(float(unit_price), 2), expiry_date, now_str, batch_code),
        )
        conn.commit()
    load_batches.clear()


def delete_batch(batch_code: str) -> None:
    """Delete a batch record by its unique batch code."""
    with get_connection() as conn:
        conn.execute("DELETE FROM batches WHERE batch_code = ?", (batch_code,))
        conn.commit()
    load_batches.clear()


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


def style_status_cell(val: str) -> str:
    """Return CSS styles for color-coded Status badges in DataFrames."""
    if val == STATUS_EXPIRED:
        return "background-color: #FEE2E2; color: #991B1B; font-weight: 700;"
    if val == STATUS_CRITICAL:
        return "background-color: #FFEDD5; color: #9A3412; font-weight: 700;"
    if val == STATUS_WARNING:
        return "background-color: #FEF3C7; color: #92400E; font-weight: 600;"
    if val == STATUS_SAFE:
        return "background-color: #CCFBF1; color: #115E59; font-weight: 600;"
    return ""


def style_stock_cell(val: int) -> str:
    """Highlight low-stock quantities softly."""
    if val < LOW_STOCK_THRESHOLD:
        return "background-color: #EDE9FE; color: #5B21B6; font-weight: 700;"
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
df_all = load_batches()

# ---------------------------------------------------------------------------
# Sidebar Navigation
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
        options=["Dashboard", "Inventory Table", "Add New Batch", "Manage & Update"],
        label_visibility="collapsed",
    )

    st.divider()

    # Quick live snapshot in sidebar
    if not df_all.empty:
        n_exp = int((df_all["status"] == STATUS_EXPIRED).sum())
        n_crit = int((df_all["status"] == STATUS_CRITICAL).sum())
        n_low = int((df_all["quantity"] < LOW_STOCK_THRESHOLD).sum())
        st.markdown(
            f"""
            <div style="background: rgba(255,255,255,0.08); border-radius: 10px; padding: 0.75rem 0.9rem; font-size: 0.82rem;">
                <div style="font-weight: 700; margin-bottom: 0.45rem; color: #FFFFFF;">Live Alerts Snapshot</div>
                <div style="margin-bottom: 0.25rem;">🔴 Expired: <strong>{n_exp}</strong></div>
                <div style="margin-bottom: 0.25rem;">🟠 Critical (≤30d): <strong>{n_crit}</strong></div>
                <div>🟣 Low Stock (&lt;{LOW_STOCK_THRESHOLD}): <strong>{n_low}</strong></div>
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
    low_stock_count = int((df_all["quantity"] < LOW_STOCK_THRESHOLD).sum())
    alerts_total = int(
        ((df_all["status"] == STATUS_EXPIRED) | (df_all["quantity"] < LOW_STOCK_THRESHOLD)).sum()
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
                "Expiring Soon (≤ 90 Days)",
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
                f"{expired_count} Expired · {low_stock_count} Low Stock (<{LOW_STOCK_THRESHOLD})",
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
            height=330,
            margin=dict(l=16, r=16, t=18, b=16),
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
            """
            <div class="pt-card">
                <div class="pt-section-title">Batch Expiry Status Breakdown</div>
                <div class="pt-section-sub">Distribution of batches by remaining shelf life</div>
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

    # Action Required Table (Expired & Critical batches)
    action_df = df_all[df_all["status"].isin([STATUS_EXPIRED, STATUS_CRITICAL])].copy()
    action_df = action_df.sort_values(["days_left", "quantity"], ascending=[True, True])

    st.markdown(
        f"""
        <div class="pt-card">
            <div class="pt-section-title">🚨 Action Required — Expired &amp; Critical Batches</div>
            <div class="pt-section-sub">
                Immediate review needed for <strong>{len(action_df)}</strong> batch(es) that are past expiry or expiring within {CRITICAL_DAYS} days.
                Value at risk: <strong>{format_inr(float(action_df['total_value'].sum()))}</strong>
            </div>
        """,
        unsafe_allow_html=True,
    )

    if action_df.empty:
        st.success("All batches are currently beyond the 30-day critical threshold.")
    else:
        display_action = action_df[
            [
                "batch_code",
                "medicine_name",
                "category",
                "quantity",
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
                f"Low Stock (<{LOW_STOCK_THRESHOLD})", value=False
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
        filtered = filtered[filtered["quantity"] < LOW_STOCK_THRESHOLD]

    # Status legend + summary + CSV download
    m1, m2 = st.columns([2.2, 1], vertical_alignment="center")
    with m1:
        st.markdown(
            f"""
            <div style="margin: 0.35rem 0 0.5rem 0;">
                <span class="status-pill pill-expired">Expired (&lt;0d)</span>
                <span class="status-pill pill-critical">Critical (≤{CRITICAL_DAYS}d)</span>
                <span class="status-pill pill-warning">Warning (≤{WARNING_DAYS}d)</span>
                <span class="status-pill pill-safe">Safe (&gt;{WARNING_DAYS}d)</span>
                <span class="status-pill pill-low">Low Stock (&lt;{LOW_STOCK_THRESHOLD})</span>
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
# PAGE 3: ADD NEW BATCH
# ---------------------------------------------------------------------------
elif page == "Add New Batch":
    render_header(
        "Register New Pharmaceutical Batch",
        "Add verified batch records with automatic expiry calculation and validation checks.",
        "Data Entry",
    )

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
                    f"— Status: **{classify_status(days_remaining)}** ({days_remaining:+d} days)."
                )
            except sqlite3.IntegrityError:
                st.error("A batch with that Batch Code already exists.")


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
                st.success(f"Batch **`{selected_code}`** updated successfully.")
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
                    Deleting a batch permanently removes it from the SQLite database.
                    This action cannot be undone.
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

