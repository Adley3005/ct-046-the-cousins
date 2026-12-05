"""Agente VERIFICADOR.

DETERMINISTA (código, sin LLM):
  (a) citas: cada quote ↔ chunk con app.kb.quote_in_chunk
  (b) vigencia: la versión citada coincide con kb/normas_manifest.json (E.030 debe ser 2026)
  (c) aritmética: recalcula el presupuesto con una implementación independiente
  (d) consistencia de supuestos entre agentes: pisos, zona, suelo
LLM (tier fuerte) SOLO para señalar frases con sobre-afirmaciones; la redacción segura es una plantilla fija (reglas.FRASE_SEGURA).
Los textos que contradicen una regla dura (p. ej. 'EMS opcional' con EMS recomendado) se corrigen en el nodo, no solo se marcan.
Los hallazgos se emiten como nodos colgados del nodo auditado. Con un hallazgo crítico no hay semáforo verde.
"""
import csv
import json
import re

from app.agents.common import KB, OVERCLAIM_RE, Caso, Uso, manifest, parse_json
from app.agents.reglas import FRASE_SEGURA, requiere_ems, texto_suelos
from app.agents.trace import Tracer
from app.kb import get_chunk, quote_in_chunk
from app.llm import LLMError, complete


def _etiqueta_coincide(ev: dict, chunk: dict | None) -> bool:
    """La norma y el artículo que ve el usuario deben ser los del fragmento citado (una cita real de otra norma no vale)."""
    if not chunk:
        return False
    codigo = chunk["norma"].replace("RNE ", "")
    if ev.get("source") and codigo not in ev["source"]:
        return False
    m = re.search(r"(?:Art\.?|Artículo|Sección)\s*(\d+(?:\.\d+)*)", ev.get("locator") or "")
    return not m or m.group(1) == chunk["articulo"]


def verificar_citas(tracer: Tracer, nodos: list[dict]) -> tuple[list[dict], int, int]:
    """(a) + (b). Devuelve (hallazgos, citas_ok, citas_total) y marca evidence.verified en cada nodo."""
    hallazgos, ok, total = [], 0, 0
    versiones = manifest()
    for nodo in nodos:
        evs = nodo.get("evidence") or []
        if not any(e.get("chunk_id") for e in evs):
            continue
        nuevas = []
        for ev in evs:
            if not ev.get("chunk_id"):
                nuevas.append(ev)
                continue
            total += 1
            chunk = get_chunk(ev["chunk_id"])
            es_literal = bool(ev.get("quote")) and quote_in_chunk(ev["quote"], ev["chunk_id"])
            etiqueta_ok = _etiqueta_coincide(ev, chunk)
            literal = es_literal and etiqueta_ok
            nuevas.append({**ev, "verified": literal})
            if literal:
                ok += 1
            else:
                hallazgos.append({"severidad": "critico", "nodo_id": nodo["id"], "tipo": "cita",
                                  "problema": ("Cita rechazada: " + (f"el fragmento {ev['chunk_id']} no existe" if not chunk else
                                               f"el texto no aparece literal en {ev['chunk_id']}" if not es_literal else
                                               f"se atribuye a {ev.get('source', '?')} {ev.get('locator', '')[:30]} pero es de "
                                               f"{chunk['norma']} Art. {chunk['articulo']}")),
                                  "correccion_sugerida": "Eliminar la afirmación o citar el texto exacto de la norma."})
            norma = (chunk or {}).get("norma", "").replace("RNE ", "")
            vigente = versiones.get(norma, {}).get("version")
            if chunk and vigente and not chunk["version"].startswith(vigente):
                hallazgos.append({"severidad": "advertencia", "nodo_id": nodo["id"], "tipo": "vigencia",
                                  "problema": f"{norma}: se citó la versión {chunk['version']}, la vigente es {vigente}",
                                  "correccion_sugerida": f"Usar {norma} {vigente}."})
        tracer.update(nodo["id"], evidence=nuevas)
    return hallazgos, ok, total


