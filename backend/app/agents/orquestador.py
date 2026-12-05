"""ORQUESTADOR: plan → normativo + suelos + presupuesto en paralelo → conflicto/relanzamiento → verificador → veredicto.

El semáforo se decide por reglas (código). El LLM (tier fuerte) redacta resumen, acciones y "qué no sabemos"
a partir de los resultados ya verificados; su texto pasa además un filtro determinista de promesas.
"""
import asyncio
import json
import re
import time

from app.agents import normativo, presupuesto, suelos, verificador
from app.agents.common import CIP_AVISO, ROOT, Caso, Uso, parse_json
from app.agents.reglas import CONF_SUELO_MAX, coherencia
from app.agents.trace import Tracer
from app.llm import LLMError, complete

OUT = ROOT / "out"
SEMAFORO_STATUS = {"verde": "ok", "amarillo": "advertencia", "rojo": "critico"}


def semaforo(suelos_r: dict, verif: dict) -> tuple[str, list[str]]:
    """Reglas explícitas. Un hallazgo crítico del verificador impide el verde."""
    razones = []
    riesgo = suelos_r.get("riesgo")
    if riesgo in ("alto", "muy alto"):
        return "rojo", [f"Riesgo del terreno {riesgo}"]
    if riesgo is None:
        razones.append("No se pudo evaluar el terreno")
    if riesgo == "medio":
        razones.append("Riesgo del terreno medio")
    if suelos_r.get("requiere_EMS"):
        razones.append("Se necesita Estudio de Mecánica de Suelos antes de diseñar")
    if not verif["aprobado"]:
        razones.append("El verificador encontró problemas críticos")
    if suelos_r.get("suelo_probable") in ("S3", "S4"):
        razones.append(f"Suelo probable {suelos_r['suelo_probable']} (blando)")
    return ("amarillo" if razones else "verde"), razones or ["Terreno de riesgo bajo y citas verificadas"]


REEMPLAZOS = [  # (patrón, reemplazo) que conservan la gramática; orientación preventiva, no promesa
    (r"\bgarantizar\b", "procurar"), (r"\bgarantiza\b", "busca"), (r"\bgarantizan\b", "buscan"),
    (r"\bgarantic(e|en)\b", r"procur\1"), (r"\bgarantizar(á|án)\b", r"procurar\1"),
    (r"\basegúrate de\b", "procura"), (r"\baseg[uú]rese de\b", "procure"), (r"\basegurar(se)?\b", "procurar"),
    (r"\basegura\b", "procura"), (r"\baseguran\b", "procuran"), (r"\basegur(e|en)\b", r"procur\1"),
    (r"\basegurar(á|án)\b", r"procurar\1"),
    (r"\baprobar\b", "revisar"), (r"\baprueba\b", "revisa"), (r"\baprueban\b", "revisan"), (r"\bapruebe(n?)\b", r"revise\1"),
    (r"\baprobar(á|án)\b", r"revisar\1"),
    (r"\bcertificar\b", "evaluar"), (r"\bcertifica\b", "evalúa"), (r"\bcertifican\b", "evalúan"),
    (r"\bcertifique(n?)\b", r"evalúe\1"), (r"\bcertificar(á|án)\b", r"evaluar\1"),
    (r"\bcumple[ns]?\b", "podría cumplir (a confirmar con un CIP)"), (r"\bcumplirá\b", "podría cumplir (a confirmar con un CIP)"),
    (r"\baprobad([oa]s?)\b", r"revisad\1 por la municipalidad"), (r"\bsegur[oa]s?\b", "menos vulnerable"),
    (r"\bsin riesgo\b", "con menor riesgo"), (r"\bresistirá\b", "debería resistir mejor"),
]


def _limpiar(texto: str) -> str:
    """Filtro determinista final de promesas en el texto del veredicto (además del verificador)."""
    if not texto:
        return texto
    def _con_mayuscula(nuevo):
        def f(m):
            r = m.expand(nuevo)
            return r[:1].upper() + r[1:] if m.group(0)[:1].isupper() else r
        return f

    for patron, nuevo in REEMPLAZOS:
        texto = re.sub(patron, _con_mayuscula(nuevo), texto, flags=re.I)
    return texto


