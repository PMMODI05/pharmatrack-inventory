# PharmaTrack — Batch & Expiry Inventory Management System

A production-ready, single-folder web application built with **Python**, **Streamlit**, and **SQLite** for pharmaceutical batch tracking, expiry risk management, FEFO dispatch, recall quarantine control, restock purchase order planning, printable QR labels, PDF compliance reporting, and audit logging.

---

## 🏗️ Architecture & Core Capabilities

| Module | Description |
| --- | --- |
| **RBAC Login Gate** | Dark-navy/teal authentication screen backed by SQLite `users` table using **salted SHA-256** password hashing (`salt$digest`, verified with `hmac.compare_digest`). **Admin** gets full access to all 7 pages, Quarantine, Delete, Audit Log, and Alert Settings; **Staff** is scoped to Dashboard, Inventory Table, FEFO Dispatch, and Add New Batch. |
| **Executive Dashboard** | 4 KPI metric cards (Total Batches, Inventory Value in INR / ₹, Expiring Soon, Expired/Quarantined/Low Stock), Plotly **Stock by Category** bar chart, **Batch Status Breakdown** donut chart, **Action Required** table, and a **12-Month Expiry Value Forecast** chart. |
| **Inventory Table** | Real-time search (Medicine Name, Batch Code, Manufacturer), filtering by Category / Status / Low Stock, computed `Days Left`, color-coded status badges (including purple **Quarantined**), and one-click **Filtered CSV Export**. |
| **FEFO Dispatch** | First-Expired, First-Out stock allocation engine. Automatically excludes expired and quarantined batches, previews exact batch-level deductions ordered by earliest `expiry_date`, executes atomic parameterized SQL updates, and logs every deduction as `DISPATCH`. |
| **Recall / Quarantine** | Admin toggle on **Manage & Update** to place batches on recall/quarantine hold or release them. Quarantined batches are excluded from FEFO Dispatch, tagged purple in alerts/tables, and logged as `QUARANTINE` / `RELEASE_QUARANTINE`. |
| **Restock Orders** | Groups all non-quarantined batches below the live Low Stock Threshold slider by Supplier, computes suggested reorder quantity (`2 × threshold − current_qty`) and estimated PO cost (INR), with one-click **Restock CSV Export**. |
| **Bulk CSV Upload** | Dual-tab **Add New Batch** page (*Single Entry* + *Bulk CSV Upload*) with a downloadable sample template, strict row-by-row validation, duplicate skipping, error reporting, and atomic `BULK_UPLOAD` logging. |
| **One-Click PDF Reports** | Uses `fpdf2` to generate a formatted landscape A4 **Compliance & Expiry Risk PDF** containing the report date, active thresholds, KPI summary, and Action Required table, logged as `PDF_EXPORT`. |
| **Printable QR Labels** | Uses `qrcode[pil]` to generate branded printable PNG batch labels encoding `batch_code`, `medicine_name`, `expiry_date`, and `quantity`, available right after adding a batch and on **Manage & Update**. |
| **Audit / Activity Log** | Persistent `audit_logs` table recording every `ADD`, `UPDATE` (with field diffs), `DELETE`, `BULK_UPLOAD`, `DISPATCH`, `QUARANTINE`, `RELEASE_QUARANTINE`, and `PDF_EXPORT` with the logged-in `username`. Filterable, searchable, and CSV-exportable. |
| **Dynamic Alert Settings** | Admin-only sidebar sliders for **Low Stock Threshold** (10–200 units) and **Warning Expiry Window** (45–180 days), wired dynamically into KPIs, charts, sidebar alerts, Inventory Table, and Action Required views. |

---

## 🔑 Demo Evaluation Credentials

| Role | Username | Password | Permissions |
| --- | --- | --- | --- |
| **Admin** | `admin` | `admin123` | Full access (all 7 pages, Quarantine, Delete, Alert Settings, Audit Log) |
| **Staff** | `staff` | `staff123` | Dashboard, Inventory Table, FEFO Dispatch, Add New Batch |

---

## 🗂️ Folder Structure

```text
.
├── app.py                              # Main Streamlit application & SQLite data layer
├── requirements.txt                    # Python dependencies
├── README.md                           # Architecture & deployment guide
└── inventory.db                        # Auto-created & seeded SQLite database on first run
```

---

## 🗄️ Database Schema (`inventory.db`)

Auto-created and safely migrated on startup with parameterized SQL queries throughout:

- **`batches`**: `id`, `batch_code` (UNIQUE), `medicine_name`, `category`, `manufacturer`, `quantity`, `unit_price`, `manufacture_date`, `expiry_date`, `supplier`, `last_updated`, `quarantined` (INTEGER DEFAULT 0). Seeded with **25 realistic records** when empty (4 Expired, 6 Critical, 5 Warning, 10 Safe, plus low-stock items).
- **`users`**: `id`, `username` (UNIQUE), `password_hash` (salted SHA-256), `role`.
- **`audit_logs`**: `id`, `timestamp`, `username`, `action`, `batch_code`, `details`.

---

## 🚀 Run Locally

1. **Create and activate a virtual environment** (recommended):
   ```bash
   python -m venv .venv
   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1
   # macOS / Linux
   source .venv/bin/activate
   ```
2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
3. **Launch the application**:
   ```bash
   streamlit run app.py
   ```

To reset demo data, stop the app, delete `inventory.db`, and restart `streamlit run app.py`.

---

## ☁️ Deploy to Streamlit Community Cloud

1. Push this repository to GitHub (`app.py`, `requirements.txt`, `README.md`).
2. Sign in to [share.streamlit.io](https://share.streamlit.io/) and click **New app**.
3. Set **Main file path** to `app.py` and click **Deploy!**
4. No external APIs or paid services are required. Note that Streamlit Community Cloud uses an ephemeral filesystem, so `inventory.db` re-seeds cleanly on cold restarts.
