"""Agente NORMATIVO: requisitos del RNE con cita literal, solo desde fragmentos recuperados de la KB (FTS5).

- Búsqueda: código (FTS5). Redacción de requisitos: LLM tier medio, restringido a los fragmentos dados.
- Zona sísmica (Anexo II E.030 2026) y disposición transitoria (R.M. 217-2026) se resuelven por código.
- Cada requisito lleva norma + artículo + quote ≤200 car. + chunk_id. Si la quote no es literal, se descarta.
- No se citan fórmulas de la E.070 (el PDF las extrae ilegibles): se remite al artículo.
"""
import json
import re

from app.agents.common import Caso, Uso, manifest, norm_text, parse_json
from app.agents.trace import Tracer, now_iso
from app.kb import get_chunk, quote_in_chunk, search
from app.llm import LLMError, complete

MAX_ORACIONES = 9  # por fragmento, para no exceder el límite de tokens por minuto
RM217_QUOTE = "pueden regirse hasta su culminación por la citada Norma Técnica antes de su modificación"

# (tema, consulta FTS5, normas preferidas)
CONSULTAS = [
    ("Factor de zona", "factores de zona Z tabla", "E.030"),
    ("Perfil de suelo", "perfiles de suelo S1 S2 S3 S4 condiciones geotécnicas", "E.030"),
    ("Categoría de la vivienda", "categoría de las edificaciones viviendas edificaciones comunes", "E.030"),
    ("Estudio de suelos", "obligatoriedad de los estudios casos donde existe obligación EMS", "E.050"),
    ("Albañilería confinada", "albañilería confinada muros portantes", "E.070"),
    ("Unidades de albañilería", "unidades de albañilería huecas tubulares muros portantes zona sísmica", "E.070"),
    ("Espesor y densidad de muros", "espesor efectivo mínimo densidad mínima de muros", "E.070"),
]
CONSULTAS_RIESGO = [
    ("Cimentación en suelos difíciles", "cimentaciones en suelos problemáticos colapsables expansivos", "E.050"),
    ("Taludes y laderas", "estabilidad de taludes excavaciones laderas", "E.050"),
]


def _locator(chunk: dict) -> str:
    a = chunk["articulo"]
    if a.startswith("Anexo"):
        return f"{a} (pág. {chunk['pagina']})"
    return (f"Art. {a}" if not re.match(r"^\d+\.\d+$", a) else f"Sección {a}") + f" — {chunk['titulo']} (pág. {chunk['pagina']})"


def _evidence(chunk: dict, quote: str) -> dict:
    return {"source": chunk["norma"] + f" ({chunk['version']})", "locator": _locator(chunk),
            "url": f"{chunk['url']}#page={chunk['pagina']}", "quote": quote[:200], "chunk_id": chunk["chunk_id"],
            "retrieved_at": chunk["retrieved_at"]}


def _es_formula(texto: str) -> bool:
    """Heurística: el texto extraído de fórmulas de la E.070 tiene muchos símbolos y letras sueltas."""
    t = texto.strip()
    if not t:
        return True
    simbolos = sum(1 for c in t if not (c.isalnum() or c.isspace() or c in ",.;:()°%-'\"«»"))
    sueltas = len(re.findall(r"(?<!\w)\w(?!\w)", t))
    return simbolos / len(t) > 0.08 or sueltas > len(t.split()) * 0.4


def _zona(caso: Caso) -> tuple[dict | None, str | None]:
    """Zona sísmica del distrito desde el Anexo II de la E.030 2026 (búsqueda literal, sin LLM)."""
    nombre = norm_text(caso.distrito.split("(")[0])
    alias = {"lurigancho": "lurigancho", "chosica": "lurigancho"}
    for k, v in alias.items():
        if k in nombre:
            nombre = v
    # La tabla de la provincia de Lima empieza con "LIMA LIMA ANCÓN 4 TODOS LOS DISTRITOS" y la lista de
    # distritos puede continuar en el fragmento siguiente: se recorre el Anexo II en orden.
    quote = "LIMA LIMA ANCÓN 4 TODOS LOS DISTRITOS"
    partes = [get_chunk(f"E030-anexo-II-p{i}") for i in range(1, 20)]
    partes = [p for p in partes if p]
    for i, parte in enumerate(partes):
        if quote_in_chunk(quote, parte["chunk_id"]):
            bloque = norm_text(parte["texto"] + " " + (partes[i + 1]["texto"] if i + 1 < len(partes) else ""))
            inicio = bloque.find(norm_text(quote))
            if nombre in bloque[inicio:inicio + 2500]:
                return parte, quote
    return None, None


