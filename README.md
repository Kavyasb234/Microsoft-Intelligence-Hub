# Microsoft Intelligence Hub

An independent research dashboard about Microsoft Corporation. It is an academic/practical project and is not a Microsoft product or endorsed by Microsoft.

## Run locally

Python 3.10 or newer is recommended.

```powershell
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m streamlit run app.py
```

Streamlit serves the interface and runs its Python data layer in one process. There is no separate Node frontend or REST API. The dashboard initializes SQLite at `data/database/intelligence_hub.db`.

## Repeat collection and exports

```powershell
python run_pipeline.py
```

The collector reads `scraper/source_registry.py`, observes each host's `robots.txt`, uses a request timeout and delay, saves raw JSON snapshots, and records source status and each run in SQLite. Source failures are logged individually. To reprocess saved data and regenerate exports without making network requests:

```powershell
python run_pipeline.py --no-collect
```

The dashboard's **Refresh sources** button calls the same pipeline. Network access is required for fresh collection. If access is blocked, the saved database remains available and the attempt is recorded as failed or partial.

## Data and evidence

The SQLite dataset includes company, people, products, financials, relationships, news, sources, raw pages, collection/processing runs, industries, technologies, locations, and social profile tables. Evidence-bearing facts link to source URLs. Product and service mentions remain `requires_verification`; a matching excerpt shows where a name appeared, not that the record is an exhaustive or verified product catalog. Locations and relationship examples are selected, not comprehensive. Executive and financial facts are sourced to Microsoft pages; the reviewed executive roster includes a CTO biography. No COO is listed in the reviewed company directory.

Exports in `data/exports/` are generated from SQLite. They include one CSV and JSON file for each of the 13 tables, the full `microsoft_intelligence_dataset.json`, assessment-facing `microsoft_company_data.csv/json` and `microsoft_leadership.csv/json`, and `data_quality_report.json`.

## Processing and optional AI

Without credentials, product candidates are extracted using transparent keyword rules. With `AI_PROVIDER=openai` and `OPENAI_API_KEY` set, OpenAI can propose structured product candidates. Both paths require source evidence; candidates are not auto-promoted to verified. The processing layer normalizes and deduplicates records, rejects missing or unsupported evidence, reports coverage gaps, and builds summaries from saved records. Executive, finance, locations, and network rows currently come from source-linked curated records rather than automatic AI parsing. Details are in [collection and AI processing](docs/collection_and_ai.md).

To enable the optional provider, copy `.env.example` to `.env` and enter the key locally. Never commit `.env`. A real key is not needed to run the dashboard or fallback processing.

## Project files

- `app.py` - Streamlit dashboard.
- `run_pipeline.py`, `scraper/` - repeatable public-page collection and run logging.
- `processing/` - optional structured extraction, evidence checks, deduplication, coverage reporting, and summaries.
- `database/` - SQLite schema and persistence.
- `services/export_service.py` - normalized and assessment-facing exports.
- `data/` - current database, saved raw pages, and generated exports.
- `docs/` - methodology, assessment mapping, architecture, collection/AI, challenges, and deployment.
- `tests/` - focused scraper, persistence, processing, and export checks.

## Deployment

Render deployment files are included. See [deployment instructions](docs/deployment.md). The deployment is prepared but not published; no live URL has been tested. Set keys in the deployment secret manager, keep SQLite on the attached persistent disk, and verify the public app after deployment.

## Current verification snapshot

The included database currently has 18 source records, 16 raw-page records, 53 source-evidence product records, 7 source-linked executive records, 6 FY2026 financial records, 20 news links, 6 historical company relationship examples, 7 selected locations, 1 social profile, 1 industry classification, and 2 technology themes. Collection run 12 in the saved history fetched all 8 configured sources. A separate CLI attempt (run 11) failed for all 8 because outbound HTTPS sockets were denied in that process; the successful run and existing source data remain in SQLite. Full news articles are not collected. AI-provider extraction was not run without a key.

## Tests

```powershell
python -m pytest -q
```

The tests use temporary databases and fake HTTP responses for repeatable checks. They do not establish that outbound collection currently succeeds. See the final submission report for the verification results from this workspace.
