# Collection, AI Processing, and Data Quality

## Repeatable collection

Run `python run_pipeline.py` from the project root. The collector reads the source registry, checks each source's `robots.txt`, waits between requests, applies a timeout, and records each page's status and error separately. Successful page text is kept in `data/raw/` and `raw_pages`; source metadata and collection history are stored in SQLite. One failed source does not stop the remaining sources. Logs are printed to the terminal; pass `--log-file logs/collection.log` to also write a local log.

Run `python run_pipeline.py --no-collect` to reprocess/export the saved database without network requests. It does not replace or delete collected raw pages.

## Processing and evidence checks

The optional OpenAI extractor uses a structured JSON response to find product mentions. It rejects a result unless the returned evidence appears verbatim in the collected source text and includes the product name. With no AI key, deterministic keyword rules select source lines. Both paths mark product candidates `requires_verification`; model output alone never promotes a candidate to verified. Processing normalizes whitespace, removes duplicate `(name, source URL)` records, validates source evidence, records rejections, and creates a data coverage report and conservative summaries from fields already in the database.

The existing executive, finance, location, relationship, and company-profile facts are curated from public Microsoft pages and linked to those sources. This collector does not yet automatically replace those records with parsed executive or relationship rows. A new page that cannot be matched to saved source evidence stays out of the verified dataset.

## Outputs

`services/export_service.py` generates a CSV and JSON for each of the 13 database tables, `microsoft_intelligence_dataset.json`, `microsoft_company_data.csv/json`, `microsoft_leadership.csv/json`, and `data_quality_report.json`. These outputs are regenerated from SQLite so they stay consistent with the saved database.

## AI configuration

Copy `.env.example` to `.env`; set `AI_PROVIDER=openai` and `OPENAI_API_KEY` to enable model extraction. Keep real keys in a local `.env` or deployment secret manager only. The `.env.example` file contains variable names and safe defaults, not credentials. AI calls incur provider costs and require outbound network access.
