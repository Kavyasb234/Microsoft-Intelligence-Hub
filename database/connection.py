import sqlite3
from config.settings import DB_PATH

def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH); db.row_factory = sqlite3.Row; db.execute("PRAGMA foreign_keys=ON")
    return db

def init_db():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY, url TEXT UNIQUE NOT NULL, title TEXT, domain TEXT, source_type TEXT, official INTEGER DEFAULT 0, collected_at TEXT, status TEXT, error TEXT, content_hash TEXT);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT, description TEXT, business_area TEXT, source_id INTEGER REFERENCES sources(id), evidence TEXT, verification_status TEXT, extraction_method TEXT, updated_at TEXT, UNIQUE(name, source_id));
        CREATE TABLE IF NOT EXISTS people(id INTEGER PRIMARY KEY, name TEXT NOT NULL, designation TEXT, division TEXT, source_id INTEGER REFERENCES sources(id), evidence TEXT, verification_status TEXT, UNIQUE(name, designation));
        CREATE TABLE IF NOT EXISTS financials(id INTEGER PRIMARY KEY, metric TEXT, value REAL, unit TEXT, currency TEXT, period TEXT, source_id INTEGER REFERENCES sources(id), verification_status TEXT, UNIQUE(metric,period));
        CREATE TABLE IF NOT EXISTS relationships(id INTEGER PRIMARY KEY, entity TEXT, relationship_type TEXT, description TEXT, source_id INTEGER REFERENCES sources(id), evidence TEXT, verification_status TEXT);
        CREATE TABLE IF NOT EXISTS news(id INTEGER PRIMARY KEY, title TEXT, url TEXT UNIQUE, published_at TEXT, summary TEXT, source_id INTEGER REFERENCES sources(id));
        CREATE TABLE IF NOT EXISTS collection_runs(id INTEGER PRIMARY KEY, started_at TEXT, finished_at TEXT, pages_total INTEGER, pages_success INTEGER, pages_failed INTEGER, status TEXT);
        CREATE TABLE IF NOT EXISTS processing_runs(id INTEGER PRIMARY KEY, started_at TEXT, finished_at TEXT, method TEXT, records_processed INTEGER, status TEXT);
        CREATE TABLE IF NOT EXISTS raw_pages(id INTEGER PRIMARY KEY, source_id INTEGER REFERENCES sources(id), collected_at TEXT, text TEXT, content_hash TEXT);
        CREATE TABLE IF NOT EXISTS company(id INTEGER PRIMARY KEY, name TEXT, founded INTEGER, headquarters TEXT, industry TEXT, overview TEXT, website TEXT);
        CREATE TABLE IF NOT EXISTS industries(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, description TEXT, source_id INTEGER REFERENCES sources(id));
        CREATE TABLE IF NOT EXISTS technologies(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, category TEXT, source_id INTEGER REFERENCES sources(id), evidence TEXT, verification_status TEXT);
        CREATE TABLE IF NOT EXISTS company_locations(id INTEGER PRIMARY KEY, name TEXT, location_type TEXT, country TEXT, region TEXT, source_id INTEGER REFERENCES sources(id), verification_status TEXT);
        CREATE TABLE IF NOT EXISTS company_socials(id INTEGER PRIMARY KEY, platform TEXT NOT NULL, url TEXT NOT NULL, source_id INTEGER REFERENCES sources(id), verification_status TEXT, UNIQUE(platform,url));
        ''')
        company_columns={row[1] for row in db.execute("PRAGMA table_info(company)")}
        for name, definition in [("founders","TEXT"),("source_id","INTEGER REFERENCES sources(id)"),("evidence","TEXT"),("verification_status","TEXT"),("founders_source_id","INTEGER REFERENCES sources(id)"),("founders_evidence","TEXT"),("employee_count","INTEGER"),("employee_count_period","TEXT"),("employee_count_source_id","INTEGER REFERENCES sources(id)"),("employee_count_evidence","TEXT")]:
            if name not in company_columns:
                db.execute(f"ALTER TABLE company ADD COLUMN {name} {definition}")
        financial_columns={row[1] for row in db.execute("PRAGMA table_info(financials)")}
        if "evidence" not in financial_columns:
            db.execute("ALTER TABLE financials ADD COLUMN evidence TEXT")
        location_columns={row[1] for row in db.execute("PRAGMA table_info(company_locations)")}
        if "evidence" not in location_columns:
            db.execute("ALTER TABLE company_locations ADD COLUMN evidence TEXT")
        people_columns={row[1] for row in db.execute("PRAGMA table_info(people)")}
        for name, definition in [("profile_url","TEXT"),("profile_source_id","INTEGER REFERENCES sources(id)"),("background","TEXT"),("extraction_method","TEXT"),("last_updated_at","TEXT")]:
            if name not in people_columns:
                db.execute(f"ALTER TABLE people ADD COLUMN {name} {definition}")
        for table, definitions in {
            "news": [("verification_status","TEXT"),("last_updated_at","TEXT")],
            "industries": [("evidence","TEXT"),("verification_status","TEXT"),("last_updated_at","TEXT")],
            "company_locations": [("last_updated_at","TEXT")],
            "relationships": [("last_updated_at","TEXT")],
            "technologies": [("last_updated_at","TEXT")],
            "company_socials": [("last_updated_at","TEXT")],
        }.items():
            existing={row[1] for row in db.execute(f"PRAGMA table_info({table})")}
            for name, definition in definitions:
                if name not in existing:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
        db.execute("UPDATE news SET verification_status=COALESCE(verification_status,'source_link_only')")
        db.execute("INSERT OR IGNORE INTO company(id,name,founded,headquarters,industry,overview,website) VALUES(1,'Microsoft Corporation',1975,'Redmond, Washington, United States','Technology; software, cloud computing, AI, gaming','Microsoft develops software, cloud services, devices, and business solutions. Independent academic research project; not endorsed by Microsoft.','https://www.microsoft.com/')")
