# PharmaTrack — Batch & Expiry Inventory Management System

A production-ready, single-folder web application built with **Python**, **Streamlit**, and **SQLite** for managing pharmaceutical batches, monitoring shelf-life risks, preventing stockouts, and exporting filtered compliance reports.

---

## ✨ Key Features

- **Executive Dashboard**
  - **4 KPI Metric Cards**: Total Batches, Total Inventory Value (INR / ₹), Expiring Soon (≤ 90 days), and Expired / Low Stock Alerts.
  - **Interactive Plotly Charts**:
    - Bar chart of Stock Quantity by Therapeutic Category (with batch count & INR value tooltips).
    - Donut chart of Batch Expiry Status breakdown (*Safe*, *Warning*, *Critical*, *Expired*).
  - **Action Required Table**: Dedicated highlight view for *Expired* and *Critical (≤ 30d)* batches with value-at-risk calculation.
- **Inventory Table**
  - Real-time search by **Medicine Name**, **Batch Code**, or **Manufacturer**.
  - Filter by **Category**, **Expiry Status**, and **Low Stock (< 50 units)**.
  - Automatically computed **Days Left** and color-coded **Status** badges.
  - One-click **Download Filtered CSV Report** export.
- **Add New Batch**
  - Validated entry form (no empty fields, quantity > 0, unit price > 0, expiry date > manufacture date, unique batch code check).
  - Immediate SQLite persistence with confirmation toast notifications.
- **Manage & Update**
  - Select any existing batch by **Batch Code** to update its Stock Quantity, Unit Price, or Expiry Date.
  - Permanently delete obsolete batches with a mandatory confirmation checkbox.

---

## 🗂️ Folder Structure

```text
.
├── app.py              # Main Streamlit application & SQLite data layer
├── requirements.txt    # Python dependencies (streamlit, pandas, plotly)
├── README.md           # Project documentation & deployment guide
└── inventory.db        # Auto-created & seeded SQLite database on first run
```

---

## 🗄️ Database Schema (`inventory.db`)

On first launch, PharmaTrack automatically creates the `batches` table and seeds **25 realistic pharmaceutical batch records** across 6 categories (*Antibiotics*, *Analgesics*, *Cardiovascular*, *Vitamins*, *Antacids*, *Injectables*):

- **4** batches already **Expired** (`< 0` days)
- **6** batches **Critical** (`0–30` days remaining)
- **5** batches **Warning** (`31–90` days remaining)
- **10** batches **Safe** (`> 90` days remaining)
- Includes multiple **Low Stock** items (`quantity < 50`) to demonstrate alert handling.

| Column | Type | Notes |
| --- | --- | --- |
| `id` | `INTEGER` | Primary key (autoincrement) |
| `batch_code` | `TEXT` | Unique batch identifier |
| `medicine_name` | `TEXT` | Drug name & strength |
| `category` | `TEXT` | Therapeutic category |
| `manufacturer` | `TEXT` | Pharmaceutical manufacturer |
| `quantity` | `INTEGER` | Current stock units |
| `unit_price` | `REAL` | Price per unit in INR (₹) |
| `manufacture_date` | `TEXT` | ISO date (`YYYY-MM-DD`) |
| `expiry_date` | `TEXT` | ISO date (`YYYY-MM-DD`) |
| `supplier` | `TEXT` | Distributor / supplier name |
| `last_updated` | `TEXT` | Last modified timestamp |

All database operations use **parameterized SQL queries** to protect against SQL injection.

---

## 🛠️ Tech Stack

- **Frontend & App Framework**: Streamlit
- **Database**: SQLite 3 (built into Python's standard library)
- **Data Processing**: Pandas
- **Visualizations**: Plotly

---

## 🚀 Run Locally

1. **Clone or download** this folder.
2. **Create and activate a virtual environment** (recommended):
   ```bash
   python -m venv .venv
   # Windows (PowerShell)
   .venv\Scripts\Activate.ps1
   # macOS / Linux
   source .venv/bin/activate
   ```
3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
4. **Launch the app**:
   ```bash
   streamlit run app.py
   ```
5. Open the local URL shown in your terminal (usually `http://localhost:8501`).

> **Note:** `inventory.db` is created and seeded automatically on the first run. To reset the demo data, stop the app, delete `inventory.db`, and restart `streamlit run app.py`.

---

## ☁️ Deploy to Streamlit Community Cloud

1. Push `app.py`, `requirements.txt`, and `README.md` to a public or private **GitHub repository**.
2. Go to [share.streamlit.io](https://share.streamlit.io/) and sign in with GitHub.
3. Click **New app**, then select:
   - **Repository**: `<your-username>/<your-repo>`
   - **Branch**: `main`
   - **Main file path**: `app.py`
4. Click **Deploy!** — no secrets, environment variables, or extra configuration are required.

---

## 🔒 Security & Data Notes

- Uses **parameterized SQL queries** (`?` placeholders) throughout.
- No hardcoded secrets, API keys, or paid external services.
- Note that Streamlit Community Cloud has an ephemeral filesystem: changes saved to `inventory.db` persist for the lifetime of the running container and re-seed cleanly on cold restarts.

