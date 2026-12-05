"""Scraper de noticias y normas del sector (FUENTES.md). Determinista, sin IA.

Uso (desde backend/):
    .venv\\Scripts\\python -m scraper.news                 # corre todas las fuentes y actualiza data/news.jsonl
    .venv\\Scripts\\python -m scraper.news --dry-run -v    # muestra qué entraría y por qué, sin escribir
    .venv\\Scripts\\python -m scraper.news --fuente sencico --fuente gestion

Flujo por fuente: listar (sitemap de noticias / RSS / listado gob.pe) → saltar lo ya guardado → prefiltro por
título → abrir el artículo solo si falta resumen o fecha (con tope por corrida) → criterios (scraper/criterios.py)
→ sin fecha verificable o demasiado antigua = descarte. Una fuente que falla no detiene a las demás; tras
3 corridas fallidas seguidas se pausa 6 h. Resultado por fuente en data/news_status.json.

Salida (data/news.jsonl, una noticia por línea):
  {id, title, summary, url, source, published_at, retrieved_at, tags, region, type, relevance, summary_method,
   fecha_metodo, criterios, requiere_ingesta_kb, fuente_id}
"""
import argparse
import hashlib
import json
import logging
import os
import re
import threading
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx

from scraper import criterios
from scraper.fuentes import FUENTES, Candidato, Fuente, completar_desde_articulo, fecha_iso, listar, recortar

ORIGEN_POR_FUENTE = {f.id: f.origen for f in FUENTES} | {f.nombre: f.origen for f in FUENTES}
from scraper.red import Bloqueado, Cliente

ROOT = Path(__file__).resolve().parents[2]
OUTPUT_FILE = ROOT / "data" / "news.jsonl"
STATUS_FILE = ROOT / "data" / "news_status.json"
MEMORIA_FILE = ROOT / "data" / "news_descartes.json"
LOCK_FILE = ROOT / "out" / "news.lock"
MANIFEST_KB = ROOT / "kb" / "normas_manifest.json"

EDAD_MAX = {"noticia": timedelta(days=120), "norma": timedelta(days=365), "sismo": timedelta(days=30)}
MAX_ITEMS = 300
FALLOS_PARA_PAUSA, PAUSA_FUENTE = 3, timedelta(hours=6)
RECORDAR_DESCARTE = timedelta(days=30)
NUM_DISPOSITIVO = re.compile(r"\b(\d{1,4}-\d{4})-VIVIENDA", re.I)

log = logging.getLogger("scraper")
logging.getLogger("httpx").setLevel(logging.WARNING)  # sin una línea por cada pedido
_lock_hilo = threading.Lock()


class EnCurso(RuntimeError):
    """Ya hay una corrida del scraper en curso."""


# --- utilidades ---------------------------------------------------------------------------------------------------
def ahora() -> datetime:
    return datetime.now(timezone.utc)


def canonicalize_url(url: str) -> str:
    """Sin fragmento, dominio en minúsculas, parámetros ordenados."""
    p = urlparse(url.strip())
    base = f"{p.scheme}://{p.netloc.lower()}{p.path}"
    return base + ("?" + "&".join(sorted(p.query.split("&"))) if p.query else "")


def hash_id(url: str) -> str:
    return hashlib.md5(canonicalize_url(url).encode()).hexdigest()[:16]


def _leer_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    items = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                items.append(json.loads(line))
            except ValueError:
                log.warning("Línea %d de %s ilegible: se omite", n, path.name)
    return items


