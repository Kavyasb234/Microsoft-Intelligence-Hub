"""Evidence-first validation, deduplication, coverage checks, and summaries."""
from __future__ import annotations

import re
from collections.abc import Iterable


def normalize(value: str | None) -> str:
    return re.sub(r"\s+", " ", value or "").strip().casefold()


def deduplicate_records(records: Iterable[dict], keys: tuple[str, ...]) -> list[dict]:
    """Collapse duplicate records by normalized keys while preserving first order."""
    result: list[dict] = []
    seen: set[tuple[str, ...]] = set()
    for record in records:
        key = tuple(normalize(str(record.get(field) or "")) for field in keys)
        if not all(key) or key in seen:
            continue
        seen.add(key)
        result.append(record)
    return result


def validate_evidence(records: Iterable[dict], source_text_by_url: dict[str, str]) -> tuple[list[dict], list[dict]]:
    """Keep only records whose evidence is present in the raw text for their URL."""
    valid, rejected = [], []
    for record in records:
        url = record.get("source_url")
        evidence = record.get("evidence")
        source_text = source_text_by_url.get(url or "", "")
        if url and evidence and normalize(evidence) in normalize(source_text):
            valid.append(record)
        else:
            rejected.append({"name": record.get("name"), "source_url": url, "reason": "missing_source_url_or_verbatim_evidence"})
    return valid, rejected


def coverage_report(company: dict, leadership: list[dict], locations: list[dict], relationships: list[dict], products: list[dict] | None = None) -> dict:
    fields = {
        "company_overview": bool(company.get("overview") and company.get("source_url")),
        "industry": bool(company.get("industry")),
        "products_and_services": bool(products),
        "headquarters": bool(company.get("headquarters")),
        "official_website": bool(company.get("website")),
        "founders": bool(company.get("founders") and company.get("founders_source_url")),
        "leadership": bool(leadership),
        "locations": bool(locations),
        "company_network": bool(relationships),
        "source_urls": bool(company.get("source_url")),
    }
    return {"fields": fields, "missing_fields": [name for name, present in fields.items() if not present],
            "counts": {"leadership": len(leadership), "locations": len(locations), "relationships": len(relationships)}}


def company_summary(company: dict, leadership: list[dict], products: list[dict], locations: list[dict]) -> str:
    name = company.get("name") or "The company"
    parts = []
    if company.get("industry"):
        parts.append(f"{name} is described as a {company['industry'].lower()}.")
    if company.get("founded") and company.get("headquarters"):
        parts.append(f"It was founded in {company['founded']} and is headquartered in {company['headquarters']}.")
    if company.get("founders"):
        parts.append(f"The recorded founders are {company['founders']}.")
    parts.append(f"The dataset contains {len(leadership)} source-linked leadership records, {len(products)} product or service evidence records, and {len(locations)} selected location records.")
    if products:
        parts.append("Product records are source mentions and may require review; they should not be read as an exhaustive catalog.")
    return " ".join(parts)


def executive_summary(leadership: list[dict]) -> str:
    if not leadership:
        return "No source-linked executive records are available."
    roles = "; ".join(f"{p.get('name')} - {p.get('designation')}" for p in leadership if p.get("name") and p.get("designation"))
    return f"The current dataset contains {len(leadership)} source-linked executive records: {roles}."
