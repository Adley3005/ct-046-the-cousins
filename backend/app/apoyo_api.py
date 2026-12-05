"""Herramientas de apoyo a la decisión, todas sin IA: capas del mapa, comparación de escenarios y guía de trámites.

  GET  /capas                   -> {"bbox": [oeste, sur, este, norte], "capas": [{id, nombre, descripcion, tipo, fuente,
                                    url, retrieved_at, leyenda: [{etiqueta, imagen?|color?}]}]}
  GET  /capas/{id}.png          -> imagen transparente (EPSG:4326) de la capa sobre toda la provincia de Lima
  GET  /capas/sencico.json      -> ensayos de SENCICO en Lima, con el perfil de la E.030 2026 para Vs30
  POST /comparar                body {"escenarios": [ConsultaIn, ConsultaIn]} -> evaluación determinista de cada uno
  GET  /guia?distrito=&area_m2=&pisos=&requiere_ems=  -> pasos con enlaces oficiales, adaptados al caso si hay datos
"""
import asyncio
import json
import os
import time
import uuid
from collections import defaultdict, deque
from datetime import datetime, timezone
from urllib.parse import quote, urlencode

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app import sencico
from app.agents import orquestador, presupuesto, suelos
from app.agents.common import KB, Caso
from app.agents.reglas import texto_suelos
from app.agents.trace import Tracer
from app.consulta_api import ConsultaIn, _ip
from app.kb import get_chunk, quote_in_chunk

router = APIRouter()

# --- Capas del mapa ---------------------------------------------------------------------------------------------
# Provincia de Lima con margen (límites del MINAM: -77.199..-76.621, -12.520..-11.572). La imagen se pide en
# EPSG:4326: es lineal en lon/lat, así que encaja exacta en el mapa SVG y, a esta escala, casi exacta en Google Maps.
BBOX = (-77.22, -12.54, -76.60, -11.55)
ALTO_PX = 1800
ANCHO_PX = round(ALTO_PX * (BBOX[2] - BBOX[0]) / (BBOX[3] - BBOX[1]))
CACHE_CAPAS = suelos.CACHE / "capas"
REFRESCO_S = 30 * 24 * 3600  # los mapas regionales cambian poco: se piden de nuevo cada 30 días
CAPAS = {
    "susceptibilidad": {
        "servicio": "SERV_SUSCEPTIBLE_MOV_MASA_REGIONAL", "capa": 1,
        "nombre": "Susceptibilidad a movimientos en masa",
        "descripcion": "Qué tan propenso es el terreno a deslizamientos, caídas de rocas o huaicos (mapa regional).",
    },
    "peligros": {
        "servicio": "SERV_PELIGROS_GEOLOGICOS", "capa": 7,
        "nombre": "Peligros geológicos registrados",
        "descripcion": "Zonas donde INGEMMET cartografió peligros (flujos, caídas, erosión, inundación) por fotointerpretación.",
    },
}
FUENTE_INGEMMET = "INGEMMET — GEOCATMIN"


def _url_capa(c: dict) -> str:
    return f"{suelos.BASE}/{c['servicio']}/MapServer"


def _leyenda(c: dict) -> tuple[list[dict], str | None]:
    try:
        data, retrieved, _ = suelos._cached_get(c["servicio"], "legend", {"f": "json"})
    except (httpx.HTTPError, ValueError):
        return [], None
    capa = next((l for l in data.get("layers", []) if l["layerId"] == c["capa"]), None)
    return ([{"etiqueta": e["label"], "imagen": f"data:{e.get('contentType', 'image/png')};base64,{e['imageData']}"}
             for e in (capa or {}).get("legend", [])], retrieved)


