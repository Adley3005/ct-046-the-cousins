"""Criterios del scraper: relevancia, temas, región y tipo. Funciones puras y deterministas (sin red ni IA).

Este es el archivo para ajustar QUÉ entra al feed. Cada decisión queda explicada en `Evaluacion.coincidencias`
y `Evaluacion.motivo`, que se guardan con la noticia.

Cómo se decide (en orden):
  1. Exclusión dura: el TÍTULO trata un tema ajeno (policial, deportes, farándula…)      → "excluida"
  2. Tema: debe tocar al menos un tema del dominio (núcleo, peligros o precios). Las
     palabras de contexto ("construcción", "obra", "vivienda") solas no bastan            → "fuera_de_tema"
  3. Puntaje: suma de pesos por término distinto; vale el doble si está en el título;
     cada categoría tiene tope; las señales de macroeconomía/gestión restan si no hay
     términos de núcleo. relevancia = puntaje / 10, entre 0 y 1                           → "baja_relevancia"
Los nombres de instituciones ("Ministerio de Vivienda, Construcción y Saneamiento", "Servicio Nacional de
Capacitación para la Industria de la Construcción", "Cámara Peruana de la Construcción") se reemplazan por su
sigla antes de puntuar: su nombre no es el tema de la noticia.
"""
import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass, field

