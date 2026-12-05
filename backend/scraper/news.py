#!/usr/bin/env python3
"""
Scraper de noticias y normas de FUENTES.md.

Fuentes:
  1. El Peruano (elperuano.pe): sitemap-noticias.xml + HTML para resumen
  2. Gestión (gestion.pe): tag Capeco/construcción + HTML
  3. SENCICO noticias (gob.pe/institucion/sencico/noticias): HTML

Salida: data/news.jsonl con {id, title, summary, url, source, published_at, retrieved_at, tags, type}
"""

import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup


# Configuration
USER_AGENT = "ConstruThonBot/0.1 (ConstruThon hackathon 2026, autoconstruccion.pe)"
TIMEOUT = 10
REQUEST_DELAY = 1.0  # seconds between requests
OUTPUT_FILE = Path(__file__).resolve().parents[2] / "data" / "news.jsonl"

# Topic keywords for classification (Spanish)
TOPICS_KEYWORDS = {
    "sismo": [
        "sismo", "terremoto", "temblor", "seísmic",
        "E.030", "norma antisísmica", "comportamiento sísmico"
    ],
    "normativa": [
        "norma", "decreto", "resolución", "RNE", "decreto supremo",
        "modificatoria", "vigente", "legal", "ordenanza"
    ],
    "vivienda": [
        "vivienda", "edificación", "autoconstrucción", "autoconstruida",
        "casa", "construcción", "edificio", "unifamiliar"
    ],
    "suelos": [
        "suelo", "geológico", "geotecnia", "capacidad portante",
        "estratificación", "cimentación", "subrasante", "INGEMMET"
    ],
    "precios": [
        "precio", "costo", "IUPC", "IPMC", "índice", "presupuesto",
        "aumento", "variación", "material", "mano de obra"
    ],
    "prevencion": [
        "prevención", "seguridad", "riesgo", "peligro", "mitigación",
        "protección", "reducción"
    ],
    "construccion": [
        "construcción", "constructora", "obra", "contratista", "técnica",
        "albañilería confinada", "estructural", "armado"
    ]
}

# Regions (simple classification)
REGIONS = ["lima", "provincias", "nacional"]


def canonicalize_url(url: str) -> str:
    """Remove fragment, sort params, lowercase domain."""
    parsed = urlparse(url)
    netloc = parsed.netloc.lower()
    path = parsed.path
    if parsed.query:
        # Simple sort to make deterministic
        params = sorted(parsed.query.split("&"))
        query = "&".join(params)
        return f"{parsed.scheme}://{netloc}{path}?{query}"
    return f"{parsed.scheme}://{netloc}{path}"


def hash_id(url: str) -> str:
    """Generate stable ID from canonical URL."""
    canonical = canonicalize_url(url)
    return hashlib.md5(canonical.encode()).hexdigest()[:16]


def classify_topics(title: str, summary: str) -> list:
    """Classify into topics based on keywords."""
    text = (title + " " + summary).lower()
    topics = []
    for topic, keywords in TOPICS_KEYWORDS.items():
        if any(kw.lower() in text for kw in keywords):
            topics.append(topic)
    return list(set(topics)) if topics else ["construccion"]  # default


def classify_region(url: str, title: str = "") -> str:
    """Simple region classification."""
    text = (url + " " + title).lower()
    if "lima" in text:
        return "lima"
    return "nacional"


def extract_summary(text: str, max_length: int = 280) -> str:
    """Extract first 280 chars of text, clean."""
    text = " ".join(text.split())  # normalize whitespace
    text = text.replace("\n", " ").replace("\r", " ")
    if len(text) > max_length:
        text = text[:max_length].rsplit(" ", 1)[0] + "…"
    return text.strip()


def can_fetch(url: str, user_agent: str = USER_AGENT) -> bool:
    """Check robots.txt."""
    try:
        parsed = urlparse(url)
        domain = f"{parsed.scheme}://{parsed.netloc}"
        robots_url = f"{domain}/robots.txt"

        rp = RobotFileParser()
        rp.set_url(robots_url)
        rp.read()
        return rp.can_fetch(user_agent, url)
    except Exception:
        # If robots.txt fails, assume we can fetch
        return True


def fetch_with_rate_limit(client: httpx.Client, url: str, delay: float = REQUEST_DELAY) -> str | None:
    """Fetch URL with rate limiting and error handling."""
    time.sleep(delay)
    try:
        resp = client.get(url, timeout=TIMEOUT, follow_redirects=True)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None


