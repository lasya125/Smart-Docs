# Minvit Pharma Business Management System

A Streamlit application for managing supplement manufacturing and distribution operations. It includes supplier and invoice records, payments, raw materials, supplier procurement comparisons, distributor orders, production planning, expenses, and budgets.

## Requirements

- Python 3.10 or newer
- Dependencies listed in `requirements.txt`

## Run locally

Create and activate a virtual environment, install the dependencies, and start Streamlit:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The app opens at <http://localhost:8501> by default. On first run it creates `business.db` in the project directory and initializes the fictional demonstration dataset from `sample_data.json`. Seeding is additive and idempotent: existing records are not replaced, and restarts do not create duplicates. The Clear all database records action still leaves the database empty after reset.

Database files are local and excluded from Git. The fictional dataset source is included in the repository so a fresh Streamlit Community Cloud deployment can initialize it. Back up any business records separately if you need to preserve them.

## Data and privacy

The database is stored locally in SQLite. The project does not include a production database in source control. Use fictional sample records for demonstrations and do not commit private business data, credentials, or environment files.

## Project files

- `app.py` — Streamlit interface and dashboard
- `business.py` — business rules, calculations, and validation
- `database.py` — SQLite schema and data access helpers
- `assets/` — application branding assets
- `test_app.py`, `test_business.py` — application and business-rule tests
