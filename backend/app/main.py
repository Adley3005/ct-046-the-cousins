"""API del Consultor Preventivo. Contrato único: TraceEvent (schemas/trace-event.schema.json)."""
import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sse_starlette.sse import EventSourceResponse

from app import apoyo_api, consulta_api, kb_api, news_api

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / "backend" / ".env")

@asynccontextmanager
async def lifespan(_app: FastAPI):
    tarea = asyncio.create_task(news_api.refresco_periodico())  # no hace nada si NEWS_REFRESH_MIN=0
    yield
    tarea.cancel()


app = FastAPI(title="Consultor Preventivo de Autoconstrucción", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://127.0.0.1:5190,http://localhost:5190").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


core = APIRouter()


@core.get("/health")
def health():
    return {"ok": True}


@core.get("/trace/demo")
async def trace_demo(delay: float = 0.8):
    """Reproduce mock/trace-demo.jsonl como SSE (plan B sin agentes)."""
    lines = (ROOT / "mock" / "trace-demo.jsonl").read_text(encoding="utf-8").splitlines()

    async def gen():
        for line in lines:
            if line.strip():
                yield {"event": "trace", "data": line}
                await asyncio.sleep(delay)
        yield {"event": "end", "data": json.dumps({"ok": True})}

    return EventSourceResponse(gen())


# Mismas rutas en la raíz (local con el proxy de Vite) y bajo /api (frontend compilado servido por FastAPI).
for prefix in ("", "/api"):
    for r in (core, kb_api.router, news_api.router, consulta_api.router, apoyo_api.router):
        app.include_router(r, prefix=prefix)

DIST = ROOT / "frontend" / "dist"
if DIST.exists():  # en despliegue: un solo servicio sirve la web y la API
    app.mount("/", StaticFiles(directory=DIST, html=True), name="frontend")
