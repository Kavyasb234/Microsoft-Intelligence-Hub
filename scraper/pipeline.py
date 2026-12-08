"""Shared collection, persistence, processing, and export workflow."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from database.connection import connect, init_db
from database.operations import fetch_all, now, save_page, save_products, save_people, seed_curated
from processing.ai_extractor import extract_leadership_page, extract_page
from processing.data_processor import deduplicate_records, validate_evidence
from scraper.source_registry import SOURCES
from scraper.website_scraper import scrape_sources
from services.export_service import export_datasets

logger = logging.getLogger("microsoft_intelligence_hub.pipeline")


def run_pipeline(collect: bool = True) -> dict:
    """Run collection (optional), evidence validation, persistence, and exports."""
    init_db()
    seed_curated()
    started = now()
    pages = scrape_sources(SOURCES) if collect else fetch_all("""
        SELECT s.url,s.domain,s.source_type,s.official,r.text
        FROM raw_pages r JOIN sources s ON s.id=r.source_id
        WHERE r.id=(SELECT MAX(r2.id) FROM raw_pages r2 WHERE r2.source_id=r.source_id)
        ORDER BY r.id
    """)
    if collect:
        for page in pages:
            try:
                save_page(page)
            except Exception:
                logger.exception("Could not persist collected page %s", page.get("url"))
                page["status"] = "persistence_failed"
                page["error"] = "Database persistence failed; see pipeline log."

    source_ids = {row["url"]: row["id"] for row in fetch_all("SELECT id,url FROM sources")}
    source_text_by_url = {page["url"]: page.get("text", "") for page in pages if page.get("text")}
    products = []
    people = []
    for page in pages:
        if not page.get("text"):
            continue
        try:
            products.extend(extract_page(page))
            people.extend(extract_leadership_page(page))
        except Exception:
            logger.exception("Processing failed for %s", page.get("url"))
    products = deduplicate_records(products, ("name", "source_url"))
    products, rejected = validate_evidence(products, source_text_by_url)
    save_products(products, source_ids)
    save_people(people, source_ids)

    finished = now()
    succeeded = sum(page.get("status") == "success" for page in pages)
    failed = len(pages) - succeeded if collect else 0
    status = "not_collected" if not collect else "completed" if not failed else "partial" if succeeded else "failed"
    with connect() as db:
        if collect:
            db.execute("INSERT INTO collection_runs(started_at,finished_at,pages_total,pages_success,pages_failed,status) VALUES(?,?,?,?,?,?)",
                       (started, finished, len(pages), succeeded, failed, status))
        method = "OpenAI" if any(row.get("extraction_method") == "openai" for row in products + people) else "Rule-based"
        db.execute("INSERT INTO processing_runs(started_at,finished_at,method,records_processed,status) VALUES(?,?,?,?,?)",
                   (started, finished, method, len(products) + len(people), "completed" if not rejected else "completed_with_rejections"))
    export_counts = export_datasets()
    logger.info("Pipeline %s: %d/%d pages; %d evidence-backed product records; %d rejected; exports=%s",
                status, succeeded, len(pages) if collect else 0, len(products), len(rejected), export_counts)
    return {"status": status, "pages_total": len(pages) if collect else 0, "saved_pages_processed": 0 if collect else len(pages), "pages_success": succeeded, "pages_failed": failed,
            "products_processed": len(products), "executives_processed": len(people), "records_rejected": rejected, "exports": export_counts}
