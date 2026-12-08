import csv
import json
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace
import json
import sys

import pytest

from database import connection
from database.operations import save_page, fetch_all, seed_curated
from processing import ai_extractor
from processing.rule_based_extractor import extract
from scraper import website_scraper
from services import export_service
from processing.data_processor import company_summary, coverage_report, deduplicate_records, validate_evidence


@pytest.fixture
def tmp_path(request):
    base = Path(__file__).resolve().parents[1] / ".pytest-temp"
    base.mkdir(exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix=f"{request.node.name}-", dir=base))
    yield path
    shutil.rmtree(path, ignore_errors=True)


class FakeResponse:
    def __init__(self, text, status=200):
        self.text = text
        self.content = text.encode("utf-8")
        self.status_code = status
        self.ok = status < 400

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    def __init__(self, page_html, robots_text="User-agent: *\nAllow: /\n"):
        self.page_html = page_html
        self.robots_text = robots_text
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return FakeResponse(self.robots_text)
        return FakeResponse(self.page_html)


def test_rule_extractor_returns_canonical_name_and_evidence():
    rows = extract("Microsoft Copilot helps teams draft a clear customer response.", "https://www.microsoft.com/example")
    assert len(rows) == 1
    assert rows[0]["name"] == "Microsoft Copilot"
    assert "Microsoft Copilot" in rows[0]["evidence"]
    assert rows[0]["source_url"].startswith("https://")
    assert rows[0]["verification_status"] == "requires_verification"
    assert website_scraper.clean_text("Microsoft\ufffds products") == "Microsoft's products"


def test_scraper_uses_main_content_and_only_story_links(tmp_path, monkeypatch):
    html = '''<html><head><title>Microsoft News</title></head><body>
    <nav>Azure navigation item</nav><main><h1>Company news</h1>
    <article><a href="/source/features/ai/a-real-story/">A sufficiently descriptive public story title</a></article>
    <a href="/source/topics/company-news/">Category: Company News</a>
    <p>Microsoft Copilot helps people complete research tasks across the company.</p></main>
    <footer>Azure footer</footer></body></html>'''
    monkeypatch.setattr(website_scraper, "RAW_DIR", tmp_path)
    monkeypatch.setattr(website_scraper.time, "sleep", lambda _: None)
    page = website_scraper.scrape_page("https://news.microsoft.com/", FakeSession(html))
    assert page["status"] == "success"
    assert "Azure navigation" not in page["text"] and "Azure footer" not in page["text"]
    assert len(page["links"]) == 1
    assert page["links"][0]["url"].endswith("/source/features/ai/a-real-story/")
    assert website_scraper.article_date("https://news.microsoft.com/source/asia/2026/12/02/a-story/") == "2026-12-02"
    assert json.loads(next(tmp_path.glob("*.json")).read_text(encoding="utf-8"))["status"] == "success"


def test_scraper_respects_robots_disallow(monkeypatch):
    monkeypatch.setattr(website_scraper.time, "sleep", lambda _: None)
    session = FakeSession("<main>Should not fetch</main>", "User-agent: *\nDisallow: /private\n")
    page = website_scraper.scrape_page("https://news.microsoft.com/private", session)
    assert page["status"] == "robots_disallowed"
    assert len(session.calls) == 1


def test_scraper_extracts_only_official_executive_profile_links_and_roles(monkeypatch):
    from processing.ai_extractor import extract_leadership_page
    monkeypatch.setattr(website_scraper.time, "sleep", lambda _: None)
    monkeypatch.setattr(ai_extractor, "AI_PROVIDER", "")
    html='''<html><body><main><section><a href="/source/exec/satya-nadella/">Satya Nadella</a><span>Chairman and Chief Executive Officer</span></section>
    <section><a href="https://example.com/fake">Not an executive</a></section></main></body></html>'''
    page=website_scraper.scrape_page("https://news.microsoft.com/source/leadership/",FakeSession(html))
    rows=extract_leadership_page(page)
    assert len(page["executive_links"])==1
    assert len(rows)==1 and rows[0]["name"]=="Satya Nadella"
    assert rows[0]["designation"]=="Chairman and Chief Executive Officer"
    assert rows[0]["extraction_method"]=="rule_based"