def _escribir_atomico(path: Path, texto: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(texto, encoding="utf-8", newline="\n")  # LF también en Windows
    os.replace(tmp, path)


def _leer_json(path: Path, defecto):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return defecto


def leer_estado() -> dict:
    estado = _leer_json(STATUS_FILE, {})
    estado.setdefault("fuentes", {})
    return estado


# --- evaluación de un ítem ------------------------------------------------------------------------------------------
def _demasiado_antigua(publicado: str, tipo: str, ref: datetime) -> bool:
    return ref - datetime.fromisoformat(publicado) > EDAD_MAX[tipo]


def dispositivos_en_kb() -> set[str]:
    """Números de dispositivo ya cargados en la base de normas (kb/normas_manifest.json), p. ej. '183-2026'."""
    try:
        manifest = json.loads(MANIFEST_KB.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {m for n in manifest for m in NUM_DISPOSITIVO.findall(n.get("dispositivo") or "")}


def id_de(c: Candidato) -> str:
    """Id estable: el del dato si lo trae (p. ej. código del sismo IGP), si no el hash de la URL."""
    return c.extra.get("id") or hash_id(c.url)


def evaluar(c: Candidato, fuente: Fuente) -> criterios.Evaluacion:
    if fuente.formato == "igp_sismos":
        return criterios.evaluar_sismo(c.titulo, c.extra["magnitud"], c.extra.get("referencia", ""),
                                      c.extra.get("intensidad"))
    return criterios.evaluar(c.titulo, c.resumen, c.palabras_clave, fuente.es_norma)


def construir_item(c: Candidato, fuente: Fuente, ev: criterios.Evaluacion, ref: datetime,
                   en_kb: set[str] | None = None) -> dict:
    item = {
        "id": id_de(c), "title": c.titulo, "summary": c.resumen or recortar(c.titulo), "url": canonicalize_url(c.url),
        "source": fuente.nombre, "fuente_id": fuente.id, "origen": fuente.origen, "published_at": c.publicado, "retrieved_at": ref.isoformat(),
        "tags": ev.temas, "region": ev.region, "type": ev.tipo, "relevance": ev.relevancia,
        "summary_method": c.resumen_metodo or "titulo", "fecha_metodo": c.fecha_metodo,
        "criterios": ev.coincidencias, "requiere_ingesta_kb": ev.requiere_ingesta_kb,
    }
    if ev.tipo == "norma":
        item["ya_en_kb"] = bool(set(NUM_DISPOSITIVO.findall(c.titulo)) & (en_kb or set()))
        item["requiere_ingesta_kb"] = ev.requiere_ingesta_kb and not item["ya_en_kb"]
    if ev.tipo == "sismo":
        item.update({k: c.extra.get(k) for k in ("magnitud", "referencia", "profundidad_km", "codigo", "intensidad")})
    return item


def _recordado(memoria: dict, id_: str, ref: datetime) -> bool:
    m = memoria.get(id_)
    return bool(m and m.get("version") == criterios.version_criterios()
                and ref - datetime.fromisoformat(m["fecha"]) < RECORDAR_DESCARTE)


def procesar_fuente(fuente: Fuente, cliente: Cliente, existentes: set[str], ref: datetime,
                    decisiones: list | None = None, memoria: dict | None = None,
                    en_kb: set[str] | None = None) -> tuple[list[dict], dict]:
    """Devuelve (ítems nuevos admitidos, estadísticas). Lanza Bloqueado/httpx.HTTPError si falla el listado.
    `memoria` (id → descarte) evita reabrir artículos ya descartados con los mismos criterios."""
    t0 = time.perf_counter()
    memoria = {} if memoria is None else memoria
    candidatos = listar(fuente, cliente)
    stats = {"candidatos": len(candidatos), "nuevas": 0, "ya_guardadas": 0, "ya_descartadas": 0,
             "articulos_abiertos": 0, "descartes": Counter()}
    # prefiltro: lo ya guardado o ya descartado se salta; lo excluido o sin ninguna señal del dominio no se abre
    pendientes = []
    for c in candidatos:
        if id_de(c) in existentes:
            stats["ya_guardadas"] += 1
            continue
        if _recordado(memoria, id_de(c), ref):
            stats["ya_descartadas"] += 1
            continue
        pre = evaluar(c, fuente)
        if pre.motivo == "excluida" or not pre.coincidencias:
            stats["descartes"][pre.motivo if pre.motivo == "excluida" else "sin_senal"] += 1
            _anotar(decisiones, fuente, c, pre.motivo, pre)
            continue
        pendientes.append((pre.relevancia, c))
    pendientes.sort(key=lambda x: x[1].publicado or "", reverse=True)  # más recientes primero…
    pendientes.sort(key=lambda x: -x[0])                                 # …dentro de la misma relevancia

    nuevos = []
    for _, c in pendientes:
        if not c.resumen or not c.publicado:
            if stats["articulos_abiertos"] >= fuente.max_articulos:
                stats["descartes"]["tope_articulos"] += 1  # se reintenta en la próxima corrida
                continue
            stats["articulos_abiertos"] += 1
            try:
                completar_desde_articulo(c, cliente)
            except (Bloqueado, httpx.HTTPError) as e:
                stats["descartes"]["articulo_no_disponible"] += 1
                _anotar(decisiones, fuente, c, f"articulo_no_disponible: {e}", None)
                continue
        ev = evaluar(c, fuente)
        motivo = ev.motivo
        if ev.admitida and not c.publicado:
            motivo = "sin_fecha"
        elif ev.admitida and _demasiado_antigua(c.publicado, ev.tipo, ref):
            motivo = "antigua"
        _anotar(decisiones, fuente, c, motivo, ev)
        if motivo != "ok":
            stats["descartes"][motivo] += 1
            memoria[id_de(c)] = {"motivo": motivo, "fecha": ref.isoformat(),
                                       "version": criterios.version_criterios(), "fuente": fuente.id}
            continue
        nuevos.append(construir_item(c, fuente, ev, ref, en_kb))
        stats["nuevas"] += 1
    stats["duracion_s"] = round(time.perf_counter() - t0, 1)
    stats["descartes"] = dict(stats["descartes"])
    return nuevos, stats


def _anotar(decisiones, fuente, c, motivo, ev):
    if decisiones is not None:
        decisiones.append({"fuente": fuente.id, "titulo": c.titulo, "motivo": motivo, "publicado": c.publicado,
                           "relevancia": ev.relevancia if ev else None, "criterios": ev.coincidencias if ev else None})


# --- almacenamiento -----------------------------------------------------------------------------------------------
def reevaluar(items: list[dict], ref: datetime, en_kb: set[str] | None = None) -> tuple[list[dict], Counter]:
    """Aplica los criterios actuales a lo ya guardado (el feed no conserva lo que hoy no entraría)."""
    kept, drop = [], Counter()
    for it in items:
        # Ítems antiguos con fecha inventada (= hora de captura): se quitan para volver a leerlos con fecha real
        if not it.get("fecha_metodo") and it.get("published_at") and it.get("retrieved_at"):
            try:
                pub, ret = fecha_iso(it["published_at"]), fecha_iso(it["retrieved_at"])
                if pub and ret and abs(datetime.fromisoformat(pub) - datetime.fromisoformat(ret)) < timedelta(seconds=5):
                    drop["fecha_no_verificable"] += 1
                    continue
            except ValueError:
                pass
        if it.get("type") == "sismo":
            ev = criterios.evaluar_sismo(it.get("title", ""), float(it.get("magnitud") or 0), it.get("referencia", ""),
                                         it.get("intensidad"))
        else:
            ev = criterios.evaluar(it.get("title", ""), it.get("summary", ""), "", it.get("type") == "norma")
        it.setdefault("origen", ORIGEN_POR_FUENTE.get(it.get("fuente_id")) or ORIGEN_POR_FUENTE.get(it.get("source"), "medio_privado"))
        publicado = fecha_iso(it.get("published_at"))
        if not ev.admitida:
            drop[ev.motivo] += 1
        elif not publicado:
            drop["sin_fecha"] += 1
        elif _demasiado_antigua(publicado, ev.tipo, ref):
            drop["antigua"] += 1
        else:
            it.update(published_at=publicado, tags=ev.temas, region=ev.region, type=ev.tipo, relevance=ev.relevancia,
                      criterios=ev.coincidencias, requiere_ingesta_kb=ev.requiere_ingesta_kb)
            if ev.tipo == "norma":
                it["ya_en_kb"] = bool(set(NUM_DISPOSITIVO.findall(it.get("title", ""))) & (en_kb or set()))
                it["requiere_ingesta_kb"] = ev.requiere_ingesta_kb and not it["ya_en_kb"]
            kept.append(it)
    return kept, drop


def fusionar(existentes: list[dict], nuevos: list[dict]) -> tuple[list[dict], int]:
    """Une, deduplica por id y por título normalizado (misma nota con otra URL; queda la más reciente), ordena
    de más reciente a más antigua y recorta."""
    out, ids, titulos, dup = [], set(), set(), 0
    for it in sorted(existentes + nuevos, key=lambda x: datetime.fromisoformat(x["published_at"]), reverse=True):
        # los datos (sismos) se distinguen por su código; las notas, por título (misma nota con otra URL)
        clave = it["id"] if it.get("type") == "sismo" else criterios.titulo_normalizado(it["title"])
        if it["id"] in ids or clave in titulos:
            dup += 1
            continue
        ids.add(it["id"])
        titulos.add(clave)
        out.append(it)
    return out[:MAX_ITEMS], dup


# --- corrida ------------------------------------------------------------------------------------------------------
def _tomar_lock():
    """Candado del sistema operativo sobre out/news.lock (entre procesos: CLI, backend, otro backend).
    Lo libera el sistema si el proceso muere a mitad de corrida (reinicio, cierre, redeploy): nunca queda huérfano.
    El archivo en sí no se borra; que exista no significa nada, solo cuenta si alguien lo tiene bloqueado."""
    LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
    f = open(LOCK_FILE, "a+b")  # noqa: SIM115 — se cierra en _soltar_lock
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as e:
        f.close()
        raise EnCurso("Ya hay una corrida del scraper en curso (otro proceso)") from e
    return f


def _soltar_lock(f) -> None:
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    except OSError:
        pass
    f.close()  # en POSIX cerrar libera el flock


def en_curso() -> bool:
    """¿Hay una corrida en este proceso o en otro? (consulta sin quedarse con el candado)."""
    if _lock_hilo.locked():
        return True
    try:
        _soltar_lock(_tomar_lock())
        return False
    except EnCurso:
        return True


def run(fuentes: list[Fuente] | None = None, dry_run: bool = False, transport: httpx.BaseTransport | None = None,
        decisiones: list | None = None, pausa_s: float = 1.0, dormir=time.sleep) -> dict:
    """Corre el scraper y devuelve el resumen de la corrida (también se guarda en data/news_status.json)."""
    if not _lock_hilo.acquire(blocking=False):
        raise EnCurso("Ya hay una corrida del scraper en curso")
    lock = None
    try:
        lock = _tomar_lock()
        return _run(fuentes or FUENTES, dry_run, transport, decisiones, pausa_s, dormir)
    finally:
        if lock is not None:
            _soltar_lock(lock)
        _lock_hilo.release()


def _run(fuentes, dry_run, transport, decisiones, pausa_s, dormir) -> dict:
    ref = ahora()
    t0 = time.perf_counter()
    estado = leer_estado()
    en_kb = dispositivos_en_kb()
    memoria = {k: v for k, v in _leer_json(MEMORIA_FILE, {}).items() if _recordado({k: v}, k, ref)}
    existentes, quitados = reevaluar(_leer_jsonl(OUTPUT_FILE), ref, en_kb)
    if quitados:
        log.info("Reevaluación de lo guardado: %d quitados %s", sum(quitados.values()), dict(quitados))
    ids = {it["id"] for it in existentes}
    nuevos = []
    with Cliente(transport=transport, pausa_s=pausa_s, dormir=dormir) as cliente:
        for f in fuentes:
            st = estado["fuentes"].get(f.id, {})
            pausa_hasta = st.get("pausada_hasta")
            if pausa_hasta and datetime.fromisoformat(pausa_hasta) > ref:
                log.warning("%s: pausada hasta %s por fallos repetidos", f.nombre, pausa_hasta)
                estado["fuentes"][f.id] = {**st, "estado": "pausada"}
                continue
            try:
                items, stats = procesar_fuente(f, cliente, ids, ref, decisiones, memoria, en_kb)
                nuevos += items
                ids |= {it["id"] for it in items}
                st = {"nombre": f.nombre, "url": f.url, "estado": "ok", **stats, "error": None,
                      "fallos_consecutivos": 0, "pausada_hasta": None, "ultima_ok": ref.isoformat()}
                log.info("%s: %d candidatos, %d nuevas, %d ya guardadas, %d ya descartadas, descartes %s", f.nombre,
                         stats["candidatos"], stats["nuevas"], stats["ya_guardadas"], stats["ya_descartadas"],
                         stats["descartes"])
            except Exception as e:  # noqa: BLE001 — una fuente caída no detiene a las demás
                fallos = st.get("fallos_consecutivos", 0) + 1
                st = {**st, "nombre": f.nombre, "url": f.url, "estado": "bloqueada" if isinstance(e, Bloqueado) else "error",
                      "error": str(e)[:300], "fallos_consecutivos": fallos,
                      "pausada_hasta": (ref + PAUSA_FUENTE).isoformat() if fallos >= FALLOS_PARA_PAUSA else None}
                log.warning("%s: %s (%d fallo/s seguido/s)", f.nombre, e, fallos)
            estado["fuentes"][f.id] = st
        pedidos = cliente.pedidos

    feed, duplicados = fusionar(existentes, nuevos)
    resumen = {"inicio": ref.isoformat(), "duracion_s": round(time.perf_counter() - t0, 1), "pedidos_http": pedidos,
               "nuevas": len(nuevos), "duplicados_omitidos": duplicados, "quitados_al_reevaluar": dict(quitados),
               "total": len(feed), "dry_run": dry_run}
    estado["ultima_corrida"] = resumen
    estado["version_criterios"] = criterios.version_criterios()
    if not dry_run:
        _escribir_atomico(MEMORIA_FILE, json.dumps(memoria, ensure_ascii=False))
        _escribir_atomico(OUTPUT_FILE, "".join(json.dumps(i, ensure_ascii=False) + "\n" for i in feed))
        _escribir_atomico(STATUS_FILE, json.dumps(estado, ensure_ascii=False, indent=2))
    return {**resumen, "fuentes": estado["fuentes"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Scraper de noticias y normas del sector construcción (Perú)")
    ap.add_argument("--dry-run", action="store_true", help="no escribe data/news.jsonl ni el estado")
    ap.add_argument("--fuente", action="append", choices=[f.id for f in FUENTES], help="solo estas fuentes")
    ap.add_argument("-v", "--explicar", action="store_true", help="muestra la decisión sobre cada ítem")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    fuentes = [f for f in FUENTES if not args.fuente or f.id in args.fuente]
    decisiones = [] if args.explicar else None
    r = run(fuentes, dry_run=args.dry_run, decisiones=decisiones)
    if decisiones is not None:
        for d in decisiones:
            marca = "✔" if d["motivo"] == "ok" else "·"
            print(f"{marca} [{d['fuente']}] {d['motivo']:<22} rel={d['relevancia'] if d['relevancia'] is not None else '-':<4} "
                  f"{(d['publicado'] or 'sin fecha')[:10]}  {d['titulo'][:90]}")
            if d["motivo"] == "ok" or args.dry_run:
                if d["criterios"]:
                    print(f"      {d['criterios']}")
    print(json.dumps({k: v for k, v in r.items() if k != "fuentes"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
