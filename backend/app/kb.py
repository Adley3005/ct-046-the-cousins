"""Búsqueda en la KB de normas (kb/normas.sqlite, generada por scripts/ingest_kb.py)."""
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = ROOT / "kb" / "normas.sqlite"
NEWS_PATH = ROOT / "data" / "news.jsonl"

COLS = "c.chunk_id, c.norma, c.articulo, c.titulo, c.texto, c.pagina, c.url, c.version, c.retrieved_at"


@contextmanager
def _db():
    """Abre y CIERRA la conexión (sqlite3 como context manager solo hace commit; en Windows bloquearía el archivo)."""
    if not DB_PATH.exists():
        raise FileNotFoundError("KB no generada: ejecuta backend/scripts/ingest_kb.py --download")
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()


def _fts_query(q: str, op: str) -> str:
    terms = [t for t in re.findall(r"\w+", q.lower()) if len(t) > 1]
    return f" {op} ".join(f'"{t}"' for t in terms)


def search(q: str, limit: int = 10) -> list[dict]:
    """Busca por relevancia (bm25). Primero exige todos los términos; si no hay resultados, cualquiera."""
    with _db() as con:
        for op in ("AND", "OR"):
            fq = _fts_query(q, op)
            if not fq:
                return []
            rows = con.execute(
                f"SELECT {COLS}, snippet(chunks_fts, 3, '«', '»', ' … ', 24) AS snippet "
                "FROM chunks_fts JOIN chunks c USING (chunk_id) WHERE chunks_fts MATCH ? "
                "ORDER BY bm25(chunks_fts, 0, 1.0, 4.0, 1.0) LIMIT ?", (fq, limit)).fetchall()
            if rows:
                return [dict(r) for r in rows]
    return []


def get_chunk(chunk_id: str) -> dict | None:
    with _db() as con:
        row = con.execute(f"SELECT {COLS} FROM chunks c WHERE chunk_id = ?", (chunk_id,)).fetchone()
    return dict(row) if row else None


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def quote_in_chunk(quote: str, chunk_id: str) -> bool:
    """Para el verificador: ¿la cita literal aparece en el texto del chunk (ignorando espacios y mayúsculas)?"""
    chunk = get_chunk(chunk_id)
    return bool(chunk and quote and _norm(quote) in _norm(chunk["texto"]))


def get_metrics() -> dict:
    n_noticias = 0
    if NEWS_PATH.exists():
        n_noticias = sum(1 for line in NEWS_PATH.read_text(encoding="utf-8").splitlines() if line.strip())
    try:
        with _db() as con:
            normas = [dict(r) for r in con.execute(
                "SELECT norma, version, url, COUNT(*) AS n_chunks FROM chunks GROUP BY norma, version, url ORDER BY norma")]
            ultima = con.execute("SELECT v FROM meta WHERE k='ultima_actualizacion'").fetchone()
    except FileNotFoundError:
        normas, ultima = [], None
    return {
        "n_normas": len(normas),
        "n_chunks": sum(n["n_chunks"] for n in normas),
        "ultima_actualizacion": ultima[0] if ultima else None,
        "normas": normas,
        "n_noticias": n_noticias,
    }