def test_news_persistence_rejects_navigation_links(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "test.db")
    page = {
        "url": "https://news.microsoft.com/", "domain": "news.microsoft.com", "title": "Index",
        "source_type": "news", "official": True, "status": "success", "collected_at": "2026-12-08T00:00:00+00:00",
        "text": "index text", "links": [
            {"title": "Real story title", "url": "https://news.microsoft.com/source/features/a-story/"},
            {"title": "Category page", "url": "https://news.microsoft.com/source/topics/company-news/"},
        ],
    }
    save_page(page)
    rows = fetch_all("SELECT * FROM news")
    assert len(rows) == 1
    assert rows[0]["title"] == "Real story title"


def test_raw_page_deduplication(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "raw.db")
    page = {"url":"https://www.microsoft.com/a","domain":"www.microsoft.com","title":"A","source_type":"company","official":True,"status":"success","collected_at":"2026-12-08T00:00:00+00:00","text":"same content"}
    save_page(page)
    page["collected_at"] = "2026-12-09T00:00:00+00:00"
    save_page(page)
    assert len(fetch_all("SELECT * FROM raw_pages")) == 1


def test_ai_module_falls_back_without_credentials(monkeypatch):
    monkeypatch.setattr(ai_extractor, "AI_PROVIDER", "")
    monkeypatch.setattr(ai_extractor, "OPENAI_API_KEY", "")
    rows = ai_extractor.extract_page({"url": "https://example.com", "text": "Azure services support application deployment."})
    assert len(rows) == 1
    assert rows[0]["extraction_method"] == "rule_based"


def test_ai_output_requires_verbatim_source_evidence(monkeypatch):
    page={"url":"https://www.microsoft.com/cloud","text":"Azure provides cloud computing services for customers."}
    payload={"products":[
        {"name":"Azure","category":"Cloud","description":"Cloud services","evidence":"Azure provides cloud computing services for customers."},
        {"name":"Fabric","category":"Analytics","description":"Not supported","evidence":"Fabric is Microsoft's leading analytics service."},
    ]}
    fake_response=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])
    fake_client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs:fake_response)))
    monkeypatch.setitem(sys.modules,"openai",SimpleNamespace(OpenAI=lambda **kwargs:fake_client))
    monkeypatch.setattr(ai_extractor,"AI_PROVIDER","openai")
    monkeypatch.setattr(ai_extractor,"OPENAI_API_KEY","test-key")
    rows=ai_extractor.extract_page(page)
    assert len(rows)==1
    assert rows[0]["name"]=="Azure" and rows[0]["source_url"]==page["url"]
    assert rows[0]["extraction_method"]=="openai"


def test_ai_leadership_extraction_requires_source_role_and_official_profile(monkeypatch):
    page={"url":"https://news.microsoft.com/source/leadership/","text":"Kevin Scott\nChief Technology Officer","executive_links":[{"name":"Kevin Scott","url":"https://news.microsoft.com/source/exec/kevin-scott/"}]}
    payload={"people":[
        {"name":"Kevin Scott","designation":"Chief Technology Officer","profile_url":"https://news.microsoft.com/source/exec/kevin-scott/","evidence":"Kevin Scott Chief Technology Officer","background":"Unsupported background text."},
        {"name":"Invented Person","designation":"Chief Operating Officer","profile_url":"https://news.microsoft.com/source/exec/fake/","evidence":"Invented Person Chief Operating Officer"},
    ]}
    fake_response=SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])
    fake_client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs:fake_response)))
    monkeypatch.setitem(sys.modules,"openai",SimpleNamespace(OpenAI=lambda **kwargs:fake_client))
    monkeypatch.setattr(ai_extractor,"AI_PROVIDER","openai"); monkeypatch.setattr(ai_extractor,"OPENAI_API_KEY","test-key")
    people=ai_extractor.extract_leadership_page(page)
    assert len(people)==1 and people[0]["name"]=="Kevin Scott"
    assert people[0]["background"] is None
    assert people[0]["verification_status"] if "verification_status" in people[0] else people[0]["extraction_method"]=="openai"


