"""Capas del mapa, comparación de escenarios y guía de trámites (app/apoyo_api.py). Sin red: caché versionada."""
import json
from urllib.parse import urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app import apoyo_api
from app.agents import suelos
from app.kb import quote_in_chunk
from app.main import app

c = TestClient(app)
DOMINIOS_OFICIALES = ("gob.pe", "cip.org.pe")  # gob.pe y sus subdominios; CIP (colegio profesional, declarado en la guía)


@pytest.fixture
def sin_red(monkeypatch):
    def falla(*a, **k):
        raise httpx.ConnectError("sin red en test")
    monkeypatch.setattr(suelos.httpx, "get", falla)  # mismo módulo httpx: también corta apoyo_api


def _escenario(**kw):
    return {"distrito": "La Molina", "lat": -12.08, "lon": -76.95, "area_m2": 120, "pisos": 2, "presupuesto_soles": 180000, **kw}


# --- capas ----------------------------------------------------------------------------------------------------
def test_capas_salen_de_la_cache_sin_red(sin_red):
    r = c.get("/api/capas").json()
    ids = {x["id"]: x for x in r["capas"]}
    assert set(ids) == {"susceptibilidad", "peligros", "suelo_medido", "periodo"}
    assert len(ids["susceptibilidad"]["leyenda"]) == 5 and ids["susceptibilidad"]["leyenda"][0]["imagen"].startswith("data:image/png")
    assert all(x["url"].startswith("https://") and x["fuente"] for x in r["capas"])
    for capa in ("susceptibilidad", "peligros"):
        img = c.get(f"/api/capas/{capa}.png")
        assert img.status_code == 200 and img.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert c.get("/api/capas/otra.png").status_code == 404


def test_imagen_de_capa_encaja_con_la_caja():
    """El mapa SVG estira la imagen a la caja: su proporción debe ser la de la caja en grados."""
    w, s, e, n = apoyo_api.BBOX
    assert apoyo_api.ANCHO_PX / apoyo_api.ALTO_PX == pytest.approx((e - w) / (n - s), rel=0.002)


def test_capa_sencico_clasifica_con_la_e030_2026():
    ensayos = c.get("/api/capas/sencico.json").json()["ensayos"]
    con_vs = [e for e in ensayos if "vs30_m_s" in e]
    assert len(con_vs) > 300 and len(ensayos) > 1000
    assert all(e["perfil"] == ("S3" if 200 <= e["vs30_m_s"] < 350 else e["perfil"]) for e in con_vs)
    assert {e["perfil"] for e in con_vs if e["vs30_m_s"] >= 800} <= {"S0"}


# --- comparar -------------------------------------------------------------------------------------------------
def test_comparar_mismo_lote_2_vs_3_pisos(sin_red):
    r = c.post("/api/comparar", json={"escenarios": [_escenario(), _escenario(pisos=3)]})
    assert r.status_code == 200
    a, b = r.json()["escenarios"]
    assert a["suelo"] == b["suelo"] and a["suelo"]["perfil"] == "S3" and a["suelo"]["fuente"] == "SENCICO"
    assert a["ems"]["requerido"] and b["ems"]["requerido"]  # suelo blando: EMS en ambos
    prev = lambda x: next(e for e in x["presupuesto"]["escenarios"] if e["nombre"] == "Preventivo recomendado")
    assert prev(b)["min_soles"] > prev(a)["min_soles"]  # un piso más cuesta más
    assert prev(b)["comparacion"]["estado"] == "debajo"
    assert a["semaforo"] in ("verde", "amarillo", "rojo") and "IA" in r.json()["aviso"]


def test_comparar_lotes_distintos_y_centro_de_distrito(sin_red):
    r = c.post("/api/comparar", json={"escenarios": [
        _escenario(distrito="San Isidro", lat=None, lon=None), _escenario(distrito="Lurigancho (Chosica)", lat=-11.94, lon=-76.69, pisos=3)]})
    a, b = r.json()["escenarios"]
    assert not a["punto_exacto"] and a["suelo"]["fuente"] == "distrito"
    assert b["terreno"]["riesgo"] in ("alto", "muy alto") and b["semaforo"] == "rojo"


def test_comparar_pide_exactamente_dos_escenarios():
    assert c.post("/api/comparar", json={"escenarios": [_escenario()]}).status_code == 422


# --- guía -----------------------------------------------------------------------------------------------------
def _enlaces(guia: dict) -> list[str]:
    urls = [e["url"] for p in guia["pasos"] + guia["apoyos"] for e in p["enlaces"]]
    urls += [p["fuente"]["url"] for p in guia["pasos"] + guia["apoyos"] if p.get("fuente")]
    return urls + [r["url"] for r in guia["referencias"]]


def test_guia_solo_enlaza_fuentes_oficiales():
    g = c.get("/api/guia").json()
    for url in _enlaces(g):
        host = urlparse(url).hostname or ""
        assert url.startswith("https://") and any(host == d or host.endswith("." + d) for d in DOMINIOS_OFICIALES), url


def test_guia_cada_paso_tiene_donde_y_por_que():
    g = json.loads(apoyo_api.GUIA.read_text(encoding="utf-8"))
    for p in g["pasos"]:
        assert p["que_es"] and p["por_que"] and p["entidad"] and p["etapa"] in ("antes", "durante", "despues")
        assert p["enlaces"] or p.get("busqueda_municipal") or p.get("cita_kb"), p["id"]


def test_guia_cita_de_la_e050_es_literal():
    g = json.loads(apoyo_api.GUIA.read_text(encoding="utf-8"))
    citas = [p["cita_kb"] for p in g["pasos"] if p.get("cita_kb")]
    assert citas and all(quote_in_chunk(x["quote"], x["chunk_id"]) for x in citas)
    ems = next(p for p in c.get("/api/guia").json()["pasos"] if p["id"] == "ems")
    assert ems["fuente"]["verified"] and ems["fuente"]["chunk_id"] == "E050-art-6-p1"


@pytest.mark.parametrize("area,pisos,modalidad", [(60, 2, "A"), (120, 3, "B"), (75, 2, "A o B")])
def test_guia_modalidad_segun_area_techada(area, pisos, modalidad):
    g = c.get("/api/guia", params={"distrito": "Ate", "area_m2": area, "pisos": pisos, "requiere_ems": True}).json()
    assert g["caso"]["modalidad"]["modalidad"] == modalidad
    licencia = next(p for p in g["pasos"] if p["id"] == "licencia")
    assert "Confírmalo en tu municipalidad" in licencia["para_ti"]
    assert any(e["tipo"] == "busqueda" and "Ate" in e["texto"] for e in licencia["enlaces"])
