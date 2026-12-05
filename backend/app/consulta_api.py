"""Consultas del Apartado 1.

  POST /consulta                 body: {distrito, lat?, lon?, area_m2, pisos, sistema, presupuesto_soles?} -> {"id"}
  GET  /consulta/{id}/stream     SSE: eventos `trace` (TraceEvent), `end` ({id, semaforo}), `error` ({message})
  GET  /consulta/{id}/informe    JSON final (202 mientras corre)
"""
import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from app.agents import orquestador, suelos
from app.agents.common import ROOT, Caso
from app.agents.trace import Tracer

router = APIRouter()
log = logging.getLogger("consulta")
RUNS: dict[str, dict] = {}


class ConsultaIn(BaseModel):
    distrito: str = Field(min_length=2, max_length=80)
    lat: float | None = Field(default=None, ge=-19, le=0)
    lon: float | None = Field(default=None, ge=-82, le=-68)
    area_m2: float = Field(gt=10, le=5000)
    pisos: int = Field(ge=1, le=5)
    sistema: str = "albanileria_confinada"
    presupuesto_soles: float | None = Field(default=None, ge=0, le=100_000_000)


async def _ejecutar(run_id: str, caso: Caso, tracer: Tracer) -> None:
    try:
        RUNS[run_id]["informe"] = await orquestador.run(caso, tracer)
    except Exception as e:  # noqa: BLE001 — el error se informa al cliente por SSE
        log.exception("consulta %s falló", run_id)
        RUNS[run_id]["error"] = str(e)
        tracer.emit(agent="orquestador", kind="alerta", parent_id=None, status="error",
                    title="La consulta se detuvo por un error", detail=str(e)[:300])
        tracer.close({"id": run_id, "message": f"Error: {e}"})


@router.post("/consulta")
async def crear_consulta(body: ConsultaIn):
    if body.sistema != "albanileria_confinada":
        raise HTTPException(422, "Por ahora solo se analiza albañilería confinada.")
    if (body.lat is None or body.lon is None) and suelos.buscar_distrito(body.distrito) is None:
        raise HTTPException(422, "Distrito fuera de cobertura. Elige un distrito de la lista o ingresa la latitud y longitud del lote.")
    run_id = uuid.uuid4().hex[:10]
    tracer = Tracer(run_id, asyncio.get_running_loop())
    caso = Caso(**body.model_dump())
    RUNS[run_id] = {"tracer": tracer, "informe": None, "error": None}
    RUNS[run_id]["task"] = asyncio.create_task(_ejecutar(run_id, caso, tracer))
    return {"id": run_id}


@router.get("/consulta/{run_id}/stream")
async def stream(run_id: str):
    run = RUNS.get(run_id)
    if not run:
        raise HTTPException(404, "Consulta no encontrada")
    return EventSourceResponse(run["tracer"].stream())


@router.get("/consulta/{run_id}/informe")
async def informe(run_id: str):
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
