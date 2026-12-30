"""
PharmaTrack — Batch & Expiry Inventory Management System
A single-folder Streamlit + SQLite web application for pharmaceutical
batch tracking, expiry risk monitoring, FEFO dispatch, quarantine control,
restock PO suggestions, bulk CSV imports, audit logging, and PDF compliance reports.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import qrcode
import streamlit as st
from fpdf import FPDF
from PIL import Image, ImageDraw, ImageFont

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
STATUS_QUARANTINED = "Quarantined"

AUDIT_ACTIONS = [
    "ADD",
    "UPDATE",
    "DELETE",
    "BULK_UPLOAD",
    "DISPATCH",
    "QUARANTINE",
    "RELEASE_QUARANTINE",
    "TRANSFER",
    "CLEARANCE",
    "PDF_EXPORT",
]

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
LOGO_PATH = BASE_DIR / "logo.png"


def _load_logo_b64() -> Optional[str]:
    """Return base64-encoded logo.png contents if present, otherwise None."""
    if os.path.exists(LOGO_PATH):
        try:
            with open(LOGO_PATH, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")
        except OSError:
            return None
    return None


st.set_page_config(
    page_title="PharmaTrack — Batch & Expiry Inventory Suite",
    page_icon=str(LOGO_PATH) if os.path.exists(LOGO_PATH) else "💊",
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
    footer {visibility: hidden; display: none;}
    div[data-testid="stFooter"] {display: none;}
    a.anchor-link { display: none !important; }
    .block-container {
        padding-top: 0.85rem;
        padding-bottom: 1.5rem;
        max-width: 1400px;
    }

    /* Subtle app-wide footer caption */
    .pt-footer {
        text-align: center;
        color: #94A3B8;
        font-size: 0.78rem;
        margin-top: 2rem;
        padding-top: 0.9rem;
        border-top: 1px solid #E2E8F0;
        letter-spacing: 0.01em;
    }

    /* Floating Bottom-Right PharmaTrack Copilot Button (above "Manage app") */
    .st-key-floating_copilot_btn {
        position: fixed !important;
        bottom: 64px !important;
        right: 24px !important;
        z-index: 9999 !important;
        width: auto !important;
    }
    .st-key-floating_copilot_btn button {
        background: linear-gradient(135deg, #0B3A63 0%, #0D9488 100%) !important;
        color: #FFFFFF !important;
        border: 1px solid rgba(255, 255, 255, 0.25) !important;
        border-radius: 999px !important;
        padding: 0.6rem 1.25rem !important;
        font-weight: 700 !important;
        font-size: 0.9rem !important;
        box-shadow: 0 8px 24px rgba(11, 58, 99, 0.28) !important;
        transition: transform 0.18s ease, box-shadow 0.2s ease !important;
    }
    .st-key-floating_copilot_btn button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 12px 28px rgba(11, 58, 99, 0.38) !important;
    }
    .st-key-floating_copilot_btn button p,
    .st-key-floating_copilot_btn button span,
    .st-key-floating_copilot_btn button div {
        color: #FFFFFF !important;
    }
    .copilot-badge-online {
        display: inline-block;
        background: #CCFBF1;
        color: #115E59;
        border: 1px solid #5EEAD4;
        border-radius: 999px;
        padding: 0.1rem 0.5rem;
        font-size: 0.7rem;
        font-weight: 700;
    }
    .copilot-badge-offline {
        display: inline-block;
        background: #E2E8F0;
        color: #334155;
        border: 1px solid #CBD5E1;
        border-radius: 999px;
        padding: 0.1rem 0.5rem;
        font-size: 0.7rem;
        font-weight: 700;
    }

    /* Sidebar styling */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0B3A63 0%, #0D4A75 55%, #0B5F66 100%);
        color: #FFFFFF;
        border-right: 1px solid rgba(255, 255, 255, 0.08);
    }
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown span:not(.pt-keep-color),
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] .stRadio label div p {
        color: #E6F0FA !important;
    }
    section[data-testid="stSidebar"] .pt-sidebar-brand .pt-pharma {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
    }
    section[data-testid="stSidebar"] .pt-sidebar-brand .pt-track {
        color: #2DD4BF !important;
        -webkit-text-fill-color: #2DD4BF !important;
    }
    section[data-testid="stSidebar"] .pt-sidebar-sub {
        color: #5EEAD4 !important;
        -webkit-text-fill-color: #5EEAD4 !important;
    }
    section[data-testid="stSidebar"] .stRadio label p {
        font-size: 15px !important;
        font-weight: 500 !important;
    }
    section[data-testid="stSidebar"] .stRadio div[role="radiogroup"] {
        gap: 8px !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label {
        background: rgba(255, 255, 255, 0.06);
        border: 1px solid rgba(255, 255, 255, 0.10);
        border-radius: 10px;
        padding: 0.5rem 0.85rem;
        margin-bottom: 0.4rem;
        transition: background-color 0.2s ease, border-color 0.2s ease, transform 0.15s ease;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {
        background: rgba(255, 255, 255, 0.18);
        border-color: rgba(255, 255, 255, 0.35);
        transform: translateX(2px);
    }
    section[data-testid="stSidebar"] hr {
        border-color: rgba(255, 255, 255, 0.16);
    }
    /* Sidebar action buttons (e.g., Logout) */
    section[data-testid="stSidebar"] div[data-testid="stButton"] button {
        background-color: rgba(11, 58, 99, 0.45) !important;
        color: #FFFFFF !important;
        border: 1px solid rgba(255, 255, 255, 0.22) !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
        transition: all 0.2s ease !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stButton"] button:hover,
    section[data-testid="stSidebar"] div[data-testid="stButton"] button:focus {
        background-color: rgba(255, 255, 255, 0.16) !important;
        border-color: rgba(255, 255, 255, 0.45) !important;
        color: #FFFFFF !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stButton"] button p,
    section[data-testid="stSidebar"] div[data-testid="stButton"] button span,
    section[data-testid="stSidebar"] div[data-testid="stButton"] button div {
        color: #FFFFFF !important;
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
        transition: transform 0.18s ease, box-shadow 0.22s ease, border-color 0.22s ease;
    }
    .kpi-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 10px 24px rgba(11, 58, 99, 0.10);
        border-color: #CBD5E1;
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
    .pill-quarantined { background: #F3E8FF; color: #6B21A8; border: 1px solid #C084FC; }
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
    """Return ordered expiry status labels reflecting the live warning window."""
    warning_label = f"Warning (≤{warning_days}d)"
    safe_label = f"Safe (>{warning_days}d)"
    return STATUS_EXPIRED, STATUS_CRITICAL, warning_label, safe_label


def get_status_colors(warning_label: str, safe_label: str) -> dict[str, str]:
    """Return consistent clinical palette mapped to active status labels."""
    return {
        STATUS_EXPIRED: "#DC2626",      # Clinical Red
        STATUS_CRITICAL: "#EA580C",     # Alert Orange
        warning_label: "#D97706",       # Amber
        safe_label: "#0D9488",          # Healthcare Teal
        STATUS_QUARANTINED: "#7C3AED",  # Recall Purple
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
        records.append((code, name, cat, mfr, qty, price, mfg_date, exp_date, supplier, now_str, 0))
    return records


def init_db() -> None:
    """Create tables if missing, migrate quarantined column safely, and seed when empty."""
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
                last_updated TEXT NOT NULL,
                quarantined INTEGER DEFAULT 0
            )
            """
        )
        # Safe migration for existing databases created before quarantine support
        try:
            conn.execute(
                "ALTER TABLE batches ADD COLUMN quarantined INTEGER DEFAULT 0"
            )
        except sqlite3.OperationalError:
            pass

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                action TEXT NOT NULL,
                batch_code TEXT NOT NULL,
                details TEXT NOT NULL,
                username TEXT DEFAULT 'system'
            )
            """
        )
        # Safe migration for existing audit_logs created before RBAC
        try:
            conn.execute(
                "ALTER TABLE audit_logs ADD COLUMN username TEXT DEFAULT 'system'"
            )
        except sqlite3.OperationalError:
            pass

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL
            )
            """
        )
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count == 0:
            demo_users = [
                ("admin", hash_password("admin123"), "Admin"),
                ("staff", hash_password("staff123"), "Staff"),
            ]
            conn.executemany(
                """
                INSERT INTO users (username, password_hash, role)
                VALUES (?, ?, ?)
                """,
                demo_users,
            )

        count = conn.execute("SELECT COUNT(*) FROM batches").fetchone()[0]
        if count == 0:
            conn.executemany(
                """
                INSERT INTO batches (
                    batch_code, medicine_name, category, manufacturer,
                    quantity, unit_price, manufacture_date, expiry_date,
                    supplier, last_updated, quarantined
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                _build_seed_records(),
            )

        audit_count = conn.execute("SELECT COUNT(*) FROM audit_logs").fetchone()[0]
        if audit_count == 0:
            now = datetime.now()
            seed_logs = [
                (
                    (now - timedelta(days=7, hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
                    "admin",
                    "BULK_UPLOAD",
                    "SYSTEM",
                    "Initial baseline import: 25 pharmaceutical batches loaded across 6 categories (₹3,40,200.00 valuation)",
                ),
                (
                    (now - timedelta(days=5, hours=4)).strftime("%Y-%m-%d %H:%M:%S"),
                    "admin",
                    "ADD",
                    "PT-IN-2003",
                    "Registered Insulin Glargine 100 IU/mL (34 units, Biocon Biologics)",
                ),
                (
                    (now - timedelta(days=3, hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
                    "staff",
                    "DISPATCH",
                    "PT-AN-4005",
                    "FEFO dispatch preview verified for Aceclofenac + Paracetamol",
                ),
                (
                    (now - timedelta(days=1, hours=3)).strftime("%Y-%m-%d %H:%M:%S"),
                    "admin",
                    "UPDATE",
                    "PT-AB-1001",
                    "Flagged expired batch for QA review (Amoxicillin 500mg Capsules)",
                ),
                (
                    now.strftime("%Y-%m-%d %H:%M:%S"),
                    "admin",
                    "PDF_EXPORT",
                    "REPORT",
                    "Generated Executive Compliance Summary PDF snapshot",
                ),
            ]
            conn.executemany(
                """
                INSERT INTO audit_logs (timestamp, username, action, batch_code, details)
                VALUES (?, ?, ?, ?, ?)
                """,
                seed_logs,
            )
        conn.commit()


def hash_password(password: str, salt: Optional[str] = None) -> str:
    """Hash a password using salted SHA-256 (stored as salt$hexdigest)."""
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.sha256(f"{salt}{password}".encode("utf-8")).hexdigest()
    return f"{salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored salted SHA-256 hash."""
    if "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    actual_digest = hashlib.sha256(f"{salt}{password}".encode("utf-8")).hexdigest()
    return hmac.compare_digest(actual_digest, expected_digest)


def authenticate_user(username: str, password: str) -> Optional[dict]:
    """Authenticate a user via parameterized SQL and salted SHA-256 verification."""
    clean_user = username.strip()
    if not clean_user or not password:
        return None
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role FROM users WHERE LOWER(username) = LOWER(?)",
            (clean_user,),
        ).fetchone()
    if row and verify_password(password, str(row["password_hash"])):
        return {"username": str(row["username"]), "role": str(row["role"])}
    return None


def _current_username() -> str:
    """Return the currently logged-in username from session state, or 'system'."""
    try:
        user = st.session_state.get("username")
        return str(user) if user else "system"
    except Exception:
        return "system"


def log_audit_event(
    action: str,
    batch_code: str,
    details: str,
    conn: Optional[sqlite3.Connection] = None,
    username: Optional[str] = None,
) -> None:
    """Record an activity entry in audit_logs using a parameterized SQL query."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    actor = username if username else _current_username()
    if conn is not None:
        conn.execute(
            """
            INSERT INTO audit_logs (timestamp, action, batch_code, details, username)
            VALUES (?, ?, ?, ?, ?)
            """,
            (timestamp, action, batch_code, details, actor),
        )
    else:
        with get_connection() as local_conn:
            local_conn.execute(
                """
                INSERT INTO audit_logs (timestamp, action, batch_code, details, username)
                VALUES (?, ?, ?, ?, ?)
                """,
                (timestamp, action, batch_code, details, actor),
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
                   supplier, last_updated, COALESCE(quarantined, 0) AS quarantined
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
    """Attach computed expiry, quarantine, valuation, and stock-flag columns."""
    if df_raw.empty:
        return df_raw.copy()

    df = df_raw.copy()
    today = pd.Timestamp(date.today())
    exp_dates = pd.to_datetime(df["expiry_date"], errors="coerce")
    df["days_left"] = (exp_dates - today).dt.days.fillna(0).astype(int)
    df["quarantined"] = df["quarantined"].fillna(0).astype(int)
    df["expiry_status"] = df["days_left"].apply(lambda d: classify_status(d, warning_days))
    df["status"] = df.apply(
        lambda r: STATUS_QUARANTINED if int(r["quarantined"]) == 1 else r["expiry_status"],
        axis=1,
    )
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
            SELECT id, timestamp, COALESCE(username, 'system') AS username,
                   action, batch_code, details
            FROM audit_logs
            ORDER BY id DESC
            """,
            conn,
        )
    return df


