"""Fuentes del scraper y lectores de cada formato. Sin IA.

Orden de preferencia (FUENTES.md): sitemap de noticias / RSS / listado HTML → página del artículo solo si falta
el resumen o la fecha. Una fecha que no se puede verificar NO se inventa: el ítem queda sin fecha y se descarta.
"""
import html as html_lib
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

LIMA = timezone(timedelta(hours=-5))
MAX_RESUMEN = 280
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "n": "http://www.google.com/schemas/sitemap-news/0.9"}
MESES = {"enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
         "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12}
RESUMEN_BASURA = re.compile(r"^\s*(fotos?|videos?|lee también|leer más|https?://|www\.)", re.I)


ORIGENES = {
    "estado": "Entidad pública",          # comunicación institucional (gob.pe)
    "medio_estatal": "Medio estatal",     # El Peruano, Andina (Editora Perú)
    "medio_privado": "Medio privado",
    "monitoreo": "Dato de monitoreo",     # catálogo instrumental (IGP), no nota de prensa
}


@dataclass
class Fuente:
    id: str
    nombre: str
    formato: str                 # "news_sitemap" | "rss" | "gobpe" | "igp_sismos"
    url: str
    origen: str = "estado"       # clave de ORIGENES
    es_norma: bool = False       # fuente oficial de normas → tipo "norma"
    max_candidatos: int = 80     # ítems leídos del sitemap/RSS/listado
    max_articulos: int = 12      # páginas de artículo que se abren por corrida (cortesía)


def _gob(slug: str, nombre: str, **kw) -> Fuente:
    return Fuente(slug, nombre, "gobpe", f"https://www.gob.pe/institucion/{slug}/noticias", "estado", **kw)


_ARC = "/arc/outboundfeeds/rss/?outputType=xml"  # RSS de los diarios con plataforma Arc (Gestión, El Comercio)

FUENTES = [
    # Datos de monitoreo
    Fuente("igp_sismos", "IGP — sismos reportados", "igp_sismos",
           "https://ultimosismo.igp.gob.pe/api/ultimo-sismo/ajaxb/{anio}", "monitoreo"),
    # Entidades públicas (gob.pe): vivienda, construcción y peligros
    _gob("sencico", "SENCICO"),
    Fuente("vivienda", "Ministerio de Vivienda", "gobpe", "https://www.gob.pe/institucion/vivienda/noticias"),
    Fuente("vivienda_normas", "Ministerio de Vivienda — normas", "gobpe",
           "https://www.gob.pe/institucion/vivienda/normas-legales", es_norma=True),
    _gob("indeci", "INDECI", max_articulos=8),
    _gob("cenepred", "CENEPRED", max_articulos=8),
    _gob("ingemmet", "INGEMMET", max_articulos=8),
    _gob("igp", "IGP", max_articulos=8),
    _gob("senamhi", "SENAMHI", max_articulos=8),
    # Medios estatales
    Fuente("elperuano", "El Peruano", "news_sitemap", "https://elperuano.pe/news-sitemap.xml", "medio_estatal"),
    Fuente("andina", "Andina", "rss", "https://andina.pe/agencia/rss/1.xml", "medio_estatal"),
    # Medios privados
    Fuente("gestion", "Gestión", "rss", "https://gestion.pe" + _ARC, "medio_privado"),
    Fuente("elcomercio", "El Comercio", "rss", "https://elcomercio.pe" + _ARC, "medio_privado"),
    Fuente("rpp", "RPP", "rss", "https://rpp.pe/rss", "medio_privado"),
    Fuente("infobae", "Infobae Perú", "rss",
           "https://www.infobae.com/arc/outboundfeeds/rss/category/peru/?outputType=xml", "medio_privado"),
]


@dataclass
class Candidato:
    titulo: str
    url: str
    publicado: str | None = None     # ISO 8601 con zona horaria, o None si no hay fecha verificable
    fecha_metodo: str | None = None  # de dónde salió la fecha
    resumen: str = ""
    resumen_metodo: str | None = None
    palabras_clave: str = ""
    extra: dict = field(default_factory=dict)


# --- texto ------------------------------------------------------------------------------------------------------
def limpiar(texto: str | None) -> str:
    t = html_lib.unescape(texto or "").replace("\xa0", " ")
    t = BeautifulSoup(t, "html.parser").get_text(" ") if "<" in t else t
    t = re.sub(r"\s*#gobpe\s*$", "", t)
    return " ".join(t.split())


def recortar(texto: str, n: int = MAX_RESUMEN) -> str:
    texto = limpiar(texto)
    if len(texto) <= n:
        return texto
    return texto[:n].rsplit(" ", 1)[0].rstrip(" ,;:.…") + "…"


# --- fechas -----------------------------------------------------------------------------------------------------
def fecha_iso(valor: str | None, ahora: datetime | None = None) -> str | None:
    """Normaliza una fecha (ISO, 'AAAA-MM-DD hh:mm:ss.fff' de gob.pe, RFC 822 de RSS o '4 de diciembre de 2026')
    a ISO 8601 con zona. Sin zona se asume hora de Lima. Devuelve None si no es una fecha plausible."""
    if not valor or not str(valor).strip():
        return None
    v = str(valor).strip()
    dt = None
    try:
        dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        pass
    if dt is None:
        try:
            dt = parsedate_to_datetime(v)
        except (TypeError, ValueError, IndexError):
            dt = None
    if dt is None:
        m = re.search(r"(\d{1,2}) de ([a-záéíóú]+) (?:de|del) (\d{4})", v.lower())
        if m and m.group(2) in MESES:
            try:
                dt = datetime(int(m.group(3)), MESES[m.group(2)], int(m.group(1)))
            except ValueError:
                dt = None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=LIMA)
    ahora = ahora or datetime.now(timezone.utc)
    if dt.year < 2000 or dt > ahora + timedelta(days=1):
        return None
    return dt.isoformat()