def recalcular_presupuesto(caso: Caso, pres: dict) -> list[dict]:
    """(c) Implementación independiente de la aritmética, leyendo los CSV directamente."""
    with (KB / "presupuesto" / "ratios.csv").open(encoding="utf-8") as f:
        r = {row["id"]: (float(row["min"]), float(row["max"])) for row in csv.DictReader(f)}
    e = pres["entradas"]
    f_ = e["factor_iupc"]
    estructura = r["cvu_muros_C"][0] + r["cvu_techos_C"][0]
    hallazgos = []
    for i, (lado, acab, tech, marg, nopre) in enumerate([
            ("mín", r["cvu_acabados_F_E"][0], r["techado_por_piso"][0], r["margen_mercado"][0], r["no_prevenir_reparacion"][0]),
            ("máx", r["cvu_acabados_F_E"][1], r["techado_por_piso"][1], r["margen_mercado"][1], r["no_prevenir_reconstruccion"][1])]):
        m2 = estructura + acab
        base = caso.area_m2 * caso.pisos * tech * m2 * f_ * (1 + marg)
        cim = base * (estructura / m2) * r.get(f"cimentacion_{e['suelo']}", r["cimentacion_S2"])[i]
        dis = base * r["diseno_cip"][i]
        ems = r["ems"][i]
        sup = base * r["supervision_obra"][i]
        extra = base * r["riesgo_alto_extra"][i] if e["riesgo"] in ("alto", "muy alto") else 0
        esperado = {"Mínimo legal": base + cim + dis + (ems if e["requiere_EMS"] else 0),
                    "Preventivo recomendado": base + cim + dis + ems + sup + extra,
                    "Riesgo de no prevenir (ilustrativo)": base * (1 + nopre)}
        for esc in pres["escenarios"]:
            valor = esc["min_soles"] if i == 0 else esc["max_soles"]
            if abs(round(esperado[esc["nombre"]], -3) - valor) > 1000:
                hallazgos.append({"severidad": "critico", "nodo_id": pres["nodo_raiz"], "tipo": "aritmetica",
                                  "problema": f"{esc['nombre']} ({lado}): el presupuesto dice {valor:,.0f} y el recálculo da {esperado[esc['nombre']]:,.0f}",
                                  "correccion_sugerida": "Recalcular el escenario."})
    return hallazgos


def consistencia(caso: Caso, norm: dict, suelos: dict, pres: dict) -> list[dict]:
    """(d) Mismos supuestos de pisos, zona y suelo en todos los agentes."""
    hallazgos = []
    if pres["entradas"]["pisos"] != caso.pisos:
        hallazgos.append({"severidad": "critico", "nodo_id": pres["nodo_raiz"], "tipo": "consistencia",
                          "problema": f"Presupuesto usa {pres['entradas']['pisos']} pisos; el caso tiene {caso.pisos}.",
                          "correccion_sugerida": "Recalcular con el número de pisos del caso."})
    suelo = suelos.get("suelo_probable")
    if suelo and pres["entradas"]["suelo"] != suelo:
        hallazgos.append({"severidad": "advertencia", "nodo_id": pres["nodo_raiz"], "tipo": "consistencia",
                          "problema": f"Presupuesto usa suelo {pres['entradas']['suelo']}; suelos estima {suelo}.",
                          "correccion_sugerida": "Relanzar el presupuesto con el suelo estimado."})
    if suelos.get("riesgo") in ("medio", "alto", "muy alto") and norm.get("suelo_usado") != suelo:
        hallazgos.append({"severidad": "advertencia", "nodo_id": norm["nodo_raiz"], "tipo": "consistencia",
                          "problema": "El análisis normativo no consideró el riesgo del terreno.",
                          "correccion_sugerida": "Relanzar normativo con los datos de suelos."})
    if norm.get("zona") is None:
        hallazgos.append({"severidad": "advertencia", "nodo_id": norm["nodo_raiz"], "tipo": "consistencia",
                          "problema": "No se determinó la zona sísmica.",
                          "correccion_sugerida": "Revisar el Anexo II de la E.030 2026."})
    return hallazgos


