"""Casos de prueba completos contra la API real (Groq + GEOCATMIN). Ejecutar: pytest -m integracion

Cada caso debe terminar sin nodos en error, con el semáforo esperado, todas las citas verificadas y en < 90 s.
Entre casos se espera para respetar el límite de tokens por minuto de Groq.
"""
import json
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

CASOS = sorted((Path(__file__).parent / "casos").glob("*.json"))
RESULTADOS = Path(__file__).resolve().parents[1] / "out" / "resultados_casos.json"


def _sse_events(text: str) -> list[tuple[str, dict]]:
    events, kind = [], None
    for line in text.splitlines():
        if line.startswith("event:"):
            kind = line.split(":", 1)[1].strip()
        elif line.startswith("data:") and kind:
            events.append((kind, json.loads(line.split(":", 1)[1])))
    return events


VENTANA_GROQ_S = 40  # límite de tokens por minuto de Groq
_casos_corridos = {"n": 0}


@pytest.fixture
def ventana_groq():
    """Espera ANTES de cada caso (salvo el primero), aunque el anterior haya fallado: si la espera va al final
    del test, un caso fallido la salta y el siguiente arranca sin cuota y falla en cascada."""
    if _casos_corridos["n"]:
        time.sleep(VENTANA_GROQ_S)
    _casos_corridos["n"] += 1


@pytest.mark.integracion
@pytest.mark.parametrize("path", CASOS, ids=[p.stem for p in CASOS])
def test_caso_completo(path, ventana_groq):
    caso = json.loads(path.read_text(encoding="utf-8"))
    with TestClient(app) as client:
        t0 = time.perf_counter()
        run_id = client.post("/consulta", json=caso["consulta"]).json()["id"]
        with client.stream("GET", f"/consulta/{run_id}/stream") as r:
            body = "".join(r.iter_text())
        segundos = time.perf_counter() - t0
        events = _sse_events(body)
        informe = client.get(f"/consulta/{run_id}/informe").json()

    nodos = {e["id"]: e for k, e in events if k == "trace"}
    errores = [n["title"] for n in nodos.values() if n["status"] == "error"]
    resultado = {"caso": caso["nombre"], "id": run_id, "semaforo": informe["semaforo"], "riesgo": informe["suelos"].get("riesgo"),
                 "segundos": round(segundos, 1), "costo_usd": informe["metrics"]["cost_usd"],
                 "citas": f"{informe['verificacion']['citas_ok']}/{informe['verificacion']['citas_total']}",
                 "nodos": len(nodos), "errores": errores, "conflictos": informe["conflictos_detectados"]}
    previos = json.loads(RESULTADOS.read_text(encoding="utf-8")) if RESULTADOS.exists() else {}
    previos[path.stem] = resultado
    RESULTADOS.write_text(json.dumps(previos, ensure_ascii=False, indent=2), encoding="utf-8")

    assert events[-1][0] == "end", body[-500:]
    assert not errores, errores
    assert informe["semaforo"] == caso["esperado"]["semaforo"]
    assert informe["suelos"]["riesgo"] == caso["esperado"]["riesgo"]
    assert informe["verificacion"]["citas_total"] > 0
    assert informe["verificacion"]["citas_ok"] == informe["verificacion"]["citas_total"]
    assert any(n["kind"] == "veredicto" and n.get("human_decision_needed") for n in nodos.values())
    assert "ingeniero civil colegiado (CIP)" in informe["aviso"]
    textos_suelos = " ".join(f"{n['title']} {n.get('detail', '')}" for n in nodos.values() if n["agent"] == "suelos").lower()
    if caso["consulta"]["pisos"] >= 3:
        assert "opcional" not in textos_suelos
        assert informe["suelos"]["requiere_EMS"] is True
    assert all(n.get("confidence", 0) <= 0.35 for n in nodos.values() if n["agent"] == "suelos")
    assert informe["suelos"]["suelo_confianza"] <= 0.35
    assert not any("Corrección:" in (n.get("detail") or "") for n in nodos.values())
    assert any(n["title"].startswith("Chequeo de coherencia") and n["status"] == "ok" for n in nodos.values())
    assert segundos < 90
