"""KB de normas (SQLite FTS5) + métricas. Lo implementa kb-metricas.

Contrato:
  GET /kb/search?q=texto&limit=10 -> {"results": [{"chunk_id","norma","articulo","titulo","texto","snippet","url","version","retrieved_at"}]}
  GET /metrics -> {"n_normas","n_chunks","ultima_actualizacion","normas":[{"norma","version","n_chunks","url"}],"n_noticias"}
"""
from fastapi import APIRouter

router = APIRouter()