def sobreafirmaciones(tracer: Tracer, nodos: list[dict], uso: Uso) -> tuple[list[dict], dict | None]:
    """LLM fuerte: frases que suenen a certeza ('cumple', 'aprobado', 'seguro'). Reescribe como orientación."""
    if not nodos:
        return [], None
    textos = [{"nodo_id": n["id"], "texto": f"{n['title']}. {n.get('detail', '')}"[:300]} for n in nodos]
    msgs = [{"role": "system", "content": (
        "Eres un auditor. Revisa textos de un consultor preventivo de autoconstrucción para familias en Perú. "
        "Detecta SOLO sobre-afirmaciones: promesas o certezas como 'cumple la norma', 'está aprobado', 'es seguro', "
        "'garantiza', 'no habrá daños', diseño estructural presentado como definitivo o certeza legal. "
        "NO marques: datos técnicos de una fuente (p. ej. 'susceptibilidad baja', 'zona sísmica 4', 'grado bajo'), "
        "advertencias, recomendaciones prudentes ni rangos de costo. Copia la frase exacta marcada. "
        "Responde JSON: {\"hallazgos\": [{\"nodo_id\": str, \"frase\": str}]} "
        "(lista vacía si no hay).")},
        {"role": "user", "content": json.dumps(textos, ensure_ascii=False)}]
    try:
        r = complete(msgs, "fuerte", max_tokens=2000, json_mode=True, timeout=90)
        uso.add(r)
        validos = {n["id"] for n in nodos}
        return [h for h in parse_json(r.text).get("hallazgos", []) if h.get("nodo_id") in validos], r.trace_metrics()
    except (LLMError, ValueError):
        # respaldo determinista si el LLM no responde
        return [{"nodo_id": n["id"], "frase": m.group(0)}
                for n in nodos for m in [OVERCLAIM_RE.search(f"{n['title']} {n.get('detail', '')}")] if m], None


def corregir_contradicciones(tracer: Tracer, caso: Caso, suelos: dict) -> list[dict]:
    """Regla dura de EMS: si un nodo dice 'opcional' cuando el EMS es recomendado, se reescribe con la plantilla."""
    hallazgos = []
    if not suelos.get("riesgo"):
        return hallazgos
    ems = requiere_ems(suelos["riesgo"], caso.pisos, suelos.get("suelo_probable"))
    if not ems:
        return hallazgos
    titulo, detalle = texto_suelos(suelos["riesgo"], caso.pisos, ems, suelos.get("susceptibilidad"), len(suelos.get("peligros", [])))
    for n in [x for a in ("suelos", "normativo", "presupuesto", "orquestador") for x in tracer.nodes_of(a)]:
        texto = f"{n['title']} {n.get('detail', '')}"
        if "opcional" in texto.lower() and ("ems" in texto.lower() or "estudio de suelos" in texto.lower()):
            if n["agent"] == "suelos":
                tracer.update(n["id"], title=titulo, detail=detalle)
            else:
                tracer.update(n["id"], detail=detalle)
            hallazgos.append({"severidad": "advertencia", "nodo_id": n["id"], "tipo": "regla_ems",
                              "problema": "Texto corregido: decía «EMS opcional»",
                              "frase": "EMS opcional", "redaccion_segura": detalle,
                              "correccion_sugerida": "Estudio de suelos (EMS) RECOMENDADO."})
    return hallazgos


