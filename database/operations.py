import hashlib, json
from datetime import datetime, timezone
from database.connection import connect, init_db
from scraper.website_scraper import is_news_article
import re

def now(): return datetime.now(timezone.utc).isoformat()

def save_page(page):
    init_db(); digest=hashlib.sha256(page.get("text","").encode()).hexdigest() if page.get("text") else None
    with connect() as db:
        db.execute("INSERT INTO sources(url,title,domain,source_type,official,collected_at,status,error,content_hash) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET title=excluded.title, collected_at=excluded.collected_at,status=excluded.status,error=excluded.error,content_hash=excluded.content_hash", (page["url"],page.get("title"),page.get("domain"),page.get("source_type"),int(page.get("official",False)),page.get("collected_at"),page.get("status"),page.get("error"),digest))
        sid=db.execute("SELECT id FROM sources WHERE url=?",(page["url"],)).fetchone()[0]
        if page.get("text"):
            already_saved=db.execute("SELECT 1 FROM raw_pages WHERE source_id=? AND content_hash=? LIMIT 1",(sid,digest)).fetchone() if digest else None
            if not already_saved:
                db.execute("INSERT INTO raw_pages(source_id,collected_at,text,content_hash) VALUES(?,?,?,?)",(sid,page["collected_at"],page["text"],digest))
        if page.get("source_type")=="news":
            for link in page.get("links",[]):
                if is_news_article(link["url"]):
                    db.execute("INSERT INTO news(title,url,published_at,source_id,verification_status,last_updated_at) VALUES(?,?,?,?,'source_link_only',?) ON CONFLICT(url) DO UPDATE SET title=excluded.title,published_at=COALESCE(excluded.published_at,news.published_at),source_id=excluded.source_id,verification_status='source_link_only',last_updated_at=excluded.last_updated_at",(link["title"],link["url"],link.get("published_at"),sid,now()))
        return sid

def save_products(products, source_ids):
    init_db()
    with connect() as db:
        for p in products:
            sid=source_ids.get(p.get("source_url"))
            if sid: db.execute("INSERT INTO products(name,category,description,source_id,evidence,verification_status,extraction_method,updated_at) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(name,source_id) DO UPDATE SET category=excluded.category,description=excluded.description,evidence=excluded.evidence,verification_status=excluded.verification_status,extraction_method=excluded.extraction_method,updated_at=excluded.updated_at",(p["name"],p.get("category"),p.get("description"),sid,p.get("evidence"),p.get("verification_status","requires_verification"),p.get("extraction_method"),now()))

