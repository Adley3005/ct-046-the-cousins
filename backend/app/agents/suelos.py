"""Agente SUELOS: riesgo geológico del lote (INGEMMET GEOCATMIN) + suelo probable.

El suelo probable sale del ensayo de velocidad (MASW/MAM) de SENCICO más desfavorable a menos de 1 km del punto
exacto, clasificado con la Tabla N° 3 de la E.030 2026; si no hay ensayo cercano, de la estimación por distrito.

Todo por código y plantillas fijas (app/agents/reglas.py), sin texto libre de IA: la recomendación de EMS es
una regla dura y la confianza de cualquier nodo de suelos se limita a 0,35. Si el servicio falla se usa la caché;
si no hay caché, evento error.
"""
import hashlib
import json
import re
import ssl
from pathlib import Path
from urllib.parse import urlencode

import certifi
import httpx

from app import sencico
from app.agents.common import KB, ROOT, Caso, Uso, norm_text, read_csv
from app.agents.reglas import cap_conf_suelos, requiere_ems, texto_suelos
from app.agents.trace import Tracer, now_iso

BASE = "https://geocatmin.ingemmet.gob.pe/arcgis/rest/services"
CACHE = ROOT / "cache" / "geocatmin"
TIMEOUT = 10.0
# El servidor de GEOCATMIN no envía el certificado intermedio: se agrega el de Sectigo (público) a certifi.
SSL_CTX = ssl.create_default_context(cafile=certifi.where())
SSL_CTX.load_verify_locations(Path(__file__).resolve().parents[2] / "certs" / "sectigo_ov_r36.pem")
SUSC_NIVEL = {"1": "Muy Baja", "2": "Baja", "3": "Media", "4": "Alta", "5": "Muy Alta"}  # leyenda de la capa 1
SUSC_IDX = {"Muy Baja": 0, "Baja": 1, "Media": 2, "Alta": 3, "Muy Alta": 4}
GRADO_IDX = {"bajo": 1, "medio": 2, "moderado": 2, "alto": 3, "muy alto": 4}
RIESGO = {0: "bajo", 1: "bajo", 2: "medio", 3: "alto", 4: "muy alto"}


def _cached_get(service: str, path: str, params: dict) -> tuple[dict, str, bool]:
    """GET con caché en disco. Devuelve (json, retrieved_at, desde_cache)."""
    url = f"{BASE}/{service}/MapServer/{path}?{urlencode(params)}"
    key = hashlib.sha1(url.encode()).hexdigest()[:16]
    file = CACHE / f"{service}_{key}.json"
    try:
        r = httpx.get(url, timeout=TIMEOUT, verify=SSL_CTX)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise httpx.HTTPError(str(data["error"]))
        retrieved = now_iso()
        CACHE.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"url": url, "retrieved_at": retrieved, "data": data}, ensure_ascii=False), encoding="utf-8")
        return data, retrieved, False
    except (httpx.HTTPError, ValueError):
        if file.exists():
            cached = json.loads(file.read_text(encoding="utf-8"))
            return cached["data"], cached["retrieved_at"], True
        raise


def _alias(nombre: str) -> set[str]:
    """'Lurigancho (Chosica)' -> {'lurigancho (chosica)', 'lurigancho', 'chosica'}. Coincidencia exacta, no por subcadena."""
    n = norm_text(nombre)
    return {n, *(norm_text(x) for x in re.split(r"[()]", n) if x.strip())}


def buscar_distrito(nombre: str) -> dict | None:
    return next((d for d in read_csv(KB / "suelos" / "distritos.csv") if norm_text(nombre) in _alias(d["distrito"])), None)


def _ubicar(caso: Caso) -> tuple[float, float, dict | None, bool]:
    """Coordenadas del lote: las del formulario o el centroide aproximado del distrito (supuesto marcado)."""
    fila = buscar_distrito(caso.distrito)
    if caso.lat is not None and caso.lon is not None:
        return caso.lat, caso.lon, fila, False
    if fila:
        return float(fila["lat"]), float(fila["lon"]), fila, True
    raise ValueError(f"No tengo coordenadas para '{caso.distrito}'. Ingresa latitud y longitud del lote.")


def _emit(tracer: Tracer, **kw) -> str:
    """emit con la confianza limitada a 0,35 (el suelo es ESTIMADO)."""
    kw["confidence"] = cap_conf_suelos(kw.get("confidence"))
    return tracer.emit(**kw)


