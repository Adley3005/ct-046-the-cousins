"""Ensayos de SENCICO cerca del lote: distancia, Tabla N° 3 de la E.030 2026 y uso en el agente de suelos."""
import httpx
import pytest

from app import sencico
from app.agents import suelos
from app.agents.common import Caso
from app.agents.reglas import CONF_SUELO_MAX
from app.agents.trace import Tracer
from app.kb import quote_in_chunk

LOTE = (-12.08, -76.95)  # La Molina: hay ensayos reales a 115 m


def _ensayo(id_, tipo, dlat_m, vs=None, t=None):
    """Ensayo sintético a dlat_m metros al norte del LOTE (1° de latitud ≈ 111 195 m)."""
    return {"id": id_, "tipo": tipo, "nombre": id_, "lat": LOTE[0] + dlat_m / 111_195, "lon": LOTE[1],
            "distrito": "Prueba", "vs30_m_s": vs, "periodo_s": t, "fuente": "prueba"}


# --- norma -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("perfil,minimo,cita", sencico.TABLA_3)
def test_citas_de_la_tabla_3_son_literales(perfil, minimo, cita):
    assert quote_in_chunk(cita, sencico.CHUNK_TABLA_3), f"{perfil}: la cita ya no aparece en {sencico.CHUNK_TABLA_3}"


def test_cita_del_periodo_es_literal():
    assert quote_in_chunk(sencico.CITA_PERIODO, sencico.CHUNK_PERIODO)


@pytest.mark.parametrize("vs,perfil", [
    (1200, "S0"), (800, "S0"), (799.9, "S1"), (550, "S1"), (549, "S2"), (350, "S2"),
    (349, "S3"), (200, "S3"), (199, "S4"), (90, "S4"),
])
def test_perfil_por_vs_usa_los_limites_de_2026(vs, perfil):
    """La E.030 2018 tenía otros límites: SENCICO rotula con esa versión, nosotros con la vigente."""
    assert sencico.perfil_por_vs(vs)[0] == perfil


# --- distancia y búsqueda ------------------------------------------------------------------------------------------
def test_distancia_un_grado_de_latitud():
    assert sencico.distancia_m(-12, -77, -11, -77) == pytest.approx(111_195, rel=0.001)


def test_cercanos_filtra_por_tipo_y_radio_y_ordena():
    ensayos = [_ensayo("lejos", "MASW", 1500, vs=400), _ensayo("b", "MASW", 600, vs=400),
               _ensayo("a", "MAM", 100, vs=400), _ensayo("t", "Microtremor", 50, t=0.3)]
    r = sencico.cercanos(*LOTE, sencico.TIPOS_VS, 1000, ensayos)
    assert [e["id"] for e in r] == ["a", "b"]
    assert r[0]["distancia_m"] == pytest.approx(100, abs=2)


def test_suelo_cercano_toma_el_mas_desfavorable():
    ensayos = [_ensayo("firme", "MASW", 100, vs=600), _ensayo("blando", "MASW", 700, vs=250)]
    r = sencico.suelo_cercano(*LOTE, ensayos)
    assert r["perfil"] == "S3" and r["ensayo"]["id"] == "blando"
    assert r["perfiles"] == ["S1", "S3"] and r["mas_cercano_m"] == pytest.approx(100, abs=2)


def test_sin_ensayos_de_vs_cerca_no_inventa_suelo():
    ensayos = [_ensayo("lejos", "MASW", 2000, vs=600), _ensayo("t", "Microtremor", 50, t=0.3),
               _ensayo("sin_dato", "MASW", 100, vs=None)]
    assert sencico.suelo_cercano(*LOTE, ensayos) is None
    assert sencico.periodo_cercano(*LOTE, ensayos)["id"] == "t"


def test_catalogo_local_es_valido():
    cat = sencico.catalogo()
    assert cat["url"].startswith("https://perfilessuelos.sencico.gob.pe") and cat["retrieved_at"]
    ensayos = cat["ensayos"]
    assert len(ensayos) > 1000
    assert all(-19 < e["lat"] < 0 and -82 < e["lon"] < -68 for e in ensayos)
    assert sum(1 for e in ensayos if e["tipo"] in sencico.TIPOS_VS and e["vs30_m_s"]) > 300


# --- agente de suelos ----------------------------------------------------------------------------------------------
@pytest.fixture
def sin_red(monkeypatch):
    """GEOCATMIN desde la caché versionada."""
    def falla(*a, **k):
        raise httpx.ConnectError("sin red en test")
    monkeypatch.setattr(suelos.httpx, "get", falla)


def _correr(lat=LOTE[0], lon=LOTE[1], pisos=2):
    t = Tracer("test-sencico")
    out = suelos.run(Caso("La Molina", 120, pisos, lat=lat, lon=lon), t, None)
    return out, t.nodes_of("suelos")


def test_suelos_usa_el_ensayo_cercano_con_cita_verificable(sin_red):
    out, nodos = _correr()
    assert out["suelo_fuente"] == "SENCICO" and out["suelo_probable"] == "S3"  # 4 ensayos reales a < 1 km, todos S3
    assert out["requiere_EMS"] is True  # suelo blando
    nodo = next(n for n in nodos if n["title"].startswith("Suelo probable"))
    assert "no en tu lote" in nodo["title"] and "Estudio de Mecánica de Suelos" in nodo["detail"]
    citas = [e for e in nodo["evidence"] if e.get("chunk_id")]
    assert citas and all(quote_in_chunk(e["quote"], e["chunk_id"]) for e in citas)
    assert all(n.get("confidence") is None or n["confidence"] <= CONF_SUELO_MAX for n in nodos)
    assert out["ensayos_cercanos"] and all({"lat", "lon", "tipo", "distancia_m"} <= set(e) for e in out["ensayos_cercanos"])


def test_suelos_con_centro_del_distrito_no_usa_ensayos(sin_red):
    out, nodos = _correr(lat=None, lon=None)
    assert out["suelo_fuente"] == "distrito" and out["ensayos_cercanos"] == []
    assert not any("Periodo del suelo" in n["title"] for n in nodos)


def test_suelos_sin_ensayos_cerca_usa_el_distrito_y_lo_dice(sin_red, monkeypatch):
    monkeypatch.setattr(sencico, "catalogo", lambda: {"ensayos": []})
    out, nodos = _correr()
    assert out["suelo_fuente"] == "distrito"
    nodo = next(n for n in nodos if n["title"].startswith("Suelo probable"))
    assert "no tiene ensayos de velocidad" in nodo["detail"]


def test_api_ensayos_cercanos():
    from fastapi.testclient import TestClient

    from app.main import app
    c = TestClient(app)
    r = c.get("/api/suelos/ensayos", params={"lat": LOTE[0], "lon": LOTE[1]}).json()
    assert r["perfil"] == "S3" and r["url"].startswith("https://perfilessuelos")
    assert any(e["tipo"] == "Microtremor" for e in r["ensayos"]) and all("distancia_m" in e for e in r["ensayos"])
    assert c.get("/api/suelos/ensayos", params={"lat": 40.4, "lon": -3.7}).status_code == 422  # fuera del Perú