def oraciones(texto: str) -> list[str]:
    """Divide un fragmento en oraciones literales (espacios normalizados) de ≤200 caracteres."""
    plano = re.sub(r"\s+", " ", texto).strip()
    partes = re.split(r"(?<=[.;:])\s+(?=[A-ZÁÉÍÓÚÑ0-9a-z(])", plano)
    out = []
    for p in partes:
        p = p.strip()
        while len(p) > 200:  # corta en un espacio: sigue siendo literal
            corte = p.rfind(" ", 0, 200)
            out.append(p[:corte])
            p = p[corte + 1:]
        if len(p) >= 25:
            out.append(p)
    return out


def _recuperar(consultas: list[tuple]) -> list[dict]:
    vistos, chunks = set(), []
    for tema, q, norma in consultas:
        resultados = [r for r in search(q, 8) if norma in r["norma"] and not r["chunk_id"].startswith("E030-anexo")]
        for r in resultados[:2]:
            if r["chunk_id"] not in vistos:
                vistos.add(r["chunk_id"])
                chunks.append({**r, "tema": tema})
    return chunks


MIN_REQUISITOS, MIN_REQUISITOS_RIESGO = 5, 2


def _completar_minimo(tracer: Tracer, tool: str, chunks: list[dict], frases: dict, out: dict, minimo: int) -> None:
    """Si la IA falló o dio pocos requisitos válidos, completa hasta `minimo` con plantilla fija + cita literal
    de los fragmentos ya recuperados (orden de búsqueda, determinista). No inventa contenido: remite al artículo."""
    usados = {(r["norma"], r["locator"].split(" —")[0]) for r in out["requisitos"]}
    temas = {r.get("tema") for r in out["requisitos"]}
    candidatos = sorted(chunks, key=lambda c: c["tema"] in temas)  # primero temas aún no cubiertos
    normas_usadas = {r["norma"] for r in out["requisitos"]}
    # 1.ª pasada: una norma distinta por cita; 2.ª pasada: cualquiera
    orden = [c for c in candidatos if c["norma"] not in normas_usadas] + candidatos
    for c in orden:
        if len(out["requisitos"]) >= minimo:
            break
        clave = (c["norma"], _locator(c).split(" —")[0])
        if clave in usados or (c["norma"] in normas_usadas and any(c2["norma"] not in normas_usadas for c2 in orden if (c2["norma"], _locator(c2).split(" —")[0]) not in usados)):
            continue
        quote = next((o for o in frases.get(c["chunk_id"], []) if not _es_formula(o) and quote_in_chunk(o, c["chunk_id"])), None)
        if not quote:
            continue
        usados.add(clave)
        normas_usadas.add(c["norma"])
        norma = c["norma"].replace("RNE ", "")
        titulo = c["titulo"].strip()
        titulo = titulo[:1] + (titulo[1:].lower() if titulo.isupper() else titulo[1:])
        texto = (f"Este artículo de la {norma} regula «{titulo}». "
                 "Pide a tu ingeniero civil colegiado (CIP) que lo aplique a tu diseño.")
        n = tracer.emit(agent="normativo", kind="evidencia", parent_id=tool, status="ok", confidence=0.7,
                        title=f"{c['tema']}: {norma} {_locator(c).split(' —')[0]}", detail=texto,
                        evidence=[_evidence(c, quote)])
        out["nodos_evidencia"].append(n)
        out["requisitos"].append({"tema": c["tema"], "requisito": texto, "chunk_id": c["chunk_id"], "quote": quote,
                                  "norma": c["norma"], "locator": _locator(c), "nodo": n, "plantilla": True})