def run(caso: Caso, tracer: Tracer, parent_id: str) -> dict:
    uso = Uso()
    root = _emit(tracer, agent="suelos", kind="plan", title="Suelos: peligros del terreno y tipo de suelo",
                       parent_id=parent_id, status="corriendo",
                       detail="Consulto los mapas públicos de INGEMMET (GEOCATMIN) en el punto del lote.")
    out = {"riesgo": None, "suelo_probable": None, "requiere_EMS": None, "fuentes_ok": False, "nodo_raiz": root}
    try:
        lat, lon, fila, es_centroide = _ubicar(caso)
    except ValueError as e:
        _emit(tracer, agent="suelos", kind="alerta", title="No pude ubicar el lote", parent_id=root, status="error", detail=str(e))
        tracer.update(root, status="error")
        out["error"] = str(e)
        out["requiere_EMS"] = requiere_ems(None, caso.pisos)
        out["metrics"] = uso.as_dict()
        return out
    out.update(lat=lat, lon=lon)
    if es_centroide:
        _emit(tracer, agent="suelos", kind="alerta", title=f"Supuesto: uso el centro aproximado de {caso.distrito}",
                    parent_id=root, status="advertencia", confidence=0.5,
                    detail="No ingresaste coordenadas exactas del lote. El resultado puede cambiar unos cientos de metros más allá.")

    susc_idx, grado_idx = None, None
    # 1) Susceptibilidad a movimientos en masa
    t1 = _emit(tracer, agent="suelos", kind="herramienta", title="GEOCATMIN: susceptibilidad a movimientos en masa",
                     parent_id=root, status="corriendo",
                     detail=f"Consulta de punto ({lon:.4f}, {lat:.4f}) a SERV_SUSCEPTIBLE_MOV_MASA_REGIONAL, capa 1.")
    params = dict(geometry=f"{lon},{lat}", geometryType="esriGeometryPoint", inSR=4326,
                  spatialRel="esriSpatialRelIntersects", outFields="*", returnGeometry="false", f="json")
    try:
        data, retrieved, from_cache = _cached_get("SERV_SUSCEPTIBLE_MOV_MASA_REGIONAL", "1/query", params)
        feats = data.get("features", [])
        if feats:
            code = str(feats[0]["attributes"].get("LEYENDA") or feats[0]["attributes"].get("GRIDCODE"))
            nivel = SUSC_NIVEL.get(code, "desconocido")
            susc_idx = SUSC_IDX.get(nivel)
            out["susceptibilidad"] = nivel
            tracer.update(t1, status="ok")
            _emit(tracer, agent="suelos", kind="evidencia", title=f"Susceptibilidad a movimientos en masa: {nivel}",
                        parent_id=t1, status="ok" if (susc_idx or 0) <= 1 else ("advertencia" if susc_idx == 2 else "critico"),
                        confidence=0.7 if not from_cache else 0.6,
                        detail=("Mapa regional de INGEMMET. Indica qué tan propenso es el terreno a deslizamientos, "
                                "derrumbes o huaicos. Es una escala regional, no un estudio del lote."
                                + (" (Dato tomado de la caché porque el servicio no respondió.)" if from_cache else "")),
                        evidence=[{"source": "INGEMMET GEOCATMIN — Susceptibilidad a movimientos en masa",
                                   "locator": f"SERV_SUSCEPTIBLE_MOV_MASA_REGIONAL/MapServer/1 · LEYENDA={code}",
                                   "url": f"{BASE}/SERV_SUSCEPTIBLE_MOV_MASA_REGIONAL/MapServer/1/query?{urlencode(params)}",
                                   "quote": f"LEYENDA {code} = {nivel}", "retrieved_at": retrieved}])
        else:
            tracer.update(t1, status="advertencia", detail="El servicio respondió sin datos para este punto.")
    except Exception as e:  # noqa: BLE001 — cualquier fallo del servicio se reporta, nunca se inventa
        tracer.update(t1, status="error", detail=f"El servicio no respondió y no hay caché: {e}")

    # 2) Peligros geológicos inventariados cerca del punto
    t2 = _emit(tracer, agent="suelos", kind="herramienta", title="GEOCATMIN: peligros geológicos cercanos",
                     parent_id=root, status="corriendo",
                     detail="Consulta 'identify' a SERV_PELIGROS_GEOLOGICOS (todas las capas, tolerancia 5 px).")
    params2 = dict(geometry=f"{lon},{lat}", geometryType="esriGeometryPoint", sr=4326, layers="all", tolerance=5,
                   mapExtent=f"{lon - .05},{lat - .05},{lon + .05},{lat + .05}", imageDisplay="800,600,96",
                   returnGeometry="false", f="json")
    peligros = []
    try:
        data, retrieved, from_cache = _cached_get("SERV_PELIGROS_GEOLOGICOS", "identify", params2)
        for r in data.get("results", []):
            a = r.get("attributes", {})
            grado = (a.get("GPELIGRO") or "").strip()
            if r.get("layerId") in (0, 1, 2, 7) and (a.get("TIPOPELIGRO") or a.get("PELIGRO")):
                peligros.append({"capa": r.get("layerName"), "tipo": a.get("TIPOPELIGRO"), "peligro": a.get("PELIGRO"),
                                 "grado": grado, "actividad": a.get("EAM"), "documento": a.get("DOCUMENTO")})
        tracer.update(t2, status="ok")
        if peligros:
            grado_idx = max(GRADO_IDX.get(p["grado"].lower(), 1) for p in peligros)
            p = max(peligros, key=lambda x: GRADO_IDX.get(x["grado"].lower(), 1))
            _emit(tracer, agent="suelos", kind="evidencia",
                        title=f"Peligro cercano: {p['tipo'] or p['peligro']} (grado {p['grado'] or 's/d'})",
                        parent_id=t2, status="ok" if grado_idx <= 1 else ("advertencia" if grado_idx == 2 else "critico"),
                        confidence=0.7,
                        detail=(f"INGEMMET registra {len(peligros)} peligro(s) geológico(s) cerca del punto. El más grave: "
                                f"{p['peligro'] or p['tipo']}, grado {p['grado'] or 'sin dato'}, actividad {p['actividad'] or 'sin dato'}."),
                        evidence=[{"source": "INGEMMET GEOCATMIN — Peligros geológicos",
                                   "locator": f"SERV_PELIGROS_GEOLOGICOS · {p['capa']}",
                                   "url": f"{BASE}/SERV_PELIGROS_GEOLOGICOS/MapServer/identify?{urlencode(params2)}",
                                   "quote": f"TIPOPELIGRO: {p['tipo']}; GPELIGRO: {p['grado']}; EAM: {p['actividad']}",
                                   "retrieved_at": retrieved}])
        else:
            _emit(tracer, agent="suelos", kind="evidencia", title="Sin peligros geológicos inventariados cerca",
                        parent_id=t2, status="ok", confidence=0.6,
                        detail="El inventario de INGEMMET no registra peligros en un radio corto. Que no haya registro no significa que no exista peligro.",
                        evidence=[{"source": "INGEMMET GEOCATMIN — Peligros geológicos", "locator": "SERV_PELIGROS_GEOLOGICOS (sin resultados)",
                                   "url": f"{BASE}/SERV_PELIGROS_GEOLOGICOS/MapServer/identify?{urlencode(params2)}",
                                   "retrieved_at": retrieved}])
    except Exception as e:  # noqa: BLE001
        tracer.update(t2, status="error", detail=f"El servicio no respondió y no hay caché: {e}")
    out["peligros"] = peligros
    out["fuentes_ok"] = susc_idx is not None

    # 3) Suelo probable: ensayos de SENCICO cerca del punto exacto; si no hay, estimación por distrito.
    #    Con el centro del distrito no se usan ensayos: la distancia al lote real sería desconocida.
    ensayos_mapa = []
    medido = None if es_centroide else sencico.suelo_cercano(lat, lon)
    if medido:
        e, suelo = medido["ensayo"], medido["perfil"]
        conf = cap_conf_suelos(0.35 if medido["mas_cercano_m"] <= 300 else 0.3)
        out.update(suelo_probable=suelo, suelo_confianza=conf, suelo_fuente="SENCICO")
        ensayos_mapa += [sencico.para_mapa(x) for x in medido["ensayos"]]
        n = len(medido["ensayos"])
        varios = (f" Hay {n} ensayos de velocidad a menos de {sencico.RADIO_VS_M} m (perfiles {', '.join(medido['perfiles'])}): "
                  "se toma el más desfavorable." if n > 1 else "")
        evid = [sencico.evidencia_ensayo(e, f"Vs30 = {e['vs30_m_s']:g} m/s")]
        if ev_norma := sencico.evidencia_norma(e["cita_tabla"], sencico.CHUNK_TABLA_3):
            evid.append(ev_norma)
        _emit(tracer, agent="suelos", kind="razonamiento",
              title=f"Suelo probable {suelo} — medido a {e['distancia_m']} m, no en tu lote",
              parent_id=root, status="advertencia", confidence=conf, human_decision_needed=True,
              detail=(f"SENCICO registra un ensayo {e['tipo']} a {e['distancia_m']} m de tu lote que midió una velocidad "
                      f"de onda de corte (Vs30) de {e['vs30_m_s']:g} m/s. La Tabla N° 3 de la E.030 (2026) clasifica ese "
                      f"valor como perfil {suelo}.{varios} El suelo puede cambiar en pocos metros: el tipo real de tu lote "
                      "solo lo da un Estudio de Mecánica de Suelos."),
              evidence=evid)
    elif fila:
        suelo, conf = fila["suelo_estimado"], cap_conf_suelos(float(fila["confianza"]))
        out.update(suelo_probable=suelo, suelo_confianza=conf, suelo_fuente="distrito")
        sin_ensayo = ("" if es_centroide else
                      f" SENCICO no tiene ensayos de velocidad a menos de {sencico.RADIO_VS_M} m de tu lote.")
        _emit(tracer, agent="suelos", kind="razonamiento", title=f"Suelo probable {suelo} — ESTIMADO, no medido",
                    parent_id=root, status="advertencia", confidence=conf, human_decision_needed=True,
                    detail=(f"Estimación por distrito: {fila['nota']}. Fuente: {fila['fuente']}.{sin_ensayo} "
                            "El tipo de suelo real (S0–S4 de la E.030) solo lo da un Estudio de Mecánica de Suelos."),
                    evidence=[{"source": "Respaldo kb/suelos/distritos.csv", "locator": f"Distrito {fila['distrito']}",
                               "quote": f"{fila['distrito']}: {suelo} ({fila['fuente']})"}])

    # 3b) Periodo del suelo (microtremor) cerca del lote: dato de referencia, no cambia la clasificación
    if not es_centroide and (t := sencico.periodo_cercano(lat, lon)):
        ensayos_mapa.append(sencico.para_mapa(t))
        out["periodo_cercano_s"] = t["periodo_s"]
        evid = [sencico.evidencia_ensayo(t, f"periodo T = {t['periodo_s']:g} s")]
        if ev_norma := sencico.evidencia_norma(sencico.CITA_PERIODO, sencico.CHUNK_PERIODO):
            evid.append(ev_norma)
        _emit(tracer, agent="suelos", kind="evidencia",
              title=f"Periodo del suelo medido cerca: {t['periodo_s']:g} s (a {t['distancia_m']} m)",
              parent_id=root, status="ok", confidence=0.3,
              detail=(f"Un ensayo de microtremor a {t['distancia_m']} m de tu lote midió el periodo con el que vibra el "
                      "suelo. La E.030 pide este dato, medido así, para ciertas edificaciones. Aquí es solo una "
                      "referencia: tu Estudio de Mecánica de Suelos lo confirmará."),
              evidence=evid)
    out["ensayos_cercanos"] = ensayos_mapa

    # 4) Clasificación de riesgo (determinista)
    idx = max([i for i in (susc_idx, grado_idx) if i is not None], default=None)
    if idx is None:
        _emit(tracer, agent="suelos", kind="alerta", title="Sin datos de peligro: no puedo clasificar el riesgo",
                    parent_id=root, status="error", detail="Ninguna fuente respondió. No se inventa un resultado.")
        tracer.update(root, status="error")
        out["requiere_EMS"] = requiere_ems(None, caso.pisos, out.get("suelo_probable"))
        out["metrics"] = uso.as_dict()
        return out
    if out.get("suelo_probable") in ("S3", "S4"):
        idx = max(idx, 2)
    riesgo = RIESGO[idx]
    requiere_ems_ = requiere_ems(riesgo, caso.pisos, out.get("suelo_probable"))
    out.update(riesgo=riesgo, requiere_EMS=requiere_ems_,
               cimentacion="según EMS (posible cimentación reforzada)" if idx >= 2 or out.get("suelo_probable") in ("S3", "S4")
               else "convencional, a confirmar con EMS")

    titulo, detalle = texto_suelos(riesgo, caso.pisos, requiere_ems_, out.get("susceptibilidad"), len(peligros))
    _emit(tracer, agent="suelos", kind="razonamiento", title=titulo, parent_id=root,
          status="ok" if riesgo == "bajo" and not requiere_ems_ else ("critico" if riesgo in ("alto", "muy alto") else "advertencia"),
          confidence=0.35, human_decision_needed=True, detail=detalle)
    tracer.update(root, status="ok")
    out["metrics"] = uso.as_dict()
    return out

