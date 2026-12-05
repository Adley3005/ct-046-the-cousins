"""Ensayos geofísicos de SENCICO cerca de un lote (copia local en kb/suelos/sencico_ensayos.json).

Sin IA: distancia geodésica y la Tabla N° 3 de la E.030 2026 para pasar de Vs30 a tipo de perfil.
La copia se actualiza con backend/scripts/sencico_ensayos.py.
"""
import json
import math
from functools import lru_cache

from app.agents.common import KB
from app.kb import get_chunk, quote_in_chunk

ARCHIVO = KB / "suelos" / "sencico_ensayos.json"
RADIO_VS_M = 1000      # MASW/MAM: más lejos ya no describe el lote
RADIO_PERIODO_M = 500  # microtremor: hay muchos puntos en Lima, se exige más cercanía
TIPOS_VS = ("MASW", "MAM")

# E.030 2026, Tabla N° 3 (art. 14.7): límites inferiores de Vs30 por perfil. Las citas son el texto literal del
# fragmento de la base de normas; una prueba comprueba que siguen apareciendo tal cual tras reingestar la norma.
CHUNK_TABLA_3 = "E030-art-14-p2"
CHUNK_PERIODO = "E030-art-14-p1"
TABLA_3 = [  # (perfil, Vs30 mínimo en m/s, cita)
    ("S0", 800, "S0 ≥ 800 m/s"),
    ("S1", 550, "S1 ≥ 550 m/s a < 800 m/s"),
    ("S2", 350, "S2 ≥ 350 m/s a < 550 m/s"),
    ("S3", 200, "S3 ≥ 200 m/s a < 350 m/s"),
    ("S4", 0, "S4 < 200 m/s"),
]
CITA_PERIODO = ("se determina el periodo predominante de vibración del terreno (Ts), a partir de mediciones de "
                "vibraciones ambientales y la relación espectral H/V")
ORDEN_PERFIL = {p: i for i, (p, _, _) in enumerate(TABLA_3)}  # mayor = más blando (más desfavorable)


@lru_cache(maxsize=1)
def catalogo() -> dict:
    if not ARCHIVO.exists():
        return {"ensayos": []}
    return json.loads(ARCHIVO.read_text(encoding="utf-8"))


def distancia_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia sobre la Tierra (haversine), en metros."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(a))


def cercanos(lat: float, lon: float, tipos: tuple[str, ...], radio_m: float, ensayos: list[dict] | None = None) -> list[dict]:
    """Ensayos de esos tipos dentro del radio, del más cercano al más lejano, con 'distancia_m'."""
    lista = catalogo()["ensayos"] if ensayos is None else ensayos
    out = []
    for e in lista:
        if e["tipo"] not in tipos:
            continue
        d = distancia_m(lat, lon, e["lat"], e["lon"])
        if d <= radio_m:
            out.append({**e, "distancia_m": round(d)})
    return sorted(out, key=lambda e: e["distancia_m"])


def perfil_por_vs(vs30: float) -> tuple[str, str]:
    """(perfil, cita literal de la Tabla N° 3) para una Vs30 en m/s."""
    return next((p, cita) for p, minimo, cita in TABLA_3 if vs30 >= minimo)


def evidencia_norma(cita: str, chunk_id: str) -> dict | None:
    """Evidencia con chunk_id para que el verificador compruebe la cita contra la base de normas."""
    chunk = get_chunk(chunk_id)
    if not chunk or not quote_in_chunk(cita, chunk_id):
        return None  # la norma cambió: mejor no citar que citar mal
    return {"source": f"{chunk['norma']} ({chunk['version']})",
            "locator": f"Art. {chunk['articulo']} — {chunk['titulo']} (pág. {chunk['pagina']})",
            "url": f"{chunk['url']}#page={chunk['pagina']}", "quote": cita, "chunk_id": chunk_id,
            "retrieved_at": chunk["retrieved_at"]}


def evidencia_ensayo(e: dict, dato: str) -> dict:
    cat = catalogo()
    return {"source": cat.get("fuente", "SENCICO — Catálogo de Perfiles de Suelo"),
            "locator": f"Ensayo {e['tipo']} {e.get('nombre') or e['id']} · {e.get('distrito') or 's/d'} · a {e['distancia_m']} m del lote",
            "url": cat.get("url"), "quote": f"{dato} (fuente del ensayo: {e.get('fuente') or 'sin dato'})",
            "retrieved_at": cat.get("retrieved_at")}


def suelo_cercano(lat: float, lon: float, ensayos: list[dict] | None = None) -> dict | None:
    """Perfil de suelo según los ensayos de Vs dentro del radio. Si hay varios, el más desfavorable (preventivo)."""
    con_vs = [e for e in cercanos(lat, lon, TIPOS_VS, RADIO_VS_M, ensayos) if e.get("vs30_m_s")]
    if not con_vs:
        return None
    for e in con_vs:
        e["perfil"], e["cita_tabla"] = perfil_por_vs(e["vs30_m_s"])
    peor = max(con_vs, key=lambda e: (ORDEN_PERFIL[e["perfil"]], -e["distancia_m"]))
    return {"perfil": peor["perfil"], "ensayo": peor, "ensayos": con_vs, "mas_cercano_m": con_vs[0]["distancia_m"],
            "perfiles": sorted({e["perfil"] for e in con_vs}, key=ORDEN_PERFIL.get)}


def periodo_cercano(lat: float, lon: float, ensayos: list[dict] | None = None) -> dict | None:
    con_t = [e for e in cercanos(lat, lon, ("Microtremor",), RADIO_PERIODO_M, ensayos) if e.get("periodo_s")]
    return con_t[0] if con_t else None


def para_mapa(e: dict) -> dict:
    """Lo que el frontend necesita para dibujar un ensayo (sin la nota larga)."""
    return {k: e.get(k) for k in ("id", "tipo", "lat", "lon", "distancia_m", "vs30_m_s", "periodo_s", "perfil",
                                  "distrito", "fuente")}
