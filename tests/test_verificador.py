"""Pruebas deterministas (sin red ni LLM) del verificador, la KB y el presupuesto."""
import pytest

from app.agents import presupuesto
from app.agents.common import Caso
from app.agents.normativo import oraciones
from app.agents.orquestador import semaforo
from app.agents.trace import Tracer
from app.agents.verificador import recalcular_presupuesto, verificar_citas
from app.kb import get_chunk, quote_in_chunk, search

CITA_REAL = "El territorio nacional se divide en cuatro zonas"


def test_kb_busca_y_cita_literal():
    assert search("factor de zona", 3)[0]["chunk_id"] == "E030-art-11"
    assert quote_in_chunk(CITA_REAL, "E030-art-10")
    assert quote_in_chunk("el  TERRITORIO nacional\nse divide en cuatro zonas", "E030-art-10")


def test_adversarial_cita_falsa_es_rechazada():
    """Se fuerza una cita inventada en un nodo: el verificador debe rechazarla como crítica."""
    t = Tracer("test-adversarial")
    falso = t.emit(agent="normativo", kind="evidencia", parent_id=None, title="Lima está en zona 3",
                   evidence=[{"source": "RNE E.030", "locator": "Art. 10", "chunk_id": "E030-art-10",
                              "quote": "El territorio nacional se divide en tres zonas"}])
    real = t.emit(agent="normativo", kind="evidencia", parent_id=None, title="Cuatro zonas",
                  evidence=[{"source": "RNE E.030", "locator": "Art. 10", "chunk_id": "E030-art-10", "quote": CITA_REAL}])
    hallazgos, ok, total = verificar_citas(t, t.nodes_of("normativo"))
    assert (ok, total) == (1, 2)
    assert [h["nodo_id"] for h in hallazgos if h["severidad"] == "critico"] == [falso]
    assert t.nodes[falso]["evidence"][0]["verified"] is False
    assert t.nodes[real]["evidence"][0]["verified"] is True


def test_cita_a_chunk_inexistente_es_rechazada():
    t = Tracer("test-adversarial-2")
    t.emit(agent="normativo", kind="evidencia", parent_id=None, title="x",
           evidence=[{"source": "RNE E.030", "locator": "Art. 999", "chunk_id": "E030-art-999", "quote": CITA_REAL}])
    hallazgos, ok, _ = verificar_citas(t, t.nodes_of("normativo"))
    assert ok == 0 and hallazgos[0]["severidad"] == "critico"


def test_oraciones_son_literales():
    chunk = get_chunk("E050-art-6-p1")
    frases = oraciones(chunk["texto"])
    assert frases and all(len(f) <= 200 and quote_in_chunk(f, chunk["chunk_id"]) for f in frases)


@pytest.mark.parametrize("suelo,riesgo,ems", [("S1", "bajo", False), ("S2", "bajo", True), ("S3", "alto", True)])
def test_aritmetica_del_presupuesto_cuadra(suelo, riesgo, ems):
    caso = Caso("La Molina", 120, 3)
    f, _ = presupuesto.factor_iupc()
    calc = presupuesto.calcular(caso, suelo, riesgo, ems, presupuesto.cargar_ratios(), f)
    calc["nodo_raiz"] = "pres-01"
    assert recalcular_presupuesto(caso, calc) == []
    esc = calc["escenarios"]
    assert esc[0]["min_soles"] <= esc[1]["min_soles"] and esc[0]["max_soles"] <= esc[1]["max_soles"]


def test_presupuesto_alterado_es_detectado():
    caso = Caso("La Molina", 120, 3)
    f, _ = presupuesto.factor_iupc()
    calc = presupuesto.calcular(caso, "S2", "bajo", True, presupuesto.cargar_ratios(), f)
    calc["nodo_raiz"] = "pres-01"
    calc["escenarios"][1]["max_soles"] += 50_000
    hallazgos = recalcular_presupuesto(caso, calc)
    assert len(hallazgos) == 1 and hallazgos[0]["severidad"] == "critico"


def test_semaforo_reglas():
    ok = {"aprobado": True}
    assert semaforo({"riesgo": "bajo", "requiere_EMS": False, "suelo_probable": "S1"}, ok)[0] == "verde"
    assert semaforo({"riesgo": "bajo", "requiere_EMS": True, "suelo_probable": "S2"}, ok)[0] == "amarillo"
    assert semaforo({"riesgo": "alto", "requiere_EMS": True}, ok)[0] == "rojo"
    # un hallazgo crítico impide el verde
    assert semaforo({"riesgo": "bajo", "requiere_EMS": False, "suelo_probable": "S1"}, {"aprobado": False})[0] == "amarillo"


@pytest.mark.parametrize("source,locator", [("RNE E.070", "Art. 10"), ("RNE E.030", "Art. 25")])
def test_cita_real_atribuida_a_otra_norma_o_articulo_es_rechazada(source, locator):
    t = Tracer("test-adversarial-3")
    t.emit(agent="normativo", kind="evidencia", parent_id=None, title="x",
           evidence=[{"source": source, "locator": locator, "chunk_id": "E030-art-10", "quote": CITA_REAL}])
    hallazgos, ok, _ = verificar_citas(t, t.nodes_of("normativo"))
    assert ok == 0 and hallazgos[0]["severidad"] == "critico"


def test_citas_fijas_siguen_siendo_literales():
    """Si una nueva ingesta de la KB cambia el texto, estas citas deterministas deben fallar aquí, no en la demo."""
    from app.agents import normativo
    from app.agents.common import Caso
    chunk, quote = normativo._zona(Caso("La Molina", 120, 2))
    assert chunk and quote_in_chunk(quote, chunk["chunk_id"])
    assert quote_in_chunk(normativo.RM217_QUOTE, "RM2172026VIVIENDA-art-1")
