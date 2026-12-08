import csv
import json
from processing.data_processor import company_summary, coverage_report, executive_summary

from config.settings import EXPORT_DIR
from database.operations import fetch_all

TABLE_QUERIES = {
    "company": "SELECT c.*,s.url AS source_url,s.collected_at AS source_collected_at,fs.url AS founders_source_url,fs.collected_at AS founders_source_collected_at,es.url AS employee_source_url,es.collected_at AS employee_source_collected_at FROM company c LEFT JOIN sources s ON c.source_id=s.id LEFT JOIN sources fs ON c.founders_source_id=fs.id LEFT JOIN sources es ON c.employee_count_source_id=es.id ORDER BY c.id",
    "sources": "SELECT * FROM sources ORDER BY id",
    "products": "SELECT p.*,s.url AS source_url,s.title AS source_title,s.collected_at AS source_collected_at FROM products p LEFT JOIN sources s ON s.id=p.source_id ORDER BY p.id",
    "leadership": "SELECT p.*,s.url AS source_url,s.collected_at AS source_collected_at,ps.url AS profile_source_url,ps.collected_at AS profile_collected_at FROM people p LEFT JOIN sources s ON s.id=p.source_id LEFT JOIN sources ps ON ps.id=p.profile_source_id ORDER BY p.id",
    "financials": "SELECT f.*,s.url AS source_url,s.title AS source_title,s.collected_at AS source_collected_at FROM financials f LEFT JOIN sources s ON s.id=f.source_id ORDER BY f.id",
    "news": "SELECT n.*,s.url AS index_source_url,s.collected_at AS source_collected_at FROM news n LEFT JOIN sources s ON s.id=n.source_id ORDER BY n.id",
    "relationships": "SELECT r.*,s.url AS source_url,s.collected_at AS source_collected_at FROM relationships r LEFT JOIN sources s ON r.source_id=s.id ORDER BY r.id",
    "industries": "SELECT i.*,s.url AS source_url,s.collected_at AS source_collected_at FROM industries i LEFT JOIN sources s ON i.source_id=s.id ORDER BY i.id",
    "technologies": "SELECT t.*,s.url AS source_url,s.collected_at AS source_collected_at FROM technologies t LEFT JOIN sources s ON t.source_id=s.id ORDER BY t.id",
    "company_locations": "SELECT l.*,s.url AS source_url,s.collected_at AS source_collected_at FROM company_locations l LEFT JOIN sources s ON l.source_id=s.id ORDER BY l.id",
    "company_socials": "SELECT cs.*,s.url AS source_url,s.collected_at AS source_collected_at FROM company_socials cs LEFT JOIN sources s ON s.id=cs.source_id ORDER BY cs.platform",
    "collection_runs": "SELECT * FROM collection_runs ORDER BY id",
    "processing_runs": "SELECT * FROM processing_runs ORDER BY id",
}

EMPTY_HEADERS = {
    "company": ["id","name","founded","headquarters","industry","overview","website","founders","source_id","evidence","verification_status","founders_source_id","founders_evidence","employee_count","employee_count_period","employee_count_source_id","employee_count_evidence","source_url","source_collected_at","founders_source_url","founders_source_collected_at","employee_source_url","employee_source_collected_at"],
    "sources": ["id","url","title","domain","source_type","official","collected_at","status","error","content_hash"],
    "products": ["id","name","category","description","business_area","source_id","evidence","verification_status","extraction_method","updated_at","source_url","source_title","source_collected_at"],
    "leadership": ["id","name","designation","division","source_id","evidence","verification_status","profile_url","profile_source_id","background","extraction_method","last_updated_at","source_url","source_collected_at","profile_source_url","profile_collected_at"],
    "financials": ["id","metric","value","unit","currency","period","source_id","verification_status","evidence","source_url","source_title","source_collected_at"],
    "news": ["id","title","url","published_at","summary","source_id","index_source_url","source_collected_at","verification_status","last_updated_at"],
    "relationships": ["id","entity","relationship_type","description","source_id","evidence","verification_status","last_updated_at","source_url","source_collected_at"],
    "industries": ["id","name","description","source_id","evidence","verification_status","last_updated_at","source_url","source_collected_at"],
    "technologies": ["id","name","category","source_id","evidence","verification_status","last_updated_at","source_url","source_collected_at"],
    "company_locations": ["id","name","location_type","country","region","source_id","verification_status","evidence","last_updated_at","source_url","source_collected_at"],
    "company_socials": ["id","platform","url","source_id","verification_status","last_updated_at","source_url","source_collected_at"],
    "collection_runs": ["id","started_at","finished_at","pages_total","pages_success","pages_failed","status"],
    "processing_runs": ["id","started_at","finished_at","method","records_processed","status"],
}

