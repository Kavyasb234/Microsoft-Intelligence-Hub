# Stage-X submission package

This package contains the complete Microsoft Intelligence Hub source, SQLite database, raw snapshots, exports, documentation, deployment configuration, tests, screenshots and final report.

## Start locally

1. Install Python 3.11 or newer.
2. In this folder run `python -m venv .venv`, activate it, then `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` only if you plan to configure optional integrations; never commit `.env`.
4. Run `streamlit run app.py`.
5. Run verification with `python -m pytest -q`.


