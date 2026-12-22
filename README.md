# ⚡ QuickBite — Neon Operations & Statistical Analytics

End-to-end Food Delivery Analytics web application built with **Python, MySQL (`quickbite_db`), Plotly, and Streamlit** in a custom **Pure Black + Neon** theme.

## 📁 Project Structure
- `backend.py` — Connects directly to MySQL `quickbite_db` (with automatic SQLite fallback), executes all SQL analytics (`DENSE_RANK`, `LEFT JOIN`, `CASE WHEN`, RFM), computes 1.5 × IQR outlier tables, and builds all Neon Plotly charts.
- `frontend.py` — 5-Tab Streamlit interactive dashboard with Pure Black + Neon CSS, glowing KPI cards, sidebar filters, What-If simulator, CSV export, and a dedicated **Statistical EDA & Outliers** tab.
- `.streamlit/config.toml` — Pure black + neon cyan theme configuration.
- `.env` — Pre-configured for local MySQL `quickbite_db`.
- `requirements.txt` — Required Python packages.

## 🚀 How to Run Locally
1. Extract this zip folder and open Command Prompt / Terminal inside `QuickBite_Neon_Analytics`.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Launch the dashboard:
   ```bash
   streamlit run frontend.py
   ```