def run(caso: Caso, tracer: Tracer, parent_id: str, norm: dict, suelos: dict, pres: dict) -> dict:
    uso = Uso()
    root = tracer.emit(agent="verificador", kind="plan", parent_id=parent_id, status="corriendo",
                       title="Verificador: intento romper los resultados",
                       detail="Reviso citas, vigencia, cuentas y supuestos con código; y uso IA solo para detectar promesas.")
    auditables = [n for a in ("normativo", "suelos", "presupuesto") for n in tracer.nodes_of(a)]

    hall_citas, ok, total = verificar_citas(tracer, auditables)
    pct = round(100 * ok / total, 1) if total else 0.0
    tracer.emit(agent="verificador", kind="razonamiento", parent_id=root,
                status="ok" if total and ok == total else "critico", confidence=1.0,
                title=f"Citas literales verificadas: {ok}/{total} ({pct:.0f} %)",
                detail="Comparación exacta (código, sin IA) de cada cita contra el texto de la norma en la KB, y de la versión contra el manifiesto.")
    hall_arit = recalcular_presupuesto(caso, pres)
    tracer.emit(agent="verificador", kind="razonamiento", parent_id=root, status="ok" if not hall_arit else "critico",
                confidence=1.0, title="Cuentas del presupuesto: " + ("coinciden" if not hall_arit else f"{len(hall_arit)} diferencias"),
                detail="Recalculé los 3 escenarios con una implementación independiente a partir de los CSV de ratios.")
    hall_cons = consistencia(caso, norm, suelos, pres) + corregir_contradicciones(tracer, caso, suelos)
    tracer.emit(agent="verificador", kind="razonamiento", parent_id=root, status="ok" if not hall_cons else "advertencia",
                confidence=1.0, title="Supuestos entre agentes: " + ("consistentes" if not hall_cons else f"{len(hall_cons)} diferencias"),
                detail=f"Pisos={caso.pisos}, zona={norm.get('zona')}, suelo={suelos.get('suelo_probable')} (presupuesto usa {pres['entradas']['suelo']}).")

    # solo textos redactados por IA (los generados por código ya están controlados)
    textuales = [n for n in auditables if n.get("model") and n.get("detail")]
    sobre, llm_metrics = sobreafirmaciones(tracer, textuales, uso)
    tracer.emit(agent="verificador", kind="razonamiento", parent_id=root, model=(llm_metrics or {}).get("tier"),
                status="ok" if not sobre else "advertencia", metrics=llm_metrics, confidence=0.7,
                title="Promesas o certezas indebidas: " + ("ninguna" if not sobre else f"{len(sobre)} marcadas"),
                detail="La IA señaló frases que podrían sonar a promesa de seguridad o cumplimiento. Cada una se muestra con una redacción segura fija.")

    hallazgos = hall_citas + hall_arit + hall_cons + [
        {"severidad": "advertencia", "nodo_id": s["nodo_id"], "tipo": "sobreafirmacion",
         "problema": "Frase que puede sonar a promesa", "frase": s.get("frase", ""), "redaccion_segura": FRASE_SEGURA,
         "correccion_sugerida": FRASE_SEGURA} for s in sobre]
    for h in hallazgos:  # cada hallazgo cuelga del nodo auditado
        if h.get("frase"):
            detalle = f"Frase marcada: «{h['frase']}»\nRedacción segura: {h['redaccion_segura']}"
        else:
            detalle = f"{h['problema']}. Qué hacer: {h['correccion_sugerida']}"
        tracer.emit(agent="verificador", kind="alerta" if h["severidad"] != "critico" else "conflicto",
                    parent_id=h["nodo_id"], status=h["severidad"], title=h["problema"], detail=detalle)
    criticos = sum(h["severidad"] == "critico" for h in hallazgos)
    supuestos = pres.get("supuestos_sin_fuente", []) + (["Tipo de suelo (estimado por distrito, sin EMS)"] if suelos.get("suelo_probable") else [])
    confs = [n.get("confidence") for n in auditables if n.get("confidence") is not None and n["status"] in ("advertencia", "critico")]
    out = {"aprobado": criticos == 0, "hallazgos": hallazgos, "pct_evidencia_verificada": pct, "citas_ok": ok,
           "citas_total": total, "confianza_global": round(min(confs), 2) if confs else 0.5,
           "supuestos_sin_verificar": supuestos, "nodo_raiz": root}
    tracer.update(root, status="ok" if criticos == 0 else "critico",
                  detail=f"{len(hallazgos)} hallazgos ({criticos} críticos). Citas verificadas: {ok}/{total}.")
    out["metrics"] = uso.as_dict()
    return out
