<div align="center">

  <h1>💊 PharmaTrack</h1>
  <h3><b>Enterprise Pharmaceutical Batch, Expiry & AI Inventory Management System</b></h3>

  <p>
    <i>Real-time expiry tracking • FEFO dispatch • Near-Expiry Recovery • Floating Gemini AI Copilot • Audit-ready PDF compliance</i>
  </p>

  <!-- Live Demo & Tech Badges -->
  <p>
    <a href="https://pharmatrack-inventory.streamlit.app">
      <img src="https://img.shields.io/badge/LIVE%20DEMO-Launch%20PharmaTrack-00B4A0?style=for-the-badge&logo=streamlit&logoColor=white" alt="Live Demo"/>
    </a>
    <a href="https://github.com/PMMODI05/pharmatrack-inventory">
      <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
    </a>
    <a href="https://streamlit.io">
      <img src="https://img.shields.io/badge/Streamlit-Community%20Cloud-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white" alt="Streamlit"/>
    </a>
    <a href="https://www.sqlite.org">
      <img src="https://img.shields.io/badge/Database-SQLite3-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite"/>
    </a>
    <a href="https://ai.google.dev">
      <img src="https://img.shields.io/badge/AI%20Copilot-Gemini%20API-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini AI"/>
    </a>
  </p>

  <p>
    <img src="https://img.shields.io/badge/Security-RBAC%20(Admin%20%2F%20Staff)-0F172A?style=flat-square" alt="RBAC"/>
    <img src="https://img.shields.io/badge/Logic-FEFO%20Engine-0D9488?style=flat-square" alt="FEFO"/>
    <img src="https://img.shields.io/badge/Reporting-PDF%20%26%20CSV%20%26%20QR-D97706?style=flat-square" alt="Exports"/>
    <img src="https://img.shields.io/badge/Status-Production%20Demo%20Ready-16A34A?style=flat-square" alt="Status"/>
  </p>

</div>

---

## 🚀 Live Demo Access

🔗 **App URL:** [pharmatrack-inventory.streamlit.app](https://pharmatrack-inventory.streamlit.app)

| Role | Username | Password | Access Level |
| :--- | :--- | :--- | :--- |
| **Admin** | `admin` | `admin123` | Full CRUD, Quarantine, Delete, PDF Compliance, Restock, Audit Log & AI Copilot |
| **Staff** | `staff` | `staff123` | Dashboard, Inventory View, FEFO Dispatch, Expiry Recovery & AI Copilot |

---

## ✨ Key Modules & Features

| Module | What It Does |
| :--- | :--- |
| **📊 Executive Dashboard** | Real-time KPI cards (Total Batches, INR `₹` Valuation, Expiring Soon, Expired/Quarantined/Low), Category Bar Chart, Status Donut Chart, and 1-click **PDF Compliance Report** |
| **🤖 Floating AI Copilot** | Always-accessible centered modal dialog (`💬 Ask Copilot`) powered by **Google Gemini API** reading live SQLite inventory context, with safe deterministic **read-only SQL fallback** |
| **🔄 Near-Expiry Recovery** | Automated tiered clearance pricing (**35% off** Critical / **20% off** Warning), inter-branch transfer matching (*Vadodara Central Hospital*, *Ahmedabad Metro Pharmacy*, *Surat Trauma Care*), and **₹ Recovered vs. ₹ Lost** analytics |
| **⚡ FEFO Stock Dispatch** | First-Expired, First-Out allocation engine that automatically prioritizes earliest-expiring eligible stock while blocking expired or quarantined batches |
| **📋 Inventory Table** | Instant search by Medicine Name / Batch Code, Category & Status filters, Low-Stock toggle, color-coded badges, and filtered **CSV export** |
| **➕ Add & Bulk Import** | Validated single-batch registration form plus **Bulk CSV Upload** for fast warehouse onboarding |
| **🏷️ Manage, Quarantine & QR** | Edit quantities/pricing/expiry, toggle **Recall / Quarantine holds**, permanent delete confirmation, and downloadable **Printable QR Code Batch Labels (PNG)** |
| **📦 Restock Orders** | Auto-generated **Supplier PO Summary** for non-quarantined low-stock batches with projected replenishment cost and CSV export |
| **🛡️ System Audit Log** | Pre-seeded chronological compliance trail tracking every `ADD`, `UPDATE`, `DISPATCH`, `TRANSFER`, `CLEARANCE`, `QUARANTINE`, `DELETE`, `BULK_UPLOAD`, and `PDF_EXPORT` |
| **🎚️ Dynamic Alert Settings** | Live sidebar sliders for *Critical Days*, *Warning Days*, and *Low-Stock Threshold* that dynamically recalculate KPIs and alerts across the app |

---

## 🏗️ Tech Stack & Architecture

```text
pharmatrack-inventory/
├── app.py               # Single-file production Streamlit application (UI, Auth, DB, FEFO, AI, PDF, QR)
├── requirements.txt     # Lightweight dependencies (streamlit, pandas, plotly, fpdf2, qrcode, google-genai)
└── README.md            # Project documentation & live demo guide