def parse_sitemap_urls(xml_text: str) -> list:
    """Parse sitemap XML and extract URLs."""
    urls = []
    try:
        soup = BeautifulSoup(xml_text, "xml")
        for url_elem in soup.find_all("url"):
            loc = url_elem.find("loc")
            lastmod = url_elem.find("lastmod")
            if loc:
                urls.append({
                    "url": loc.text.strip(),
                    "published_at": lastmod.text.strip() if lastmod else None
                })
    except Exception as e:
        print(f"Error parsing sitemap: {e}")
    return urls


def scrape_elperuano(client: httpx.Client) -> list:
    """Scrape El Peruano noticias from sitemap."""
    articles = []
    sitemap_url = "https://elperuano.pe/sitemap-noticias.xml"

    print(f"Scraping El Peruano from {sitemap_url}...")

    if not can_fetch(sitemap_url):
        print(f"robots.txt disallows fetching {sitemap_url}")
        return articles

    xml_text = fetch_with_rate_limit(client, sitemap_url)
    if not xml_text:
        return articles

    items = parse_sitemap_urls(xml_text)
    print(f"Found {len(items)} URLs in sitemap")

    # Fetch first 10 articles for demo
    for item in items[:10]:
        url = item["url"]
        if not can_fetch(url):
            print(f"robots.txt disallows {url}")
            continue

        html = fetch_with_rate_limit(client, url)
        if not html:
            continue

        soup = BeautifulSoup(html, "html.parser")

        # Extract title
        title_elem = soup.find("h1", {"class": re.compile(".*title.*", re.I)}) or soup.find("h1")
        title = title_elem.text.strip() if title_elem else "Sin título"

        # Extract published date (in meta or article)
        pub_date = item["published_at"]
        if not pub_date:
            meta_date = soup.find("meta", {"property": "article:published_time"})
            if meta_date:
                pub_date = meta_date.get("content", "")

        # Extract summary from lead paragraph
        lead = soup.find("p", {"class": re.compile(".*lead.*", re.I)}) or soup.find("p")
        summary = extract_summary(lead.text.strip()) if lead else extract_summary(title)

        article = {
            "id": hash_id(url),
            "title": title,
            "summary": summary,
            "url": canonicalize_url(url),
            "source": "El Peruano",
            "published_at": pub_date or datetime.now(timezone.utc).isoformat(),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "tags": classify_topics(title, summary),
            "region": classify_region(url, title),
            "type": "noticia",
            "summary_method": "extractivo"
        }
        articles.append(article)

    print(f"Scraped {len(articles)} articles from El Peruano")
    return articles


def scrape_gestion(client: httpx.Client) -> list:
    """Scrape Gestión noticias de Capeco/construcción."""
    articles = []
    base_url = "https://gestion.pe/noticias/Capeco/"

    print(f"Scraping Gestión from {base_url}...")

    if not can_fetch(base_url):
        print(f"robots.txt disallows fetching {base_url}")
        return articles

    html = fetch_with_rate_limit(client, base_url)
    if not html:
        return articles

    soup = BeautifulSoup(html, "html.parser")

    # Find all article links (typical news site structure)
    # Gestión uses article tags or divs with data-id
    article_links = soup.find_all("a", href=re.compile(r"^/noticia/"))
    print(f"Found {len(article_links)} article links")

    for link in article_links[:10]:  # First 10
        url = urljoin(base_url, link.get("href", ""))
        if not url or not can_fetch(url):
            continue

        article_html = fetch_with_rate_limit(client, url)
        if not article_html:
            continue

        article_soup = BeautifulSoup(article_html, "html.parser")

        # Extract title
        title_elem = article_soup.find("h1") or article_soup.find("title")
        title = title_elem.text.strip() if title_elem else "Sin título"

        # Extract date
        time_elem = article_soup.find("time")
        pub_date = time_elem.get("datetime", "") if time_elem else datetime.now(timezone.utc).isoformat()

        # Extract summary
        summary_elem = article_soup.find("p") or article_soup.find("meta", {"name": "description"})
        summary = extract_summary(summary_elem.text.strip() if summary_elem and summary_elem.name == "p"
                                  else summary_elem.get("content", "") if summary_elem else title)

        article = {
            "id": hash_id(url),
            "title": title,
            "summary": summary,
            "url": canonicalize_url(url),
            "source": "Gestión",
            "published_at": pub_date,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "tags": classify_topics(title, summary),
            "region": classify_region(url, title),
            "type": "noticia",
            "summary_method": "extractivo"
        }
        articles.append(article)

    print(f"Scraped {len(articles)} articles from Gestión")
    return articles