def test_curated_financial_rows_are_source_linked(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "curated.db")
    seed_curated()
    assert all(x["verification_status"]=="requires_verification" for x in fetch_all("SELECT verification_status FROM financials"))
    from database.operations import save_page
    report_url="https://www.microsoft.com/investor/reports/ar26/"
    report_text="Revenue\n$\n331,839\nOperating income\n155,237\nNet income\n133,749\nProductivity and Business Processes\nRevenue\n139,996\nIntelligent Cloud\nRevenue\n137,791\nMore Personal Computing\nRevenue\n54,052\nAs of June 30, 2026, Microsoft employed approximately 223,000 people on a full-time basis."
    save_page({"url":report_url,"domain":"www.microsoft.com","title":"Microsoft 2026 Annual Report","source_type":"financial","official":True,"status":"success","collected_at":"2026-12-08T00:00:00+00:00","text":report_text})
    seed_curated()
    rows = fetch_all("SELECT f.metric,f.value,f.period,f.evidence,s.url FROM financials f JOIN sources s ON s.id=f.source_id WHERE f.verification_status='verified_official'")
    assert len(rows) == 6
    assert all(r["period"] == "FY2026" and r["url"].endswith("/ar26/") for r in rows)
    assert all(r["evidence"] for r in rows)
    assert {r["metric"] for r in rows} >= {"Revenue", "Operating income", "Net income"}
    employee=fetch_all("SELECT c.employee_count,c.employee_count_period,c.employee_count_evidence,s.url FROM company c JOIN sources s ON s.id=c.employee_count_source_id")[0]
    assert employee["employee_count"]==223000
    assert employee["employee_count_period"]=="As of June 30, 2026"
    assert employee["employee_count_evidence"] in report_text and employee["url"].endswith("/ar26/")


def test_exporter_writes_consistent_json_and_csv(tmp_path, monkeypatch):
    monkeypatch.setattr(connection, "DB_PATH", tmp_path / "export.db")
    target=tmp_path / "exports"
    monkeypatch.setattr(export_service, "EXPORT_DIR", target)
    seed_curated()
    counts=export_service.export_datasets()
    assert counts["company"]==1 and counts["financials"]==6
    company=json.loads((target / "company.json").read_text(encoding="utf-8"))[0]
    assert company["source_url"].endswith("/facts-about-microsoft/")
    assert company["founders_source_url"].endswith("/about/")
    full=json.loads((target / "microsoft_intelligence_dataset.json").read_text(encoding="utf-8"))
    assert isinstance(full["company"],dict) and len(full["financials"])==6
    assert len(list(target.glob("*.csv")))==15
    assert len(full["company_socials"])==1
    leadership=json.loads((target / "leadership.json").read_text(encoding="utf-8"))
    assert len(leadership)==7 and all(x["profile_url"].startswith("https://news.microsoft.com/source/exec/") for x in leadership)
    assert (target / "microsoft_company_data.csv").exists()
    assert (target / "microsoft_company_data.json").exists()
    assert (target / "microsoft_leadership.csv").exists()
    assert (target / "microsoft_leadership.json").exists()
    with (target / "relationships.csv").open(encoding="utf-8-sig",newline="") as handle:
        assert next(csv.reader(handle))==export_service.EMPTY_HEADERS["relationships"]