def generate_qr_label_png(
    batch_code: str,
    medicine_name: str,
    expiry_date: str,
    quantity: int,
) -> bytes:
    """Generate a printable PNG pharmacy batch label containing a QR code and key text."""
    payload = (
        f"Batch Code: {batch_code}\n"
        f"Medicine: {medicine_name}\n"
        f"Expiry Date: {expiry_date}\n"
        f"Quantity: {int(quantity)} units"
    )
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    qr_img = qr.make_image(fill_color="#0B3A63", back_color="white").convert("RGB")

    # Build printable label canvas around QR code
    qr_w, qr_h = qr_img.size
    canvas_w = max(qr_w + 60, 380)
    canvas_h = qr_h + 135
    label = Image.new("RGB", (canvas_w, canvas_h), "#FFFFFF")
    draw = ImageDraw.Draw(label)

    # Top corporate bar
    draw.rectangle([0, 0, canvas_w, 34], fill="#0B3A63")
    draw.rectangle([0, 34, canvas_w, 38], fill="#0D9488")

    try:
        font_title = ImageFont.truetype("arialbd.ttf", 14)
        font_bold = ImageFont.truetype("arialbd.ttf", 13)
        font_reg = ImageFont.truetype("arial.ttf", 12)
    except OSError:
        font_title = ImageFont.load_default()
        font_bold = font_title
        font_reg = font_title

    draw.text((14, 9), "PHARMATRACK  |  BATCH LABEL", fill="#FFFFFF", font=font_title)

    # Center QR code
    qr_x = (canvas_w - qr_w) // 2
    qr_y = 48
    label.paste(qr_img, (qr_x, qr_y))

    # Batch details footer
    text_y = qr_y + qr_h + 10
    med_short = medicine_name if len(medicine_name) <= 36 else medicine_name[:33] + "..."
    draw.text((18, text_y), f"Batch: {batch_code}", fill="#0B3A63", font=font_bold)
    draw.text((18, text_y + 20), f"Medicine: {med_short}", fill="#0F172A", font=font_reg)
    draw.text(
        (18, text_y + 39),
        f"Expiry: {expiry_date}   |   Qty: {int(quantity):,} units",
        fill="#334155",
        font=font_reg,
    )

    # Outer border
    draw.rectangle([1, 1, canvas_w - 2, canvas_h - 2], outline="#CBD5E1", width=2)

    buf = io.BytesIO()
    label.save(buf, format="PNG")
    return buf.getvalue()


