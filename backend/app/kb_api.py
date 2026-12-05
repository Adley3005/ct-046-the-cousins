"""KB de normas (SQLite FTS5) + métricas.

Contrato:
  GET /kb/search?q=texto&limit=10 -> {"results": [{"chunk_id","norma","articulo","titulo","texto","snippet","pagina","url","version","retrieved_at"}]}
  GET /kb/chunk/{chunk_id} -> {"chunk_id","norma","articulo","titulo","texto","pagina","url","version","retrieved_at"}
  GET /metrics -> {"n_normas","n_chunks","ultima_actualizacion","normas":[{"norma","version","n_chunks","url"}],"n_noticias"}
"""
from fastapi import APIRouter, HTTPException, Query

from app.kb import get_chunk, get_metrics, search

router = APIRouter()


@router.get("/kb/search")
def kb_search(q: str = Query(..., min_length=1), limit: int = Query(10, ge=1, le=50)):
    try:
        return {"results": search(q, limit), "query": q}
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))


@router.get("/kb/chunk/{chunk_id}")
def kb_chunk(chunk_id: str):
    try:
        chunk = get_chunk(chunk_id)
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))
    if not chunk:
        raise HTTPException(404, f"Chunk no encontrado: {chunk_id}")
    return chunk


@router.get("/metrics")
def metrics():
    return get_metrics()