def run(caso: Caso, tracer: Tracer, parent_id: str, suelos_ctx: dict | None = None, ronda: int = 1) -> dict:
    uso = Uso()
    titulo = "Normativo: qué exige el RNE" + (" (con datos de suelo)" if ronda > 1 else "")
    root = tracer.emit(agent="normativo", kind="plan", title=titulo, parent_id=parent_id, status="corriendo",
                       detail="Busco en las normas oficiales (E.030 2026, E.050, E.060, E.070) solo lo que aplica a tu caso.")
    out = {"requisitos": [], "zona": None, "suelo_usado": (suelos_ctx or {}).get("suelo_probable"), "nodo_raiz": root,
           "nodos_evidencia": []}

    if ronda == 1:  # en la 2.ª ronda (tras el conflicto) solo se consultan los temas de riesgo
        # 1) Zona sísmica (Anexo II) — determinista
        chunk, quote = _zona(caso)
        if chunk and quote and quote_in_chunk(quote, chunk["chunk_id"]):
            out["zona"] = 4
            n = tracer.emit(agent="normativo", kind="evidencia", title=f"{caso.distrito}: zona sísmica 4 (la más alta del país)",
                            parent_id=root, status="advertencia", confidence=0.9,
                            detail="Según el Anexo II de la E.030 2026, todos los distritos de la provincia de Lima están en la zona 4. Es la zona de mayor peligro sísmico: el diseño debe considerarlo.",
                            evidence=[_evidence(chunk, quote)])
            out["nodos_evidencia"].append(n)
        else:
            tracer.emit(agent="normativo", kind="alerta", title="No encontré la zona sísmica del distrito en la KB",
                        parent_id=root, status="advertencia", detail="Revisa el Anexo II de la E.030 2026 o consulta a un CIP.")

        # 2) Disposición transitoria R.M. 217-2026 — determinista
        rm = get_chunk("RM2172026VIVIENDA-art-1")
        if rm and quote_in_chunk(RM217_QUOTE, rm["chunk_id"]):
            n = tracer.emit(agent="normativo", kind="evidencia", title="E.030 2026 vigente; trámites en curso pueden usar la anterior",
                            parent_id=root, status="ok", confidence=0.9,
                            detail=("Se aplica la E.030 2026 (R.M. 183-2026-VIVIENDA). Si ya tienes licencia, expediente o anteproyecto "
                                    "en trámite, la R.M. 217-2026-VIVIENDA permite terminar con la versión anterior. Confírmalo con tu municipalidad."),
                            evidence=[_evidence(rm, RM217_QUOTE)])
            out["nodos_evidencia"].append(n)

    # 3) Recuperación FTS5 + redacción con LLM restringida a los fragmentos
    consultas = CONSULTAS if ronda == 1 else CONSULTAS_RIESGO
    tool = tracer.emit(agent="normativo", kind="herramienta", title="Búsqueda en la base de normas (FTS5)",
                       parent_id=root, status="corriendo", detail=f"{len(consultas)} consultas sobre el texto literal de las normas.")
    chunks = _recuperar(consultas)
    tracer.update(tool, status="ok", detail=f"{len(consultas)} consultas → {len(chunks)} fragmentos recuperados: "
                                            + ", ".join(c["chunk_id"] for c in chunks))
    frases = {c["chunk_id"]: oraciones(c["texto"])[:MAX_ORACIONES] for c in chunks}
    contexto = "\n\n".join(f"[{c['chunk_id']}] {c['norma']} {_locator(c)}\n"
                           + "\n".join(f"  ({i}) {o}" for i, o in enumerate(frases[c["chunk_id"]], 1)) for c in chunks)
    caso_txt = caso.resumen() + (f". Suelo estimado {suelos_ctx['suelo_probable']}, riesgo del terreno {suelos_ctx['riesgo']}"
                                 if suelos_ctx and suelos_ctx.get("riesgo") else ". Suelo aún no conocido")
    msgs = [{"role": "system", "content": (
        "Eres el agente normativo de un consultor preventivo de autoconstrucción en Perú. Público: familias, no ingenieros.\n"
        "REGLAS DURAS:\n"
        "1. Solo puedes afirmar lo que está en los FRAGMENTOS dados. Si algo no está, no lo digas.\n"
        "2. Cada requisito indica el chunk_id y el NÚMERO (n) de la oración que lo respalda. No copies texto: el sistema extrae la cita.\n"
        "3. NO elijas oraciones que sean fórmulas o símbolos; si el requisito es una fórmula, explícalo en palabras y elige la oración del título del artículo.\n"
        "4. Lenguaje simple. No digas que la vivienda 'cumple' ni que es 'segura': esto es orientación preventiva.\n"
        "Responde SOLO JSON: {\"requisitos\": [{\"tema\": str, \"requisito\": str (máx. 220 car., lenguaje simple), "
        "\"chunk_id\": str, \"oracion\": int, \"importancia\": \"alta\"|\"media\"}]} con " + ("5 a 8" if ronda == 1 else "2 a 4") + " requisitos relevantes para el caso.")},
        {"role": "user", "content": f"CASO: {caso_txt}.\n\nFRAGMENTOS:\n{contexto}"}]
    try:
        r = complete(msgs, "medio", max_tokens=1800, json_mode=True, timeout=60)
        uso.add(r)
        reqs = parse_json(r.text).get("requisitos", [])
        llm_metrics = r.trace_metrics()
    except (LLMError, ValueError, json.JSONDecodeError) as e:
        tracer.emit(agent="normativo", kind="alerta", title="No pude redactar los requisitos con IA", parent_id=tool,
                    status="error", detail=f"Error del modelo: {str(e)[:200]}. Se muestran solo los requisitos determinísticos.")
        reqs, llm_metrics = [], None

    validos = {c["chunk_id"] for c in chunks}
    descartados = 0
    for i, req in enumerate(reqs[:8]):
        cid = req.get("chunk_id", "")
        chunk = get_chunk(cid) if cid in validos else None
        try:
            quote = frases[cid][int(req.get("oracion")) - 1]
        except (KeyError, ValueError, TypeError, IndexError):
            chunk = None
        if not chunk:
            descartados += 1
            tracer.emit(agent="normativo", kind="alerta", title=f"Cita rechazada: el fragmento u oración no existe ({cid or 'sin fragmento'})",
                        parent_id=tool, status="advertencia", detail="El modelo citó un fragmento u oración que no existe. No se usa.")
            continue
        if chunk["norma"].endswith("E.070") and _es_formula(quote):
            # remitir al artículo: se cita su encabezado literal
            quote = chunk["texto"].split("\n")[0].strip()[:200]
        if len(quote) > 200 or not quote_in_chunk(quote, cid):
            descartados += 1
            tracer.emit(agent="normativo", kind="alerta", title=f"Cita rechazada: no es literal ({cid})", parent_id=tool,
                        status="advertencia", detail=f"El modelo propuso una cita que no aparece literal en {cid}. No se usa.")
            continue
        n = tracer.emit(agent="normativo", kind="evidencia", model=(llm_metrics or {}).get("tier"),
                        title=f"{req.get('tema', 'Requisito')}: {chunk['norma'].replace('RNE ', '')} {_locator(chunk).split(' —')[0]}",
                        parent_id=tool, status="ok", confidence=0.85 if req.get("importancia") == "alta" else 0.75,
                        detail=req.get("requisito", ""), evidence=[_evidence(chunk, quote)],
                        metrics=llm_metrics if i == 0 else None)
        out["nodos_evidencia"].append(n)
        out["requisitos"].append({"tema": req.get("tema"), "requisito": req.get("requisito"), "chunk_id": cid,
                                  "quote": quote, "norma": chunk["norma"], "locator": _locator(chunk), "nodo": n})
    if descartados:
        out["descartados"] = descartados
    _completar_minimo(tracer, tool, chunks, frases, out, MIN_REQUISITOS if ronda == 1 else MIN_REQUISITOS_RIESGO)
    versiones = manifest()
    out["version_e030"] = versiones.get("E.030", {}).get("version")
    tracer.update(root, status="ok", detail=f"{len(out['requisitos'])} requisitos con cita literal verificable"
                                            + (f"; {descartados} descartados por no tener cita literal." if descartados else "."))
    out["metrics"] = uso.as_dict()
    return out