def render_login_screen() -> None:
    """Render a calm, clinical-minimal SaaS split-screen RBAC login gate."""
    st.markdown(
        """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

            /* Hide sidebar & default Streamlit chrome on login view */
            section[data-testid="stSidebar"] { display: none !important; }
            header[data-testid="stHeader"] {
                background: transparent !important;
                height: 0 !important;
                min-height: 0 !important;
            }
            div[data-testid="stToolbar"] { display: none !important; }
            #MainMenu, footer, div[data-testid="stFooter"] { display: none !important; }
            a.anchor-link { display: none !important; }

            /* Light-clinical airy background with subtle mint/slate radial wash */
            .stApp {
                background:
                    radial-gradient(760px circle at 8% 10%, rgba(13, 148, 136, 0.06) 0%, rgba(13, 148, 136, 0) 60%),
                    #F4F7FA !important;
                min-height: 100vh !important;
            }
            /* Scope webfont ONLY to text elements so Material Symbols icons never break */
            .stApp h1, .stApp h2, .stApp h3, .stApp p, .stApp label, .stApp input, .stApp button,
            .pt-showcase, .pt-demo-strip, .pt-login-footer {
                font-family: 'Plus Jakarta Sans', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            }
            .block-container {
                max-width: 1100px !important;
                padding-top: 2rem !important;
                padding-bottom: 1rem !important;
            }

            /* Left showcase column */
            .pt-showcase {
                padding: 0.4rem 0.75rem 0.4rem 0;
                color: #0F172A !important;
            }
            .pt-login-kicker {
                font-size: 0.73rem !important;
                font-weight: 700 !important;
                letter-spacing: 0.12em !important;
                text-transform: uppercase !important;
                color: #64748B !important;
                margin-top: 0 !important;
                margin-bottom: 10px !important;
            }
            .pt-showcase h1.pt-login-headline {
                font-size: 2.35rem !important;
                font-weight: 800 !important;
                line-height: 1.13 !important;
                letter-spacing: -0.03em !important;
                color: #0F172A !important;
                margin: 0 0 0.7rem 0 !important;
                padding: 0 !important;
            }
            .pt-showcase h1.pt-login-headline .pt-teal-accent {
                color: #0F766E !important;
            }
            .pt-showcase p.pt-login-sub {
                font-size: 0.95rem !important;
                line-height: 1.55 !important;
                color: #475569 !important;
                margin: 0 0 1.25rem 0 !important;
                max-width: 470px !important;
            }

            /* Minimal clinical feature rows */
            .pt-feature-row {
                display: flex;
                align-items: flex-start;
                gap: 0.85rem;
                margin-bottom: 0.82rem;
                max-width: 470px;
            }
            .pt-feature-icon {
                width: 38px;
                height: 38px;
                border-radius: 10px;
                background: #E6F4F1;
                display: flex;
                align-items: center;
                justify-content: center;
                flex-shrink: 0;
                margin-top: 2px;
            }
            .pt-feature-title {
                font-size: 0.92rem !important;
                font-weight: 700 !important;
                color: #0F172A !important;
                margin: 0 0 0.16rem 0 !important;
            }
            .pt-feature-desc {
                font-size: 0.83rem !important;
                color: #64748B !important;
                margin: 0 !important;
                line-height: 1.45 !important;
            }

            /* Right column clean clinical white sign-in card */
            div[data-testid="stForm"] {
                background: #FFFFFF !important;
                border: 1px solid #E2E8F0 !important;
                border-radius: 16px !important;
                padding: 1.65rem 1.85rem 1.35rem 1.85rem !important;
                box-shadow: 0 12px 32px -8px rgba(15, 23, 42, 0.08) !important;
                width: 100% !important;
                box-sizing: border-box !important;
            }
            div[data-testid="stForm"] label p {
                color: #334155 !important;
                font-weight: 600 !important;
                font-size: 0.83rem !important;
            }
            div[data-testid="stForm"] input {
                border-radius: 9px !important;
                border: 1px solid #CBD5E1 !important;
                background-color: #FFFFFF !important;
                color: #0F172A !important;
                padding: 0.56rem 0.78rem !important;
                font-size: 0.92rem !important;
                transition: border-color 0.15s ease, box-shadow 0.15s ease !important;
            }
            div[data-testid="stForm"] input:focus {
                border-color: #0F766E !important;
                box-shadow: 0 0 0 3px rgba(15, 118, 110, 0.14) !important;
                outline: none !important;
            }
            /* Solid refined deep slate primary submit button */
            div[data-testid="stForm"] button[kind="primaryFormSubmit"],
            div[data-testid="stForm"] div[data-testid="stFormSubmitButton"] button {
                background: #0F172A !important;
                color: #FFFFFF !important;
                border: none !important;
                border-radius: 9px !important;
                padding: 0.68rem 1rem !important;
                font-weight: 600 !important;
                font-size: 0.92rem !important;
                letter-spacing: 0.01em !important;
                box-shadow: none !important;
                transition: background-color 0.15s ease !important;
                margin-top: 0.45rem !important;
            }
            div[data-testid="stForm"] button[kind="primaryFormSubmit"]:hover,
            div[data-testid="stForm"] div[data-testid="stFormSubmitButton"] button:hover {
                background: #0F766E !important;
            }
            div[data-testid="stForm"] div[data-testid="stFormSubmitButton"] button p,
            div[data-testid="stForm"] div[data-testid="stFormSubmitButton"] button span {
                color: #FFFFFF !important;
            }

            /* Subtle light-slate Demo Credentials box */
            .pt-demo-strip {
                width: 100% !important;
                box-sizing: border-box !important;
                background: #EEF2F6 !important;
                border: 1px solid #E2E8F0 !important;
                border-radius: 12px !important;
                padding: 0.85rem 1.05rem !important;
                margin-top: 0.85rem !important;
                color: #475569 !important;
                font-size: 0.81rem !important;
            }
            .pt-demo-strip-title {
                font-size: 0.69rem !important;
                font-weight: 700 !important;
                text-transform: uppercase !important;
                letter-spacing: 0.08em !important;
                color: #64748B !important;
                margin-bottom: 0.45rem !important;
            }
            .pt-demo-row {
                display: flex;
                align-items: center;
                justify-content: space-between;
                gap: 0.5rem;
                margin-bottom: 0.3rem;
                color: #334155 !important;
            }
            .pt-demo-row:last-child { margin-bottom: 0; }
            .pt-cred-pill {
                font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace !important;
                background: #0F172A !important;
                color: #FFFFFF !important;
                padding: 0.16rem 0.5rem !important;
                border-radius: 6px !important;
                font-size: 0.76rem !important;
                font-weight: 600 !important;
            }
            .pt-login-footer {
                text-align: center;
                color: #94A3B8 !important;
                font-size: 0.78rem !important;
                margin-top: 2.6rem !important;
                letter-spacing: 0.01em !important;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )

    left_col, right_col = st.columns([1.15, 1], gap="large", vertical_alignment="center")

    logo_html = (
        '<div style="font-size:24px; font-weight:800; color:#0F172A; '
        'letter-spacing:-0.02em; margin-bottom:14px;">'
        'Pharma<span style="color:#0F766E;">Track</span></div>'
    )

    with left_col:
        st.markdown(
            f"""
            <div class="pt-showcase">
                {logo_html}
                <div class="pt-login-kicker">PHARMATRACK INVENTORY SUITE</div>
                <h1 class="pt-login-headline">
                    Smarter Pharmaceutical<br/>
                    <span class="pt-teal-accent">Batch &amp; Expiry Control.</span>
                </h1>
                <p class="pt-login-sub">
                    Prevent expiry losses, automate FEFO dispatch, recover near-expiry value,
                    and query live stock with confidence.
                </p>
                <div class="pt-feature-row">
                    <div class="pt-feature-icon">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#0D9488" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                            <polygon points="12 2 2 7 12 12 22 7 12 2"></polygon>
                            <polyline points="2 17 12 22 22 17"></polyline>
                            <polyline points="2 12 12 17 22 12"></polyline>
                        </svg>
                    </div>
                    <div>
                        <div class="pt-feature-title">FEFO Dispatch Engine</div>
                        <div class="pt-feature-desc">Automatically prioritizes earliest-expiring stock and blocks quarantined batches.</div>
                    </div>
                </div>
                <div class="pt-feature-row">
                    <div class="pt-feature-icon">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#0D9488" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                            <polyline points="23 4 23 10 17 10"></polyline>
                            <polyline points="1 20 1 14 7 14"></polyline>
                            <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path>
                        </svg>
                    </div>
                    <div>
                        <div class="pt-feature-title">Near-Expiry Recovery</div>
                        <div class="pt-feature-desc">Tiered clearance pricing and inter-branch transfer matching.</div>
                    </div>
                </div>
                <div class="pt-feature-row">
                    <div class="pt-feature-icon">
                        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#0D9488" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                            <polyline points="4 17 10 11 4 5"></polyline>
                            <line x1="12" y1="19" x2="20" y2="19"></line>
                        </svg>
                    </div>
                    <div>
                        <div class="pt-feature-title">Intelligent Inventory Copilot</div>
                        <div class="pt-feature-desc">Natural-language queries backed by live, read-only SQL.</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with right_col:
        with st.form("login_form"):
            st.markdown(
                """
                <div style="margin-bottom: 1.05rem;">
                    <div style="font-size: 1.45rem; font-weight: 800; color: #0F172A; letter-spacing: -0.025em; margin-bottom: 0.22rem;">
                        Welcome back
                    </div>
                    <div style="font-size: 0.86rem; color: #64748B;">
                        Sign in with your authorized PharmaTrack credentials.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            username_input = st.text_input("Username", placeholder="Enter username")
            password_input = st.text_input(
                "Password", type="password", placeholder="Enter password"
            )
            login_submitted = st.form_submit_button(
                "Sign In",
                type="primary",
                width="stretch",
            )
            st.markdown(
                '<div style="text-align:center; font-size:0.78rem; color:#94A3B8; margin-top:0.6rem;">'
                "Need access? Contact your system administrator.</div>",
                unsafe_allow_html=True,
            )

        if login_submitted:
            user = authenticate_user(username_input, password_input)
            if user:
                st.session_state["authenticated"] = True
                st.session_state["username"] = user["username"]
                st.session_state["role"] = user["role"]
                st.rerun()
            else:
                st.error("Invalid username or password. Please try again.")

        st.markdown(
            """
            <div class="pt-demo-strip">
                <div class="pt-demo-strip-title">Demo Evaluation Credentials</div>
                <div class="pt-demo-row">
                    <span><strong>Admin</strong> &nbsp;<span style="color:#64748B;">(Full Access)</span></span>
                    <span class="pt-cred-pill">admin / admin123</span>
                </div>
                <div class="pt-demo-row">
                    <span><strong>Staff</strong> &nbsp;<span style="color:#64748B;">(Core Ops)</span></span>
                    <span class="pt-cred-pill">staff / staff123</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        '<div class="pt-login-footer" style="margin-top:18px !important; padding-bottom:8px !important;">'
        '<span style="color:#10B981;">●</span> System Operational &nbsp;&bull;&nbsp; '
        'PharmaTrack Batch &amp; Expiry Suite &nbsp;&bull;&nbsp; RBAC Secured</div>',
        unsafe_allow_html=True,
    )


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
                supplier, last_updated, quarantined
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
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
    records = [(*row, now_str, 0) for row in valid_rows]
    with get_connection() as conn:
        if records:
            conn.executemany(
                """
                INSERT INTO batches (
                    batch_code, medicine_name, category, manufacturer,
                    quantity, unit_price, manufacture_date, expiry_date,
                    supplier, last_updated, quarantined
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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


def set_batch_quarantine(batch_code: str, quarantined: bool) -> None:
    """Toggle quarantine status for a batch and log QUARANTINE / RELEASE_QUARANTINE."""
    flag = 1 if quarantined else 0
    action = "QUARANTINE" if quarantined else "RELEASE_QUARANTINE"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        row = conn.execute(
            "SELECT medicine_name, quantity FROM batches WHERE batch_code = ?",
            (batch_code,),
        ).fetchone()
        conn.execute(
            """
            UPDATE batches
            SET quarantined = ?, last_updated = ?
            WHERE batch_code = ?
            """,
            (flag, now_str, batch_code),
        )
        med_name = row["medicine_name"] if row else batch_code
        qty = int(row["quantity"]) if row else 0
        if quarantined:
            details = f"Placed {med_name} on recall/quarantine hold (Qty: {qty}; excluded from FEFO dispatch)"
        else:
            details = f"Released {med_name} from quarantine back to active inventory (Qty: {qty})"
        log_audit_event(
            action=action,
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


def compute_fefo_plan(
    eligible_df: pd.DataFrame,
    requested_qty: int,
) -> tuple[list[dict], int]:
    """
    Build a First-Expired, First-Out (FEFO) deduction plan from eligible batches
    (non-expired, non-quarantined, quantity > 0).
    Returns (allocations_list, remaining_shortfall).
    """
    if eligible_df.empty or requested_qty <= 0:
        return [], max(0, int(requested_qty))

    sorted_df = eligible_df.sort_values(
        by=["expiry_date", "batch_code"], ascending=[True, True]
    )
    remaining = int(requested_qty)
    allocations: list[dict] = []

    for _, row in sorted_df.iterrows():
        if remaining <= 0:
            break
        avail = int(row["quantity"])
        if avail <= 0:
            continue
        deduct = min(avail, remaining)
        unit_price = float(row["unit_price"])
        allocations.append(
            {
                "batch_code": str(row["batch_code"]),
                "medicine_name": str(row["medicine_name"]),
                "expiry_date": str(row["expiry_date"]),
                "days_left": int(row["days_left"]),
                "available_qty": avail,
                "deduct_qty": deduct,
                "remaining_qty": avail - deduct,
                "unit_price": unit_price,
                "dispatch_value": round(deduct * unit_price, 2),
            }
        )
        remaining -= deduct

    return allocations, remaining


def execute_fefo_dispatch(allocations: list[dict], medicine_name: str) -> None:
    """Atomically deduct stock for each FEFO batch and log DISPATCH entries."""
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with get_connection() as conn:
        for item in allocations:
            cursor = conn.execute(
                """
                UPDATE batches
                SET quantity = quantity - ?, last_updated = ?
                WHERE batch_code = ? AND quantity >= ? AND COALESCE(quarantined, 0) = 0
                """,
                (item["deduct_qty"], now_str, item["batch_code"], item["deduct_qty"]),
            )
            if cursor.rowcount != 1:
                conn.rollback()
                raise ValueError(
                    f"Insufficient or quarantined stock for batch {item['batch_code']}. Please refresh and try again."
                )
            log_audit_event(
                action="DISPATCH",
                batch_code=item["batch_code"],
                details=(
                    f"FEFO dispatch of {item['deduct_qty']} units of {medicine_name} | "
                    f"Stock: {item['available_qty']} → {item['remaining_qty']} | "
                    f"Expiry: {item['expiry_date']} | Value: ₹{item['dispatch_value']:,.2f}"
                ),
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
    """Validate an uploaded DataFrame for bulk batch import."""
    valid_rows: list[tuple] = []
    issues: list[dict] = []
    seen_in_file: set[str] = set()

    for idx, row in upload_df.iterrows():
        row_num = int(idx) + 2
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


# ---------------------------------------------------------------------------
# PDF Compliance Report Builder (fpdf2)
# ---------------------------------------------------------------------------
def _pdf_safe(text: object) -> str:
    """Convert Unicode symbols to Latin-1 safe text for core PDF fonts."""
    s = str(text)
    replacements = {
        "₹": "INR ",
        "≤": "<=",
        "≥": ">=",
        "→": "->",
        "—": "-",
        "–": "-",
        "·": "|",
        "’": "'",
        "“": '"',
        "”": '"',
    }
    for src, dst in replacements.items():
        s = s.replace(src, dst)
    return s.encode("latin-1", "replace").decode("latin-1")


def _format_inr_ascii(value: float) -> str:
    """Format INR currency cleanly without the ₹ glyph for core PDF fonts."""
    return _pdf_safe(format_inr(value))


def build_compliance_pdf(
    df_all: pd.DataFrame,
    action_df: pd.DataFrame,
    warning_days: int,
    low_stock_threshold: int,
) -> bytes:
    """Generate a formatted PharmaTrack Compliance & Expiry Risk PDF report."""
    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    # Header banner
    pdf.set_fill_color(11, 58, 99)
    pdf.rect(10, 10, 277, 22, style="F")
    pdf.set_xy(15, 13.5)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 7, "PharmaTrack - Compliance & Expiry Risk Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(15)
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(220, 235, 248)
    pdf.cell(
        0,
        6,
        _pdf_safe(
            f"Generated: {datetime.now().strftime('%d %b %Y %H:%M')}  |  "
            f"Low Stock Threshold: <{low_stock_threshold} units  |  "
            f"Warning Window: <= {warning_days} days"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    # KPI Summary Cards
    total_batches = len(df_all)
    total_value = float(df_all["total_value"].sum()) if not df_all.empty else 0.0
    value_at_risk = float(action_df["total_value"].sum()) if not action_df.empty else 0.0
    expired_count = int((df_all["expiry_status"] == STATUS_EXPIRED).sum()) if not df_all.empty else 0
    critical_count = int((df_all["expiry_status"] == STATUS_CRITICAL).sum()) if not df_all.empty else 0
    quarantined_count = int((df_all["quarantined"] == 1).sum()) if not df_all.empty else 0

    kpis = [
        ("TOTAL BATCHES", str(total_batches), (15, 76, 129)),
        ("TOTAL INVENTORY VALUE", _format_inr_ascii(total_value), (13, 148, 136)),
        ("VALUE AT RISK", _format_inr_ascii(value_at_risk), (217, 119, 6)),
        (
            "EXPIRED / CRITICAL / QUARANTINED",
            f"{expired_count} / {critical_count} / {quarantined_count}",
            (220, 38, 38),
        ),
    ]

    pdf.ln(9)
    card_w = 66.25
    gap = 4.0
    start_x = 10.0
    y_top = pdf.get_y()
    for i, (label, value, color) in enumerate(kpis):
        x = start_x + i * (card_w + gap)
        pdf.set_fill_color(248, 250, 252)
        pdf.set_draw_color(226, 232, 240)
        pdf.rect(x, y_top, card_w, 19, style="DF")
        pdf.set_fill_color(*color)
        pdf.rect(x, y_top, card_w, 2.2, style="F")
        pdf.set_xy(x + 3, y_top + 4)
        pdf.set_font("Helvetica", "B", 7.2)
        pdf.set_text_color(100, 116, 139)
        pdf.cell(card_w - 6, 4, _pdf_safe(label))
        pdf.set_xy(x + 3, y_top + 9.5)
        pdf.set_font("Helvetica", "B", 11.5)
        pdf.set_text_color(15, 23, 42)
        pdf.cell(card_w - 6, 6.5, _pdf_safe(value))

    pdf.set_y(y_top + 25)

    # Action Required Table
    pdf.set_font("Helvetica", "B", 11.5)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(
        0,
        7,
        _pdf_safe(
            f"Action Required Batches ({len(action_df)} records - Expired, Critical, Quarantined, or Low Stock)"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(1.5)

    headers = [
        ("Batch Code", 28),
        ("Medicine Name", 62),
        ("Category", 30),
        ("Qty", 18),
        ("Value (INR)", 32),
        ("Expiry Date", 27),
        ("Days Left", 20),
        ("Status", 30),
        ("Supplier", 30),
    ]

    def _draw_table_header() -> None:
        pdf.set_fill_color(15, 76, 129)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 8.2)
        for text, width in headers:
            pdf.cell(width, 7.5, text, border=1, align="C", fill=True)
        pdf.ln()

    if action_df.empty:
        pdf.set_font("Helvetica", "I", 10)
        pdf.set_text_color(13, 148, 136)
        pdf.cell(0, 10, "All batches are compliant and above threshold levels.")
    else:
        _draw_table_header()
        pdf.set_font("Helvetica", "", 7.9)
        for row_idx, (_, row) in enumerate(action_df.iterrows()):
            if pdf.get_y() > 186:
                pdf.add_page()
                _draw_table_header()
                pdf.set_font("Helvetica", "", 7.9)

            if row_idx % 2 == 1:
                pdf.set_fill_color(244, 247, 251)
            else:
                pdf.set_fill_color(255, 255, 255)
            pdf.set_text_color(15, 23, 42)

            vals = [
                (_pdf_safe(row["batch_code"]), "L"),
                (_pdf_safe(str(row["medicine_name"])[:34]), "L"),
                (_pdf_safe(row["category"]), "L"),
                (f"{int(row['quantity']):,}", "R"),
                (_pdf_safe(f"{float(row['total_value']):,.2f}"), "R"),
                (_pdf_safe(row["expiry_date"]), "C"),
                (f"{int(row['days_left']):+d}", "C"),
                (_pdf_safe(row["status"]), "C"),
                (_pdf_safe(str(row["supplier"])[:17]), "L"),
            ]
            for (val, align), (_, width) in zip(vals, headers):
                pdf.cell(width, 6.8, val, border=1, align=align, fill=True)
            pdf.ln()

    # Footer note
    pdf.ln(5)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(
        0,
        5,
        "PharmaTrack Batch & Expiry Inventory Management System - Confidential Internal Compliance Report",
    )

    output = pdf.output()
    return bytes(output) if isinstance(output, (bytes, bytearray)) else output.encode("latin-1")


# ---------------------------------------------------------------------------
# Formatting & Styling Helpers
# ---------------------------------------------------------------------------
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
        if val == STATUS_QUARANTINED:
            return "background-color: #F3E8FF; color: #6B21A8; font-weight: 700;"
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
    styles = {
        "ADD": "background-color: #CCFBF1; color: #115E59; font-weight: 700;",
        "UPDATE": "background-color: #DBEAFE; color: #1E40AF; font-weight: 700;",
        "DELETE": "background-color: #FEE2E2; color: #991B1B; font-weight: 700;",
        "BULK_UPLOAD": "background-color: #FEF3C7; color: #92400E; font-weight: 700;",
        "DISPATCH": "background-color: #E0F2FE; color: #075985; font-weight: 700;",
        "QUARANTINE": "background-color: #F3E8FF; color: #6B21A8; font-weight: 700;",
        "RELEASE_QUARANTINE": "background-color: #DCFCE7; color: #166534; font-weight: 700;",
        "TRANSFER": "background-color: #CFFAFE; color: #155E75; font-weight: 700;",
        "CLEARANCE": "background-color: #FFEDD5; color: #9A3412; font-weight: 700;",
        "PDF_EXPORT": "background-color: #E2E8F0; color: #334155; font-weight: 700;",
    }
    return styles.get(val, "")


# ---------------------------------------------------------------------------
# Near-Expiry Discount & Inter-Branch Transfer Recovery Helpers
# ---------------------------------------------------------------------------
SISTER_BRANCHES = [
    "Vadodara Central Hospital",
    "Ahmedabad Metro Pharmacy",
    "Surat Trauma Care",
]
BRANCH_BY_CATEGORY = {
    "Antibiotics": "Surat Trauma Care",
    "Injectables": "Surat Trauma Care",
    "Cardiovascular": "Vadodara Central Hospital",
    "Vitamins": "Vadodara Central Hospital",
    "Analgesics": "Ahmedabad Metro Pharmacy",
    "Antacids": "Ahmedabad Metro Pharmacy",
}


def build_expiry_recovery_plan(
    df_all: pd.DataFrame,
    warning_days: int,
) -> pd.DataFrame:
    """
    Build deterministic recovery pricing & inter-branch transfer recommendations
    for non-quarantined, non-expired batches within warning_days.
    """
    if df_all.empty:
        return pd.DataFrame()

    near_exp = df_all[
        (df_all["quarantined"] == 0)
        & (df_all["days_left"] >= 0)
        & (df_all["days_left"] <= int(warning_days))
        & (df_all["quantity"] > 0)
    ].copy()

    if near_exp.empty:
        return pd.DataFrame()

    zones = []
    discounts = []
    branches = []
    actions = []
    recovery_vals = []
    loss_vals = []

    for _, row in near_exp.iterrows():
        days_left = int(row["days_left"])
        cat = str(row["category"])
        code = str(row["batch_code"])
        orig_val = float(row["total_value"])

        # Deterministic sister branch match by category (hash fallback for custom categories)
        branch = BRANCH_BY_CATEGORY.get(cat)
        if not branch:
            branch_idx = int(hashlib.md5(code.encode("utf-8")).hexdigest(), 16) % len(SISTER_BRANCHES)
            branch = SISTER_BRANCHES[branch_idx]

        if days_left <= CRITICAL_DAYS:
            zone = f"Critical (≤{CRITICAL_DAYS}d)"
            discount_pct = 35
            action = (
                "Express Transfer"
                if orig_val >= 15000
                else "Urgent Clearance (35% Off)"
            )
        else:
            zone = f"Warning (≤{int(warning_days)}d)"
            discount_pct = 20
            action = (
                "Transfer to High-Demand Branch"
                if days_left >= 60
                else "Clearance Sale (20% Off)"
            )

        rec_val = round(orig_val * (1.0 - discount_pct / 100.0), 2)
        est_loss = round(orig_val - rec_val, 2)

        zones.append(zone)
        discounts.append(discount_pct)
        branches.append(branch)
        actions.append(action)
        recovery_vals.append(rec_val)
        loss_vals.append(est_loss)

    near_exp["zone"] = zones
    near_exp["discount_pct"] = discounts
    near_exp["target_branch"] = branches
    near_exp["recommended_action"] = actions
    near_exp["recovery_value"] = recovery_vals
    near_exp["estimated_loss"] = loss_vals
    near_exp = near_exp.sort_values(["days_left", "total_value"], ascending=[True, False])
    return near_exp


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


def build_12_month_forecast(df_all: pd.DataFrame) -> pd.DataFrame:
    """Compute INR stock value expiring in each of the next 12 calendar months."""
    today = date.today()
    first_of_month = date(today.year, today.month, 1)
    month_periods = pd.period_range(start=first_of_month, periods=12, freq="M")
    forecast = pd.DataFrame(
        {
            "period": month_periods,
            "month_label": [p.strftime("%b %Y") for p in month_periods],
        }
    )

    if df_all.empty:
        forecast["expiring_value"] = 0.0
        forecast["batch_count"] = 0
        return forecast

    active = df_all[df_all["days_left"] >= 0].copy()
    if active.empty:
        forecast["expiring_value"] = 0.0
        forecast["batch_count"] = 0
        return forecast

    active["period"] = pd.to_datetime(active["expiry_date"], errors="coerce").dt.to_period("M")
    grouped = (
        active.groupby("period", as_index=False)
        .agg(expiring_value=("total_value", "sum"), batch_count=("id", "count"))
    )
    merged = forecast.merge(grouped, on="period", how="left")
    merged["expiring_value"] = merged["expiring_value"].fillna(0.0).round(2)
    merged["batch_count"] = merged["batch_count"].fillna(0).astype(int)
    return merged


# ---------------------------------------------------------------------------
# Ask Inventory AI Copilot (100% Offline, Deterministic Read-Only SQL)
# ---------------------------------------------------------------------------
QUICK_PROMPTS = [
    "Which antibiotics expire in the next 45 days?",
    "How much total money is sitting in Cipla stock?",
    "Show all expired or quarantined batches",
    "What should I reorder from PharmaCore Logistics?",
    "Which 5 batches have the highest stock value?",
]

COPILOT_STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "to", "of", "in", "on",
    "at", "for", "from", "with", "by", "about", "as", "into", "and", "or", "all",
    "any", "show", "me", "list", "find", "get", "give", "tell", "which", "what",
    "who", "where", "when", "how", "much", "many", "do", "does", "i", "we",
    "my", "our", "batch", "batches", "stock", "inventory", "items", "medicine",
    "medicines", "tablets", "capsules", "have", "has", "sitting", "currently",
    "please", "need", "should", "can", "could", "will", "would",
}


def _fetch_copilot_entities() -> tuple[list[str], list[str], list[str]]:
    """Load distinct categories, manufacturers, and suppliers from SQLite."""
    with get_connection() as conn:
        cats = [
            str(r[0])
            for r in conn.execute(
                "SELECT DISTINCT category FROM batches ORDER BY category"
            ).fetchall()
            if r[0]
        ]
        mfrs = [
            str(r[0])
            for r in conn.execute(
                "SELECT DISTINCT manufacturer FROM batches ORDER BY manufacturer"
            ).fetchall()
            if r[0]
        ]
        sups = [
            str(r[0])
            for r in conn.execute(
                "SELECT DISTINCT supplier FROM batches ORDER BY supplier"
            ).fetchall()
            if r[0]
        ]
    return cats, mfrs, sups


def _match_entity(q_lower: str, entities: list[str]) -> Optional[str]:
    """Match a dynamic DB entity by full name, cleaned name, or distinctive prefix."""
    # Prefer longest full-name matches first
    for ent in sorted(entities, key=len, reverse=True):
        ent_lower = ent.lower()
        if ent_lower in q_lower:
            return ent

    # Fallback: match distinctive first token(s) (>= 4 chars) ignoring generic suffixes
    for ent in sorted(entities, key=len, reverse=True):
        cleaned = re.sub(
            r"\b(ltd\.?|limited|labs?\.?|laboratories|healthcare|pharma|logistics|distributors|wholesale|agencies|supply chain|biologics)\b",
            "",
            ent.lower(),
        )
        cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned).strip()
        tokens = [t for t in cleaned.split() if len(t) >= 4]
        if cleaned and len(cleaned) >= 4 and cleaned in q_lower:
            return ent
        if tokens and re.search(rf"\b{re.escape(tokens[0])}\b", q_lower):
            return ent
    return None


def _format_sql_for_display(sql: str, params: tuple) -> str:
    """Return a clean, readable SQL string alongside its bound parameters."""
    cleaned = "\n".join(line.rstrip() for line in sql.strip().splitlines())
    if params:
        return f"{cleaned}\n\n-- Bound Parameters (parameterized read-only SELECT):\n-- {list(params)}"
    return cleaned


def _run_readonly_select(sql: str, params: tuple = ()) -> pd.DataFrame:
    """Execute a pre-built read-only SELECT query with parameterized bindings."""
    if not sql.lstrip().upper().startswith("SELECT"):
        raise ValueError("Only read-only SELECT queries are permitted.")
    with get_connection() as conn:
        df = pd.read_sql_query(sql, conn, params=params)
    return df


def _enrich_copilot_df(df: pd.DataFrame, warning_days: int) -> pd.DataFrame:
    """Add friendly Days Left and Status columns when expiry_date is present."""
    if df.empty or "expiry_date" not in df.columns:
        return df
    out = df.copy()
    today = pd.Timestamp(date.today())
    exp_dates = pd.to_datetime(out["expiry_date"], errors="coerce")
    out["days_left"] = (exp_dates - today).dt.days.fillna(0).astype(int)
    if "quarantined" in out.columns:
        out["status"] = out.apply(
            lambda r: STATUS_QUARANTINED
            if int(r["quarantined"] or 0) == 1
            else classify_status(int(r["days_left"]), warning_days),
            axis=1,
        )
    else:
        out["status"] = out["days_left"].apply(lambda d: classify_status(int(d), warning_days))
    return out


def parse_inventory_query(
    question: str,
    low_stock_threshold: int = DEFAULT_LOW_STOCK_THRESHOLD,
    warning_days: int = DEFAULT_WARNING_DAYS,
) -> dict:
    """
    Deterministically map a plain-English inventory question to a safe,
    read-only parameterized SQLite SELECT query.
    Returns dict with keys: summary, df, sql_display.
    """
    q = question.strip()
    q_lower = q.lower()
    today = date.today()
    today_iso = today.isoformat()

    cats, mfrs, sups = _fetch_copilot_entities()
    matched_cat = _match_entity(q_lower, cats)
    matched_mfr = _match_entity(q_lower, mfrs)
    matched_sup = _match_entity(q_lower, sups)

    base_cols = (
        "batch_code, medicine_name, category, manufacturer, quantity, "
        "unit_price, ROUND(quantity * unit_price, 2) AS stock_value, "
        "expiry_date, supplier, COALESCE(quarantined, 0) AS quarantined"
    )

    # Extract optional N days / Top N integers
    days_match = re.search(r"(\d+)\s*days?", q_lower)
    n_days = int(days_match.group(1)) if days_match else None

    top_match = re.search(
        r"\b(?:top|highest|lowest|least|largest|smallest|fewest|which|show|first)\s+(\d+)\b|\b(\d+)\s+batches?\b",
        q_lower,
    )
    n_limit = int(top_match.group(1) or top_match.group(2)) if top_match else 5
    n_limit = max(1, min(n_limit, 50))

    # Intent (c): Reorder / Low Stock Suggestions
    if any(kw in q_lower for kw in ("reorder", "restock", "low stock", "purchase order", "po ", "running low")):
        clauses = ["COALESCE(quarantined, 0) = 0", "quantity < ?"]
        params: list = [int(low_stock_threshold)]
        filter_notes = [f"qty < {low_stock_threshold}"]
        if matched_sup:
            clauses.append("supplier = ?")
            params.append(matched_sup)
            filter_notes.append(f"supplier = {matched_sup}")
        if matched_cat:
            clauses.append("category = ?")
            params.append(matched_cat)
            filter_notes.append(f"category = {matched_cat}")
        if matched_mfr:
            clauses.append("manufacturer = ?")
            params.append(matched_mfr)
            filter_notes.append(f"manufacturer = {matched_mfr}")

        target_stock = 2 * int(low_stock_threshold)
        sql = f"""
SELECT batch_code, medicine_name, category, supplier, quantity,
       {target_stock} - quantity AS suggested_reorder_qty,
       unit_price,
       ROUND(({target_stock} - quantity) * unit_price, 2) AS estimated_po_cost,
       expiry_date
FROM batches
WHERE {' AND '.join(clauses)}
ORDER BY quantity ASC, expiry_date ASC
"""
        df = _run_readonly_select(sql, tuple(params))
        total_po = float(df["estimated_po_cost"].sum()) if not df.empty else 0.0
        total_units = int(df["suggested_reorder_qty"].sum()) if not df.empty else 0
        scope = f" from **{matched_sup}**" if matched_sup else ""
        if df.empty:
            summary = f"No non-quarantined batches{scope} are currently below your active low-stock threshold (**{low_stock_threshold} units**)."
        else:
            summary = (
                f"Found **{len(df)}** active batch(es){scope} below **{low_stock_threshold} units**. "
                f"Suggested reorder: **{total_units:,} units** to restore stock to **{target_stock} units** "
                f"(estimated PO cost: **{format_inr(total_po)}**)."
            )
        return {
            "summary": summary,
            "df": _enrich_copilot_df(df, warning_days),
            "sql_display": _format_sql_for_display(sql, tuple(params)),
        }

    # Intent (e): Top N highest-value or lowest-quantity batches
    if any(kw in q_lower for kw in ("highest", "most valuable", "largest value", "top ")) and any(
        kw in q_lower for kw in ("value", "money", "worth", "stock", "batch", "expensive", "price")
    ):
        clauses = ["1 = 1"]
        params = []
        if matched_cat:
            clauses.append("category = ?")
            params.append(matched_cat)
        if matched_mfr:
            clauses.append("manufacturer = ?")
            params.append(matched_mfr)
        if matched_sup:
            clauses.append("supplier = ?")
            params.append(matched_sup)
        params.append(n_limit)
        sql = f"""
SELECT {base_cols}
FROM batches
WHERE {' AND '.join(clauses)}
ORDER BY stock_value DESC
LIMIT ?
"""
        df = _run_readonly_select(sql, tuple(params))
        total_val = float(df["stock_value"].sum()) if not df.empty else 0.0
        summary = (
            f"Here are the **top {len(df)}** highest-value batch(es) in inventory, "
            f"representing a combined value of **{format_inr(total_val)}**."
        )
        return {
            "summary": summary,
            "df": _enrich_copilot_df(df, warning_days),
            "sql_display": _format_sql_for_display(sql, tuple(params)),
        }

    if any(kw in q_lower for kw in ("lowest", "least", "smallest", "fewest")):
        clauses = ["1 = 1"]
        params = []
        if matched_cat:
            clauses.append("category = ?")
            params.append(matched_cat)
        if matched_mfr:
            clauses.append("manufacturer = ?")
            params.append(matched_mfr)
        if matched_sup:
            clauses.append("supplier = ?")
            params.append(matched_sup)
        params.append(n_limit)
        sql = f"""
SELECT {base_cols}
FROM batches
WHERE {' AND '.join(clauses)}
ORDER BY quantity ASC, expiry_date ASC
LIMIT ?
"""
        df = _run_readonly_select(sql, tuple(params))
        total_val = float(df["stock_value"].sum()) if not df.empty else 0.0
        summary = (
            f"Found the **{len(df)}** lowest-quantity batch(es) in stock "
            f"(combined value: **{format_inr(total_val)}**)."
        )
        return {
            "summary": summary,
            "df": _enrich_copilot_df(df, warning_days),
            "sql_display": _format_sql_for_display(sql, tuple(params)),
        }

    # Intent (a): Expiring within N days (optionally filtered by category / mfr / sup)
    if ("expir" in q_lower or "shelf" in q_lower) and (
        n_days is not None or "soon" in q_lower or "next" in q_lower or "within" in q_lower
    ) and "expired" not in q_lower:
        window = n_days if n_days is not None else int(warning_days)
        cutoff_iso = (today + timedelta(days=window)).isoformat()
        clauses = ["expiry_date >= ?", "expiry_date <= ?"]
        params = [today_iso, cutoff_iso]
        label_parts = []
        if matched_cat:
            clauses.append("category = ?")
            params.append(matched_cat)
            label_parts.append(matched_cat)
        if matched_mfr:
            clauses.append("manufacturer = ?")
            params.append(matched_mfr)
            label_parts.append(matched_mfr)
        if matched_sup:
            clauses.append("supplier = ?")
            params.append(matched_sup)
            label_parts.append(matched_sup)

        sql = f"""
SELECT {base_cols}
FROM batches
WHERE {' AND '.join(clauses)}
ORDER BY expiry_date ASC, batch_code ASC
"""
        df = _run_readonly_select(sql, tuple(params))
        total_val = float(df["stock_value"].sum()) if not df.empty else 0.0
        scope_label = f" ({', '.join(label_parts)})" if label_parts else ""
        if df.empty:
            summary = f"No batches{scope_label} are expiring within the next **{window} days**."
        else:
            summary = (
                f"Found **{len(df)}** batch(es){scope_label} expiring in the next **{window} days** "
                f"(by {cutoff_iso}), worth **{format_inr(total_val)}**."
            )
        return {
            "summary": summary,
            "df": _enrich_copilot_df(df, warning_days),
            "sql_display": _format_sql_for_display(sql, tuple(params)),
        }

    # Intent (d): Expired / Critical / Warning / Quarantined status queries
    want_expired = "expired" in q_lower or "past expiry" in q_lower
    want_quar = "quarantin" in q_lower or "recall" in q_lower or "hold" in q_lower
    want_critical = "critical" in q_lower
    want_warning = "warning" in q_lower
    if want_expired or want_quar or want_critical or want_warning:
        or_clauses = []
        params = []
        labels = []
        if want_expired:
            or_clauses.append("expiry_date < ?")
            params.append(today_iso)
            labels.append("Expired")
        if want_quar:
            or_clauses.append("COALESCE(quarantined, 0) = 1")
            labels.append("Quarantined")
        if want_critical:
            crit_iso = (today + timedelta(days=CRITICAL_DAYS)).isoformat()
            or_clauses.append("(expiry_date >= ? AND expiry_date <= ?)")
            params.extend([today_iso, crit_iso])
            labels.append(f"Critical (≤{CRITICAL_DAYS}d)")
        if want_warning:
            crit_iso = (today + timedelta(days=CRITICAL_DAYS)).isoformat()
            warn_iso = (today + timedelta(days=int(warning_days))).isoformat()
            or_clauses.append("(expiry_date > ? AND expiry_date <= ?)")
            params.extend([crit_iso, warn_iso])
            labels.append(f"Warning (≤{warning_days}d)")

        where_parts = [f"({' OR '.join(or_clauses)})"]
        if matched_cat:
            where_parts.append("category = ?")
            params.append(matched_cat)
        if matched_mfr:
            where_parts.append("manufacturer = ?")
            params.append(matched_mfr)
        if matched_sup:
            where_parts.append("supplier = ?")
            params.append(matched_sup)

        sql = f"""
SELECT {base_cols}
FROM batches
WHERE {' AND '.join(where_parts)}
ORDER BY expiry_date ASC, batch_code ASC
"""
        df = _run_readonly_select(sql, tuple(params))
        total_val = float(df["stock_value"].sum()) if not df.empty else 0.0
        status_text = " / ".join(labels)
        if df.empty:
            summary = f"No batches currently match **{status_text}** status."
        else:
            summary = (
                f"Found **{len(df)}** **{status_text}** batch(es) "
                f"with a combined stock value of **{format_inr(total_val)}**."
            )
        return {
            "summary": summary,
            "df": _enrich_copilot_df(df, warning_days),
            "sql_display": _format_sql_for_display(sql, tuple(params)),
        }

    # Intent (b): Total valuation / stock value by manufacturer, supplier, or category
    if any(kw in q_lower for kw in ("total money", "money", "value", "worth", "valuation", "how much")):
        clauses = ["1 = 1"]
        params = []
        scope_parts = []
        if matched_mfr:
            clauses.append("manufacturer = ?")
            params.append(matched_mfr)
            scope_parts.append(f"manufacturer **{matched_mfr}**")
        if matched_sup:
            clauses.append("supplier = ?")
            params.append(matched_sup)
            scope_parts.append(f"supplier **{matched_sup}**")
        if matched_cat:
            clauses.append("category = ?")
            params.append(matched_cat)
            scope_parts.append(f"category **{matched_cat}**")

        sql = f"""
SELECT {base_cols}
FROM batches
WHERE {' AND '.join(clauses)}
ORDER BY stock_value DESC
"""
        df = _run_readonly_select(sql, tuple(params))
        total_val = float(df["stock_value"].sum()) if not df.empty else 0.0
        total_units = int(df["quantity"].sum()) if not df.empty else 0
        scope_text = " for " + ", ".join(scope_parts) if scope_parts else " across all inventory"
        summary = (
            f"Total stock valuation{scope_text} is **{format_inr(total_val)}** "
            f"across **{len(df)}** batch(es) (**{total_units:,}** total units)."
        )
        return {
            "summary": summary,
            "df": _enrich_copilot_df(df, warning_days),
            "sql_display": _format_sql_for_display(sql, tuple(params)),
        }

    # Intent (f): General listing questions ("names of medicines", "which medicines", "available here", "list all", etc.)
    is_list_all = bool(
        re.search(
            r"\b(list all|show all|all medicines|all batches|what(?:'s| is) in stock|which medicines|what medicines|names of medicines|medicine names|available medicines|available here|medicines (?:are )?(?:available )?here|entire inventory|full inventory)\b",
            q_lower,
        )
    )
    if is_list_all:
        clauses = ["1 = 1"]
        params = []
        if matched_cat:
            clauses.append("category = ?")
            params.append(matched_cat)
        if matched_mfr:
            clauses.append("manufacturer = ?")
            params.append(matched_mfr)
        if matched_sup:
            clauses.append("supplier = ?")
            params.append(matched_sup)
        sql = f"""
SELECT {base_cols}
FROM batches
WHERE {' AND '.join(clauses)}
ORDER BY expiry_date ASC, batch_code ASC
"""
        df = _run_readonly_select(sql, tuple(params))
        total_val = float(df["stock_value"].sum()) if not df.empty else 0.0
        total_units = int(df["quantity"].sum()) if not df.empty else 0
        summary = (
            f"Showing all **{len(df)}** batch(es) currently in inventory "
            f"(**{total_units:,}** total units, combined value: **{format_inr(total_val)}**)."
        )
        return {
            "summary": summary,
            "df": _enrich_copilot_df(df, warning_days),
            "sql_display": _format_sql_for_display(sql, tuple(params)),
        }

    # Intent (g): General fallback search using LIKE ?
    tokens = [
        t for t in re.findall(r"[a-z0-9]+", q_lower)
        if t not in COPILOT_STOPWORDS and len(t) >= 2
    ]
    if tokens:
        token_clauses = []
        params = []
        for tok in tokens[:5]:
            like_val = f"%{tok}%"
            token_clauses.append(
                "(LOWER(medicine_name) LIKE ? OR LOWER(batch_code) LIKE ? OR "
                "LOWER(category) LIKE ? OR LOWER(manufacturer) LIKE ? OR LOWER(supplier) LIKE ?)"
            )
            params.extend([like_val] * 5)
        where_sql = " AND ".join(token_clauses)
        sql = f"""
SELECT {base_cols}
FROM batches
WHERE {where_sql}
ORDER BY expiry_date ASC
"""
        df = _run_readonly_select(sql, tuple(params))
        # Relax to OR if AND found nothing
        if df.empty and len(tokens) > 1:
            where_sql = " OR ".join(token_clauses)
            sql = f"""
SELECT {base_cols}
FROM batches
WHERE {where_sql}
ORDER BY expiry_date ASC
"""
            df = _run_readonly_select(sql, tuple(params))
    else:
        params = []
        sql = f"""
SELECT {base_cols}
FROM batches
ORDER BY expiry_date ASC
LIMIT 10
"""
        df = _run_readonly_select(sql, tuple(params))

    total_val = float(df["stock_value"].sum()) if not df.empty else 0.0
    if df.empty:
        summary = (
            f"I couldn't find any batches matching **\"{q}\"**.\n\n"
            "Try asking about expiring batches, manufacturer/supplier stock values, low-stock reorders, or expired/quarantined items."
        )
    else:
        summary = (
            f"Found **{len(df)}** matching batch(es) worth **{format_inr(total_val)}**."
        )
    return {
        "summary": summary,
        "df": _enrich_copilot_df(df, warning_days),
        "sql_display": _format_sql_for_display(sql, tuple(params)),
    }


# ---------------------------------------------------------------------------
# Initialize Database & Enforce RBAC Login Gate
# ---------------------------------------------------------------------------
init_db()

if not st.session_state.get("authenticated", False):
    render_login_screen()
    st.stop()

current_user = str(st.session_state.get("username", "unknown"))
current_role = str(st.session_state.get("role", "Staff"))
is_admin = current_role == "Admin"

df_raw = load_batches()

# ---------------------------------------------------------------------------
# Sidebar Navigation & Dynamic Alert Settings
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        """
        <div class="pt-sidebar-brand" style="padding: 8px 4px 14px 4px; border-bottom: 1px solid rgba(255,255,255,0.12); margin-bottom: 14px;">
          <div style="font-size: 24px; font-weight: 800; letter-spacing: -0.02em; line-height: 1.2;">
            <b class="pt-pharma">Pharma</b><b class="pt-track">Track</b>
          </div>
          <div class="pt-sidebar-sub" style="font-size: 10px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; margin-top: 3px;">
            Batch &amp; Expiry Suite
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    role_badge_color = "#0D9488" if is_admin else "#0284C7"
    st.markdown(
        f"""
        <div style="background: rgba(255,255,255,0.10); border: 1px solid rgba(255,255,255,0.18); border-radius: 10px; padding: 0.6rem 0.85rem; margin-bottom: 0.6rem; font-size: 0.82rem;">
            <div style="color:#FFFFFF; font-weight:700;">👤 {current_user}</div>
            <div style="margin-top:0.15rem;">
                <span style="background:{role_badge_color}; color:#FFFFFF; padding:0.12rem 0.5rem; border-radius:999px; font-size:0.72rem; font-weight:600;">{current_role}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("🚪 Logout", width="stretch", key="sidebar_logout"):
        for key in ["authenticated", "username", "role", "last_added_qr", "copilot_messages"]:
            st.session_state.pop(key, None)
        st.rerun()

    st.divider()

    nav_options = (
        [
            "Dashboard",
            "Inventory Table",
            "FEFO Dispatch",
            "Add New Batch",
            "Manage & Update",
            "Restock Orders",
            "Expiry Recovery",
            "Audit Log",
        ]
        if is_admin
        else [
            "Dashboard",
            "Inventory Table",
            "FEFO Dispatch",
            "Add New Batch",
            "Expiry Recovery",
        ]
    )

    page = st.radio(
        "Navigation",
        options=nav_options,
        label_visibility="collapsed",
    )

    st.divider()

    if is_admin:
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
    else:
        low_stock_threshold = DEFAULT_LOW_STOCK_THRESHOLD
        warning_days = DEFAULT_WARNING_DAYS

    # Compute dynamic labels, colors, and enriched inventory DataFrame
    _, _, STATUS_WARNING, STATUS_SAFE = get_status_labels(warning_days)
    STATUS_ORDER = [
        STATUS_EXPIRED,
        STATUS_CRITICAL,
        STATUS_WARNING,
        STATUS_SAFE,
        STATUS_QUARANTINED,
    ]
    STATUS_COLORS = get_status_colors(STATUS_WARNING, STATUS_SAFE)
    style_status_cell = make_status_styler(STATUS_WARNING, STATUS_SAFE)
    style_stock_cell = make_stock_styler(low_stock_threshold)

    df_all = enrich_batches(df_raw, warning_days, low_stock_threshold)

    st.markdown("<div style='height: 0.55rem;'></div>", unsafe_allow_html=True)

    # Quick live snapshot in sidebar
    if not df_all.empty:
        n_exp = int((df_all["expiry_status"] == STATUS_EXPIRED).sum())
        n_crit = int((df_all["expiry_status"] == STATUS_CRITICAL).sum())
        n_warn = int((df_all["expiry_status"] == STATUS_WARNING).sum())
        n_quar = int((df_all["quarantined"] == 1).sum())
        n_low = int(((df_all["quantity"] < low_stock_threshold) & (df_all["quarantined"] == 0)).sum())
        st.markdown(
            f"""
            <div style="background: rgba(255,255,255,0.08); border-radius: 10px; padding: 0.75rem 0.9rem; font-size: 0.82rem;">
                <div style="font-weight: 700; margin-bottom: 0.45rem; color: #FFFFFF;">Live Alerts Snapshot</div>
                <div style="margin-bottom: 0.22rem;">🔴 Expired: <strong>{n_exp}</strong></div>
                <div style="margin-bottom: 0.22rem;">🟠 Critical (≤{CRITICAL_DAYS}d): <strong>{n_crit}</strong></div>
                <div style="margin-bottom: 0.22rem;">🟡 Warning (≤{warning_days}d): <strong>{n_warn}</strong></div>
                <div style="margin-bottom: 0.22rem;">🟣 Quarantined: <strong>{n_quar}</strong></div>
                <div>📦 Low Stock (&lt;{low_stock_threshold}): <strong>{n_low}</strong></div>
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
        "Real-time overview of pharmaceutical batch health, expiry risk, 12-month forecast, and compliance reporting.",
        f"{len(df_all)} Active Records",
    )

    if df_all.empty:
        st.info("No inventory records found. Navigate to **Add New Batch** to get started.")
        st.stop()

    total_batches = len(df_all)
    total_units = int(df_all["quantity"].sum())
    total_value = float(df_all["total_value"].sum())
    expiring_soon_df = df_all[df_all["expiry_status"].isin([STATUS_CRITICAL, STATUS_WARNING])]
    expiring_soon_count = len(expiring_soon_df)
    expired_count = int((df_all["expiry_status"] == STATUS_EXPIRED).sum())
    quarantined_count = int((df_all["quarantined"] == 1).sum())
    low_stock_count = int(
        ((df_all["quantity"] < low_stock_threshold) & (df_all["quarantined"] == 0)).sum()
    )
    alerts_total = int(
        (
            (df_all["expiry_status"] == STATUS_EXPIRED)
            | (df_all["quarantined"] == 1)
            | (df_all["quantity"] < low_stock_threshold)
        ).sum()
    )

    # Action Required dataset (computed early so PDF export button can include it)
    action_df = df_all[
        df_all["expiry_status"].isin([STATUS_EXPIRED, STATUS_CRITICAL])
        | (df_all["quarantined"] == 1)
        | (df_all["quantity"] < low_stock_threshold)
    ].copy()
    action_df = action_df.sort_values(["days_left", "quantity"], ascending=[True, True])

    # PDF Compliance Report One-Click Export Bar
    def _log_pdf_export() -> None:
        log_audit_event(
            action="PDF_EXPORT",
            batch_code="REPORT",
            details=(
                f"Exported PDF Compliance Report | Total Batches: {total_batches} | "
                f"Action Required Rows: {len(action_df)} | Value at Risk: ₹{float(action_df['total_value'].sum()):,.2f}"
            ),
        )

    pdf_col_info, pdf_col_btn = st.columns([2.8, 1.2], vertical_alignment="center")
    with pdf_col_info:
        st.markdown(
            "<div style='font-size:0.86rem; color:#475569;'>"
            "Need an audit-ready snapshot? Download a formatted PDF summary containing KPIs and the Action Required table."
            "</div>",
            unsafe_allow_html=True,
        )
    with pdf_col_btn:
        pdf_bytes = build_compliance_pdf(
            df_all=df_all,
            action_df=action_df,
            warning_days=warning_days,
            low_stock_threshold=low_stock_threshold,
        )
        st.download_button(
            label="📄 Generate PDF Compliance Report",
            data=pdf_bytes,
            file_name=f"pharmatrack_compliance_report_{date.today().isoformat()}.pdf",
            mime="application/pdf",
            type="primary",
            on_click=_log_pdf_export,
            width="stretch",
        )

    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

    # 4 KPI Cards
    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        st.markdown(
            kpi_card(
                "Total Batches",
                f"{total_batches}",
                f"{total_units:,} total units · {quarantined_count} Quarantined",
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
                f"{int((df_all['expiry_status'] == STATUS_CRITICAL).sum())} Critical · {int((df_all['expiry_status'] == STATUS_WARNING).sum())} Warning",
                "#D97706",
            ),
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            kpi_card(
                "Expired / Quarantined / Low",
                f"{alerts_total}",
                f"{expired_count} Exp · {quarantined_count} Quar · {low_stock_count} Low (<{low_stock_threshold})",
                "#DC2626",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 1.15rem;'></div>", unsafe_allow_html=True)

    # Interactive Plotly Charts Row 1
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
                <div class="pt-section-title">Batch Status Breakdown</div>
                <div class="pt-section-sub">Active {warning_days}-day warning window &amp; quarantine holds</div>
            """,
            unsafe_allow_html=True,
        )
        active_order = [
            s for s in STATUS_ORDER if (s != STATUS_QUARANTINED or (df_all["status"] == s).any())
        ]
        status_counts = (
            df_all["status"]
            .value_counts()
            .reindex(active_order, fill_value=0)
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

    # 12-Month Expiry Value Forecast Chart
    st.markdown(
        """
        <div class="pt-card">
            <div class="pt-section-title">12-Month Expiry Value Forecast (INR)</div>
            <div class="pt-section-sub">Projected stock value (Quantity × Unit Price) expiring in each of the next 12 months</div>
        """,
        unsafe_allow_html=True,
    )
    forecast_df = build_12_month_forecast(df_all)
    fig_forecast = px.bar(
        forecast_df,
        x="month_label",
        y="expiring_value",
        custom_data=["batch_count"],
        color="expiring_value",
        color_continuous_scale=["#CCFBF1", "#0D9488", "#0F4C81"],
        labels={"month_label": "Expiry Month", "expiring_value": "Expiring Value (₹)"},
    )
    fig_forecast.update_traces(
        text=[
            f"₹{v/1000:.1f}k" if v >= 1000 else (f"₹{v:.0f}" if v > 0 else "")
            for v in forecast_df["expiring_value"]
        ],
        textposition="outside",
        hovertemplate=(
            "<b>%{x}</b><br>"
            "Expiring Value: ₹%{y:,.2f}<br>"
            "Batches: %{customdata[0]}<extra></extra>"
        ),
    )
    fig_forecast.update_layout(
        height=310,
        coloraxis_showscale=False,
        margin=dict(l=16, r=16, t=22, b=18),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(title="", showgrid=False, tickfont=dict(size=11, color="#334155")),
        yaxis=dict(
            title="INR (₹)",
            gridcolor="#E2E8F0",
            zeroline=False,
            tickfont=dict(size=11, color="#475569"),
        ),
    )
    st.plotly_chart(fig_forecast, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

    # Action Required Table
    st.markdown(
        f"""
        <div class="pt-card">
            <div class="pt-section-title">🚨 Action Required — Expired, Critical, Quarantined &amp; Low Stock Batches</div>
            <div class="pt-section-sub">
                Immediate review needed for <strong>{len(action_df)}</strong> batch(es) past expiry, expiring within {CRITICAL_DAYS} days,
                quarantined, or below <strong>{low_stock_threshold}</strong> units.
                Value at risk: <strong>{format_inr(float(action_df['total_value'].sum()))}</strong>
            </div>
        """,
        unsafe_allow_html=True,
    )

    if action_df.empty:
        st.success(
            f"All batches are beyond the {CRITICAL_DAYS}-day critical threshold, active, and above {low_stock_threshold} units."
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
        "Search, filter, inspect computed shelf-life and quarantine statuses, and export customized CSV reports.",
        "Live SQLite View",
    )

    if df_all.empty:
        st.info("No batches found in the database.")
        st.stop()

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
            selected_status = st.selectbox("Status", status_options)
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

    m1, m2 = st.columns([2.2, 1], vertical_alignment="center")
    with m1:
        st.markdown(
            f"""
            <div style="margin: 0.35rem 0 0.5rem 0;">
                <span class="status-pill pill-expired">Expired (&lt;0d)</span>
                <span class="status-pill pill-critical">Critical (≤{CRITICAL_DAYS}d)</span>
                <span class="status-pill pill-warning">Warning (≤{warning_days}d)</span>
                <span class="status-pill pill-safe">Safe (&gt;{warning_days}d)</span>
                <span class="status-pill pill-quarantined">Quarantined</span>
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
# PAGE 3: FEFO DISPATCH
# ---------------------------------------------------------------------------
elif page == "FEFO Dispatch":
    render_header(
        "FEFO Stock Dispatch",
        "First-Expired, First-Out allocation engine — automatically prioritizes earliest-expiring eligible stock and excludes expired or quarantined batches.",
        "FEFO Engine",
    )

    if df_all.empty:
        st.info("No batches available in inventory.")
        st.stop()

    eligible_all = df_all[
        (df_all["days_left"] >= 0)
        & (df_all["quarantined"] == 0)
        & (df_all["quantity"] > 0)
    ].copy()

    if eligible_all.empty:
        st.warning(
            "No eligible non-expired, non-quarantined batches with positive stock are currently available for dispatch."
        )
        st.stop()

    med_availability = (
        eligible_all.groupby("medicine_name", as_index=False)
        .agg(available_units=("quantity", "sum"), batch_count=("id", "count"))
        .sort_values("medicine_name")
    )
    med_names = med_availability["medicine_name"].tolist()
    avail_map = {
        r["medicine_name"]: (int(r["available_units"]), int(r["batch_count"]))
        for _, r in med_availability.iterrows()
    }

    st.markdown('<div class="pt-card">', unsafe_allow_html=True)
    d1, d2 = st.columns([2, 1])
    with d1:
        selected_med = st.selectbox(
            "Select Medicine Name",
            options=med_names,
            format_func=lambda m: f"{m}  ({avail_map[m][0]:,} units across {avail_map[m][1]} eligible batch(es))",
        )
    max_avail, eligible_batch_count = avail_map[selected_med]
    with d2:
        dispatch_qty = st.number_input(
            "Quantity to Dispatch (Units)",
            min_value=1,
            step=1,
            value=min(25, max_avail),
        )
    st.markdown("</div>", unsafe_allow_html=True)

    # Check if any batches of this medicine were excluded due to expiry or quarantine
    excluded_df = df_all[
        (df_all["medicine_name"] == selected_med)
        & ((df_all["days_left"] < 0) | (df_all["quarantined"] == 1))
    ]
    if not excluded_df.empty:
        st.info(
            f"Note: **{len(excluded_df)}** batch(es) of **{selected_med}** are automatically excluded from FEFO dispatch "
            "because they are **expired** or **quarantined**."
        )

    med_eligible = eligible_all[eligible_all["medicine_name"] == selected_med]
    allocations, shortfall = compute_fefo_plan(med_eligible, int(dispatch_qty))

    total_dispatch_value = sum(a["dispatch_value"] for a in allocations)
    k1, k2, k3 = st.columns(3, gap="medium")
    with k1:
        st.markdown(
            kpi_card(
                "Eligible Stock Available",
                f"{max_avail:,}",
                f"Across {eligible_batch_count} active batch(es)",
                "#0F4C81",
            ),
            unsafe_allow_html=True,
        )
    with k2:
        st.markdown(
            kpi_card(
                "Batches to Deduct",
                f"{len(allocations)}",
                "Ordered earliest expiry first (FEFO)",
                "#0D9488",
            ),
            unsafe_allow_html=True,
        )
    with k3:
        st.markdown(
            kpi_card(
                "Dispatch Value (INR)",
                format_inr(total_dispatch_value),
                f"{int(dispatch_qty) - shortfall:,} units allocated",
                "#0284C7",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 0.9rem;'></div>", unsafe_allow_html=True)
    st.markdown("#### Live FEFO Deduction Preview")

    preview_df = pd.DataFrame(allocations).rename(
        columns={
            "batch_code": "Batch Code",
            "medicine_name": "Medicine Name",
            "expiry_date": "Expiry Date",
            "days_left": "Days Left",
            "available_qty": "Available Qty",
            "deduct_qty": "Qty to Deduct",
            "remaining_qty": "Remaining Qty",
            "unit_price": "Unit Price (₹)",
            "dispatch_value": "Line Value (₹)",
        }
    )
    st.dataframe(
        preview_df.style.format(
            {
                "Days Left": "{:+d}",
                "Available Qty": "{:,}",
                "Qty to Deduct": "{:,}",
                "Remaining Qty": "{:,}",
                "Unit Price (₹)": "₹{:,.2f}",
                "Line Value (₹)": "₹{:,.2f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    if shortfall > 0:
        st.error(
            f"Insufficient eligible stock! You requested **{int(dispatch_qty):,}** units, "
            f"but only **{max_avail:,}** eligible units are available (shortfall: **{shortfall:,}** units)."
        )

    confirm_dispatch = st.button(
        f"✅ Confirm FEFO Dispatch ({int(dispatch_qty):,} units)",
        type="primary",
        disabled=shortfall > 0 or len(allocations) == 0,
        width="stretch",
    )
    if confirm_dispatch:
        try:
            execute_fefo_dispatch(allocations, selected_med)
            st.toast(
                f"Dispatched {int(dispatch_qty):,} units of {selected_med} via FEFO!",
                icon="✅",
            )
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


# ---------------------------------------------------------------------------
# PAGE 4: ADD NEW BATCH (Single Entry & Bulk CSV Upload)
# ---------------------------------------------------------------------------
elif page == "Add New Batch":
    render_header(
        "Register New Pharmaceutical Batch",
        "Add verified individual batches or import multiple records at once via validated CSV upload.",
        "Data Entry & Import",
    )

    tab_single, tab_bulk = st.tabs(["Single Entry", "Bulk CSV Upload"])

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
                    clean_code = batch_code.strip().upper()
                    clean_name = medicine_name.strip()
                    st.session_state["last_added_qr"] = {
                        "batch_code": clean_code,
                        "medicine_name": clean_name,
                        "expiry_date": exp_date.isoformat(),
                        "quantity": int(quantity),
                    }
                    st.toast(
                        f"Batch {clean_code} added successfully!",
                        icon="✅",
                    )
                    st.success(
                        f"**Batch `{clean_code}`** ({clean_name}) has been saved to `inventory.db` "
                        f"and logged in **Audit Log** — Status: **{classify_status(days_remaining, warning_days)}** ({days_remaining:+d} days)."
                    )
                except sqlite3.IntegrityError:
                    st.error("A batch with that Batch Code already exists.")

        # Display QR label immediately after adding a batch
        if st.session_state.get("last_added_qr"):
            qr_info = st.session_state["last_added_qr"]
            st.markdown("<div style='height: 0.6rem;'></div>", unsafe_allow_html=True)
            st.markdown("##### 🏷️ Printable Batch QR Label")
            qr_col_img, qr_col_meta = st.columns([1, 2], vertical_alignment="center")
            qr_png = generate_qr_label_png(
                batch_code=qr_info["batch_code"],
                medicine_name=qr_info["medicine_name"],
                expiry_date=qr_info["expiry_date"],
                quantity=int(qr_info["quantity"]),
            )
            with qr_col_img:
                st.image(qr_png, caption=f"Batch {qr_info['batch_code']}", width=240)
            with qr_col_meta:
                st.markdown(
                    f"""
                    <div class="pt-card">
                        <div class="pt-section-title">{qr_info['medicine_name']}</div>
                        <div class="pt-section-sub" style="margin-bottom:0.4rem;">
                            Batch Code: <strong>{qr_info['batch_code']}</strong> &nbsp;·&nbsp;
                            Expiry: <strong>{qr_info['expiry_date']}</strong> &nbsp;·&nbsp;
                            Qty: <strong>{int(qr_info['quantity']):,} units</strong>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.download_button(
                    label="📥 Download QR Label (PNG)",
                    data=qr_png,
                    file_name=f"qr_label_{qr_info['batch_code']}.png",
                    mime="image/png",
                    width="stretch",
                    key=f"dl_qr_add_{qr_info['batch_code']}",
                )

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
                    preview_df = pd.DataFrame(valid_rows, columns=REQUIRED_CSV_COLUMNS)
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
# PAGE 5: MANAGE & UPDATE (with Recall / Quarantine Toggle)
# ---------------------------------------------------------------------------
elif page == "Manage & Update":
    render_header(
        "Manage & Update Existing Batches",
        "Adjust stock, update pricing/expiry, toggle recall quarantine holds, or retire obsolete batch records.",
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
    is_quarantined = int(record["quarantined"]) == 1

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

    col_upd, col_side = st.columns([1.45, 1], gap="large")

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

    with col_side:
        # Quarantine / Recall Control
        st.markdown("#### Batch Recall / Quarantine")
        if is_quarantined:
            st.markdown(
                """
                <div class="pt-card" style="border-color: #C084FC; background: #FAF5FF;">
                    <div style="font-size:0.88rem; color:#6B21A8; font-weight:700; margin-bottom:0.25rem;">
                        Status: Quarantined (Hold Active)
                    </div>
                    <div style="font-size:0.81rem; color:#581C87;">
                        This batch is excluded from FEFO Dispatch and flagged in alerts.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                "✅ Release from Quarantine",
                type="primary",
                width="stretch",
                key=f"release_{selected_code}",
            ):
                set_batch_quarantine(selected_code, quarantined=False)
                st.toast(f"Released {selected_code} from quarantine.", icon="✅")
                st.rerun()
        else:
            st.markdown(
                """
                <div class="pt-card" style="border-color: #CBD5E1; background: #F8FAFC;">
                    <div style="font-size:0.88rem; color:#0F172A; font-weight:600; margin-bottom:0.25rem;">
                        Status: Active Inventory
                    </div>
                    <div style="font-size:0.81rem; color:#475569;">
                        Place this batch on recall/quarantine hold to block FEFO dispatch immediately.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button(
                "🚫 Quarantine Batch",
                type="secondary",
                width="stretch",
                key=f"quarantine_{selected_code}",
            ):
                set_batch_quarantine(selected_code, quarantined=True)
                st.toast(f"Batch {selected_code} placed in quarantine.", icon="🚫")
                st.rerun()

        st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)

        # Delete Section
        st.markdown("#### Delete Batch Record")
        st.markdown(
            """
            <div class="pt-card" style="border-color: #FCA5A5; background: #FEF2F2;">
                <div style="font-size:0.88rem; color:#991B1B; font-weight:600; margin-bottom:0.3rem;">
                    Permanent Removal
                </div>
                <div style="font-size:0.82rem; color:#7F1D1D;">
                    Deleting a batch permanently removes it from SQLite and records it in the Audit Log.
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
            disabled=not confirm_delete or not is_admin,
            width="stretch",
        ):
            if not is_admin:
                st.error("Admin privileges required to delete batches.")
            else:
                delete_batch(selected_code)
                st.toast(f"Deleted batch {selected_code}.", icon="🗑️")
                st.rerun()

    # Printable QR Code Batch Label section
    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)
    st.markdown("#### 🏷️ Printable QR Code Batch Label")
    qr_png_manage = generate_qr_label_png(
        batch_code=str(record["batch_code"]),
        medicine_name=str(record["medicine_name"]),
        expiry_date=str(record["expiry_date"]),
        quantity=int(record["quantity"]),
    )
    qm_img, qm_info = st.columns([1, 2.2], vertical_alignment="center")
    with qm_img:
        st.image(qr_png_manage, caption=f"Label — {record['batch_code']}", width=250)
    with qm_info:
        st.markdown(
            f"""
            <div class="pt-card">
                <div class="pt-section-title">Encoded Payload</div>
                <div style="font-size:0.84rem; color:#334155; line-height:1.6;">
                    <strong>Batch Code:</strong> {record['batch_code']}<br/>
                    <strong>Medicine Name:</strong> {record['medicine_name']}<br/>
                    <strong>Expiry Date:</strong> {record['expiry_date']}<br/>
                    <strong>Quantity:</strong> {int(record['quantity']):,} units
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.download_button(
            label="📥 Download QR Label (PNG)",
            data=qr_png_manage,
            file_name=f"qr_label_{record['batch_code']}.png",
            mime="image/png",
            width="stretch",
            key=f"dl_qr_manage_{record['batch_code']}",
        )


# ---------------------------------------------------------------------------
# PAGE 6: RESTOCK ORDERS
# ---------------------------------------------------------------------------
elif page == "Restock Orders":
    render_header(
        "Restock & Purchase Order Suggestions",
        f"Non-quarantined batches below the active low-stock threshold (<{low_stock_threshold} units), grouped by supplier.",
        f"Target: {2 * low_stock_threshold} Units",
    )

    restock_df = df_all[
        (df_all["quarantined"] == 0) & (df_all["quantity"] < low_stock_threshold)
    ].copy()

    if restock_df.empty:
        st.success(
            f"All active (non-quarantined) batches have at least **{low_stock_threshold}** units in stock. No restock orders needed!"
        )
        st.stop()

    target_stock = 2 * low_stock_threshold
    restock_df["target_stock"] = target_stock
    restock_df["suggested_reorder_qty"] = (target_stock - restock_df["quantity"]).astype(int)
    restock_df["estimated_po_cost"] = (
        restock_df["suggested_reorder_qty"] * restock_df["unit_price"]
    ).round(2)
    restock_df = restock_df.sort_values(["supplier", "quantity", "expiry_date"])

    supplier_summary = (
        restock_df.groupby("supplier", as_index=False)
        .agg(
            batches=("batch_code", "count"),
            reorder_units=("suggested_reorder_qty", "sum"),
            estimated_cost=("estimated_po_cost", "sum"),
        )
        .sort_values("estimated_cost", ascending=False)
    )

    r1, r2, r3, r4 = st.columns(4, gap="medium")
    with r1:
        st.markdown(
            kpi_card(
                "Batches to Reorder",
                f"{len(restock_df)}",
                f"Active batches < {low_stock_threshold} units",
                "#0F4C81",
            ),
            unsafe_allow_html=True,
        )
    with r2:
        st.markdown(
            kpi_card(
                "Suppliers Affected",
                f"{len(supplier_summary)}",
                "Distinct PO vendors",
                "#0284C7",
            ),
            unsafe_allow_html=True,
        )
    with r3:
        st.markdown(
            kpi_card(
                "Total Reorder Units",
                f"{int(restock_df['suggested_reorder_qty'].sum()):,}",
                f"To restore stock to {target_stock} units",
                "#0D9488",
            ),
            unsafe_allow_html=True,
        )
    with r4:
        st.markdown(
            kpi_card(
                "Estimated PO Cost",
                format_inr(float(restock_df["estimated_po_cost"].sum())),
                "Projected replenishment spend",
                "#D97706",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    export_restock = restock_df[
        [
            "supplier",
            "batch_code",
            "medicine_name",
            "category",
            "quantity",
            "target_stock",
            "suggested_reorder_qty",
            "unit_price",
            "estimated_po_cost",
            "status",
        ]
    ].rename(
        columns={
            "supplier": "Supplier",
            "batch_code": "Batch Code",
            "medicine_name": "Medicine Name",
            "category": "Category",
            "quantity": "Current Qty",
            "target_stock": "Target Stock (2x)",
            "suggested_reorder_qty": "Suggested Reorder Qty",
            "unit_price": "Unit Price (INR)",
            "estimated_po_cost": "Estimated PO Cost (INR)",
            "status": "Status",
        }
    )

    st.download_button(
        label="📥 Download Restock CSV",
        data=export_restock.to_csv(index=False).encode("utf-8"),
        file_name=f"pharmatrack_restock_orders_{date.today().isoformat()}.csv",
        mime="text/csv",
        width="stretch",
    )

    st.markdown("<div style='height: 0.65rem;'></div>", unsafe_allow_html=True)
    st.markdown("#### Supplier PO Summary")
    sup_display = supplier_summary.rename(
        columns={
            "supplier": "Supplier",
            "batches": "Batches",
            "reorder_units": "Total Reorder Units",
            "estimated_cost": "Estimated PO Cost (₹)",
        }
    )
    st.dataframe(
        sup_display.style.format(
            {
                "Total Reorder Units": "{:,}",
                "Estimated PO Cost (₹)": "₹{:,.2f}",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    st.markdown("#### Detailed Reorder Lines by Supplier")
    for _, sup_row in supplier_summary.iterrows():
        sup_name = sup_row["supplier"]
        sup_lines = export_restock[export_restock["Supplier"] == sup_name]
        with st.expander(
            f"{sup_name} — {int(sup_row['batches'])} batch(es) · {int(sup_row['reorder_units']):,} units · {format_inr(float(sup_row['estimated_cost']))}",
            expanded=True,
        ):
            st.dataframe(
                sup_lines.drop(columns=["Supplier"])
                .style.map(style_status_cell, subset=["Status"])
                .format(
                    {
                        "Current Qty": "{:,}",
                        "Target Stock (2x)": "{:,}",
                        "Suggested Reorder Qty": "{:,}",
                        "Unit Price (INR)": "₹{:,.2f}",
                        "Estimated PO Cost (INR)": "₹{:,.2f}",
                    }
                ),
                width="stretch",
                hide_index=True,
            )


# ---------------------------------------------------------------------------
# PAGE 7: EXPIRY RECOVERY (Near-Expiry Discount & Transfer Marketplace)
# ---------------------------------------------------------------------------
elif page == "Expiry Recovery":
    render_header(
        "Near-Expiry Discount & Transfer Marketplace",
        f"Recover value from Warning (≤ {warning_days}d) and Critical (≤ {CRITICAL_DAYS}d) stock through inter-branch transfers or tiered clearance pricing.",
        "Revenue Recovery",
    )

    recovery_df = build_expiry_recovery_plan(df_all, warning_days)

    # Mini tiered discount legend
    st.markdown(
        f"""
        <div style="margin-bottom:0.85rem; font-size:0.83rem; color:#334155;">
            <strong>Tiered Clearance Rules:</strong> &nbsp;
            <span class="status-pill pill-critical">Critical (≤{CRITICAL_DAYS}d): 35% Discount &rarr; 65% Recovery</span>
            <span class="status-pill pill-warning">Warning ({CRITICAL_DAYS + 1}–{warning_days}d): 20% Discount &rarr; 80% Recovery</span>
            <span class="status-pill pill-safe">Inter-Branch Transfer: Up to 100% Value Preserved</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if recovery_df.empty:
        st.success(
            f"Great news! There are no non-quarantined batches expiring within the next **{warning_days} days**."
        )
        st.stop()

    total_risk = float(recovery_df["total_value"].sum())
    total_recovery = float(recovery_df["recovery_value"].sum())
    total_loss = float(recovery_df["estimated_loss"].sum())
    n_crit_rec = int((recovery_df["days_left"] <= CRITICAL_DAYS).sum())
    n_warn_rec = int((recovery_df["days_left"] > CRITICAL_DAYS).sum())
    recovery_pct = (total_recovery / total_risk * 100.0) if total_risk > 0 else 0.0

    # 4 Executive Recovery KPI Cards
    rk1, rk2, rk3, rk4 = st.columns(4, gap="medium")
    with rk1:
        st.markdown(
            kpi_card(
                "VALUE AT RISK (INR)",
                format_inr(total_risk),
                f"Active Warning + Critical (≤{warning_days}d)",
                "#DC2626",
            ),
            unsafe_allow_html=True,
        )
    with rk2:
        st.markdown(
            kpi_card(
                "PROJECTED CLEARANCE RECOVERY",
                format_inr(total_recovery),
                f"{recovery_pct:.1f}% blended recovery rate",
                "#0D9488",
            ),
            unsafe_allow_html=True,
        )
    with rk3:
        st.markdown(
            kpi_card(
                "POTENTIAL WRITE-OFF AVOIDED",
                format_inr(total_recovery),
                f"Net discount loss absorbed: {format_inr(total_loss)}",
                "#0F4C81",
            ),
            unsafe_allow_html=True,
        )
    with rk4:
        st.markdown(
            kpi_card(
                "ACTIONABLE BATCHES",
                f"{len(recovery_df)}",
                f"{n_crit_rec} Critical · {n_warn_rec} Warning",
                "#D97706",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

    # Grouped Bar Chart comparing Original Risk vs Clearance Recovery vs Net Loss by Category
    st.markdown(
        """
        <div class="pt-card">
            <div class="pt-section-title">Recovery Comparison by Therapeutic Category (INR)</div>
            <div class="pt-section-sub">Original value at risk compared against projected clearance recovery and net loss absorbed</div>
        """,
        unsafe_allow_html=True,
    )
    cat_rec = (
        recovery_df.groupby("category", as_index=False)
        .agg(
            original_val=("total_value", "sum"),
            recovery_val=("recovery_value", "sum"),
            loss_val=("estimated_loss", "sum"),
        )
        .sort_values("original_val", ascending=False)
    )
    fig_rec = go.Figure(
        data=[
            go.Bar(
                name="Original Value at Risk (₹)",
                x=cat_rec["category"],
                y=cat_rec["original_val"],
                marker_color="#0F4C81",
                hovertemplate="<b>%{x}</b><br>Original Value: ₹%{y:,.2f}<extra></extra>",
            ),
            go.Bar(
                name="Clearance Recovery (₹)",
                x=cat_rec["category"],
                y=cat_rec["recovery_val"],
                marker_color="#0D9488",
                hovertemplate="<b>%{x}</b><br>Clearance Recovery: ₹%{y:,.2f}<extra></extra>",
            ),
            go.Bar(
                name="Net Loss Absorbed (₹)",
                x=cat_rec["category"],
                y=cat_rec["loss_val"],
                marker_color="#EA580C",
                hovertemplate="<b>%{x}</b><br>Net Loss Absorbed: ₹%{y:,.2f}<extra></extra>",
            ),
        ]
    )
    fig_rec.update_layout(
        barmode="group",
        height=330,
        margin=dict(l=16, r=16, t=18, b=46),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="top", y=-0.16, xanchor="center", x=0.5),
        xaxis=dict(title="", showgrid=False, tickfont=dict(size=12, color="#334155")),
        yaxis=dict(
            title="INR (₹)",
            gridcolor="#E2E8F0",
            zeroline=False,
            tickfont=dict(size=11, color="#475569"),
        ),
    )
    st.plotly_chart(fig_rec, width="stretch")
    st.markdown("</div>", unsafe_allow_html=True)

    # Export table & CSV download
    export_recovery = recovery_df[
        [
            "batch_code",
            "medicine_name",
            "category",
            "days_left",
            "zone",
            "quantity",
            "total_value",
            "recommended_action",
            "target_branch",
            "discount_pct",
            "recovery_value",
            "estimated_loss",
        ]
    ].rename(
        columns={
            "batch_code": "Batch Code",
            "medicine_name": "Medicine Name",
            "category": "Category",
            "days_left": "Days Left",
            "zone": "Zone",
            "quantity": "Qty",
            "total_value": "Original Value (₹)",
            "recommended_action": "Recommended Action",
            "target_branch": "Target Branch",
            "discount_pct": "Discount %",
            "recovery_value": "Recovery Value (₹)",
            "estimated_loss": "Estimated Loss (₹)",
        }
    )

    tb_left, tb_right = st.columns([3.2, 1.3], vertical_alignment="center")
    with tb_left:
        st.markdown("#### Interactive Recovery Marketplace")
    with tb_right:
        st.download_button(
            label="📥 Download Recovery Plan CSV",
            data=export_recovery.to_csv(index=False).encode("utf-8"),
            file_name=f"pharmatrack_expiry_recovery_{date.today().isoformat()}.csv",
            mime="text/csv",
            width="stretch",
        )

    def _style_zone(val: str) -> str:
        if "Critical" in str(val):
            return "background-color: #FFEDD5; color: #9A3412; font-weight: 700;"
        return "background-color: #FEF3C7; color: #92400E; font-weight: 600;"

    styled_rec = (
        export_recovery.style.map(_style_zone, subset=["Zone"])
        .format(
            {
                "Days Left": "{:+d}",
                "Qty": "{:,}",
                "Original Value (₹)": "₹{:,.2f}",
                "Discount %": "{:d}%",
                "Recovery Value (₹)": "₹{:,.2f}",
                "Estimated Loss (₹)": "₹{:,.2f}",
            }
        )
    )
    st.dataframe(styled_rec, width="stretch", hide_index=True)

    # Interactive Simulate Recovery Action panel
    st.markdown("<div style='height: 0.75rem;'></div>", unsafe_allow_html=True)
    st.markdown("#### ⚡ Simulate Recovery Action")
    rec_codes = recovery_df["batch_code"].tolist()
    rec_label_map = {
        r["batch_code"]: f"{r['batch_code']}  —  {r['medicine_name']} ({int(r['days_left']):+d}d · {r['target_branch']})"
        for _, r in recovery_df.iterrows()
    }

    with st.container(border=True):
        sel_rec_code = st.selectbox(
            "Select Near-Expiry Batch",
            options=rec_codes,
            format_func=lambda c: rec_label_map[c],
            key="recovery_batch_select",
        )
        sel_rec_row = recovery_df[recovery_df["batch_code"] == sel_rec_code].iloc[0]

        st.markdown(
            f"""
            <div style="font-size:0.86rem; color:#334155; margin-bottom:0.65rem;">
                <strong>Target Branch:</strong> {sel_rec_row['target_branch']} &nbsp;·&nbsp;
                <strong>Recommended:</strong> {sel_rec_row['recommended_action']} &nbsp;·&nbsp;
                <strong>Original Value:</strong> {format_inr(float(sel_rec_row['total_value']))} &nbsp;·&nbsp;
                <strong>Clearance Recovery ({int(sel_rec_row['discount_pct'])}% off):</strong> {format_inr(float(sel_rec_row['recovery_value']))}
            </div>
            """,
            unsafe_allow_html=True,
        )

        act_c1, act_c2 = st.columns(2, gap="medium")
        with act_c1:
            if st.button(
                "🚚 Approve Inter-Branch Transfer",
                type="primary",
                width="stretch",
                key="btn_sim_transfer",
            ):
                log_audit_event(
                    action="TRANSFER",
                    batch_code=sel_rec_code,
                    details=(
                        f"Approved inter-branch transfer of {sel_rec_row['medicine_name']} "
                        f"({int(sel_rec_row['quantity'])} units) to {sel_rec_row['target_branch']} | "
                        f"Value saved: ₹{float(sel_rec_row['total_value']):,.2f}"
                    ),
                )
                st.toast(
                    f"Transfer approved for {sel_rec_code} → {sel_rec_row['target_branch']}!",
                    icon="🚚",
                )
                st.success(
                    f"Logged **`TRANSFER`** for **`{sel_rec_code}`** → **{sel_rec_row['target_branch']}** "
                    f"(value saved: **{format_inr(float(sel_rec_row['total_value']))}**)."
                )
        with act_c2:
            if st.button(
                "🏷️ Publish Clearance Discount",
                type="secondary",
                width="stretch",
                key="btn_sim_clearance",
            ):
                log_audit_event(
                    action="CLEARANCE",
                    batch_code=sel_rec_code,
                    details=(
                        f"Published {int(sel_rec_row['discount_pct'])}% clearance discount for "
                        f"{sel_rec_row['medicine_name']} ({int(sel_rec_row['quantity'])} units) | "
                        f"Projected recovery: ₹{float(sel_rec_row['recovery_value']):,.2f}"
                    ),
                )
                st.toast(
                    f"Published {int(sel_rec_row['discount_pct'])}% clearance for {sel_rec_code}!",
                    icon="🏷️",
                )
                st.success(
                    f"Logged **`CLEARANCE`** for **`{sel_rec_code}`** at **{int(sel_rec_row['discount_pct'])}% off** "
                    f"(projected recovery: **{format_inr(float(sel_rec_row['recovery_value']))}**)."
                )


# ---------------------------------------------------------------------------
# PAGE 8: AUDIT LOG
# ---------------------------------------------------------------------------
elif page == "Audit Log":
    if not is_admin:
        st.error("Access denied. Only **Admin** users can view the Audit Log.")
        st.stop()

    render_header(
        "System Audit & Activity Log",
        "Chronological trace of every add, update, delete, dispatch, quarantine, bulk upload, and PDF export.",
        "Compliance Trail",
    )

    df_logs = load_audit_logs()

    if df_logs.empty:
        st.info(
            "No audit events recorded yet. Perform an **Add**, **Bulk CSV Upload**, **FEFO Dispatch**, "
            "**Update**, **Quarantine**, **Delete**, or **PDF Export** action to populate the activity log."
        )
        st.stop()

    admin_actions_count = int((df_logs["username"].astype(str).str.lower() == "admin").sum())
    latest_row = df_logs.iloc[0]

    a1, a2, a3 = st.columns(3, gap="medium")
    with a1:
        st.markdown(
            kpi_card("Total Events", f"{len(df_logs)}", "All logged system activities", "#0F4C81"),
            unsafe_allow_html=True,
        )
    with a2:
        st.markdown(
            kpi_card(
                "Admin Actions",
                f"{admin_actions_count}",
                f"{len(df_logs) - admin_actions_count} non-admin / staff event(s)",
                "#0D9488",
            ),
            unsafe_allow_html=True,
        )
    with a3:
        st.markdown(
            kpi_card(
                "Last Recorded Action",
                str(latest_row["action"]),
                f"{latest_row['batch_code']} · {latest_row['username']} · {latest_row['timestamp']}",
                "#0284C7",
            ),
            unsafe_allow_html=True,
        )

    st.markdown("<div style='height: 1rem;'></div>", unsafe_allow_html=True)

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
            | filtered_logs["username"].str.lower().str.contains(q, na=False)
        ]

    export_logs = filtered_logs.rename(
        columns={
            "id": "Log ID",
            "timestamp": "Timestamp",
            "username": "Username",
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


# ---------------------------------------------------------------------------
# Subtle Global Footer Caption
# ---------------------------------------------------------------------------
st.markdown(
    '<div class="pt-footer">PharmaTrack &bull; Batch &amp; Expiry Inventory Management System</div>',
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Floating Mini Chatbot Window ("PharmaTrack Copilot" — Hybrid Gemini + SQL)
# ---------------------------------------------------------------------------
def _get_gemini_api_key() -> Optional[str]:
    """Read GEMINI_API_KEY securely from st.secrets or environment variables."""
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY")
        if secret_key and str(secret_key).strip():
            return str(secret_key).strip()
    except Exception:
        pass
    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    return env_key if env_key else None


def _build_live_inventory_context(
    df: pd.DataFrame,
    low_stock_threshold: int,
    warning_days: int,
) -> str:
    """Build a compact plain-text snapshot of live SQLite inventory for Gemini."""
    if df.empty:
        return "Inventory is currently empty."

    total_batches = len(df)
    total_value = float(df["total_value"].sum())
    expired = df[df["expiry_status"] == STATUS_EXPIRED]
    critical = df[df["expiry_status"] == STATUS_CRITICAL]
    quarantined = df[df["quarantined"] == 1]
    low_stock = df[(df["quarantined"] == 0) & (df["quantity"] < low_stock_threshold)]

    cat_lines = [
        f"- {cat}: {int(grp['quantity'].sum())} units, {format_inr(float(grp['total_value'].sum()))}"
        for cat, grp in df.groupby("category")
    ]
    sup_lines = [
        f"- {sup}: {int(len(grp))} batch(es), {format_inr(float(grp['total_value'].sum()))}"
        for sup, grp in df.groupby("supplier")
    ]

    def _fmt_rows(sub: pd.DataFrame, limit: Optional[int] = None) -> str:
        if sub.empty:
            return "  None"
        view = sub if limit is None else sub.head(limit)
        return "\n".join(
            f"  - {r['batch_code']} | {r['medicine_name']} | {r['category']} | "
            f"{int(r['quantity'])} units | ₹{float(r['unit_price']):,.2f} | "
            f"{r['expiry_date']} | {r['status']} | {r['supplier']}"
            for _, r in view.iterrows()
        )

    return (
        f"Reference Date: {date.today().isoformat()}\n"
        f"Active Alert Settings: Low Stock < {low_stock_threshold} units | Warning Window <= {warning_days} days\n"
        f"Totals: {total_batches} batches, {int(df['quantity'].sum())} units, Total Value: {format_inr(total_value)}\n"
        f"Counts: {len(expired)} Expired | {len(critical)} Critical (<=30d) | {len(quarantined)} Quarantined | {len(low_stock)} Low Stock\n\n"
        f"Category Totals:\n" + "\n".join(cat_lines) + "\n\n"
        f"Supplier Totals:\n" + "\n".join(sup_lines) + "\n\n"
        f"Full Live Batch Inventory ({total_batches} batches):\n{_fmt_rows(df.sort_values(['expiry_date', 'batch_code']))}"
    )


def _ask_copilot_hybrid(
    question: str,
    df: pd.DataFrame,
    low_stock_threshold: int,
    warning_days: int,
    api_key: Optional[str],
) -> dict:
    """
    Answer using Gemini (gemini-3.5-flash-lite) when GEMINI_API_KEY is available;
    gracefully fall back to deterministic read-only parameterized SQL otherwise.
    """
    fallback_reason: Optional[str] = None
    if api_key:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            context = _build_live_inventory_context(df, low_stock_threshold, warning_days)
            sys_prompt = (
                "You are PharmaTrack Copilot, a friendly, sharp AI assistant embedded inside "
                "the PharmaTrack pharmaceutical inventory management system. Answer ANY question "
                "the user asks naturally—including casual greetings like 'hi', general "
                "pharmaceutical/supply-chain concepts, or questions about the live inventory. "
                "When the user asks about current stock, batches, expiry dates, suppliers, values, "
                "or alerts, use the provided LIVE INVENTORY SNAPSHOT with exact INR ₹ figures and "
                "batch codes."
            )
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=f"LIVE INVENTORY SNAPSHOT:\n{context}\n\nUSER QUESTION:\n{question}",
                config=types.GenerateContentConfig(
                    system_instruction=sys_prompt,
                    temperature=0.4,
                ),
            )
            text = (response.text or "").strip()
            if text:
                return {
                    "summary": text,
                    "df": None,
                    "sql_display": None,
                    "mode": "Gemini",
                    "fallback_reason": None,
                }
            fallback_reason = "Empty response returned by gemini-3.5-flash-lite"
        except Exception as exc:
            err_type = type(exc).__name__
            err_msg = str(exc).strip().splitlines()[0][:180] if str(exc).strip() else "Unknown error"
            fallback_reason = f"{err_type}: {err_msg}"

    # Safe deterministic offline SQL fallback
    res = parse_inventory_query(
        question,
        low_stock_threshold=low_stock_threshold,
        warning_days=warning_days,
    )
    res["mode"] = "SQL"
    res["fallback_reason"] = fallback_reason
    return res


@st.dialog("PharmaTrack AI Copilot", width="large")
def open_copilot_dialog(
    df_live: pd.DataFrame,
    low_stock_threshold: int,
    warning_days: int,
) -> None:
    """Wide, centered modal chatbot dialog with Gemini + Safe Offline SQL."""
    if "copilot_messages" not in st.session_state:
        st.session_state["copilot_messages"] = []

    api_key = _get_gemini_api_key()
    badge_html = (
        '<span class="copilot-badge-online">Online &bull; Gemini</span>'
        if api_key
        else '<span class="copilot-badge-offline">Offline &bull; Smart SQL</span>'
    )

    h_left, h_right = st.columns([4.5, 1], vertical_alignment="center")
    with h_left:
        st.markdown(
            f"{badge_html} &nbsp; <span style='font-size:0.82rem; color:#64748B;'>"
            "Ask about expiring batches, stock value, quarantined holds, or restock orders.</span>",
            unsafe_allow_html=True,
        )
    with h_right:
        if st.button("Clear", key="dlg_copilot_clear", width="stretch"):
            st.session_state["copilot_messages"] = []
            st.rerun(scope="fragment")

    # 3 quick-prompt buttons in a horizontal row
    starter_prompts = [
        "Which antibiotics expire soon?",
        "Value at risk right now?",
        "What should I reorder?",
    ]
    triggered: Optional[str] = None
    sp_cols = st.columns(3, gap="small")
    for idx, sp in enumerate(starter_prompts):
        with sp_cols[idx]:
            if st.button(sp, key=f"dlg_sp_{idx}", width="stretch"):
                triggered = sp

    # Scrollable chat messages container
    chat_box = st.container(height=360, border=True)
    with chat_box:
        if not st.session_state["copilot_messages"]:
            st.caption(
                "Click a quick prompt above or type your own question below to query live inventory data."
            )
        for msg in st.session_state["copilot_messages"]:
            with st.chat_message(msg["role"]):
                if msg["role"] == "user":
                    st.markdown(msg["content"])
                else:
                    st.markdown(msg["summary"])
                    res_df = msg.get("df")
                    if isinstance(res_df, pd.DataFrame) and not res_df.empty:
                        cols_keep = [
                            c
                            for c in [
                                "batch_code",
                                "medicine_name",
                                "quantity",
                                "stock_value",
                                "suggested_reorder_qty",
                                "estimated_po_cost",
                                "expiry_date",
                                "status",
                            ]
                            if c in res_df.columns
                        ]
                        mini_df = res_df[cols_keep].head(15).rename(
                            columns={
                                "batch_code": "Batch",
                                "medicine_name": "Medicine",
                                "quantity": "Qty",
                                "stock_value": "Value (₹)",
                                "suggested_reorder_qty": "Reorder",
                                "estimated_po_cost": "PO (₹)",
                                "expiry_date": "Expiry",
                                "status": "Status",
                            }
                        )
                        st.dataframe(mini_df, width="stretch", hide_index=True)
                    if msg.get("sql_display"):
                        with st.expander("View Generated Read-Only SQL", expanded=False):
                            st.code(msg["sql_display"], language="sql")
                    if msg.get("fallback_reason"):
                        st.caption(f"Gemini error: {msg['fallback_reason']}")

    # Clean, reliably typable form input inside the dialog
    with st.form(key="copilot_form", clear_on_submit=True):
        inp_col, send_col = st.columns([5, 1], vertical_alignment="center")
        with inp_col:
            user_q = st.text_input(
                "Ask Copilot",
                placeholder="Ask anything about your stock...",
                label_visibility="collapsed",
            )
        with send_col:
            send_clicked = st.form_submit_button(
                "Send",
                type="primary",
                width="stretch",
            )

    active_q = triggered or (user_q.strip() if send_clicked and user_q.strip() else None)
    if active_q:
        st.session_state["copilot_messages"].append(
            {"role": "user", "content": active_q}
        )
        if not api_key and "value at risk" in active_q.lower():
            at_risk_df = df_live[
                df_live["expiry_status"].isin([STATUS_EXPIRED, STATUS_CRITICAL])
                | (df_live["quarantined"] == 1)
            ].copy()
            risk_val = float(at_risk_df["total_value"].sum()) if not at_risk_df.empty else 0.0
            result = {
                "summary": (
                    f"Total **value at risk** (Expired, Critical ≤{CRITICAL_DAYS}d, or Quarantined) is "
                    f"**{format_inr(risk_val)}** across **{len(at_risk_df)}** batch(es)."
                ),
                "df": at_risk_df.rename(columns={"total_value": "stock_value"}),
                "sql_display": (
                    "SELECT batch_code, medicine_name, quantity, ROUND(quantity * unit_price, 2) AS stock_value, expiry_date\n"
                    "FROM batches\n"
                    "WHERE expiry_date <= date('now', '+30 days') OR COALESCE(quarantined, 0) = 1\n"
                    "ORDER BY expiry_date ASC;"
                ),
            }
        else:
            result = _ask_copilot_hybrid(
                question=active_q,
                df=df_live,
                low_stock_threshold=low_stock_threshold,
                warning_days=warning_days,
                api_key=api_key,
            )

        st.session_state["copilot_messages"].append(
            {
                "role": "assistant",
                "summary": result["summary"],
                "df": result.get("df"),
                "sql_display": result.get("sql_display"),
                "fallback_reason": result.get("fallback_reason"),
            }
        )
        st.rerun(scope="fragment")


def render_floating_copilot(
    df_live: pd.DataFrame,
    low_stock_threshold: int,
    warning_days: int,
) -> None:
    """Render the floating bottom-right trigger button that opens the Copilot dialog."""
    if st.button("💬 Ask Copilot", key="floating_copilot_btn"):
        open_copilot_dialog(df_live, low_stock_threshold, warning_days)


render_floating_copilot(df_all, low_stock_threshold, warning_days)