def _jsonld_fecha(soup: BeautifulSoup) -> str | None:
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(s.string or "")
        except (ValueError, TypeError):
            continue
        pila = [data]
        while pila:
            x = pila.pop()
            if isinstance(x, list):
                pila.extend(x)
            elif isinstance(x, dict):
                if x.get("datePublished"):
                    return str(x["datePublished"])
                pila.extend(v for v in x.values() if isinstance(v, (list, dict)))
    return None


def fecha_de_articulo(soup: BeautifulSoup) -> tuple[str | None, str | None]:
    """Fecha de publicación desde la página: JSON-LD → meta → <time> → texto en español. (fecha, método)."""
    intentos = [("jsonld", _jsonld_fecha(soup))]
    for attrs in ({"property": "article:published_time"}, {"itemprop": "datePublished"}, {"name": "date"},
                  {"name": "pubdate"}, {"property": "og:published_time"}):
        m = soup.find("meta", attrs)
        intentos.append(("meta", m.get("content") if m else None))
    t = soup.find("time")
    intentos.append(("time", (t.get("datetime") or t.get_text(" ", strip=True)) if t else None))
    cuerpo = soup.find("article") or soup.find("main") or soup
    m = re.search(r"\d{1,2} de [a-záéíóú]+ (?:de|del) \d{4}", cuerpo.get_text(" ", strip=True)[:4000].lower())
    intentos.append(("texto", m.group(0) if m else None))
    for metodo, valor in intentos:
        iso = fecha_iso(valor)
        if iso:
            return iso, metodo
    return None, None


def resumen_de_articulo(soup: BeautifulSoup, titulo: str) -> tuple[str, str]:
    """Primera descripción útil: og:description / description / primer párrafo con contenido. (texto, método)."""
    for attrs in ({"property": "og:description"}, {"name": "description"}):
        m = soup.find("meta", attrs)
        c = limpiar(m.get("content") if m else "")
        if len(c) >= 60 and not RESUMEN_BASURA.match(c) and c.lower() != titulo.lower():
            return recortar(c), "meta"
    for p in soup.find_all("p")[:20]:
        c = limpiar(p.get_text(" ", strip=True))
        if len(c) >= 60 and not RESUMEN_BASURA.match(c) and c.lower() != titulo.lower():
            return recortar(c), "parrafo"
    return recortar(titulo), "titulo"


# --- lectores por formato -----------------------------------------------------------------------------------------
def leer_news_sitemap(xml: bytes, limite: int = 80) -> list[Candidato]:
    """Sitemap de Google News: título, fecha y palabras clave sin abrir cada artículo."""
    raiz = ET.fromstring(xml)
    out = []
    for u in raiz.findall("s:url", NS)[:limite]:
        loc = (u.findtext("s:loc", default="", namespaces=NS) or "").strip()
        titulo = limpiar(u.findtext("n:news/n:title", default="", namespaces=NS))
        if not loc or not titulo:
            continue
        fecha = fecha_iso(u.findtext("n:news/n:publication_date", default="", namespaces=NS))
        if not fecha:
            fecha = fecha_iso(u.findtext("s:lastmod", default="", namespaces=NS))
        out.append(Candidato(titulo=titulo, url=loc, publicado=fecha, fecha_metodo="sitemap" if fecha else None,
                             palabras_clave=limpiar(u.findtext("n:news/n:keywords", default="", namespaces=NS))))
    return out


def leer_rss(xml: bytes, limite: int = 80) -> list[Candidato]:
    """RSS 2.0: título, enlace, descripción y fecha. No se usa el contenido completo del artículo."""
    raiz = ET.fromstring(xml)
    out = []
    for it in raiz.iter("item"):
        if len(out) >= limite:
            break
        titulo, url = limpiar(it.findtext("title")), (it.findtext("link") or "").strip()
        if not titulo or not url:
            continue
        fecha = fecha_iso(it.findtext("pubDate"))
        desc = limpiar(it.findtext("description"))
        cats = ", ".join(limpiar(c.text) for c in it.findall("category") if c.text)
        out.append(Candidato(titulo=titulo, url=url, publicado=fecha, fecha_metodo="rss" if fecha else None,
                             resumen=recortar(desc) if len(desc) >= 40 else "",
                             resumen_metodo="rss" if len(desc) >= 40 else None, palabras_clave=cats))
    return out


