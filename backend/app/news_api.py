"""Feed de noticias/normas (data/news.jsonl), generado por backend/scraper.

Contrato:
  GET  /news?limit=50&tag=sismo&tipo=norma -> {"items": [{"id","title","summary","url","source","published_at",
                                               "retrieved_at","tags":[],"region","type","relevance",...}],
                                               "updated_at","total","count"}
  GET  /news/status   -> estado por fuente (ok/error/bloqueada/pausada, nuevas, descartes) y última corrida
  POST /news/refresh  -> lanza el scraper en segundo plano (202); 409 si ya corre; 429 si corrió hace poco
Refresco automático: NEWS_REFRESH_MIN en backend/.env (0 = apagado).
"""
import asyncio
import json
import logging
import os
import threading
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from scraper import news as scraper

router = APIRouter()
log = logging.getLogger("news_api")
NEWS_FILE = scraper.OUTPUT_FILE
ESPERA_MINIMA = timedelta(minutes=5)  # entre corridas pedidas desde la web (cortesía con las fuentes)
_EPOCA = datetime(1970, 1, 1, tzinfo=timezone.utc)
_corrida: dict = {"hilo": None, "error": None}


def load_news() -> list:
    items = []
    if not NEWS_FILE.exists():
        return items
    for line in NEWS_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                items.append(json.loads(line))
            except ValueError:
                log.warning("Línea ilegible en %s", NEWS_FILE.name)
    return items


def parse_iso_date(date_str: str | None) -> datetime:
    """Fecha ISO 8601; sin fecha válida va al final (nunca se presenta como 'ahora')."""
    try:
        dt = datetime.fromisoformat((date_str or "").replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone(timedelta(hours=-5)))
    except ValueError:
        return _EPOCA


@router.get("/news")
async def get_news(limit: int = Query(50, ge=1, le=1000), tag: str | None = None, tipo: str | None = None):
    items = load_news()
    if tag:
        items = [i for i in items if tag in i.get("tags", [])]
    if tipo:
        items = [i for i in items if i.get("type", "noticia") == tipo]
    items.sort(key=lambda x: parse_iso_date(x.get("published_at")), reverse=True)
    updated_at = (datetime.fromtimestamp(NEWS_FILE.stat().st_mtime, tz=timezone.utc).isoformat()
                  if NEWS_FILE.exists() else None)
    return {"items": items[:limit], "updated_at": updated_at, "total": len(items), "count": min(limit, len(items))}


def _en_curso() -> bool:
    """Corrida en un hilo de este backend o en otro proceso (CLI, otro backend): ambos toman el mismo candado."""
    return bool(_corrida["hilo"] and _corrida["hilo"].is_alive()) or scraper.en_curso()


@router.get("/news/status")
async def news_status():
    estado = scraper.leer_estado()
    return {**estado, "en_curso": _en_curso(), "refresco_automatico_min": _refresco_min(),
            "error_ultima_corrida_web": _corrida["error"]}


def _correr() -> None:
    try:
        r = scraper.run()
        _corrida["error"] = None
        log.info("Scraper: %d nuevas, %d en el feed", r["nuevas"], r["total"])
    except scraper.EnCurso:  # otro proceso tomó el candado entre la comprobación y el arranque
        _corrida["error"] = "No corrió: otra actualización (de otro proceso) estaba en curso."
        log.warning("Scraper: %s", _corrida["error"])
    except Exception as e:  # noqa: BLE001 — se informa en /news/status
        _corrida["error"] = str(e)[:300]
        log.exception("Scraper falló")


def lanzar() -> str:
    """Lanza una corrida en un hilo. Devuelve 'iniciada' | 'en_curso' | 'reciente'."""
    if _en_curso():
        return "en_curso"
    ultima = scraper.leer_estado().get("ultima_corrida", {}).get("inicio")
    if ultima and datetime.now(timezone.utc) - datetime.fromisoformat(ultima) < ESPERA_MINIMA:
        return "reciente"
    _corrida["hilo"] = threading.Thread(target=_correr, name="scraper-noticias", daemon=True)
    _corrida["hilo"].start()
    return "iniciada"


@router.post("/news/refresh")
async def refresh_news():
    estado = lanzar()
    if estado == "en_curso":
        return JSONResponse({"estado": estado, "mensaje": "Ya hay una actualización en curso."}, status_code=409)
    if estado == "reciente":
        return JSONResponse({"estado": estado, "mensaje": f"Se actualizó hace menos de {ESPERA_MINIMA.seconds // 60} min."},
                            status_code=429)
    return JSONResponse({"estado": estado, "mensaje": "Actualización iniciada; revisa GET /news/status."}, status_code=202)


def _refresco_min() -> float:
    try:
        return max(0.0, float(os.getenv("NEWS_REFRESH_MIN", "0")))
    except ValueError:
        return 0.0


async def refresco_periodico() -> None:
    """Tarea de fondo: corre el scraper cada NEWS_REFRESH_MIN minutos mientras el backend está encendido."""
    minutos = _refresco_min()
    if not minutos:
        return
    log.info("Refresco automático de noticias cada %.0f min", minutos)
    while True:
        await asyncio.sleep(minutos * 60)
        if not _en_curso():
            await asyncio.to_thread(_correr)