def export_datasets(directory=None):
    target = directory or EXPORT_DIR
    target.mkdir(parents=True, exist_ok=True)
    tables = {name: fetch_all(query) for name, query in TABLE_QUERIES.items()}
    for name, rows in tables.items():
        (target / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        fields = list(rows[0]) if rows else EMPTY_HEADERS[name]
        with (target / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    app_news = fetch_all("SELECT n.title,n.url,n.published_at,s.title AS source_title FROM news n LEFT JOIN sources s ON n.source_id=s.id ORDER BY COALESCE(n.published_at,'') DESC,n.id DESC")
    full = {
        "company": tables["company"][0] if tables["company"] else None,
        "products": fetch_all("SELECT p.*,s.url source_url,s.title source_title FROM products p LEFT JOIN sources s ON p.source_id=s.id ORDER BY p.name"),
        "people": fetch_all("SELECT p.*,s.url source_url,s.collected_at source_collected_at,ps.url profile_source_url,ps.collected_at profile_collected_at FROM people p LEFT JOIN sources s ON p.source_id=s.id LEFT JOIN sources ps ON ps.id=p.profile_source_id ORDER BY p.name"),
        "financials": fetch_all("SELECT f.*,s.url source_url,s.collected_at source_collected_at FROM financials f LEFT JOIN sources s ON f.source_id=s.id ORDER BY f.period DESC"),
        "sources": fetch_all("SELECT * FROM sources ORDER BY collected_at DESC"),
        "industries": tables["industries"], "technologies": tables["technologies"],
        "company_locations": tables["company_locations"], "relationships": tables["relationships"],
        "company_socials": tables["company_socials"],
        "news": app_news, "collection_runs": fetch_all("SELECT * FROM collection_runs ORDER BY started_at DESC"),
        "processing_runs": fetch_all("SELECT * FROM processing_runs ORDER BY started_at DESC"),
    }
    (target / "microsoft_intelligence_dataset.json").write_text(json.dumps(full, ensure_ascii=False, indent=2), encoding="utf-8")
    company = full["company"] or {}
    leadership = full["people"]
    locations = full["company_locations"]
    relationships = full["relationships"]
    products = full["products"]
    (target / "microsoft_company_data.json").write_text(json.dumps({
        "company": company,
        "industry": full["industries"],
        "products_and_services": products,
        "locations": locations,
        "social_profiles": full["company_socials"],
        "relationships": relationships,
        "summary": company_summary(company, leadership, products, locations),
        "coverage": coverage_report(company, leadership, locations, relationships, products),
        "source_urls": sorted({row.get("source_url") for row in [company, *products, *locations, *relationships] if row.get("source_url")}),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    company_row = dict(company)
    company_row.update({
        "leadership_count": len(leadership), "product_evidence_count": len(products),
        "location_count": len(locations), "relationship_count": len(relationships),
        "company_summary": company_summary(company, leadership, products, locations),
        "executive_summary": executive_summary(leadership),
    })
    company_csv = target / "microsoft_company_data.csv"
    with company_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(company_row))
        writer.writeheader(); writer.writerow(company_row)
    # Assessment-facing names are emitted alongside the normalized table exports.
    for ext in ("csv", "json"):
        (target / f"microsoft_leadership.{ext}").write_bytes((target / f"leadership.{ext}").read_bytes())
    (target / "data_quality_report.json").write_text(json.dumps(coverage_report(company, leadership, locations, relationships, products), indent=2), encoding="utf-8")
    return {name: len(rows) for name, rows in tables.items()}