def leer_gobpe(html: str, base: str, limite: int = 80) -> list[Candidato]:
    """Listado de gob.pe (noticias o normas legales): cada ítem trae <time datetime> y, en normas, la sumilla."""
    soup = BeautifulSoup(html, "html.parser")
    ruta = re.sub(r"^https?://[^/]+", "", base).rstrip("/") + "/"
    out, vistos = [], set()
    for t in soup.find_all("time"):
        cont, enlace = t.parent, None
        for _ in range(4):  # el <time> y el enlace comparten un contenedor cercano
            if cont is None:
                break
            enlace = cont.find("a", href=lambda h: h and ruta in h and re.search(r"/\d+-", h))
            if enlace:
                break
            cont = cont.parent
        if not enlace:
            continue
        url = urljoin(base, enlace["href"])
        titulo = limpiar(enlace.get_text(" ", strip=True))
        if not titulo or url in vistos:
            continue
        vistos.add(url)
        desc_el = cont.find(id=re.compile(r"(^p-filter-item-|-description$)"))
        desc = limpiar(desc_el.get_text(" ", strip=True)) if desc_el else ""
        fecha = fecha_iso(t.get("datetime") or t.get_text(" ", strip=True))
        out.append(Candidato(titulo=titulo, url=url, publicado=fecha, fecha_metodo="listado" if fecha else None,
                             resumen=recortar(desc) if len(desc) >= 40 else "",
                             resumen_metodo="listado" if len(desc) >= 40 else None))
        if len(out) >= limite:
            break
    return out


IGP_LISTADO = "https://ultimosismo.igp.gob.pe/ultimo-sismo/sismos-reportados"


def leer_igp(registros: list[dict], limite: int = 80) -> list[Candidato]:
    """Catálogo oficial de sismos del IGP (API JSON, orden cronológico). Devuelve los más recientes primero.
    La fecha y la hora locales vienen en campos separados ('2026-12-05T00:00:00Z' + '1970-01-01T04:45:08Z')."""
    out = []
    for r in reversed(registros):
        if len(out) >= limite:
            break
        if str(r.get("publicado", "1")) != "1":
            continue
        try:
            mag = float(r["magnitud"])
            dt = datetime.fromisoformat(f"{r['fecha_local'][:10]}T{r['hora_local'][11:19]}").replace(tzinfo=LIMA)
        except (KeyError, TypeError, ValueError):
            continue
        ref = limpiar(r.get("referencia"))
        partes = [f"Magnitud {mag:g}", f"profundidad {r.get('profundidad')} km" if r.get("profundidad") else None,
                  f"intensidad {limpiar(r.get('intensidad'))}" if r.get("intensidad") else None,
                  f"hora local {dt:%H:%M}", f"reporte IGP {r.get('codigo')}"]
        out.append(Candidato(
            titulo=f"Sismo de magnitud {mag:g}: {ref}", url=r.get("reporte_acelerometrico_pdf") or IGP_LISTADO,
            publicado=dt.isoformat(), fecha_metodo="catalogo", resumen=", ".join(p for p in partes if p) + ".",
            resumen_metodo="catalogo", extra={"id": f"igp-{r.get('codigo')}", "magnitud": mag, "referencia": ref,
                                              "profundidad_km": r.get("profundidad"), "codigo": r.get("codigo"),
                                              "intensidad": limpiar(r.get("intensidad")) or None}))
    return out


def listar(fuente: Fuente, cliente) -> list[Candidato]:
    if fuente.formato == "igp_sismos":
        hoy = datetime.now(LIMA)
        anios = sorted({hoy.year, (hoy - timedelta(days=31)).year})  # en enero también el año anterior
        registros = [x for a in anios for x in cliente.get(fuente.url.format(anio=a)).json()]
        return leer_igp(registros, fuente.max_candidatos)
    r = cliente.get(fuente.url)
    if fuente.formato == "news_sitemap":
        return leer_news_sitemap(r.content, fuente.max_candidatos)
    if fuente.formato == "rss":
        return leer_rss(r.content, fuente.max_candidatos)
    if fuente.formato == "gobpe":
        return leer_gobpe(r.text, fuente.url, fuente.max_candidatos)
    raise ValueError(f"Formato desconocido: {fuente.formato}")


def completar_desde_articulo(c: Candidato, cliente) -> None:
    """Abre la página del artículo solo para completar resumen y/o fecha que faltan."""
    soup = BeautifulSoup(cliente.get(c.url).text, "html.parser")
    if not c.resumen:
        c.resumen, c.resumen_metodo = resumen_de_articulo(soup, c.titulo)
    if not c.publicado:
        c.publicado, c.fecha_metodo = fecha_de_articulo(soup)
