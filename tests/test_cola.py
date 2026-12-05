"""Cola (concurrencia máx. 2), límite por IP y limpieza de consultas viejas. Sin red ni LLM."""
import asyncio
import time

import httpx
import pytest

from app import consulta_api
from app.main import app

BODY = {"distrito": "La Molina", "lat": -12.08, "lon": -76.95, "area_m2": 120, "pisos": 2}


@pytest.fixture(autouse=True)
def limpio(monkeypatch):
    consulta_api.RUNS.clear(); consulta_api.COLA.clear(); consulta_api._por_ip.clear()
    monkeypatch.setattr(consulta_api, "_cupos", None)

    async def falso_run(caso, tracer):
        await asyncio.sleep(0.3)
        tracer.close({"id": tracer.run_id, "semaforo": "amarillo"})
        return {"semaforo": "amarillo"}
    monkeypatch.setattr(consulta_api.orquestador, "run", falso_run)


async def test_tercera_consulta_espera_en_cola_con_posicion():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        ids = [(await c.post("/consulta", json=BODY)).json()["id"] for _ in range(3)]
        await asyncio.sleep(0.05)
        cola = consulta_api.RUNS[ids[2]]["tracer"].nodes.get("orqu-cola")
        assert cola and cola["title"] == "En cola, posición 1"
        await asyncio.sleep(1.0)
        assert all(consulta_api.RUNS[i]["informe"] for i in ids)
        assert consulta_api.RUNS[ids[2]]["tracer"].nodes["orqu-cola"]["status"] == "ok"


async def test_limite_por_ip_devuelve_429_con_mensaje():
    h = {"x-forwarded-for": "200.1.2.3"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        codes = [(await c.post("/api/consulta", json=BODY, headers=h)).status_code for _ in range(consulta_api.LIMITE_POR_HORA + 1)]
        r = await c.post("/consulta", json=BODY, headers=h)
    assert codes[:-1] == [200] * consulta_api.LIMITE_POR_HORA and codes[-1] == 429
    assert "límite" in r.json()["detail"]


def test_consultas_terminadas_se_borran_tras_ttl():
    consulta_api.RUNS["vieja"] = {"fin": time.time() - consulta_api.TTL_S - 1}
    consulta_api.RUNS["nueva"] = {"fin": time.time()}
    consulta_api._limpiar_viejas()
    assert "vieja" not in consulta_api.RUNS and "nueva" in consulta_api.RUNS


@pytest.mark.parametrize("slug,semaforo", [("san-isidro", "verde"), ("la-molina", "amarillo"), ("chosica", "rojo")])
async def test_ejemplo_guardado_se_reproduce_sin_ia(slug, semaforo, monkeypatch):
    monkeypatch.setattr(consulta_api.orquestador, "run", lambda *a, **k: pytest.fail("no debe correr agentes"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        inf = (await c.get(f"/api/consulta/ejemplo-{slug}/informe")).json()
        sse = (await c.get(f"/api/consulta/ejemplo-{slug}/stream?delay=0")).text
    assert inf["semaforo"] == semaforo and inf["ejemplo_guardado"] is True
    assert "event: end" in sse and f'"semaforo": "{semaforo}"' in sse and "veredicto" in sse


async def test_ejemplo_inexistente_da_404():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        assert (await c.get("/consulta/ejemplo-..%2Fsecreto/informe")).status_code == 404