def _imagen_capa(capa_id: str) -> tuple[bytes, str]:
    """PNG de la capa con caché en disco. Si GEOCATMIN no responde, la última copia guardada."""
    c = CAPAS[capa_id]
    png, meta = CACHE_CAPAS / f"{capa_id}.png", CACHE_CAPAS / f"{capa_id}.json"
    fresco = png.exists() and time.time() - png.stat().st_mtime < REFRESCO_S
    if not fresco:
        params = {"bbox": ",".join(map(str, BBOX)), "bboxSR": 4326, "imageSR": 4326, "size": f"{ANCHO_PX},{ALTO_PX}",
                  "format": "png32", "transparent": "true", "layers": f"show:{c['capa']}", "f": "image"}
        url = f"{_url_capa(c)}/export?{urlencode(params)}"
        try:
            r = httpx.get(url, timeout=40, verify=suelos.SSL_CTX)
            r.raise_for_status()
            if not r.headers.get("content-type", "").startswith("image/"):
                raise httpx.HTTPError("GEOCATMIN no devolvió una imagen")
            CACHE_CAPAS.mkdir(parents=True, exist_ok=True)
            png.write_bytes(r.content)
            meta.write_text(json.dumps({"url": url, "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}),
                            encoding="utf-8")
        except httpx.HTTPError:
            if not png.exists():
                raise HTTPException(503, "INGEMMET no respondió y no hay copia guardada de esta capa.")
    retrieved = json.loads(meta.read_text(encoding="utf-8"))["retrieved_at"] if meta.exists() else ""
    return png.read_bytes(), retrieved


@router.get("/capas")
def capas():
    out = []
    for capa_id, c in CAPAS.items():
        leyenda, retrieved = _leyenda(c)
        meta = CACHE_CAPAS / f"{capa_id}.json"
        if meta.exists():
            retrieved = json.loads(meta.read_text(encoding="utf-8"))["retrieved_at"]
        out.append({"id": capa_id, "tipo": "imagen", "nombre": c["nombre"], "descripcion": c["descripcion"],
                    "fuente": FUENTE_INGEMMET, "url": _url_capa(c), "retrieved_at": retrieved, "leyenda": leyenda,
                    "imagen": f"capas/{capa_id}.png"})
    cat = sencico.catalogo()
    out.append({"id": "suelo_medido", "tipo": "puntos", "nombre": "Suelo medido (ensayos de velocidad)",
                "descripcion": "Ensayos MASW y MAM de SENCICO, coloreados por perfil de suelo según la Tabla N° 3 de la E.030 2026.",
                "fuente": cat.get("fuente"), "url": cat.get("url"), "retrieved_at": cat.get("retrieved_at"),
                "leyenda": [{"etiqueta": f"{p} · Vs30 {cita.split(' ', 1)[1]}", "perfil": p} for p, _, cita in sencico.TABLA_3]})
    out.append({"id": "periodo", "tipo": "puntos", "nombre": "Periodo del suelo (microtremor)",
                "descripcion": "Con qué periodo vibra el suelo, medido por SENCICO. Valores mayores suelen indicar suelos más blandos o profundos.",
                "fuente": cat.get("fuente"), "url": cat.get("url"), "retrieved_at": cat.get("retrieved_at"),
                "leyenda": [{"etiqueta": e, "rango": r} for e, r in
                            (("< 0,2 s", [0, 0.2]), ("0,2 – 0,4 s", [0.2, 0.4]), ("0,4 – 0,6 s", [0.4, 0.6]), ("≥ 0,6 s", [0.6, 99]))]})
    return {"bbox": BBOX, "capas": out}


@router.get("/capas/sencico.json")
def capa_sencico():
    """Ensayos dentro de la caja de Lima. Vs30 → perfil con la tabla vigente (SENCICO rotula con la E.030 2018)."""
    w, s, e, n = BBOX
    ensayos = []
    for x in sencico.catalogo()["ensayos"]:
        if not (w <= x["lon"] <= e and s <= x["lat"] <= n):
            continue
        if x.get("vs30_m_s"):
            ensayos.append({"tipo": x["tipo"], "lat": x["lat"], "lon": x["lon"], "vs30_m_s": x["vs30_m_s"],
                            "perfil": sencico.perfil_por_vs(x["vs30_m_s"])[0], "distrito": x.get("distrito"), "fuente": x.get("fuente")})
        elif x.get("periodo_s"):
            ensayos.append({"tipo": x["tipo"], "lat": x["lat"], "lon": x["lon"], "periodo_s": x["periodo_s"],
                            "distrito": x.get("distrito"), "fuente": x.get("fuente")})
    return {"ensayos": ensayos}


@router.get("/capas/{capa_id}.png")
def capa_png(capa_id: str):
    if capa_id not in CAPAS:
        raise HTTPException(404, "Capa desconocida")
    data, _ = _imagen_capa(capa_id)
    return Response(data, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})


# --- Comparar escenarios ----------------------------------------------------------------------------------------
LIMITE_COMPARAR_HORA = int(os.getenv("LIMITE_COMPARAR_HORA", "30"))
_comparaciones: dict[str, deque] = defaultdict(deque)


class CompararIn(BaseModel):
    escenarios: list[ConsultaIn] = Field(min_length=2, max_length=2)


def evaluar(c: ConsultaIn) -> dict:
    """Lo mismo que calcula la consulta completa para el terreno y el costo, pero sin IA ni normas citadas:
    agente de suelos (INGEMMET + SENCICO), regla del EMS, presupuesto y semáforo preliminar."""
    caso = Caso(c.distrito, c.area_m2, c.pisos, c.sistema, c.presupuesto_soles, c.lat, c.lon)
    tracer = Tracer(f"comparar-{uuid.uuid4().hex[:8]}")
    s = suelos.run(caso, tracer, None)
    ratios = presupuesto.cargar_ratios()
    f_iupc, _ = presupuesto.factor_iupc()
    calc = presupuesto.calcular(caso, s.get("suelo_probable") or "S1", s.get("riesgo"), bool(s.get("requiere_EMS")), ratios, f_iupc)
    # Semáforo preliminar: misma regla del informe, pero sin verificador (no hay citas normativas que verificar aquí)
    color, razones = orquestador.semaforo(s, {"aprobado": True})
    ems_titulo, _ = (texto_suelos(s["riesgo"], c.pisos, s["requiere_EMS"], s.get("susceptibilidad"), len(s.get("peligros") or []))
                     if s.get("riesgo") else ("Estudio de suelos (EMS) RECOMENDADO", ""))
    evidencias = [{"titulo": n["title"], "evidence": n["evidence"]} for n in tracer.nodes_of("suelos") if n.get("evidence")]
    return {
        "entrada": {"distrito": c.distrito, "lat": c.lat, "lon": c.lon, "area_m2": c.area_m2, "pisos": c.pisos,
                    "presupuesto_soles": c.presupuesto_soles},
        "punto_exacto": c.lat is not None and c.lon is not None,
        "semaforo": color, "razones": razones,
        "terreno": {"riesgo": s.get("riesgo"), "susceptibilidad": s.get("susceptibilidad"),
                    "peligros": [p.get("peligro") or p.get("tipo") for p in (s.get("peligros") or [])][:3],
                    "n_peligros": len(s.get("peligros") or []), "error": s.get("error")},
        "suelo": {"perfil": s.get("suelo_probable"), "fuente": s.get("suelo_fuente"), "confianza": s.get("suelo_confianza"),
                  "ensayos_cercanos": len([e for e in s.get("ensayos_cercanos", []) if e.get("vs30_m_s")]),
                  "periodo_s": s.get("periodo_cercano_s")},
        "ems": {"requerido": bool(s.get("requiere_EMS")), "texto": ems_titulo.split("· ")[-1]},
        "presupuesto": {"area_techada_m2": calc["area_techada_m2"],
                        "escenarios": presupuesto.comparar_disponible(calc["escenarios"], c.presupuesto_soles)},
        "evidencias": evidencias,
    }


@router.post("/comparar")
async def comparar(body: CompararIn, request: Request):
    ip = _ip(request)
    if ip is not None:
        marcas, ahora = _comparaciones[ip], time.time()
        while marcas and ahora - marcas[0] > 3600:
            marcas.popleft()
        if len(marcas) >= LIMITE_COMPARAR_HORA:
            raise HTTPException(429, f"Llegaste al límite de {LIMITE_COMPARAR_HORA} comparaciones por hora.")
        marcas.append(ahora)
    a, b = await asyncio.gather(*(asyncio.to_thread(evaluar, e) for e in body.escenarios))
    return {"escenarios": [a, b],
            "aviso": ("Comparación preliminar con datos públicos y reglas fijas, sin IA. No incluye la revisión de normas "
                      "del informe completo. La decisión es tuya, con un ingeniero civil colegiado (CIP).")}


# --- Guía de trámites -------------------------------------------------------------------------------------------
GUIA = KB / "guia" / "tramites.json"
UMBRAL_MODALIDAD_A_M2 = 120  # gob.pe: «Construcción nueva de vivienda unifamiliar de hasta 120 m2.»


def _busqueda_gobpe(tramite: str, distrito: str | None) -> str:
    termino = f"{tramite} {distrito}" if distrito else tramite
    return f"https://www.gob.pe/busquedas?term={quote(termino)}"


def _modalidad(area_m2: float, pisos: int) -> dict:
    """Modalidad probable según el área techada estimada (mismo cálculo que el presupuesto)."""
    r = presupuesto.cargar_ratios()["techado_por_piso"]
    techado = [area_m2 * pisos * r["min"], area_m2 * pisos * r["max"]]
    if techado[1] <= UMBRAL_MODALIDAD_A_M2:
        clave, texto = "A", "Probablemente modalidad A: tu vivienda tendría hasta 120 m² techados."
    elif techado[0] > UMBRAL_MODALIDAD_A_M2:
        clave, texto = "B", (f"Probablemente modalidad B: tu vivienda tendría unos {techado[0]:.0f}–{techado[1]:.0f} m² "
                             "techados, más de los 120 m² de la modalidad A.")
    else:
        clave, texto = "A o B", (f"Modalidad A o B: tu vivienda tendría unos {techado[0]:.0f}–{techado[1]:.0f} m² techados, "
                                 "cerca del límite de 120 m² de la modalidad A. Depende del área final de tus planos.")
    return {"modalidad": clave, "texto": texto + " Confírmalo en tu municipalidad.",
            "area_techada_m2": [round(techado[0]), round(techado[1])]}


@router.get("/guia")
def guia(distrito: str | None = Query(None, max_length=80), area_m2: float | None = Query(None, gt=10, le=5000),
         pisos: int | None = Query(None, ge=1, le=5), requiere_ems: bool | None = None):
    data = json.loads(GUIA.read_text(encoding="utf-8"))
    for paso in data["pasos"]:
        if paso.get("busqueda_municipal"):
            paso["enlaces"] = [*paso["enlaces"], {
                "texto": f"Buscar el trámite de la Municipalidad de {distrito}" if distrito else "Buscar el trámite de tu municipalidad",
                "url": _busqueda_gobpe(paso["busqueda_municipal"], distrito), "tipo": "busqueda"}]
        if cita := paso.pop("cita_kb", None):  # cita de la base de normas: se verifica aquí, como en el informe
            chunk = get_chunk(cita["chunk_id"])
            if chunk and quote_in_chunk(cita["quote"], cita["chunk_id"]):
                paso["fuente"] = {"source": f"{chunk['norma']} ({chunk['version']})",
                                  "locator": f"Art. {chunk['articulo']} — {chunk['titulo']} (pág. {chunk['pagina']})",
                                  "url": f"{chunk['url']}#page={chunk['pagina']}", "quote": cita["quote"].replace("ﬁ ", "fi"),
                                  "chunk_id": cita["chunk_id"], "verified": True}
        if paso["id"] == "licencia" and area_m2 and pisos:
            paso["para_ti"] = _modalidad(area_m2, pisos)["texto"]
        if paso["id"] == "ems" and requiere_ems is not None:
            paso["para_ti"] = ("Tu consulta recomienda el EMS: hazlo antes de que el ingeniero diseñe la cimentación."
                               if requiere_ems else
                               "Tu consulta no lo exige por la regla de este consultor, pero sigue siendo la forma de conocer tu suelo real.")
    data["caso"] = {"distrito": distrito, "area_m2": area_m2, "pisos": pisos, "requiere_ems": requiere_ems,
                    "modalidad": _modalidad(area_m2, pisos) if area_m2 and pisos else None}
    return data