def _veredicto_llm(caso: Caso, color: str, razones: list[str], norm: dict, suelos_r: dict, pres: dict, verif: dict,
                   uso: Uso) -> tuple[dict, dict | None]:
    hechos = {
        "caso": caso.resumen(), "semaforo": color, "razones": razones,
        "zona_sismica": norm.get("zona"), "requisitos": [f"{r['tema']}: {r['requisito']} ({r['norma']} {r['locator'].split(' —')[0]})" for r in norm["requisitos"]],
        "terreno": {k: suelos_r.get(k) for k in ("susceptibilidad", "riesgo", "suelo_probable", "requiere_EMS")},
        "peligros": [f"{p['peligro'] or p['tipo']} grado {p['grado']}" for p in suelos_r.get("peligros", [])][:3],
        "presupuesto": [f"{e['nombre']}: S/ {e['min_soles']:,.0f} – {e['max_soles']:,.0f}" for e in pres["escenarios"]],
        "verificacion": {"citas": f"{verif['citas_ok']}/{verif['citas_total']}", "hallazgos": len(verif["hallazgos"])},
        "supuestos_sin_verificar": verif["supuestos_sin_verificar"],
        "glosario": {"EMS": "Estudio de Mecánica de Suelos", "ITS": "Informe Técnico de Suelos",
                     "CIP": "ingeniero civil colegiado", "RNE": "Reglamento Nacional de Edificaciones"},
    }
    msgs = [{"role": "system", "content": (
        "Eres el orquestador de un consultor PREVENTIVO de autoconstrucción en Perú. Escribe para una familia, no ingenieros. "
        "Usa SOLO los hechos del JSON: no inventes normas, cifras, siglas ni lugares; usa el glosario para las siglas y nunca les des otro significado. No incluyas fórmulas ni símbolos. "
        "Las acciones son pasos que la familia puede hacer (contratar un CIP, hacer el EMS, tramitar la licencia, supervisar la obra, ajustar el presupuesto), "
        "NO especificaciones técnicas (espesores, factores, tipos de cimentación, refuerzos): eso lo decide el CIP. No prometas que la casa será segura ni que cumple: "
        "es orientación preventiva y la decisión es de la persona. Responde JSON: "
        "{\"resumen\": str (máx. 60 palabras), \"acciones\": [{\"prioridad\": 1..5, \"accion\": str, \"por_que\": str}] (3 a 5, "
        "ordenadas por prioridad, la 1 la más urgente), \"que_no_sabemos\": [str] (2 a 4)}")},
        {"role": "user", "content": json.dumps(hechos, ensure_ascii=False)}]
    try:
        r = complete(msgs, "fuerte", max_tokens=2000, json_mode=True, timeout=90)
        uso.add(r)
        data = parse_json(r.text)
        acciones = sorted(data.get("acciones", []), key=lambda a: a.get("prioridad", 9))[:5]
        if len(acciones) >= 3 and data.get("resumen"):
            return {"resumen": data["resumen"], "acciones": acciones, "que_no_sabemos": data.get("que_no_sabemos", [])[:4]}, r.trace_metrics()
    except (LLMError, ValueError):
        pass
    # respaldo determinista
    acciones = [{"prioridad": 1, "accion": "Contrata un ingeniero civil colegiado (CIP) para el diseño estructural",
                 "por_que": "La zona 4 exige diseño sismorresistente profesional."}]
    if suelos_r.get("requiere_EMS"):
        acciones.append({"prioridad": 2, "accion": "Haz un Estudio de Mecánica de Suelos (EMS) antes de diseñar",
                         "por_que": "El tipo de suelo es solo estimado y define la cimentación."})
    acciones.append({"prioridad": len(acciones) + 1, "accion": "Tramita la licencia de edificación en tu municipalidad",
                     "por_que": "Permite revisar el diseño antes de construir."})
    return {"resumen": f"Semáforo {color}: " + "; ".join(razones) + ".", "acciones": acciones,
            "que_no_sabemos": ["El tipo de suelo real del lote", "El estado de la obra si ya empezó"]}, None


