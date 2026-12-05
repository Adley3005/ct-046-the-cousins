"""Agente PRESUPUESTO: rangos (no cifras exactas) con ratios declarados en kb/presupuesto/ratios.csv.

Cálculo 100 % determinista (este módulo). El LLM (tier rápido) solo redacta la explicación a partir de las cifras.
Valores oficiales: Cuadro de Valores Unitarios Oficiales de Edificación 2026 (al 31-dic-2025) ajustado con los
IUPC de Lima (base dic-2025=100). Todo lo que no tiene fuente se marca "supuesto del equipo".
"""
import json

from app.agents.common import KB, Caso, Uso, parse_json, read_csv
from app.agents.trace import Tracer
from app.llm import LLMError, complete


def cargar_ratios() -> dict[str, dict]:
    return {r["id"]: {**r, "min": float(r["min"]), "max": float(r["max"])} for r in read_csv(KB / "presupuesto" / "ratios.csv")}


def factor_iupc() -> tuple[float | None, dict]:
    """Promedio ponderado de los IUPC de Lima (pesos = supuesto del equipo). None si no hay datos."""
    try:
        indices = {r["codigo"]: r for r in read_csv(KB / "presupuesto" / "iupc_lima.csv")}
        pesos = read_csv(KB / "presupuesto" / "iupc_pesos.csv")
    except FileNotFoundError:
        return None, {}
    total = sum(float(p["peso"]) * float(indices[p["codigo"]]["indice"]) for p in pesos) / 100
    meta = next(iter(indices.values()))
    return round(total, 4), {"mes": meta["mes"], "base": meta["base"], "area": meta["area"], "fuente": meta["fuente"],
                             "url": meta["url"], "indices": {k: float(v["indice"]) for k, v in indices.items()}}


def calcular(caso: Caso, suelo: str, riesgo: str | None, requiere_ems: bool, ratios: dict, f_iupc: float | None) -> dict:
    """Escenarios en soles. Fórmulas explícitas para que el verificador las recalcule por su cuenta."""
    r = ratios
    f = f_iupc or 1.0
    area = [caso.area_m2 * caso.pisos * r["techado_por_piso"]["min"], caso.area_m2 * caso.pisos * r["techado_por_piso"]["max"]]
    estructura_m2 = r["cvu_muros_C"]["min"] + r["cvu_techos_C"]["min"]
    m2 = [estructura_m2 + r["cvu_acabados_F_E"]["min"], estructura_m2 + r["cvu_acabados_F_E"]["max"]]
    base = [area[0] * m2[0] * f * (1 + r["margen_mercado"]["min"]), area[1] * m2[1] * f * (1 + r["margen_mercado"]["max"])]
    cim = r.get(f"cimentacion_{suelo}", r["cimentacion_S2"])
    share = [estructura_m2 / m2[0], estructura_m2 / m2[1]]
    cimentacion = [base[0] * share[0] * cim["min"], base[1] * share[1] * cim["max"]]
    diseno = [base[0] * r["diseno_cip"]["min"], base[1] * r["diseno_cip"]["max"]]
    ems = [r["ems"]["min"], r["ems"]["max"]]
    extra_riesgo = ([base[0] * r["riesgo_alto_extra"]["min"], base[1] * r["riesgo_alto_extra"]["max"]]
                    if riesgo in ("alto", "muy alto") else [0.0, 0.0])
    supervision = [base[0] * r["supervision_obra"]["min"], base[1] * r["supervision_obra"]["max"]]
    minimo = [base[i] + cimentacion[i] + diseno[i] + (ems[i] if requiere_ems else 0) for i in (0, 1)]
    preventivo = [base[i] + cimentacion[i] + diseno[i] + ems[i] + supervision[i] + extra_riesgo[i] for i in (0, 1)]
    no_prevenir = [base[0] * (1 + r["no_prevenir_reparacion"]["min"]), base[1] * (1 + r["no_prevenir_reconstruccion"]["max"])]

    def rng(x):
        return [round(x[0], -3), round(x[1], -3)]

    return {
        "entradas": {"area_m2": caso.area_m2, "pisos": caso.pisos, "suelo": suelo, "riesgo": riesgo,
                     "requiere_EMS": requiere_ems, "factor_iupc": f},
        "area_techada_m2": [round(a, 1) for a in area], "valor_m2_soles": [round(x, 2) for x in m2],
        "costo_base": rng(base), "cimentacion": rng(cimentacion), "diseno_cip": rng(diseno), "ems": rng(ems),
        "supervision": rng(supervision),
        "extra_riesgo": rng(extra_riesgo),
        "escenarios": [
            {"nombre": "Mínimo legal", "min_soles": rng(minimo)[0], "max_soles": rng(minimo)[1],
             "supuestos": ["Obra + cimentación según suelo + diseño firmado por profesional"
                           + (" + EMS (obligatorio/recomendado para tu caso)" if requiere_ems else "")]},
            {"nombre": "Preventivo recomendado", "min_soles": rng(preventivo)[0], "max_soles": rng(preventivo)[1],
             "supuestos": ["Mínimo legal + EMS siempre + supervisión de obra por un profesional colegiado"
                           + (" + medidas por peligro geológico alto" if extra_riesgo[1] else "")]},
            {"nombre": "Riesgo de no prevenir (ilustrativo)", "min_soles": rng(no_prevenir)[0], "max_soles": rng(no_prevenir)[1],
             "supuestos": ["Construir sin diseño ni EMS y luego reparar (30 %) o reconstruir (130 %) tras un sismo. Ilustrativo, no es predicción."]},
        ],
    }


