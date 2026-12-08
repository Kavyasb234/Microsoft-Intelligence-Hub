# Challenges and solutions

- **Optional credentials:** Core app works without an AI key using explicit rule-based extraction.
- **Source access variability:** Each URL records its own status/error; robots.txt restrictions are respected.
- **Evidence quality:** Candidate extraction records remain `requires_verification`; curated official leadership/financial facts retain source URLs.
- **Avoiding false company links:** Relationships are not inferred from product names. The company profile shows only dated acquisition/partnership records with Microsoft source evidence.
- **News navigation pollution:** The first persisted list mixed article links with site navigation; the scraper now accepts known story URL patterns. The cleaned index contains 20 links.
- **Weak product evidence:** The earlier collector captured header/footer text and empty seeded rows. It now prefers semantic content, stores matched source lines and removes product placeholders; the current offline processing pass matched all 53 product evidence records to their linked raw text.
- **Current executive title:** Amy Coleman's stored title was corrected to “Executive Vice President and Chief People Officer,” matching Microsoft's current listing.
- **Export drift:** Static exports did not refresh after recollection. A shared exporter now updates table CSV/JSON files after collection.
- **Overbuilt navigation:** Duplicate company, financial, market, and project-note pages were consolidated into five assessment-focused sections. Selected, sourced locations and historical company relationship examples are labeled as non-exhaustive.
- **Variable outbound access:** One CLI collection attempt could not open outbound HTTPS sockets and was recorded as 0/8. The collection history also contains a successful 8/8 run from the Streamlit app; saved source-linked records remain available if outbound access fails again.
- **Local persistence:** SQLite avoids a database service requirement; moving to hosted PostgreSQL is recommended for persistent cloud deployment.
