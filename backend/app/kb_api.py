"""KB de normas (SQLite FTS5) + métricas.

Contrato:
  GET /kb/search?q=texto&limit=10 -> {"results": [{"chunk_id","norma","articulo","titulo","texto","snippet","pagina","url","version","retrieved_at"}]}
  GET /kb/chunk/{chunk_id} -> {"chunk_id","norma","articulo","titulo","texto","pagina","url","version","retrieved_at"}
  GET /metrics -> {"n_normas","n_chunks","ultima_actualizacion","normas":[{"norma","version","n_chunks","url"}],"n_noticias"}
  GET /suelos/ensayos?lat=&lon= -> ensayos de SENCICO cerca del punto: {"ensayos": [...], "perfil": "S3"|null, "fuente", "url",
                                   "retrieved_at"} (Vs a < 1 km y microtremor a < 500 m; el perfil es el más desfavorable)
"""
from fastapi import APIRouter, HTTPException, Query

from app import sencico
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


@router.get("/suelos/ensayos")
def suelos_ensayos(lat: float = Query(..., ge=-19, le=0), lon: float = Query(..., ge=-82, le=-68)):
    """Para el mapa del formulario: lo que el agente de suelos usará con ese punto, antes de lanzar la consulta."""
    medido = sencico.suelo_cercano(lat, lon)
    periodo = sencico.periodo_cercano(lat, lon)
    ensayos = [sencico.para_mapa(e) for e in (medido["ensayos"] if medido else [])]
    if periodo:
        ensayos.append(sencico.para_mapa(periodo))
    cat = sencico.catalogo()
    return {"ensayos": ensayos, "perfil": medido["perfil"] if medido else None, "radio_vs_m": sencico.RADIO_VS_M,
            "radio_periodo_m": sencico.RADIO_PERIODO_M, "fuente": cat.get("fuente"), "url": cat.get("url"),
            "retrieved_at": cat.get("retrieved_at")}