UMBRAL_RELEVANCIA = 0.35
PUNTOS_POR_UNIDAD = 10.0  # relevancia = puntos / 10


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes, sin signos raros y con espacios simples (para comparar términos)."""
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r"[^\w\s.\-%]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# Nombres institucionales → sigla (se aplica sobre texto ya normalizado)
INSTITUCIONES = [
    (r"ministerio de vivienda,? construccion y saneamiento", "mvcs"),
    (r"servicio nacional de capacitacion para la industria de la construccion", "sencico"),
    (r"camara peruana de la construccion", "capeco"),
    (r"(ministerio|ministro|ministra|sector|sectores) de vivienda", "mvcs"),
    # trámite ITSE (locales y espectáculos), no trata de construir una vivienda
    (r"(inspectora?|inspeccion) tecnica de seguridad en edificaciones", "itse"),
    (r"pliego \d+ ?:? ?mvcs", "mvcs"),
    (r"\d+-\d{4}-vivienda", "dispositivo-mvcs"),  # número de norma: "183-2026-VIVIENDA" no es el tema
]


def _sin_instituciones(t: str) -> str:
    for patron, sigla in INSTITUCIONES:
        t = re.sub(patron, sigla, t)
    return t


# Términos sin tildes. "*" al final = prefijo (autoconstru* → autoconstrucción, autoconstruida…).
# Un término que empieza con "re:" es una expresión regular.
CATEGORIAS: dict[str, dict] = {
    "nucleo": {  # lo que le importa directamente a quien autoconstruye
        "peso": 3, "tope": 12,
        "terminos": [
            "autoconstru*", "construccion informal", "vivienda* informal*", "albanileria", "pandereta",
            "cimentacion*", "mecanica de suelos", "estudio* de suelos", "sismorresistent*", "antisismic*",
            "reglamento nacional de edificaciones", "rne", "norma tecnica", "re:\\be\\.? ?0[1-9]0\\b",
            "licencia* de edificacion", "licencia* de construccion", "maestro* de obra", "reforzamiento",
            "vivienda* segura*", "techo propio", "mivivienda", "bono familiar habitacional",
            "edificacion*", "construccion de vivienda*", "habilitacion* urbana*", "zonificacion",
            "concreto armado", "seguridad estructural", "vulnerabilidad sismica",
            "trabajador* de construccion", "trabajador* de la construccion", "obrero* de construccion",
            "vivienda* rural*", "mejoramiento de vivienda*", "reconstruccion de vivienda*",
            "reconstruccion con cambios",  # "reconstrucción" sola también se usa en deportes
        ],
    },
    "peligros": {  # amenazas al lote y a la vivienda
        "peso": 2, "tope": 8,
        "terminos": [
            "sismo*", "sismic*", "temblor*", "terremoto*", "tsunami*", "huaico*", "huayco*", "deslizamiento*", "inunda*",
            "desborde*", "derrumbe*", "colaps*", "licuefaccion", "fenomeno el nino", "el nino costero",
            "lluvia* intensa*", "intensa* lluvia*",
            "precipitacion*",  # así redactan INDECI y SENAMHI sus avisos de lluvias
            "peligro* geologico*", "movimiento* en masa", "zona* de riesgo", "zona* de alto riesgo",
            # sin siglas de instituciones (INDECI, IGP, INGEMMET…): cualquier nota suya entraría
            "damnificad*", "vivienda* afectad*", "alerta* de lluvia*", "aviso* meteorologico*",
            "vivienda* inhabitable*", "falla geologica",
        ],
    },
    "precios": {  # costo de construir
        "peso": 2, "tope": 6,
        "terminos": [
            "cemento", "acero", "fierro", "ladrillo*", "agregados", "materiales de construccion",
            "precio* de* material*", "iupc", "ipmc", "indice* unificado*", "indice de precios de materiales",
            "costo* de construccion", "costo* de la construccion",
        ],
    },
    "contexto": {  # sector, por sí solo no alcanza
        "peso": 1, "tope": 3,
        "terminos": [
            "construccion", "construir", "obra*", "vivienda*", "capeco", "sencico", "mvcs",
            "municipalidad*", "prevencion", "capacitacion", "certifica*", "infraestructura",
        ],
    },
}

# Señales de macroeconomía, gestión pública u otros sectores: restan si no hay términos de núcleo
PENALIZA = {
    "peso": -2, "tope": -6,
    "terminos": [
        "pbi", "crecimiento", "crecio", "crecera", "creceria", "habria crecido", "inversion publica", "mef",
        "inmobiliari*", "bolsa de valores", "exportacion*", "indecopi", "presupuesto institucional",
        "mayores ingresos", "transferencia* de partidas", "modificacion presupuestaria", "designa*",
        "encarga*", "viaje", "agua potable", "alcantarillado", "saneamiento", "feriado*", "elecciones",
        "criminalidad", "extorsion*", "cupos", "proinversion", "economia circular",
        "agricultor*", "productores", "cultivo*", "agrari*", "cosecha*", "ganader*",
    ],
}

# Una norma solo se marca para ingerir a la base de normas si es técnica (RNE / normas E.0xx)
NORMA_TECNICA = ["reglamento nacional de edificaciones", "rne", "norma* tecnica*", "re:\\be\\.? ?0[1-9]0\\b",
                 "sismorresistent*", "reglamento* de edificacion*"]

# Si el TÍTULO contiene alguno, la noticia no entra (temas ajenos)
EXCLUYE_TITULO = [
    "futbol", "deporte*", "farandula", "electoral", "asesinat*", "homicidio*", "detiene*", "detenido*",
    "robo*", "narcotrafico", "dengue", "concierto*", "horoscopo", "novela", "turistas", "turismo",
    "vacunacion", "examen de admision", "violencia contra la mujer", "onpe", "votacion",
    # Páginas de seguimiento ("Temblor en Perú HOY / EN VIVO", "último temblor"): se repiten en cada medio y
    # el dato oficial ya entra directo del catálogo del IGP
    "re:\\btemblor(es)? (en [a-z. ]+ )?(hoy|en vivo)\\b", "re:\\bultimos? (temblor|sismo)", "re:\\ben vivo\\b.*\\btemblor",
]

# Sismos y peligros de otros países: fuera, salvo que el título también mencione al Perú
EXTRANJERO = [
    "california", "re:\\bee\\.? ?uu\\b", "estados unidos", "mexico", "chile", "argentina", "colombia", "ecuador", "bolivia",
    "japon", "china", "indonesia", "filipinas", "turquia", "guatemala", "venezuela", "pacifico sur", "taiwan",
]
_PERU = ["peru", "peruan*", "lima", "callao"]

# Temas para filtrar en la web (mismo vocabulario que usaba el feed)
TEMAS = {
    "sismo": ["sismo*", "sismic*", "temblor*", "terremoto*", "sismorresistent*", "antisismic*", "re:\\be\\.? ?030\\b",
              "vulnerabilidad sismica", "tsunami*"],
    "suelos": ["suelo*", "cimentacion*", "mecanica de suelos", "ingemmet", "deslizamiento*", "huaico*", "huayco*",
               "movimiento* en masa", "licuefaccion", "peligro* geologico*", "re:\\be\\.? ?050\\b"],
    "normativa": ["rne", "reglamento*", "norma tecnica", "resolucion ministerial", "decreto supremo",
                  "decreto legislativo", "licencia*", "ordenanza*", "zonificacion", "re:\\be\\.? ?0[1-9]0\\b"],
    "vivienda": ["vivienda*", "autoconstru*", "techo propio", "mivivienda", "bono familiar habitacional"],
    "precios": ["precio*", "costo*", "iupc", "ipmc", "cemento", "acero", "fierro", "ladrillo*",
                "materiales de construccion"],
    "prevencion": ["prevencion", "peligro*", "riesgo*", "emergencia*", "inunda*", "desborde*", "lluvia*", "precipitacion*", "fenomeno el nino",
                   "indeci", "cenepred", "damnificad*", "reforzamiento", "vulnerabilidad*"],
    "capacitacion": ["capacita*", "maestro* de obra", "certifica*", "sencico"],
}

DEPARTAMENTOS = [
    "amazonas", "ancash", "apurimac", "arequipa", "ayacucho", "cajamarca", "callao", "cusco", "huancavelica",
    "huanuco", "ica", "junin", "la libertad", "lambayeque", "lima", "loreto", "madre de dios", "moquegua",
    "pasco", "piura", "puno", "san martin", "tacna", "tumbes", "ucayali",
]
CIUDADES = {  # ciudad o provincia frecuente → departamento
    "iquitos": "loreto", "chiclayo": "lambayeque", "trujillo": "la libertad", "huancayo": "junin",
    "moyobamba": "san martin", "tarapoto": "san martin", "chimbote": "ancash", "huaraz": "ancash",
    "pucallpa": "ucayali", "juliaca": "puno", "cajamarca": "cajamarca", "sullana": "piura", "talara": "piura",
    "chosica": "lima", "huaral": "lima", "canete": "lima", "huacho": "lima", "barranca": "lima",
    "puerto maldonado": "madre de dios", "abancay": "apurimac", "huamanga": "ayacucho", "chachapoyas": "amazonas",
    "cerro de pasco": "pasco", "ilo": "moquegua", "nasca": "ica", "pisco": "ica",
}
# Distritos de Lima Metropolitana y Callao con nombre inequívoco (se omiten "Independencia", "Santa Rosa", "Lima"…)
DISTRITOS_LIMA = [
    "ancon", "ate", "barranco", "brena", "carabayllo", "chaclacayo", "chorrillos", "cieneguilla", "comas",
    "el agustino", "jesus maria", "la molina", "la victoria", "lince", "los olivos", "lurigancho", "lurin",
    "magdalena del mar", "miraflores", "pachacamac", "pucusana", "pueblo libre", "puente piedra", "punta hermosa",
    "punta negra", "rimac", "san bartolo", "san borja", "san isidro", "san juan de lurigancho",
    "san juan de miraflores", "san luis", "san martin de porres", "san miguel", "santa anita",
    "santa maria del mar", "santiago de surco", "surquillo", "villa el salvador", "villa maria del triunfo",
    "bellavista", "carmen de la legua", "la perla", "la punta", "ventanilla", "mi peru", "cercado de lima",
]


def _patron(termino: str) -> str:
    if termino.startswith("re:"):
        return termino[3:]
    partes = [re.escape(p[:-1]) + r"\w*" if p.endswith("*") else re.escape(p) for p in termino.split(" ")]
    return r"(?<!\w)" + r"\s+".join(partes) + (r"" if termino.endswith("*") else r"(?!\w)")


_CACHE: dict[str, re.Pattern] = {}


def _re(termino: str) -> re.Pattern:
    if termino not in _CACHE:
        _CACHE[termino] = re.compile(_patron(termino))
    return _CACHE[termino]


def _coinciden(terminos: list[str], texto: str) -> list[str]:
    return [t for t in terminos if _re(t).search(texto)]


@dataclass
class Evaluacion:
    relevancia: float
    admitida: bool
    motivo: str                       # "ok" | "excluida" | "fuera_de_tema" | "baja_relevancia"
    coincidencias: dict = field(default_factory=dict)  # categoría → términos encontrados (explicación)
    temas: list = field(default_factory=list)
    region: str = "nacional"
    tipo: str = "noticia"             # "noticia" | "norma" | "sismo" (dato del catálogo IGP)
    requiere_ingesta_kb: bool = False


def evaluar(titulo: str, resumen: str = "", palabras_clave: str = "", es_norma: bool = False,
            umbral: float = UMBRAL_RELEVANCIA) -> Evaluacion:
    """Decide si una noticia/norma entra al feed y por qué. `es_norma` = viene de una fuente oficial de normas."""
    tit = _sin_instituciones(normalizar(titulo))
    cuerpo = _sin_instituciones(normalizar(f"{resumen} {palabras_clave}"))
    todo = f"{tit} {cuerpo}"
    temas = clasificar_temas(todo, es_norma)
    region = clasificar_region(f"{titulo} {resumen}")
    tipo = "norma" if es_norma else "noticia"

    excl = _coinciden(EXCLUYE_TITULO, tit)
    if excl:
        return Evaluacion(0.0, False, "excluida", {"excluye": excl}, temas, region, tipo)
    fuera = _coinciden(EXTRANJERO, tit)
    if fuera and not _coinciden(_PERU, tit) and clasificar_region(titulo) == "nacional":
        return Evaluacion(0.0, False, "extranjero", {"extranjero": fuera}, temas, region, tipo)

    puntos, coincidencias = 0.0, {}
    for nombre, cat in CATEGORIAS.items():
        en_titulo = _coinciden(cat["terminos"], tit)
        en_cuerpo = [t for t in _coinciden(cat["terminos"], cuerpo) if t not in en_titulo]
        if en_titulo or en_cuerpo:
            coincidencias[nombre] = en_titulo + en_cuerpo
        puntos += min(cat["tope"], cat["peso"] * (2 * len(en_titulo) + len(en_cuerpo)))

    if not any(k in coincidencias for k in ("nucleo", "peligros", "precios")):
        return Evaluacion(0.0, False, "fuera_de_tema", coincidencias, temas, region, tipo)

    if "nucleo" not in coincidencias:
        pen = _coinciden(PENALIZA["terminos"], todo)
        if pen:
            coincidencias["penaliza"] = pen
            puntos += max(PENALIZA["tope"], PENALIZA["peso"] * len(pen))

    relevancia = round(max(0.0, min(1.0, puntos / PUNTOS_POR_UNIDAD)), 2)
    admitida = relevancia >= umbral
    return Evaluacion(relevancia, admitida, "ok" if admitida else "baja_relevancia", coincidencias, temas, region,
                      tipo, requiere_ingesta_kb=es_norma and admitida and bool(_coinciden(NORMA_TECNICA, todo)))


MAGNITUD_MIN = 4.5   # ~11 sismos al mes en 2026 (con 4,0 eran ~32: demasiado ruido)
INTENSIDAD_MIN = 4   # …o los que se sintieron con intensidad IV o más (Mercalli), aunque sean menores
ROMANOS = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11}


def intensidad_maxima(texto: str | None) -> int:
    """'II-III Sechura' → 3; 'IV San Juan de Marcona' → 4; sin dato → 0."""
    return max((ROMANOS[x] for x in re.findall(r"\b(XI|X|IX|VIII|VII|VI|V|IV|III|II|I)\b", texto or "")), default=0)


def evaluar_sismo(titulo: str, magnitud: float, referencia: str = "", intensidad: str | None = None) -> Evaluacion:
    """Dato instrumental del catálogo oficial del IGP: entra por magnitud o intensidad, no por palabras clave.
    Relevancia 0,5 con M4,5, 0,8 con M5,5 y 1,0 desde M6,2 aprox."""
    imax = intensidad_maxima(intensidad)
    admitida = magnitud >= MAGNITUD_MIN or imax >= INTENSIDAD_MIN
    relevancia = round(max(0.5, min(1.0, 0.5 + (magnitud - MAGNITUD_MIN) * 0.3)), 2) if admitida else 0.0
    motivos = [f"magnitud {magnitud:g} (mínimo {MAGNITUD_MIN:g})"]
    if imax:
        motivos.append(f"intensidad máxima {intensidad} (entra desde IV)")
    return Evaluacion(relevancia, admitida, "ok" if admitida else "magnitud_menor",
                      {"dato": motivos + ["catálogo oficial del IGP"]},
                      ["sismo", "prevencion"], clasificar_region(referencia or titulo), "sismo")


def clasificar_temas(texto_normalizado: str, es_norma: bool = False) -> list[str]:
    temas = [tema for tema, terminos in TEMAS.items() if _coinciden(terminos, texto_normalizado)]
    if es_norma and "normativa" not in temas:
        temas.append("normativa")
    return temas or ["construccion"]


def clasificar_region(texto: str) -> str:
    """Departamento mencionado primero (por posición). Distritos de Lima/Callao → 'lima'. Si no hay, 'nacional'."""
    t = normalizar(texto)
    hallazgos = []  # (posición, región)
    for d in DISTRITOS_LIMA:
        m = _re(d).search(t)
        if m:
            hallazgos.append((m.start(), "lima"))
    for c, dep in CIUDADES.items():
        m = _re(c).search(t)
        if m:
            hallazgos.append((m.start(), dep))
    for dep in DEPARTAMENTOS:
        for m in _re(dep).finditer(t):
            # "san martin de porres" es Lima, no el departamento de San Martín
            if dep == "san martin" and t[m.end():m.end() + 10].startswith(" de porres"):
                continue
            hallazgos.append((m.start(), "lima" if dep == "callao" else dep))
            break
    return min(hallazgos)[1] if hallazgos else "nacional"


def titulo_normalizado(titulo: str) -> str:
    """Clave para deduplicar la misma noticia con distinta URL. Ignora números y meses para unir las páginas
    "en vivo" que solo cambian la fecha del título ("Temblor en Perú EN VIVO hoy, 4 de diciembre…")."""
    t = re.sub(r"[^a-z ]", " ", normalizar(titulo))
    t = re.sub(r"\b(" + "|".join(MESES) + r"|de|del|hoy)\b", " ", t)
    return " ".join(t.split())


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "setiembre",
         "octubre", "noviembre", "diciembre"]


def version_criterios() -> str:
    """Huella de los criterios: si cambian, se reconsideran los ítems descartados antes."""
    datos = [CATEGORIAS, PENALIZA, EXCLUYE_TITULO, INSTITUCIONES, UMBRAL_RELEVANCIA, PUNTOS_POR_UNIDAD,
             MAGNITUD_MIN, INTENSIDAD_MIN, EXTRANJERO]
    return hashlib.sha1(json.dumps(datos, sort_keys=True).encode()).hexdigest()[:10]
