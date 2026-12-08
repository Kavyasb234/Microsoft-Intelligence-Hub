import hashlib, json, time
import re
from datetime import datetime, timezone
from urllib.parse import urlparse, urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from config.settings import RAW_DIR, SCRAPE_DELAY, REQUEST_TIMEOUT

UA = "MicrosoftIntelligenceHubResearch/1.0 (educational project; respectful public-page collection)"

def clean_text(value: str) -> str:
    # The Microsoft index currently emits replacement characters for typographic quotes.
    return value.replace("\ufffd", "'")
NEWS_ARTICLE_PATHS = (
    re.compile(r"^/source/(?:[a-z0-9-]+/)?features/.+", re.I),
    re.compile(r"^/source/(?:[a-z0-9-]+/)?\d{4}/\d{2}/\d{2}/.+", re.I),
    re.compile(r"^/signal/articles/.+", re.I),
    re.compile(r"^/microsoft-signal/magazine/issue/\d+/.+", re.I),
)

def article_date(url: str):
    match = re.search(r"/(\d{4})/(\d{2})/(\d{2})/", urlparse(url).path)
    return "-".join(match.groups()) if match else None

def is_news_article(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.netloc.lower() == "news.microsoft.com" and any(p.match(parsed.path) for p in NEWS_ARTICLE_PATHS)

def scrape_page(url: str, session=None) -> dict:
    session = session or requests.Session()
    result = {"url": url, "domain": urlparse(url).netloc, "status": "failed", "collected_at": datetime.now(timezone.utc).isoformat(), "title": "", "text": "", "error": None}
    try:
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        rp = RobotFileParser(); rp.set_url(robots_url)
        try:
            robots_resp = session.get(robots_url, headers={"User-Agent": UA}, timeout=REQUEST_TIMEOUT)
            if robots_resp.ok:
                rp.parse(robots_resp.text.splitlines())
                if not rp.can_fetch(UA, url):
                    result["status"] = "robots_disallowed"; result["error"] = "Disallowed by robots.txt"; return result
        except requests.RequestException:
            pass
        time.sleep(max(0, SCRAPE_DELAY))
        response = session.get(url, headers={"User-Agent": UA}, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "html.parser")
        for tag in soup(["script", "style", "noscript", "svg"]): tag.decompose()
        content = soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"})
        if content is None:
            for tag in soup(["header", "nav", "footer"]): tag.decompose()
            content = soup.body or soup
        links=[]; executive_links=[]
        for a in content.find_all("a", href=True):
            label=a.get_text(" ", strip=True); target=urljoin(url,a["href"])
            if label and is_news_article(target) and len(label)>18:
                links.append({"title":label[:300],"url":target,"published_at":article_date(target)})
            if label and urlparse(target).netloc.lower() == "news.microsoft.com" and re.search(r"/source/exec/[^/]+/?$", urlparse(target).path, re.I):
                container=a.parent
                context=container.get_text(" ",strip=True) if container else label
                executive_links.append({"name":clean_text(label[:160]),"url":target,"context":clean_text(context[:600])})
        result.update(title=clean_text(soup.title.get_text(" ", strip=True) if soup.title else ""), text=clean_text("\n".join(x.strip() for x in content.stripped_strings)), links=[{**link,"title":clean_text(link["title"])} for link in links], executive_links=executive_links, status="success", http_status=response.status_code)
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(url.encode()).hexdigest()[:16]
        (RAW_DIR / f"{key}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result

def scrape_sources(sources):
    session = requests.Session()
    return [scrape_page(s["url"], session) | {"source_type": s.get("type", "web"), "official": s.get("official", False)} for s in sources]
