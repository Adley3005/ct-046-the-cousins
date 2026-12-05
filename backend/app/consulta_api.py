"""Consultas del Apartado 1.

  POST /consulta                 body: {distrito, lat?, lon?, area_m2, pisos, sistema, presupuesto_soles?} -> {"id"}
  GET  /consulta/{id}/stream     SSE: eventos `trace` (TraceEvent), `end` ({id, semaforo}), `error` ({message})
  GET  /consulta/{id}/informe    JSON final (202 mientras corre)
"""
import asyncio
import json
import logging
import os
import time
import uuid
from collections import defaultdict, deque

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.agents import orquestador, suelos
from app.agents.common import ROOT, Caso
from app.agents.trace import Tracer

router = APIRouter()
log = logging.getLogger("consulta")
RUNS: dict[str, dict] = {}

# Robustez: como mucho MAX_CONCURRENTES consultas a la vez (el resto espera en cola, con su posición visible),
# LIMITE_POR_HORA consultas por IP y limpieza de consultas terminadas tras TTL_S.
MAX_CONCURRENTES = int(os.getenv("MAX_CONCURRENTES", "2"))
LIMITE_POR_HORA = int(os.getenv("LIMITE_POR_HORA", "6"))
TTL_S = 3600
_cupos: asyncio.Semaphore | None = None
COLA: list[str] = []  # run_ids esperando turno, en orden
_por_ip: dict[str, deque] = defaultdict(deque)


def _ip(request: Request) -> str | None:
    """IP del cliente; None si es local sin proxy (no se limita al ensayar en la propia máquina)."""
    fwd = request.headers.get("x-forwarded-for")
    if fwd:
        return fwd.split(",")[0].strip()
    host = request.client.host if request.client else None
    return None if host in ("127.0.0.1", "::1", "localhost", "testclient") else host


def _limitar(ip: str | None) -> None:
    if ip is None:
        return
    ahora, marcas = time.time(), _por_ip[ip]
    while marcas and ahora - marcas[0] > 3600:
        marcas.popleft()
    if len(marcas) >= LIMITE_POR_HORA:
        minutos = int((3600 - (ahora - marcas[0])) // 60) + 1
        raise HTTPException(429, f"Llegaste al límite de {LIMITE_POR_HORA} consultas por hora. Vuelve en {minutos} min "
                                 "o usa «Ver caso de ejemplo», que no consume consultas.")
    marcas.append(ahora)


def _limpiar_viejas() -> None:
    ahora = time.time()
    for rid in [r for r, v in RUNS.items() if v.get("fin") and ahora - v["fin"] > TTL_S]:
        RUNS.pop(rid, None)


def _avisar_cola() -> None:
    for i, rid in enumerate(COLA, 1):
        run = RUNS.get(rid)
        if run:
            run["tracer"].emit(id="orqu-cola", agent="orquestador", kind="alerta", parent_id=None, status="pendiente",
                               title=f"En cola, posición {i}",
                               detail=f"Hay {MAX_CONCURRENTES} análisis en curso. El tuyo empieza automáticamente cuando se libere un turno.")


class ConsultaIn(BaseModel):
    distrito: str = Field(min_length=2, max_length=80)
    lat: float | None = Field(default=None, ge=-19, le=0)
    lon: float | None = Field(default=None, ge=-82, le=-68)
    area_m2: float = Field(gt=10, le=5000)
    pisos: int = Field(ge=1, le=5)
    sistema: str = "albanileria_confinada"
    presupuesto_soles: float | None = Field(default=None, ge=0, le=100_000_000)


async def _ejecutar(run_id: str, caso: Caso, tracer: Tracer) -> None:
    global _cupos
    if _cupos is None:
        _cupos = asyncio.Semaphore(MAX_CONCURRENTES)
    en_cola = _cupos.locked()
    if en_cola:
        COLA.append(run_id)
        _avisar_cola()
    try:
        async with _cupos:
            if en_cola:
                COLA.remove(run_id)
                _avisar_cola()
                tracer.emit(id="orqu-cola", agent="orquestador", kind="alerta", parent_id=None, status="ok",
                            title="Turno asignado: empieza el análisis", detail="Saliste de la cola.")
            RUNS[run_id]["informe"] = await orquestador.run(caso, tracer)
    except Exception as e:  # noqa: BLE001 — el error se informa al cliente por SSE
        log.exception("consulta %s falló", run_id)
        RUNS[run_id]["error"] = str(e)
        if not tracer.closed:
            tracer.emit(agent="orquestador", kind="alerta", parent_id=None, status="error",
                        title="La consulta se detuvo por un error", detail=str(e)[:300])
            tracer.close({"id": run_id, "message": f"Error: {e}"})
    finally:
        if run_id in COLA:
            COLA.remove(run_id)
        RUNS[run_id]["fin"] = time.time()


@router.post("/consulta")
async def crear_consulta(body: ConsultaIn, request: Request):
    if body.sistema != "albanileria_confinada":
        raise HTTPException(422, "Por ahora solo se analiza albañilería confinada.")
    if (body.lat is None or body.lon is None) and suelos.buscar_distrito(body.distrito) is None:
        raise HTTPException(422, "Distrito fuera de cobertura. Elige un distrito de la lista o ingresa la latitud y longitud del lote.")
    _limpiar_viejas()
    _limitar(_ip(request))
    run_id = uuid.uuid4().hex[:10]
    tracer = Tracer(run_id, asyncio.get_running_loop())
    caso = Caso(**body.model_dump())
    RUNS[run_id] = {"tracer": tracer, "informe": None, "error": None}
    RUNS[run_id]["task"] = asyncio.create_task(_ejecutar(run_id, caso, tracer))
    return {"id": run_id}


EJEMPLOS = ROOT / "mock" / "ejemplos"
EJEMPLOS_VALIDOS = ("san-isidro", "la-molina", "chosica")


def _ejemplo(run_id: str) -> str | None:
    """'ejemplo-chosica' -> 'chosica'. Trazas guardadas de consultas reales: se reproducen sin llamar a la IA."""
    slug = run_id.removeprefix("ejemplo-")
    return slug if run_id.startswith("ejemplo-") and slug in EJEMPLOS_VALIDOS else None


async def _reproducir(slug: str, delay: float):
    informe = json.loads((EJEMPLOS / f"{slug}.informe.json").read_text(encoding="utf-8"))
    for line in (EJEMPLOS / f"{slug}.trace.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            yield {"event": "trace", "data": line}
            await asyncio.sleep(delay)
    yield {"event": "end", "data": json.dumps({"id": f"ejemplo-{slug}", "semaforo": informe["semaforo"]})}


@router.get("/consulta/{run_id}/stream")
async def stream(run_id: str, delay: float = 0.15):
    if slug := _ejemplo(run_id):
        return EventSourceResponse(_reproducir(slug, min(max(delay, 0.0), 2.0)))
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "Consulta no encontrada")
    return EventSourceResponse(run["tracer"].stream())


@router.get("/consulta/{run_id}/informe")
async def informe(run_id: str):
    if slug := _ejemplo(run_id):
        return {**json.loads((EJEMPLOS / f"{slug}.informe.json").read_text(encoding="utf-8")), "ejemplo_guardado": True}
    run = RUNS.get(run_id)
    if run and run.get("informe"):
        return run["informe"]
    if run and run.get("error"):
        raise HTTPException(500, run["error"])
    if run:
        return JSONResponse({"status": "en_proceso"}, status_code=202)
    path = ROOT / "out" / f"informe-{run_id}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    raise HTTPException(404, "Consulta no encontrada")
