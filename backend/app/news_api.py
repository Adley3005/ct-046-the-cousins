"""Feed de noticias/normas (data/news.jsonl). Lo implementa scraper-noticias.

Contrato:
  GET /news?limit=50&tag=sismo -> {"items": [{"id","title","summary","url","source","published_at","retrieved_at","tags":[]}], "updated_at"}
"""
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Query

router = APIRouter()

ROOT = Path(__file__).resolve().parents[2]
NEWS_FILE = ROOT / "data" / "news.jsonl"


def load_news() -> list:
    """Load all news from JSONL file."""
    items = []
    if not NEWS_FILE.exists():
        return items

    try:
        with open(NEWS_FILE, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    items.append(json.loads(line))
    except Exception as e:
        print(f"Error loading news: {e}")

    return items


def parse_iso_date(date_str: str) -> datetime:
    """Parse ISO 8601 datetime string."""
    try:
        # Try with timezone
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        # Fallback to now
        return datetime.now(timezone.utc)


@router.get("/news")
async def get_news(limit: int = Query(50, ge=1, le=1000), tag: str | None = None):
    """
    Get news/norms feed filtered and paginated.

    Query params:
      - limit: number of items to return (1-1000, default 50)
      - tag: filter by tag (e.g., "sismo", "normativa", "vivienda")

    Returns:
      - items: array of news items sorted by published_at (newest first)
      - updated_at: timestamp of last refresh
    """
    all_items = load_news()

    # Filter by tag if provided
    if tag:
        all_items = [item for item in all_items if tag in item.get("tags", [])]

    # Sort by published_at descending (newest first)
    all_items.sort(
        key=lambda x: parse_iso_date(x.get("published_at", "")),
        reverse=True
    )

    # Apply limit
    items = all_items[:limit]

    # Get last modified time of news file
    updated_at = datetime.now(timezone.utc).isoformat()
    if NEWS_FILE.exists():
        mtime = NEWS_FILE.stat().st_mtime
        updated_at = datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat()

    return {
        "items": items,
        "updated_at": updated_at,
        "total": len(all_items),
        "count": len(items)
    }


@router.post("/news/refresh")
async def refresh_news():
    """
    Trigger a news scrape (rate-limited to prevent abuse).

    Returns:
      - message: status message
      - new_items: number of new items added
    """
    # For now, this is a placeholder. In production, this would trigger
    # the scraper in a background task. For the hackathon, manual runs are OK.
    return {
        "message": "To refresh news, run: python -m scraper.news",
        "new_items": 0
    }
