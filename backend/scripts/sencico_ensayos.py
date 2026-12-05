"""Descarga los ensayos geofísicos del Catálogo de Perfiles de Suelo de SENCICO a kb/suelos/sencico_ensayos.json.

Fuente pública: https://perfilessuelos.sencico.gob.pe/CatalogoWeb (su API devuelve cada tipo de ensayo como GeoJSON).
Se guarda una copia local para que la consulta no dependa de que el servidor de SENCICO responda.

Uso:  cd backend; .venv\\Scripts\\python -m scripts.sencico_ensayos
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scraper.red import Cliente  # noqa: E402 — cliente cortés: robots.txt, 1 req/s, reintentos

API = "https://perfilessuelosbackend.sencico.gob.pe"
CATALOGO = "https://perfilessuelos.sencico.gob.pe/CatalogoWeb"
CAPAS = {"microtremor": "Microtremor", "masw": "MASW", "mam": "MAM", "perforacion": "Perforación"}
SALIDA = Path(__file__).resolve().parents[2] / "kb" / "suelos" / "sencico_ensayos.json"


def _numero(valor) -> float | None:
    """SENCICO usa 'NN' cuando no hay dato."""
    try:
        return float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _texto(valor) -> str | None:
    v = " ".join(str(valor or "").split())
    return None if v in ("", "NN") else v


def compactar(capa: str, feature: dict) -> dict | None:
    """Un ensayo en formato propio. Sin coordenadas válidas, se descarta."""
    p = feature.get("properties") or {}
    try:
        lon, lat = (float(x) for x in feature["geometry"]["coordinates"][:2])
    except (KeyError, TypeError, ValueError):
        return None
    if not (-19 < lat < 0 and -82 < lon < -68):  # fuera del Perú: dato mal cargado
        return None
    return {
        "id": f"{capa}-{p.get('name') or p.get('id')}",
        "tipo": CAPAS[capa],
        "nombre": _texto(p.get("name")),
        "lat": round(lat, 6), "lon": round(lon, 6),
        "departamento": _texto(p.get("departamento")), "provincia": _texto(p.get("provincia")),
        "distrito": _texto(p.get("distrito")),
        # microtremor: periodo predominante del suelo (s); en perforación el campo trae la profundidad, no un periodo
        "periodo_s": _numero(p.get("periodo")) if capa == "microtremor" else None,
        "vs30_m_s": _numero(p.get("velcorte")) if capa in ("masw", "mam") else None,
        "fuente": _texto(p.get("fuente")),
        "nota": _texto(p.get("documentacion")),
    }


def descargar(cliente) -> dict:
    ensayos = []
    for capa in CAPAS:
        datos = cliente.get(f"{API}/{capa}.geojson").json()
        ensayos += [e for f in datos.get("features", []) if (e := compactar(capa, f))]
    return {"fuente": "SENCICO — Catálogo de Perfiles de Suelo", "url": CATALOGO, "api": API,
            "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "ensayos": ensayos}


def main() -> int:
    with Cliente() as cliente:
        datos = descargar(cliente)
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    por_tipo = {t: sum(1 for e in datos["ensayos"] if e["tipo"] == t) for t in CAPAS.values()}
    print(f"{len(datos['ensayos'])} ensayos → {SALIDA.relative_to(SALIDA.parents[2])} ({SALIDA.stat().st_size // 1024} KB) {por_tipo}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
