"""Reglas duras y plantillas fijas. Todo texto que afirma riesgo, EMS o semáforo sale de aquí, no del LLM."""

CONF_SUELO_MAX = 0.35  # tope de confianza para cualquier nodo de suelos (el suelo es ESTIMADO)
FRASE_SEGURA = ("Estimación preliminar con datos públicos; confirmar con estudio de suelos y "
                "un ingeniero civil colegiado (CIP).")
RIESGOS_ALTOS = ("alto", "muy alto")


def requiere_ems(riesgo: str | None, pisos: int, suelo: str | None = None) -> bool:
    """Regla dura: EMS recomendado si pisos ≥ 3, riesgo ≥ medio, suelo blando o riesgo desconocido."""
    return pisos >= 3 or riesgo in ("medio", *RIESGOS_ALTOS) or suelo in ("S3", "S4") or riesgo is None


def cap_conf_suelos(conf: float | None) -> float | None:
    return None if conf is None else min(conf, CONF_SUELO_MAX)


def texto_suelos(riesgo: str, pisos: int, ems: bool, susceptibilidad: str | None, n_peligros: int) -> tuple[str, str]:
    """(título, detalle) del nodo de riesgo del terreno según (riesgo, pisos). Plantillas fijas."""
    ems_txt = "Estudio de suelos (EMS) RECOMENDADO" if ems else "Estudio de suelos (EMS) sugerido como buena práctica"
    titulo = f"Riesgo del terreno: {riesgo.upper()} · {ems_txt}"
    motivos = []
    if pisos >= 3:
        motivos.append(f"la vivienda tendrá {pisos} pisos")
    if riesgo in ("medio", *RIESGOS_ALTOS):
        motivos.append(f"el riesgo del terreno es {riesgo}")
    base = (f"Mapa regional de INGEMMET: susceptibilidad {susceptibilidad or 'sin dato'} a movimientos en masa y "
            f"{n_peligros} peligro(s) geológico(s) registrado(s) cerca del punto. Clasificación del terreno: {riesgo}. ")
    if ems:
        base += f"Se RECOMIENDA un Estudio de Mecánica de Suelos antes de diseñar porque {' y '.join(motivos) or 'el suelo es solo estimado'}. "
    else:
        base += "Con 1 o 2 pisos y riesgo bajo, el EMS no es exigido por esta regla, pero es buena práctica para conocer el suelo real. "
    return titulo, base + FRASE_SEGURA


def coherencia(informe: dict, textos: list[str]) -> list[str]:
    """Chequeo determinista riesgo ↔ pisos ↔ EMS ↔ semáforo. Devuelve la lista de contradicciones (vacía = OK)."""
    errores = []
    pisos = informe["input"]["pisos"]
    s = informe["suelos"]
    riesgo, ems, color = s.get("riesgo"), s.get("requiere_EMS"), informe["semaforo"]
    if ems != requiere_ems(riesgo, pisos, s.get("suelo_probable")):
        errores.append(f"EMS={ems} no corresponde a riesgo={riesgo}, pisos={pisos}")
    if ems and any("opcional" in t.lower() and ("ems" in t.lower() or "estudio de suelos" in t.lower()) for t in textos):
        errores.append("Un texto dice 'EMS opcional' cuando el EMS es recomendado")
    if color == "verde" and (ems or riesgo != "bajo" or not informe["verificacion"]["aprobado"]):
        errores.append(f"Semáforo verde incompatible (EMS={ems}, riesgo={riesgo}, aprobado={informe['verificacion']['aprobado']})")
    if riesgo in RIESGOS_ALTOS and color != "rojo":
        errores.append(f"Riesgo {riesgo} exige semáforo rojo (hay {color})")
    if color == "rojo" and riesgo not in RIESGOS_ALTOS:
        errores.append(f"Semáforo rojo sin riesgo alto (riesgo={riesgo})")
    if (s.get("suelo_confianza") or 0) > CONF_SUELO_MAX:
        errores.append(f"Confianza del suelo {s.get('suelo_confianza')} > {CONF_SUELO_MAX}")
    return errores
