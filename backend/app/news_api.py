"""Feed de noticias/normas (data/news.jsonl). Lo implementa scraper-noticias.

Contrato:
  GET /news?limit=50&tag=sismo -> {"items": [{"id","title","summary","url","source","published_at","retrieved_at","tags":[]}], "updated_at"}
"""
from fastapi import APIRouter

router = APIRouter()