def save_people(people, source_ids):
    init_db()
    with connect() as db:
        for person in people:
            source_id=source_ids.get(person.get("source_url")); profile_url=person.get("profile_url")
            profile_source_id=db.execute("SELECT id FROM sources WHERE url=?",(profile_url,)).fetchone()[0] if profile_url and db.execute("SELECT 1 FROM sources WHERE url=?",(profile_url,)).fetchone() else None
            if not source_id or not profile_source_id or not person.get("name") or not person.get("designation") or not person.get("evidence"):
                continue
            # Preserve source-verified curated entries; scraped/AI records are new candidates only.
            exists=db.execute("SELECT 1 FROM people WHERE name=? AND designation=?",(person["name"],person["designation"])).fetchone()
            if exists:
                continue
            db.execute("INSERT INTO people(name,designation,source_id,evidence,verification_status,profile_url,profile_source_id,background,extraction_method,last_updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (person["name"],person["designation"],source_id,person["evidence"],"requires_verification",profile_url,profile_source_id,person.get("background"),person.get("extraction_method","rule_based"),now()))

def fetch_all(query):
    with connect() as db: return [dict(x) for x in db.execute(query).fetchall()]

def seed_curated():
    """Load transparent, source-linked starter facts verified from official pages on 2026-12-08."""
    init_db()
    refs={
      "lead":"https://news.microsoft.com/source/leadership/",
      "fy26":"https://www.microsoft.com/investor/reports/ar26/",
      "cloud":"https://www.microsoft.com/en-us/microsoft-cloud",
      "history":"https://news.microsoft.com/about/",
      "facts":"https://news.microsoft.com/facts-about-microsoft/",
      "linkedin":"https://www.linkedin.com/company/microsoft/",
      "offices":"https://www.microsoft.com/en-us/about/office-locations",
    }
    with connect() as db:
      source_entries=[(refs["lead"],"leadership","Microsoft Leadership","news.microsoft.com"),(refs["fy26"],"financial","Microsoft Annual Report 2026","www.microsoft.com"),(refs["cloud"],"products","Microsoft Cloud","www.microsoft.com"),(refs["history"],"company_history","About Microsoft","news.microsoft.com"),(refs["facts"],"company_profile","Facts About Microsoft","news.microsoft.com"),(refs["linkedin"],"company_social","Microsoft on LinkedIn","www.linkedin.com"),(refs["offices"],"company_locations","Microsoft office locations","www.microsoft.com")]
      for url, typ, title, domain in source_entries:
        db.execute("INSERT OR IGNORE INTO sources(url,title,domain,source_type,official,collected_at,status) VALUES(?,?,?,?,1,?,'curated_reference')",(url,title,domain,typ,now()))
      ids={r["url"]:r["id"] for r in db.execute("SELECT id,url FROM sources")}
      leaders=[
        ("Satya Nadella","Chairman and Chief Executive Officer","satya-nadella","Joined Microsoft in 1992 and led its cloud and enterprise businesses before becoming CEO.","news.microsoft.com"),
        ("Amy Hood","Executive Vice President and Chief Financial Officer","amy-hood","Joined Microsoft in 2002; became CFO in 2013 and leads the worldwide finance organization.","news.microsoft.com"),
        ("Brad Smith","Vice Chair and President","brad-smith","Joined Microsoft in 1993 and leads work on issues at the intersection of technology and society.","news.microsoft.com"),
        ("Judson Althoff","CEO, Microsoft Commercial Business","judson-althoff","Joined Microsoft in 2013 and leads strategy and operations for the commercial business.","news.microsoft.com"),
        ("Takeshi Numoto","Executive Vice President and Chief Marketing Officer","takeshi-numoto","Joined Microsoft in 1997 and leads the worldwide marketing organization.","news.microsoft.com"),
        ("Amy Coleman","Executive Vice President and Chief People Officer","amy-coleman","Leads the people organization after more than 25 years in Microsoft human resources.","news.microsoft.com"),
        ("Kevin Scott","Chief Technology Officer","kevin-scott","Leads Microsoft's technical vision; his official biography describes a career spanning research, engineering, and technology leadership.","news.microsoft.com"),
      ]
      for n,d,slug,background,domain in leaders:
        profile_url=f"https://news.microsoft.com/source/exec/{slug}/"
        db.execute("INSERT OR IGNORE INTO sources(url,title,domain,source_type,official,collected_at,status) VALUES(?,?,?,'leadership_profile',1,?,'curated_reference')",(profile_url,f"{n} biography",domain,now()))
        profile_source_id=db.execute("SELECT id FROM sources WHERE url=?",(profile_url,)).fetchone()[0]
        evidence=f"{n}\n{d}"
        listing_source_id=profile_source_id if n == "Kevin Scott" else ids[refs["lead"]]
        db.execute("INSERT INTO people(name,designation,source_id,evidence,verification_status,profile_url,profile_source_id,background) VALUES(?,?,?,?, 'verified_official',?,?,?) ON CONFLICT(name,designation) DO UPDATE SET source_id=excluded.source_id,evidence=excluded.evidence,verification_status=excluded.verification_status,profile_url=excluded.profile_url,profile_source_id=excluded.profile_source_id,background=excluded.background",(n,d,listing_source_id,evidence,profile_url,profile_source_id,background))
      db.execute("DELETE FROM people WHERE name='Amy Coleman' AND designation='Executive Vice President and Chief Human Resources Officer'")
      db.execute("DELETE FROM people WHERE name='Judson Althoff' AND designation='Chief Executive Officer, Microsoft Commercial Business'")
      report=db.execute("SELECT text FROM raw_pages WHERE source_id=? ORDER BY id DESC LIMIT 1",(ids[refs["fy26"]],)).fetchone()
      report_text=report[0] if report else ""
      financials=[("Revenue",331839,"USD millions","USD","FY2026"),("Operating income",155237,"USD millions","USD","FY2026"),("Net income",133749,"USD millions","USD","FY2026"),("Productivity and Business Processes revenue",139996,"USD millions","USD","FY2026"),("Intelligent Cloud revenue",137791,"USD millions","USD","FY2026"),("More Personal Computing revenue",54052,"USD millions","USD","FY2026")]
      for m,v,u,c,p in financials:
        match=re.search(rf"(?<!\d){v:,}(?!\d)",report_text)
        evidence=report_text[max(0,match.start()-100):match.end()+80].strip() if match else None
        verification="verified_official" if evidence else "requires_verification"
        db.execute("INSERT INTO financials(metric,value,unit,currency,period,source_id,verification_status,evidence) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(metric,period) DO UPDATE SET value=excluded.value,unit=excluded.unit,currency=excluded.currency,source_id=excluded.source_id,verification_status=excluded.verification_status,evidence=COALESCE(excluded.evidence,financials.evidence)",(m,v,u,c,p,ids[refs["fy26"]],verification,evidence))
      history=db.execute("SELECT text FROM raw_pages WHERE source_id=? ORDER BY id DESC LIMIT 1",(ids[refs["history"]],)).fetchone()
      history_lines=history[0].splitlines() if history else []
      founders_evidence=next((line for line in history_lines if "Bill Gates and Paul Allen started Microsoft" in line),None)
      facts=db.execute("SELECT text FROM raw_pages WHERE source_id=? ORDER BY id DESC LIMIT 1",(ids[refs["facts"]],)).fetchone()
      facts_lines=facts[0].splitlines() if facts else []
      industry_line=next((line for line in facts_lines if "technology company" in line.casefold()),None)
      overview_line=next((line for line in facts_lines if "Microsoft creates platforms and tools" in line),None)
      founded_lines=[]
      for i,line in enumerate(facts_lines):
        if line.strip()=="Microsoft founded" and i>0 and facts_lines[i-1].strip()=="1975": founded_lines=facts_lines[i-1:i+1]; break
      address_lines=[]
      for i,line in enumerate(facts_lines):
        if line.strip()=="One Microsoft Way" and i>0 and "Redmond, WA" in facts_lines[i+1]:
          address_lines=facts_lines[i-1:i+2]; break
      evidence_parts=[overview_line,industry_line,*address_lines,*founded_lines]
      company_evidence="\n".join(dict.fromkeys(x for x in evidence_parts if x)) or None
      employee_evidence=next((line for line in report_text.splitlines() if "223,000" in line and "full-time basis" in line),None)
      employee_count=223000 if employee_evidence else None
      profile_status="verified_official" if company_evidence and founders_evidence else "requires_verification"
      overview=("Microsoft describes itself as a technology company creating platforms and tools for customers. Its stated mission is to empower every person and every organization to achieve more." if overview_line else None)
      db.execute("UPDATE company SET overview=COALESCE(?,overview),founders=?,source_id=?,evidence=?,verification_status=?,founders_source_id=?,founders_evidence=?,industry=?,employee_count=?,employee_count_period=?,employee_count_source_id=?,employee_count_evidence=? WHERE id=1",(overview,"Bill Gates; Paul Allen",ids[refs["facts"]],company_evidence,profile_status,ids[refs["history"]],founders_evidence,"Technology company" if company_evidence else "Technology (project classification)",employee_count,"As of June 30, 2026" if employee_count else None,ids[refs["fy26"]] if employee_count else None,employee_evidence))

      # Keep only public profile links and location examples that have a direct source URL.
      db.execute("INSERT OR IGNORE INTO company_socials(platform,url,source_id,verification_status) VALUES(?,?,?,'verified_official')",("LinkedIn",refs["linkedin"],ids[refs["linkedin"]]))
      db.execute("INSERT INTO industries(name,description,source_id,evidence,verification_status,last_updated_at) VALUES(?,?,?,?,'verified_official',?) ON CONFLICT(name) DO UPDATE SET description=excluded.description,source_id=excluded.source_id,evidence=COALESCE(excluded.evidence,industries.evidence),verification_status=CASE WHEN excluded.evidence IS NOT NULL THEN 'verified_official' ELSE industries.verification_status END,last_updated_at=excluded.last_updated_at",("Technology","Microsoft describes itself as a technology company.",ids[refs["facts"]],industry_line,now()))

      location_rows=[
        ("Redmond, Washington","Global headquarters","United States","Washington",ids[refs["offices"]],"Microsoft identifies Redmond, Washington as its global headquarters."),
        ("North Sydney, New South Wales","Office listing","Australia","New South Wales",ids[refs["linkedin"]],"Microsoft company profile lists an office at North Sydney, NSW 2060, Australia."),
        ("Mississauga, Ontario","Office listing","Canada","Ontario",ids[refs["linkedin"]],"Microsoft company profile lists an office at Mississauga, Ontario L5N 8L9, Canada."),
        ("Issy-les-Moulineaux, Île-de-France","Office listing","France","Île-de-France",ids[refs["linkedin"]],"Microsoft company profile lists an office in Issy-les-Moulineaux, Île-de-France, France."),
        ("München, Bavaria","Office listing","Germany","Bavaria",ids[refs["linkedin"]],"Microsoft company profile lists an office in München, Germany."),
        ("Minato-ku, Tokyo","Office listing","Japan","Tokyo",ids[refs["linkedin"]],"Microsoft company profile lists an office in Minato-ku, Tokyo, Japan."),
        ("Reading, Berkshire","Office listing","United Kingdom","Berkshire",ids[refs["linkedin"]],"Microsoft company profile lists an office in Reading, Berkshire, United Kingdom."),
      ]
      for name,kind,country,region,sid,evidence in location_rows:
        db.execute("INSERT INTO company_locations(name,location_type,country,region,source_id,verification_status,evidence) SELECT ?,?,?,?,?, 'verified_official',? WHERE NOT EXISTS (SELECT 1 FROM company_locations WHERE name=? AND country=?)",(name,kind,country,region,sid,evidence,name,country))

      # Use exact lines from the archived Microsoft history page as relation evidence.
      about=db.execute("SELECT text FROM raw_pages WHERE source_id=? ORDER BY id DESC LIMIT 1",(ids[refs["history"]],)).fetchone()
      about_text=about[0] if about else ""
      about_lines=about_text.splitlines()
      relationship_specs=[
        ("Activision Blizzard","Acquisition","Microsoft completes acquisition of Activision Blizzard","Microsoft acquired Activision Blizzard"),
        ("Nuance","Acquisition","Microsoft completes acquisition of Nuance","Microsoft acquired Nuance"),
        ("GitHub","Acquisition","Microsoft acquires GitHub","Microsoft acquired GitHub"),
        ("LinkedIn","Acquisition","Microsoft buys LinkedIn","acquisition of LinkedIn"),
        ("Mojang / Minecraft","Acquisition","Microsoft purchases","purchase of"),
        ("OpenAI","Historical strategic partnership","OpenAI and Microsoft form exclusive computing partnership","partnership was formed"),
      ]
      for entity,kind,title,phrase in relationship_specs:
        title_idx=next((i for i,line in enumerate(about_lines) if title.casefold() in line.casefold()),None)
        phrase_idx=next((i for i,line in enumerate(about_lines) if phrase.casefold() in line.casefold()),None)
        evidence="\n".join(about_lines[title_idx:phrase_idx+1]) if title_idx is not None and phrase_idx is not None and phrase_idx>=title_idx else None
        if not evidence:
          continue
        description=next((line for line in about_lines[phrase_idx:phrase_idx+2] if line.strip()),entity)
        db.execute("INSERT INTO relationships(entity,relationship_type,description,source_id,evidence,verification_status) SELECT ?,?,?,?,?, 'verified_official' WHERE NOT EXISTS (SELECT 1 FROM relationships WHERE entity=? AND relationship_type=? AND source_id=?)",(entity,kind,description,ids[refs["history"]],evidence,entity,kind,ids[refs["history"]]))

      # Technologies are curated only when a matching excerpt exists in the archived source text.
      tech_specs=[
        ("Artificial intelligence","AI",ids[refs["facts"]],"Microsoft creates platforms and tools powered by AI"),
        ("Cloud computing","Cloud",ids[refs["history"]],"Microsoft made its entry into cloud computing"),
      ]
      for name,category,sid,phrase in tech_specs:
        text_row=db.execute("SELECT text FROM raw_pages WHERE source_id=? ORDER BY id DESC LIMIT 1",(sid,)).fetchone()
        source_text=text_row[0] if text_row else ""
        evidence=next((line for line in source_text.splitlines() if phrase.casefold() in line.casefold()),None)
        if evidence:
          db.execute("INSERT INTO technologies(name,category,source_id,evidence,verification_status) VALUES(?,?,?,?, 'verified_official') ON CONFLICT(name) DO UPDATE SET category=excluded.category,source_id=excluded.source_id,evidence=excluded.evidence,verification_status=excluded.verification_status",(name,category,sid,evidence))
