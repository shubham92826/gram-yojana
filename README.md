# 🌾 Gram Yojana — Rural Welfare Scheme Eligibility Finder

Gram Yojana is a bilingual (English / Hindi) Streamlit web app that helps citizens check potential eligibility for Indian welfare schemes, view required documents and official portal links, and inspect rule-by-rule evaluation results without requiring login or personal ID numbers.

## Key Features
- **Dynamic Rule Engine (`rule_engine.py`):** Evaluates operators (`==`, `!=`, `>=`, `<=`, `between`, `in`, `not_in`), tri-state missing inputs (`needs_verification`), override rules, and condition-wise explanations (`passed`, `needs_verification`, `failed`).
- **SQLite Storage (`db.py` & `migrate_json.py`):** Stores schemes, official portal metadata, eligibility rules, required documents, and assessment logs in `gram_yojana.db`, seeded from `schemes.json`.
- **Bilingual Eligibility UI (`app.py`):** Supports profile inputs, category & keyword filtering, expandable scheme cards, and a downloadable `.txt` checklist.
- **Admin Dashboard (`pages/admin.py`):** Add, edit, activate/deactivate, or delete schemes and rules in SQLite, with optional protection via `st.secrets["ADMIN_KEY"]`.
- **Analytics Dashboard (`pages/analytics.py`):** Visualizes scheme distribution by category, hard vs. soft rule counts, and assessment log trends using `pandas` and `plotly`.

## Project Structure
- `app.py` — Main citizen eligibility checker app
- `db.py` — SQLite schema and CRUD helpers
- `rule_engine.py` — Rule evaluation engine
- `migrate_json.py` — Seeds/migrates `schemes.json` into SQLite
- `schemes.json` — Seed dataset of welfare schemes
- `pages/admin.py` — Admin management page
- `pages/analytics.py` — Analytics charts and catalogue table
- `tests/test_rule_engine.py` — Unit tests for the rule engine

## Run Locally
```bash
pip install -r requirements.txt
python migrate_json.py
streamlit run app.py
