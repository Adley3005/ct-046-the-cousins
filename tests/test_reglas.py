"""Reglas duras y plantillas: EMS, confianza del suelo, redacción segura y coherencia del informe."""
import httpx
import pytest

from app.agents import suelos, verificador
from app.agents.common import Caso
from app.agents.reglas import CONF_SUELO_MAX, FRASE_SEGURA, coherencia, requiere_ems, texto_suelos
from app.agents.trace import Tracer

RIESGOS = ["bajo", "medio", "alto", "muy alto"]


@pytest.mark.parametrize("pisos", [3, 4, 5])
@pytest.mark.parametrize("riesgo", RIESGOS)
def test_tres_pisos_o_mas_nunca_dice_opcional(riesgo, pisos):
    ems = requiere_ems(riesgo, pisos)
    titulo, detalle = texto_suelos(riesgo, pisos, ems, "Baja", 1)
    assert ems
    assert "opcional" not in (titulo + detalle).lower()
    assert "Estudio de suelos (EMS) RECOMENDADO" in titulo


@pytest.mark.parametrize("riesgo", ["medio", "alto", "muy alto"])
def test_riesgo_medio_o_mas_recomienda_ems(riesgo):
    assert requiere_ems(riesgo, 1)
    assert "RECOMENDADO" in texto_suelos(riesgo, 1, True, "Media", 0)[0]


@pytest.fixture
def sin_red(monkeypatch):
    """Fuerza a suelos a usar la caché de GEOCATMIN (sin red)."""
    def falla(*a, **k):
        raise httpx.ConnectError("sin red en test")
    monkeypatch.setattr(suelos.httpx, "get", falla)


def test_suelos_la_molina_3_pisos_desde_cache(sin_red):
    t = Tracer("test-suelos-molina")
    out = suelos.run(Caso("La Molina", 120, 3, lat=-12.08, lon=-76.95), t, None)
    nodos = t.nodes_of("suelos")
    textos = " ".join(f"{n['title']} {n.get('detail', '')}" for n in nodos).lower()
    assert out["requiere_EMS"] is True
    assert "opcional" not in textos
    assert any("Estudio de suelos (EMS) RECOMENDADO" in n["title"] for n in nodos)
    assert all(n.get("confidence") is None or n["confidence"] <= CONF_SUELO_MAX for n in nodos)
    assert out["suelo_confianza"] <= CONF_SUELO_MAX


def test_sobreafirmacion_usa_plantilla_fija(monkeypatch):
    t = Tracer("test-sobre")
    n = t.emit(agent="normativo", kind="evidencia", parent_id=None, model="medio", title="Tu casa es segura",
               detail="Con esto tu casa es segura y cumple la norma.")
    monkeypatch.setattr(verificador, "complete", lambda *a, **k: (_ for _ in ()).throw(verificador.LLMError("sin LLM")))
    sobre, _ = verificador.sobreafirmaciones(t, [t.nodes[n]], verificador.Uso())
    assert sobre and all("reescritura" not in s for s in sobre)
    t2 = Tracer("test-sobre-2")
    suelos_r = {"riesgo": "bajo", "suelo_probable": "S2", "requiere_EMS": True, "peligros": [], "nodo_raiz": None}
    t2.emit(agent="suelos", kind="razonamiento", parent_id=None, title="Riesgo del terreno: BAJO · EMS opcional", detail="x")
    hall = verificador.corregir_contradicciones(t2, Caso("La Molina", 120, 3), suelos_r)
    assert hall and "opcional" not in t2.nodes_of("suelos")[0]["title"].lower()
    assert FRASE_SEGURA in t2.nodes_of("suelos")[0]["detail"]


def _informe(semaforo, riesgo, pisos, ems, aprobado=True, conf=0.3):
    return {"input": {"pisos": pisos}, "semaforo": semaforo, "verificacion": {"aprobado": aprobado},
            "suelos": {"riesgo": riesgo, "requiere_EMS": ems, "suelo_probable": "S2", "suelo_confianza": conf}}


def test_coherencia_detecta_contradicciones():
    assert coherencia(_informe("amarillo", "bajo", 3, True), ["Riesgo BAJO · EMS RECOMENDADO"]) == []
    assert coherencia(_informe("amarillo", "bajo", 3, True), ["Riesgo BAJO · EMS opcional"])
    assert coherencia(_informe("verde", "bajo", 3, True), [])                  # verde con EMS recomendado
    assert coherencia(_informe("amarillo", "bajo", 3, False), [])              # EMS no recomendado con 3 pisos
    assert coherencia(_informe("amarillo", "alto", 2, True), [])               # riesgo alto sin rojo
    assert coherencia(_informe("amarillo", "bajo", 3, True, conf=0.6), [])     # confianza > 0,35
    assert coherencia(_informe("verde", "bajo", 2, False), []) == []