def scrape_sencico(client: httpx.Client) -> list:
    """Scrape SENCICO noticias."""
    articles = []
    base_url = "https://www.gob.pe/institucion/sencico/noticias"

    print(f"Scraping SENCICO from {base_url}...")

    if not can_fetch(base_url):
        print(f"robots.txt disallows fetching {base_url}")
        return articles

    html = fetch_with_rate_limit(client, base_url)
    if not html:
        return articles

    soup = BeautifulSoup(html, "html.parser")

    # Find article links
    article_links = soup.find_all("a", href=re.compile(r"^/noticias/"))
    print(f"Found {len(article_links)} article links in SENCICO")

    for link in article_links[:10]:  # First 10
        url = urljoin(base_url, link.get("href", ""))
        if not url or not can_fetch(url):
            continue

        article_html = fetch_with_rate_limit(client, url)
        if not article_html:
            continue

        article_soup = BeautifulSoup(article_html, "html.parser")

        # Extract title
        title_elem = article_soup.find("h1") or article_soup.find("title")
        title = title_elem.text.strip() if title_elem else "Sin título"

        # Extract published date
        date_text = None
        date_elem = article_soup.find("time") or article_soup.find("span", {"class": re.compile(".*date.*", re.I)})
        if date_elem:
            date_text = date_elem.get("datetime", "") or date_elem.text.strip()

        # Extract summary
        summary_elem = article_soup.find("p") or article_soup.find("meta", {"name": "description"})
        summary = extract_summary(summary_elem.text.strip() if summary_elem and summary_elem.name == "p"
                                  else summary_elem.get("content", "") if summary_elem else title)

        article = {
            "id": hash_id(url),
            "title": title,
            "summary": summary,
            "url": canonicalize_url(url),
            "source": "SENCICO",
            "published_at": date_text or datetime.now(timezone.utc).isoformat(),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "tags": classify_topics(title, summary),
            "region": classify_region(url, title),
            "type": "noticia",
            "summary_method": "extractivo"
        }
        articles.append(article)

    print(f"Scraped {len(articles)} articles from SENCICO")
    return articles


def deduplicate_articles(articles: list, existing_ids: set) -> list:
    """Remove duplicates by URL and ID."""
    unique = []
    seen_urls = set()
    seen_ids = existing_ids.copy()

    for article in articles:
        url = article["url"]
        article_id = article["id"]

        if url in seen_urls or article_id in seen_ids:
            continue

        seen_urls.add(url)
        seen_ids.add(article_id)
        unique.append(article)

    return unique


def load_existing_ids() -> set:
    """Load existing IDs from output file for deduplication."""
    if not OUTPUT_FILE.exists():
        return set()

    ids = set()
    try:
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    data = json.loads(line)
                    ids.add(data.get("id"))
    except Exception as e:
        print(f"Warning: Could not load existing IDs: {e}")

    return ids


def save_articles(articles: list):
    """Append articles to JSONL file."""
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
        for article in articles:
            f.write(json.dumps(article, ensure_ascii=False) + "\n")

    print(f"Saved {len(articles)} articles to {OUTPUT_FILE}")


def main():
    """Main scraper entry point."""
    print("=" * 60)
    print("ConstruThon Scraper - News & Norms")
    print(f"Output: {OUTPUT_FILE}")
    print("=" * 60)

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    existing_ids = load_existing_ids()
    print(f"Loaded {len(existing_ids)} existing IDs for deduplication")

    all_articles = []

    with httpx.Client(headers={"User-Agent": USER_AGENT}) as client:
        all_articles.extend(scrape_elperuano(client))
        all_articles.extend(scrape_gestion(client))
        all_articles.extend(scrape_sencico(client))

    print(f"\nTotal articles before dedup: {len(all_articles)}")

    unique_articles = deduplicate_articles(all_articles, existing_ids)
    print(f"Unique new articles: {len(unique_articles)}")

    if unique_articles:
        save_articles(unique_articles)

    print(f"\nFinal count in {OUTPUT_FILE}: ", end="")
    total = 0
    if OUTPUT_FILE.exists():
        with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
            total = sum(1 for _ in f)
    print(total)

    return len(unique_articles)


if __name__ == "__main__":
    main()