def comparar_disponible(escenarios: list[dict], monto: float | None) -> list[dict]:
    if monto is None:
        return escenarios

    resultado = []
    for escenario in escenarios:
        if escenario["nombre"] not in ("Mínimo legal", "Preventivo recomendado"):
            resultado.append(escenario)
            continue

        minimo, maximo = escenario["min_soles"], escenario["max_soles"]
        if monto < minimo:
            comparacion = {"estado": "debajo", "diferencia_soles": minimo - monto}
        elif monto > maximo:
            comparacion = {"estado": "encima", "diferencia_soles": monto - maximo}
        else:
            comparacion = {"estado": "dentro"}
        resultado.append({**escenario, "comparacion": comparacion})
    return resultado


def run(caso: Caso, tracer: Tracer, parent_id: str, suelos_ctx: dict | None = None, ronda: int = 1) -> dict:
    uso = Uso()
    ratios = cargar_ratios()
    f_iupc, iupc_meta = factor_iupc()
    suelo = (suelos_ctx or {}).get("suelo_probable") or "S1"
    supone_suelo = not (suelos_ctx or {}).get("suelo_probable")
    riesgo = (suelos_ctx or {}).get("riesgo")
    requiere_ems = (suelos_ctx or {}).get("requiere_EMS")
    if requiere_ems is None:
        requiere_ems = caso.pisos >= 3
    root = tracer.emit(agent="presupuesto", kind="plan", parent_id=parent_id, status="corriendo",
                       title="Presupuesto: rangos de costo" + (" (recalculado con suelo)" if ronda > 1 else ""),
                       detail=("Estimo rangos con valores oficiales por m² y el índice de precios del INEI. "
                               + ("Aún no conozco el suelo: supongo S1 (sin ajuste de cimentación)." if supone_suelo else f"Uso suelo {suelo}.")))
    supuestos = [r for r in ratios.values() if r["verificado"] != "si"]
    tracer.emit(agent="presupuesto", kind="herramienta", parent_id=root, status="ok",
                title="Valores oficiales por m² (CVU 2026, Lima)",
                detail=("Muros y columnas de albañilería confinada + techo aligerado (categoría C) + acabados básicos (F a E). "
                        "Es el valor oficial de edificación, no un precio de mercado."),
                confidence=0.8,
                evidence=[{"source": ratios[k]["fuente"], "locator": ratios[k]["concepto"][:90],
                           "url": ratios[k]["url"], "quote": f"{ratios[k]['min']:.2f}" + (f" – {ratios[k]['max']:.2f}" if ratios[k]['max'] != ratios[k]['min'] else "")}
                          for k in ("cvu_muros_C", "cvu_techos_C", "cvu_acabados_F_E")])
    if f_iupc:
        tracer.emit(agent="presupuesto", kind="herramienta", parent_id=root, status="ok",
                    title=f"Ajuste por índice INEI: ×{f_iupc:.3f} ({iupc_meta['mes']}, base {iupc_meta['base']})",
                    detail=(f"IUPC del {iupc_meta['area']} ({iupc_meta['fuente']}). Promedio ponderado de mano de obra, cemento, "
                            "ladrillo, acero, agregados e IPC. Los pesos son un supuesto del equipo."),
                    confidence=0.6,
                    evidence=[{"source": iupc_meta["fuente"], "locator": f"Art. 1, {iupc_meta['area']}, mes {iupc_meta['mes']}",
                               "url": iupc_meta["url"],
                               "quote": "; ".join(f"{k}: {v:.2f}" for k, v in iupc_meta["indices"].items())}])
    else:
        tracer.emit(agent="presupuesto", kind="alerta", parent_id=root, status="advertencia",
                    title="No pude obtener el índice INEI: sin ajuste", detail="Se usa el valor oficial sin actualizar.")

    calc = calcular(caso, suelo, riesgo, requiere_ems, ratios, f_iupc)
    calc["supuestos_sin_fuente"] = [r["concepto"] for r in supuestos]
    calc["indice_inei"] = {"factor": f_iupc, **iupc_meta} if f_iupc else None

    confianza = 0.45 if supuestos else 0.6
    if supone_suelo:
        confianza = min(confianza, 0.35)
    texto, metrics = _explicar(caso, calc, uso)
    for esc, status in zip(calc["escenarios"], ("ok", "ok", "advertencia")):
        tracer.emit(agent="presupuesto", kind="razonamiento", parent_id=root, status=status,
                    title=f"{esc['nombre']}: S/ {esc['min_soles']:,.0f} – {esc['max_soles']:,.0f}".replace(",", " "),
                    detail=" ".join(esc["supuestos"]), confidence=confianza)
    tracer.emit(agent="presupuesto", kind="alerta", parent_id=root, status="advertencia",
                title=f"{len(supuestos)} supuestos del equipo sin fuente verificable", confidence=confianza,
                detail="Sin fuente verificable (bajan la confianza): " + "; ".join(calc["supuestos_sin_fuente"]))
    tracer.update(root, status="ok", model="rapido" if metrics else None, metrics=metrics,
                  detail=(texto or "Rangos calculados con valores oficiales y supuestos declarados.")
                  + f" Área techada estimada: {calc['area_techada_m2'][0]:.0f}–{calc['area_techada_m2'][1]:.0f} m².")
    calc["confianza"] = confianza
    calc["nodo_raiz"] = root
    calc["metrics"] = uso.as_dict()
    return calc


def _explicar(caso: Caso, calc: dict, uso: Uso) -> tuple[str | None, dict | None]:
    datos = {"caso": caso.resumen(), "escenarios": calc["escenarios"], "suelo": calc["entradas"]["suelo"]}
    msgs = [{"role": "system", "content": (
        "Explica a una familia (no ingenieros) en 2 frases qué significan estos rangos de costo. Usa SOLO los datos dados, "
        "no inventes cifras nuevas ni prometas nada. Responde JSON: {\"explicacion\": str}")},
        {"role": "user", "content": json.dumps(datos, ensure_ascii=False)}]
    try:
        r = complete(msgs, "rapido", max_tokens=600, json_mode=True, timeout=30)
        uso.add(r)
        return parse_json(r.text).get("explicacion"), r.trace_metrics()
    except (LLMError, ValueError):
        return None, None