def test_curated_profiles_locations_relationships_and_socials_are_sourced(tmp_path, monkeypatch):
    monkeypatch.setattr(connection,"DB_PATH",tmp_path / "coverage.db")
    seed_curated()
    from database.operations import save_page
    about="""Microsoft completes acquisition of Activision Blizzard
October 13, 2023
Microsoft acquired Activision Blizzard, a gaming company.
OpenAI and Microsoft form exclusive computing partnership
July 22, 2019
The partnership was formed with a shared focus on AI.
Microsoft made its entry into cloud computing with Windows Azure.
"""
    facts="Microsoft creates platforms and tools powered by AI to deliver solutions."
    save_page({"url":"https://news.microsoft.com/about/","domain":"news.microsoft.com","title":"About Microsoft","source_type":"company_history","official":True,"status":"success","collected_at":"2026-12-08T00:00:00Z","text":about})
    save_page({"url":"https://news.microsoft.com/facts-about-microsoft/","domain":"news.microsoft.com","title":"Facts About Microsoft","source_type":"company_profile","official":True,"status":"success","collected_at":"2026-12-08T00:00:00Z","text":facts})
    seed_curated()
    assert len(fetch_all("SELECT * FROM company_socials"))==1
    assert len(fetch_all("SELECT * FROM company_locations"))==7
    assert len(fetch_all("SELECT * FROM relationships"))==2
    assert len(fetch_all("SELECT * FROM technologies"))==2
    assert all(x["profile_url"] and x["background"] for x in fetch_all("SELECT profile_url,background FROM people"))
    assert all("https://" in x["url"] for x in fetch_all("SELECT url FROM company_socials"))
    assert all(x["evidence"] in about for x in fetch_all("SELECT evidence FROM relationships"))


def test_company_claim_evidence_uses_two_official_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(connection,"DB_PATH",tmp_path / "company.db")
    seed_curated()
    from database.operations import save_page
    save_page({"url":"https://news.microsoft.com/facts-about-microsoft/","domain":"news.microsoft.com","title":"Facts About Microsoft","source_type":"company_profile","official":True,"status":"success","collected_at":"2026-12-08T00:00:00Z","text":"Technology company\n1975\nMicrosoft founded\nMicrosoft Corporation\nOne Microsoft Way\nRedmond, WA 98052"})
    save_page({"url":"https://news.microsoft.com/about/","domain":"news.microsoft.com","title":"About Microsoft","source_type":"company_history","official":True,"status":"success","collected_at":"2026-12-08T00:00:00Z","text":"1975\nInspired by the cover, friends Bill Gates and Paul Allen started Microsoft and developed software."})
    seed_curated()
    row=fetch_all("SELECT c.*,s.url source_url,fs.url founders_source_url FROM company c JOIN sources s ON c.source_id=s.id JOIN sources fs ON c.founders_source_id=fs.id")[0]
    assert row["verification_status"]=="verified_official"
    assert row["source_url"].endswith("/facts-about-microsoft/")
    assert row["founders_source_url"].endswith("/about/")
    with connection.connect() as db:
        facts_text=db.execute("SELECT text FROM raw_pages WHERE source_id=? ORDER BY id DESC LIMIT 1",(row["source_id"],)).fetchone()["text"]
    assert all(snippet in facts_text for snippet in row["evidence"].splitlines())
    assert "Technology company" in row["evidence"] and "1975" in row["evidence"]
    assert "Bill Gates and Paul Allen started Microsoft" in row["founders_evidence"]


def test_processor_validates_evidence_deduplicates_and_reports_gaps():
    rows=[
        {"name":"Azure","source_url":"https://example.com/a","evidence":"Azure is a cloud service."},
        {"name":"Azure","source_url":"https://example.com/a","evidence":"Azure is a cloud service."},
        {"name":"Unsupported","source_url":"https://example.com/a","evidence":"Made-up claim."},
    ]
    unique=deduplicate_records(rows,("name","source_url"))
    valid,rejected=validate_evidence(unique,{"https://example.com/a":"Azure is a cloud service."})
    assert len(valid)==1 and len(rejected)==1
    coverage=coverage_report({"name":"Microsoft Corporation","overview":"Short overview","source_url":"https://example.com"},[],[],[])
    assert "founders" in coverage["missing_fields"] and "leadership" in coverage["missing_fields"]
    summary=company_summary({"name":"Microsoft Corporation","founded":1975,"industry":"Technology","headquarters":"Redmond"},[],[],[])
    assert "founded in 1975" in summary