async def run(caso: Caso, tracer: Tracer) -> dict:
    t0 = time.perf_counter()
    uso = Uso()
    q = tracer.emit(agent="orquestador", kind="pregunta", parent_id=None, status="ok",
                    title=caso.resumen()[:80],
                    detail=f"Caso recibido: {caso.resumen()}" + (f", presupuesto S/ {caso.presupuesto_soles:,.0f}" if caso.presupuesto_soles is not None else "") + ".")
    plan = tracer.emit(agent="orquestador", kind="plan", parent_id=q, status="ok",
                       title="Plan: normas, terreno y costos en paralelo; luego verificación",
                       detail="Consulto a la vez al agente normativo, al de suelos y al de presupuesto. Si el terreno cambia los supuestos, relanzo y lo marco como conflicto.")

    norm_r, suelos_r, pres_r = await asyncio.gather(
        asyncio.to_thread(normativo.run, caso, tracer, plan),
        asyncio.to_thread(suelos.run, caso, tracer, plan),
        asyncio.to_thread(presupuesto.run, caso, tracer, plan))
    por_agente = {"normativo": norm_r["metrics"], "suelos": suelos_r["metrics"], "presupuesto": pres_r["metrics"]}

    # Conflicto: el terreno cambia lo que pide la norma y lo que cuesta
    relanzar_norm = suelos_r.get("riesgo") in ("medio", "alto", "muy alto")
    relanzar_pres = relanzar_norm or (suelos_r.get("suelo_probable") and suelos_r["suelo_probable"] != pres_r["entradas"]["suelo"]) \
        or (suelos_r.get("requiere_EMS") is not None and suelos_r["requiere_EMS"] != pres_r["entradas"]["requiere_EMS"])
    conflictos = 0
    if relanzar_norm or relanzar_pres:
        conflictos = 1
        cambios = []
        if relanzar_pres:
            cambios.append(f"el presupuesto suponía suelo {pres_r['entradas']['suelo']}; suelos estima {suelos_r.get('suelo_probable')}"
                           + (f" y riesgo {suelos_r['riesgo']}" if suelos_r.get("riesgo") else ""))
        if relanzar_norm:
            cambios.append(f"el riesgo {suelos_r['riesgo']} del terreno exige revisar normas de cimentación y taludes")
        c = tracer.emit(agent="orquestador", kind="conflicto", parent_id=suelos_r["nodo_raiz"], status="critico" if relanzar_norm else "advertencia",
                        title="El terreno cambia los supuestos: relanzo " + " y ".join(
                            x for x, f in (("normativo", relanzar_norm), ("presupuesto", relanzar_pres)) if f),
                        detail="Qué cambió: " + "; ".join(cambios) + ".")
        tareas = []
        if relanzar_norm:
            tareas.append(asyncio.to_thread(normativo.run, caso, tracer, c, suelos_r, 2))
        if relanzar_pres:
            tareas.append(asyncio.to_thread(presupuesto.run, caso, tracer, c, suelos_r, 2))
        res = await asyncio.gather(*tareas)
        if relanzar_norm:
            norm2 = res.pop(0)
            norm_r = {**norm2, "requisitos": norm_r["requisitos"] + norm2["requisitos"],
                      "zona": norm2.get("zona") or norm_r.get("zona")}
            por_agente["normativo"] = _sum(por_agente["normativo"], norm2["metrics"])
        if relanzar_pres:
            pres2 = res.pop(0)
            por_agente["presupuesto"] = _sum(por_agente["presupuesto"], pres2["metrics"])
            pres_r = pres2

    verif = await asyncio.to_thread(verificador.run, caso, tracer, plan, norm_r, suelos_r, pres_r)
    por_agente["verificador"] = verif["metrics"]

    color, razones = semaforo(suelos_r, verif)
    uso = Uso()  # métricas propias del orquestador (redacción del veredicto)
    texto, llm_metrics = await asyncio.to_thread(_veredicto_llm, caso, color, razones, norm_r, suelos_r, pres_r, verif, uso)
    # Resumen por plantilla (reglas), no texto libre del LLM
    ems_txt = ("Estudio de suelos (EMS) RECOMENDADO" if suelos_r.get("requiere_EMS")
               else "Estudio de suelos (EMS) sugerido como buena práctica")
    texto["resumen"] = (f"Semáforo {color.upper()}. Terreno: riesgo {suelos_r.get('riesgo') or 'sin evaluar'}; "
                        f"{caso.pisos} piso(s); {ems_txt}. Motivo: {'; '.join(razones)}. "
                        f"Citas verificadas: {verif['citas_ok']}/{verif['citas_total']}.")
    for a in texto["acciones"]:
        a["accion"], a["por_que"] = _limpiar(a["accion"]), _limpiar(a["por_que"])
    texto["que_no_sabemos"] = [_limpiar(x) for x in texto["que_no_sabemos"]]
    if not any("cip" in a["accion"].lower() or "ingenier" in a["accion"].lower() for a in texto["acciones"]):
        texto["acciones"].insert(0, {"prioridad": 1, "accion": "Contrata un ingeniero civil colegiado (CIP) para el diseño estructural",
                                     "por_que": "Solo un profesional puede diseñar y firmar los planos de tu vivienda."})
    if suelos_r.get("requiere_EMS") and not any("suelo" in a["accion"].lower() or "ems" in a["accion"].lower() for a in texto["acciones"]):
        texto["acciones"].insert(0, {"prioridad": 1, "accion": "Haz un Estudio de Mecánica de Suelos (EMS) antes de diseñar",
                                     "por_que": "Es RECOMENDADO para tu caso: el tipo de suelo es solo estimado."})
    for i, a in enumerate(texto["acciones"][:5], 1):
        a["prioridad"] = i
    texto["acciones"] = texto["acciones"][:5]
    por_agente["orquestador"] = uso.as_dict()
    acciones_txt = " ".join(f"{a['prioridad']}) {a['accion']}." for a in texto["acciones"])
    tracer.emit(agent="orquestador", kind="veredicto", parent_id=verif["nodo_raiz"], status=SEMAFORO_STATUS[color],
                model=(llm_metrics or {}).get("tier"), metrics=llm_metrics, human_decision_needed=True,
                confidence=verif["confianza_global"],
                title=f"{color.upper()}: " + razones[0][:70],
                detail=f"{texto['resumen']} Acciones: {acciones_txt} {CIP_AVISO}")

    total = {k: sum(m.get(k, 0) for m in por_agente.values()) for k in ("tokens_in", "tokens_out", "cost_usd")}
    informe = {
        "id": tracer.run_id, "input": caso.__dict__, "semaforo": color, "razones": razones,
        "resumen": texto["resumen"], "acciones": texto["acciones"], "que_no_sabemos": texto["que_no_sabemos"],
        "verificacion": {k: verif[k] for k in ("aprobado", "hallazgos", "pct_evidencia_verificada", "citas_ok", "citas_total",
                                                "confianza_global", "supuestos_sin_verificar")},
        "normativo": {"zona": norm_r.get("zona"), "requisitos": norm_r["requisitos"]},
        "suelos": {k: v for k, v in suelos_r.items() if k not in ("metrics", "nodo_raiz")},
        "presupuesto": {
            **{k: v for k, v in pres_r.items() if k not in ("metrics", "nodo_raiz")},
            "escenarios": presupuesto.comparar_disponible(pres_r["escenarios"], caso.presupuesto_soles),
        },
        "conflictos_detectados": conflictos,
        "metrics": {"total_ms": round((time.perf_counter() - t0) * 1000), **{k: round(v, 6) if k == "cost_usd" else v for k, v in total.items()},
                    "por_agente": por_agente},
        "aviso": CIP_AVISO,
    }
    informe["suelos"]["suelo_confianza"] = min(informe["suelos"].get("suelo_confianza") or 0, CONF_SUELO_MAX)
    # Chequeo determinista de coherencia: si falla, NO se emite el informe
    textos = [f"{n['title']} {n.get('detail', '')}" for n in tracer.nodes.values()]
    textos += [informe["resumen"]] + [f"{a['accion']} {a['por_que']}" for a in informe["acciones"]]
    errores = coherencia(informe, textos)
    if errores:
        tracer.emit(agent="orquestador", kind="alerta", parent_id=verif["nodo_raiz"], status="error",
                    title="Chequeo de coherencia FALLÓ: informe no emitido", detail=" | ".join(errores))
        tracer.close({"id": tracer.run_id, "message": "Chequeo de coherencia falló: " + " | ".join(errores)})
        raise RuntimeError("Chequeo de coherencia falló: " + " | ".join(errores))
    tracer.emit(agent="orquestador", kind="razonamiento", parent_id=verif["nodo_raiz"], status="ok", confidence=1.0,
                title="Chequeo de coherencia: riesgo, pisos, EMS y semáforo concuerdan",
                detail=f"Riesgo {suelos_r.get('riesgo')}, {caso.pisos} piso(s), EMS {'recomendado' if suelos_r.get('requiere_EMS') else 'no exigido'}, semáforo {color}.")
    (OUT / f"informe-{tracer.run_id}.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    tracer.close({"id": tracer.run_id, "semaforo": color})
    return informe


def _sum(a: dict, b: dict) -> dict:
    return {k: (a.get(k, 0) + b.get(k, 0)) for k in set(a) | set(b)}
