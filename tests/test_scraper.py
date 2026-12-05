"""Scraper de noticias: criterios, lectores de formato, fechas, deduplicación y robustez. Sin red (httpx.MockTransport)."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from bs4 import BeautifulSoup

from scraper import criterios, fuentes, news
from scraper.fuentes import Fuente
from scraper.red import Bloqueado, Cliente

AHORA = datetime.now(timezone.utc)
HOY = AHORA.astimezone(fuentes.LIMA)


def _iso(dias=0):
    return (HOY - timedelta(days=dias)).replace(microsecond=0).isoformat()


# --- criterios ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("titulo,resumen", [
    ("SENCICO fortalece capacidades de 30 maestros de obra para identificar riesgos en viviendas ante sismos", ""),
    ("¿Cómo proteger tu vivienda ante lluvias intensas?", "Recomendaciones para viviendas autoconstruidas."),
    ("Modifican la Norma Técnica E.030 Diseño Sismorresistente del RNE", ""),
    ("Temblor de magnitud 4,5 se registró en Lima, según el IGP", ""),
    ("Ríos en Piura y Tumbes en alerta roja por riesgo de desbordes", ""),
])
def test_entra_lo_del_dominio(titulo, resumen):
    ev = criterios.evaluar(titulo, resumen)
    assert ev.admitida, (ev.motivo, ev.coincidencias)


@pytest.mark.parametrize("titulo,resumen,motivo", [
    ("Construcción habría crecido 8.1% en julio, ¿ritmo continuará?", "El PBI del sector creció por el consumo interno",
     "fuera_de_tema"),
    ("MEF está siendo muy optimista sobre inversión pública hasta 2028, advierte Capeco", "", "fuera_de_tema"),
    ("En menos de 17 horas PNP detiene a implicado en asesinato de suboficial en SMP", "", "excluida"),
    ("Criminalidad en construcción va más allá del cobro de cupos", "", "fuera_de_tema"),
    ("Resolución Ministerial N.° 445-2026-VIVIENDA",
     "Autorizar la incorporación de mayores ingresos públicos en el Presupuesto Institucional del Pliego 037: "
     "Ministerio de Vivienda, Construcción y Saneamiento", "fuera_de_tema"),
])
def test_no_entra_lo_ajeno(titulo, resumen, motivo):
    ev = criterios.evaluar(titulo, resumen)
    assert not ev.admitida and ev.motivo == motivo, (ev.motivo, ev.coincidencias)


def test_nombre_de_institucion_no_cuenta_como_tema():
    """'Servicio Nacional de Capacitación para la Industria de la Construcción' no hace relevante a cualquier nota."""
    ev = criterios.evaluar("SENCICO presenta carreras técnicas a jóvenes",
                           "El Servicio Nacional de Capacitación para la Industria de la Construcción participó en una feria.")
    assert not ev.admitida and "construccion" not in ev.coincidencias.get("contexto", [])


def test_macroeconomia_resta_solo_sin_nucleo():
    con_nucleo = criterios.evaluar("Crecimiento de la autoconstrucción informal preocupa a Capeco")
    sin_nucleo = criterios.evaluar("Crecimiento del PBI por consumo de cemento")
    assert "penaliza" not in con_nucleo.coincidencias and con_nucleo.admitida
    assert "penaliza" in sin_nucleo.coincidencias and not sin_nucleo.admitida


def test_titulo_pesa_mas_que_el_cuerpo():
    en_titulo = criterios.evaluar("Sismo en Lima", "Nota breve")
    en_cuerpo = criterios.evaluar("Nota breve", "Sismo en Lima")
    assert en_titulo.relevancia > en_cuerpo.relevancia


def test_norma_no_tecnica_no_pide_ingesta():
    convenio = criterios.evaluar("Convenio 057-2026-VIVIENDA", "Convenio para la ejecución del Bono Familiar "
                                 "Habitacional en la modalidad de adquisición de vivienda nueva", es_norma=True)
    assert convenio.admitida and not convenio.requiere_ingesta_kb
    itse = criterios.evaluar("Resolución Directoral N.° 160-2026-VIVIENDA/VMCS-DGPRCS", "Autorizar como Inspectora "
                             "Técnica de Seguridad en Edificaciones, para ejecutar la ITSE", es_norma=True)
    assert not itse.admitida


def test_norma_relevante_pide_ingesta():
    ev = criterios.evaluar("Resolución Ministerial N.° 183-2026-VIVIENDA",
                           "Modifican la Norma Técnica E.030 Diseño Sismorresistente del Reglamento Nacional de Edificaciones",
                           es_norma=True)
    assert ev.admitida and ev.tipo == "norma" and ev.requiere_ingesta_kb
    assert "normativa" in ev.temas and "sismo" in ev.temas


@pytest.mark.parametrize("texto,region", [
    ("Lluvias intensas en Piura dejan viviendas afectadas", "piura"),
    ("Huaico en San Juan de Lurigancho afecta 20 viviendas", "lima"),
    ("Sismo en San Martín de Porres", "lima"),
    ("SENCICO certifica operadores en Moyobamba", "san martin"),
    ("Callao: simulacro de sismo", "lima"),
    ("Norma técnica de edificación a nivel nacional", "nacional"),
])
def test_region(texto, region):
    assert criterios.clasificar_region(texto) == region


def test_paginas_en_vivo_comparten_clave():
    a = criterios.titulo_normalizado("Temblor en Perú EN VIVO hoy, 5 de noviembre 2026: hora exacta")
    b = criterios.titulo_normalizado("Temblor en Perú EN VIVO hoy, 4 de diciembre 2026: hora exacta")
    assert a == b


# --- fechas -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("valor,esperado", [
    ("2026-11-20 17:14:00.000", "2026-11-20T17:14:00-05:00"),           # gob.pe (hora de Lima)
    ("Sat, 05 Dec 2026 17:29:17 +0000", "2026-12-05T17:29:17+00:00"),  # RSS
    ("2026-12-05T11:20:00-05:00", "2026-12-05T11:20:00-05:00"),        # sitemap
    ("4 de diciembre de 2026", "2026-12-04T00:00:00-05:00"),           # texto
    ("20 de setiembre de 2026", "2026-09-20T00:00:00-05:00"),
])
def test_fecha_iso(valor, esperado):
    assert fuentes.fecha_iso(valor, ahora=datetime(2026, 12, 6, tzinfo=timezone.utc)) == esperado


@pytest.mark.parametrize("valor", [None, "", "mañana", "31 de febrero de 2026", "1999-01-01", "2099-01-01T00:00:00Z"])
def test_fecha_invalida_o_futura_no_se_inventa(valor):
    assert fuentes.fecha_iso(valor, ahora=datetime(2026, 12, 6, tzinfo=timezone.utc)) is None


@pytest.mark.parametrize("html,metodo", [
    ('<script type="application/ld+json">{"@graph":[{"@type":"NewsArticle","datePublished":"2026-12-01T10:00:00-05:00"}]}</script>', "jsonld"),
    ('<meta property="article:published_time" content="2026-12-01T10:00:00-05:00">', "meta"),
    ('<time datetime="2026-12-01 10:00:00.000">1 de diciembre</time>', "time"),
    ('<article><p>Lima, 1 de diciembre de 2026. Texto de la nota.</p></article>', "texto"),
])
def test_fecha_de_articulo(html, metodo):
    fecha, m = fuentes.fecha_de_articulo(BeautifulSoup(html, "html.parser"))
    assert fecha and fecha.startswith("2026-12-01") and m == metodo


def test_articulo_sin_fecha_devuelve_none():
    assert fuentes.fecha_de_articulo(BeautifulSoup("<p>Sin fecha</p>", "html.parser")) == (None, None)


# --- lectores -----------------------------------------------------------------------------------------------------
SITEMAP = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">
  <url><loc>https://diario.test/noticia/1-sismo-en-lima</loc>
    <news:news><news:publication_date>{_iso(0)}</news:publication_date>
      <news:title><![CDATA[Sismo de magnitud 5 sacude Lima: IGP reporta daños en viviendas]]></news:title>
      <news:keywords><![CDATA[sismo,IGP,Lima]]></news:keywords></news:news></url>
  <url><loc>https://diario.test/noticia/2-futbol</loc>
    <news:news><news:publication_date>{_iso(0)}</news:publication_date>
      <news:title><![CDATA[Clásico de fútbol termina empatado]]></news:title></news:news></url>
</urlset>""".encode()

RSS = f"""<?xml version="1.0"?><rss version="2.0"><channel>
<item><title><![CDATA[Precio del cemento y del fierro sube 4% en noviembre]]></title>
  <link>https://rss.test/precios-noticia/</link>
  <description><![CDATA[El índice de precios de materiales de construcción subió por el acero y el cemento.]]></description>
  <pubDate>{(AHORA - timedelta(hours=3)).strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate></item>
<item><title>Dólar cierra al alza</title><link>https://rss.test/dolar/</link>
  <description>El tipo de cambio subió por factores externos de los mercados globales.</description>
  <pubDate>{(AHORA - timedelta(hours=3)).strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate></item>
</channel></rss>""".encode()


def _gobpe(ruta, items):
    bloques = "".join(
        f'<div class="col-md-9"><a href="{ruta}{n}-x">{t}</a><div id="p-filter-item-{n}">{d}</div>'
        f'<time datetime="{f}">texto</time></div>' for n, t, d, f in items)
    return f"<html><body>{bloques}</body></html>"


def test_leer_news_sitemap():
    c = fuentes.leer_news_sitemap(SITEMAP)
    assert len(c) == 2 and c[0].titulo.startswith("Sismo") and c[0].publicado and c[0].fecha_metodo == "sitemap"
    assert "IGP" in c[0].palabras_clave


def test_leer_rss():
    c = fuentes.leer_rss(RSS)
    assert c[0].resumen.startswith("El índice") and c[0].resumen_metodo == "rss" and c[0].fecha_metodo == "rss"


def test_leer_gobpe_con_sumilla_y_fecha_local():
    ruta = "/institucion/vivienda/normas-legales/"
    html = _gobpe(ruta, [(11, "Resolución Ministerial N.° 9-2026-VIVIENDA",
                          "Modifican la Norma Técnica E.070 Albañilería del Reglamento Nacional de Edificaciones",
                          "2026-12-01 00:00:00.000")])
    c = fuentes.leer_gobpe(html, "https://www.gob.pe" + ruta)
    assert c[0].url == "https://www.gob.pe/institucion/vivienda/normas-legales/11-x"
    assert c[0].publicado == "2026-12-01T00:00:00-05:00" and c[0].resumen.startswith("Modifican")


def test_resumen_limpio_y_corto():
    largo = "&nbsp;Autorizar " + "la incorporación de mayores ingresos " * 20 + " #gobpe"
    r = fuentes.recortar(largo)
    assert len(r) <= fuentes.MAX_RESUMEN + 1 and r.endswith("…") and "&nbsp;" not in r and "#gobpe" not in r


# --- flujo completo con red simulada ------------------------------------------------------------------------------
SENCICO_LISTA = _gobpe("/institucion/sencico/noticias/", [
    (21, "SENCICO certifica a 20 maestros de obra en Lima", "", "2026-12-01 10:00:00.000"),
    (22, "SENCICO capacita a 43 mujeres de Lambayeque", "", "2026-12-01 10:00:00.000"),
]).replace("2026-12-01", HOY.date().isoformat())
ARTICULO = ('<html><head><meta property="og:description" content="Los maestros de obra aprendieron a reconocer '
            'fallas en viviendas de albañilería confinada y a prevenir daños por sismos."></head></html>')


def _fuentes_prueba():
    return [Fuente("diario", "Diario", "news_sitemap", "https://diario.test/news-sitemap.xml"),
            Fuente("rss", "RSS", "rss", "https://rss.test/feed.xml"),
            Fuente("sencico", "SENCICO", "gobpe", "https://www.gob.pe/institucion/sencico/noticias"),
            Fuente("caida", "Fuente caída", "rss", "https://caida.test/feed.xml")]


def _transport(registro, robots=None):
    robots = robots or {}

    def handler(req: httpx.Request):
        url = str(req.url)
        registro.append(url)
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text=robots.get(req.url.host, "User-agent: *\nDisallow: /admin/\n"))
        if "caida.test" in url:
            return httpx.Response(503)
        if url == "https://diario.test/news-sitemap.xml":
            return httpx.Response(200, content=SITEMAP)
        if url.startswith("https://diario.test/noticia/"):
            return httpx.Response(200, text='<meta name="description" content="El IGP informó que el sismo se sintió en '
                                            'varios distritos y que hubo daños menores en viviendas antiguas.">')
        if url == "https://rss.test/feed.xml":
            return httpx.Response(200, content=RSS)
        if url == "https://www.gob.pe/institucion/sencico/noticias":
            return httpx.Response(200, text=SENCICO_LISTA)
        if "/institucion/sencico/noticias/21-" in url:
            return httpx.Response(200, text=ARTICULO)
        if "/institucion/sencico/noticias/22-" in url:
            return httpx.Response(200, text='<meta property="og:description" content="Las participantes recibieron '
                                            'formación en atención al cliente y gestión de pequeños negocios familiares.">')
        return httpx.Response(404)
    return httpx.MockTransport(handler)


@pytest.fixture
def aislado(tmp_path, monkeypatch):
    for nombre, archivo in (("OUTPUT_FILE", "news.jsonl"), ("STATUS_FILE", "news_status.json"),
                            ("MEMORIA_FILE", "news_descartes.json"), ("LOCK_FILE", "news.lock"),
                            ("MANIFEST_KB", "manifest.json")):
        monkeypatch.setattr(news, nombre, tmp_path / archivo)
    (tmp_path / "manifest.json").write_text(json.dumps([{"dispositivo": "R.M. 183-2026-VIVIENDA"}]), encoding="utf-8")
    return tmp_path


def _correr(registro, **kw):
    return news.run(_fuentes_prueba(), transport=_transport(registro, **kw), pausa_s=0, dormir=lambda s: None)


def test_flujo_completo_y_fuente_caida_no_detiene_a_las_demas(aislado):
    registro = []
    r = _correr(registro)
    items = [json.loads(line) for line in (aislado / "news.jsonl").read_text(encoding="utf-8").splitlines()]
    titulos = {i["title"] for i in items}
    assert "Sismo de magnitud 5 sacude Lima: IGP reporta daños en viviendas" in titulos
    assert "Precio del cemento y del fierro sube 4% en noviembre" in titulos
    assert "SENCICO certifica a 20 maestros de obra en Lima" in titulos
    assert not any("fútbol" in t or "Dólar" in t or "mujeres" in t for t in titulos)
    for i in items:  # contrato que lee el frontend + fecha verificable
        assert {"id", "title", "summary", "url", "source", "published_at", "retrieved_at", "tags"} <= set(i)
        assert i["published_at"] and i["fecha_metodo"] and i["criterios"]
    assert r["fuentes"]["caida"]["estado"] == "error" and r["fuentes"]["caida"]["fallos_consecutivos"] == 1
    assert r["fuentes"]["diario"]["estado"] == "ok"
    # el artículo de fútbol (excluido por título) no se abre
    assert not any("futbol" in u for u in registro)


def test_segunda_corrida_no_reabre_lo_guardado_ni_lo_descartado(aislado):
    _correr([])
    registro = []
    r = _correr(registro)
    assert r["nuevas"] == 0
    abiertos = [u for u in registro if "/noticia/" in u or "/sencico/noticias/" in u]
    assert abiertos == [], abiertos  # ni lo guardado ni "mujeres de Lambayeque" (descartado y recordado)
    assert r["fuentes"]["sencico"]["ya_descartadas"] == 1


def test_fuente_se_pausa_tras_tres_fallos(aislado):
    for _ in range(3):
        r = _correr([])
    assert r["fuentes"]["caida"]["pausada_hasta"]
    registro = []
    r = _correr(registro)
    assert r["fuentes"]["caida"]["estado"] == "pausada" and not any("caida.test" in u for u in registro)


def test_robots_txt_se_respeta(aislado):
    registro = []
    r = _correr(registro, robots={"rss.test": "User-agent: *\nDisallow: /\n"})
    assert r["fuentes"]["rss"]["estado"] == "bloqueada"
    assert "https://rss.test/feed.xml" not in registro


def test_robots_se_lee_una_vez_por_dominio(aislado):
    registro = []
    _correr(registro)
    robots = [u for u in registro if u.endswith("/robots.txt")]
    assert len(robots) == len(set(robots))


def test_dry_run_no_escribe(aislado):
    news.run(_fuentes_prueba(), dry_run=True, transport=_transport([]), pausa_s=0, dormir=lambda s: None)
    assert not (aislado / "news.jsonl").exists() and not (aislado / "news_status.json").exists()


def test_no_corren_dos_a_la_vez(aislado):
    otro = news._tomar_lock()  # otro handle = otra corrida (el SO no deja bloquear dos veces)
    try:
        assert news.en_curso()
        with pytest.raises(news.EnCurso):
            _correr([])
    finally:
        news._soltar_lock(otro)
    assert not news.en_curso()


def test_archivo_de_candado_suelto_no_bloquea(aislado):
    (aislado / "news.lock").write_text("", encoding="utf-8")  # quedó de una corrida anterior
    assert not news.en_curso()
    _correr([])  # no lanza EnCurso


def _proceso_con_candado(lock: Path):
    import subprocess
    import sys
    codigo = ("import sys, time; sys.path.insert(0, sys.argv[2]); from scraper import news; from pathlib import Path; "
              "news.LOCK_FILE = Path(sys.argv[1]); candado = news._tomar_lock(); print('tomado', flush=True); time.sleep(60)")
    backend = str(Path(news.__file__).resolve().parents[1])
    p = subprocess.Popen([sys.executable, "-c", codigo, str(lock), backend], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "tomado"
    return p


def test_proceso_que_muere_a_mitad_no_deja_candado_huerfano(aislado):
    """Caso real: el backend se reinicia mientras el scraper corre."""
    p = _proceso_con_candado(aislado / "news.lock")
    try:
        assert news.en_curso()
        with pytest.raises(news.EnCurso):
            _correr([])
    finally:
        p.kill()
        p.wait(10)
    import time
    limite = time.monotonic() + 5
    while news.en_curso() and time.monotonic() < limite:  # Windows libera el candado unos ms después
        time.sleep(0.02)
    assert (aislado / "news.lock").exists() and not news.en_curso()
    _correr([])


def test_api_no_promete_corrida_si_otro_proceso_corre(aislado, monkeypatch):
    from fastapi.testclient import TestClient

    from app import news_api
    from app.main import app
    monkeypatch.setattr(news_api, "_corrida", {"hilo": None, "error": None})
    monkeypatch.setattr(news_api.scraper, "leer_estado", lambda: {"fuentes": {}})
    monkeypatch.setattr(news_api.scraper, "run", lambda: {"nuevas": 0, "total": 0})  # nunca una corrida real
    p = _proceso_con_candado(aislado / "news.lock")
    try:
        cliente = TestClient(app)
        assert cliente.post("/news/refresh").status_code == 409
        assert cliente.get("/news/status").json()["en_curso"] is True
    finally:
        p.kill()
        p.wait(10)


def test_reevaluar_quita_fechas_inventadas_y_lo_que_ya_no_entra(aislado):
    ref = AHORA
    legado_falso = {"id": "a", "title": "SENCICO certifica maestros de obra", "summary": "", "url": "u",
                    "published_at": ref.isoformat(), "retrieved_at": ref.isoformat(), "tags": []}
    macro = {"id": "b", "title": "Construcción crecería 3% en 2027 según el MEF", "summary": "", "url": "u2",
             "published_at": _iso(2), "retrieved_at": ref.isoformat(), "fecha_metodo": "rss", "tags": []}
    ok = {"id": "c", "title": "Sismo de magnitud 4 en Ica", "summary": "", "url": "u3",
          "published_at": _iso(2), "retrieved_at": ref.isoformat(), "fecha_metodo": "rss", "tags": []}
    kept, drop = news.reevaluar([legado_falso, macro, ok], ref)
    assert [k["id"] for k in kept] == ["c"] and kept[0]["region"] == "ica"
    assert drop == {"fecha_no_verificable": 1, "fuera_de_tema": 1}


def test_fusionar_deduplica_y_deja_la_mas_reciente():
    viejo = {"id": "1", "title": "Temblor en Perú EN VIVO hoy, 4 de diciembre 2026", "published_at": _iso(1)}
    nuevo = {"id": "2", "title": "Temblor en Perú EN VIVO hoy, 5 de diciembre 2026", "published_at": _iso(0)}
    feed, dup = news.fusionar([viejo], [nuevo])
    assert [i["id"] for i in feed] == ["2"] and dup == 1


def test_norma_ya_en_kb_no_pide_ingesta(aislado):
    c = fuentes.Candidato(titulo="Resolución Ministerial N.° 183-2026-VIVIENDA", url="https://www.gob.pe/x/1-x",
                          publicado=_iso(1), fecha_metodo="listado",
                          resumen="Modifican la Norma Técnica E.030 Diseño Sismorresistente")
    ev = criterios.evaluar(c.titulo, c.resumen, es_norma=True)
    item = news.construir_item(c, Fuente("n", "Normas", "gobpe", "u", es_norma=True), ev, AHORA,
                               news.dispositivos_en_kb())
    assert item["ya_en_kb"] and not item["requiere_ingesta_kb"]


# --- cliente HTTP -------------------------------------------------------------------------------------------------
def test_cliente_reintenta_y_respeta_retry_after():
    llamadas, esperas = [], []

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        llamadas.append(1)
        return httpx.Response(429, headers={"Retry-After": "3"}) if len(llamadas) == 1 else httpx.Response(200, text="ok")
    with Cliente(transport=httpx.MockTransport(handler), pausa_s=0, dormir=esperas.append) as c:
        assert c.get("https://x.test/a").text == "ok"
    assert len(llamadas) == 2 and 3.0 in esperas


def test_cliente_no_espera_minutos():
    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(429, headers={"Retry-After": "600"})
    with Cliente(transport=httpx.MockTransport(handler), pausa_s=0, dormir=lambda s: None) as c:
        with pytest.raises(httpx.HTTPError):
            c.get("https://x.test/a")


def test_robots_inaccesible_bloquea_el_dominio():
    def handler(req):
        raise httpx.ConnectError("sin red")
    with Cliente(transport=httpx.MockTransport(handler), pausa_s=0, dormir=lambda s: None) as c:
        with pytest.raises(Bloqueado):
            c.get("https://x.test/a")


# --- API ----------------------------------------------------------------------------------------------------------
def test_api_refresh_lanza_en_segundo_plano_y_no_duplica(aislado, monkeypatch):
    import threading

    from fastapi.testclient import TestClient

    from app import news_api
    from app.main import app

    liberar, empezo = threading.Event(), threading.Event()

    def run_lento():
        empezo.set()
        liberar.wait(5)
        return {"nuevas": 0, "total": 0}
    monkeypatch.setattr(news_api.scraper, "run", run_lento)
    monkeypatch.setattr(news_api, "_corrida", {"hilo": None, "error": None})
    cliente = TestClient(app)
    r1 = cliente.post("/news/refresh")
    assert r1.status_code == 202 and empezo.wait(2)
    r2 = cliente.post("/news/refresh")
    assert r2.status_code == 409
    assert cliente.get("/news/status").json()["en_curso"] is True
    liberar.set()
    news_api._corrida["hilo"].join(2)
    assert cliente.get("/news/status").json()["en_curso"] is False


# --- fuentes ampliadas: datos IGP, entidades de peligros y origen ---------------------------------------------------
def _igp(codigo, mag, ref, dias=0, hora="04:45:08", pdf=True):
    fecha = (HOY - timedelta(days=dias)).date().isoformat()
    return {"codigo": codigo, "magnitud": str(mag), "referencia": ref, "profundidad": 20, "publicado": "1",
            "intensidad": "II-III Sechura", "fecha_local": f"{fecha}T00:00:00.000Z", "hora_local": f"1970-01-01T{hora}.000Z",
            "reporte_acelerometrico_pdf": f"https://www.igp.gob.pe/r/{codigo}.pdf" if pdf else ""}


def test_leer_igp_compone_fecha_local_y_ordena_reciente_primero():
    c = fuentes.leer_igp([_igp("2026-0845", 3.5, "29 km al SO de Chala, Caravelí - Arequipa", dias=1),
                          _igp("2026-0846", 4.6, "42 km al SO de Sechura, Sechura - Piura")])
    assert [x.extra["codigo"] for x in c] == ["2026-0846", "2026-0845"]
    assert c[0].publicado.endswith("T04:45:08-05:00") and c[0].fecha_metodo == "catalogo"
    assert c[0].titulo == "Sismo de magnitud 4.6: 42 km al SO de Sechura, Sechura - Piura"
    assert "profundidad 20 km" in c[0].resumen and c[0].extra["id"] == "igp-2026-0846"


def test_sismo_entra_por_magnitud_no_por_palabras():
    fuerte = criterios.evaluar_sismo("Sismo de magnitud 5.2: 30 km al O de Ica", 5.2, "30 km al O de Ica - Ica")
    leve = criterios.evaluar_sismo("Sismo de magnitud 3.5: Chala", 3.5, "Caravelí - Arequipa")
    assert fuerte.admitida and fuerte.tipo == "sismo" and fuerte.region == "ica" and fuerte.relevancia > 0.6
    assert not leve.admitida and leve.motivo == "magnitud_menor"


@pytest.mark.parametrize("titulo,entra", [
    ("INGEMMET se posiciona entre los mejores equipos de planeamiento estratégico", False),
    ("Jefe del INDECI participó en ceremonia de aniversario institucional", False),
    ("CENEPRED participó en sesión de la ODPE-Huaura para el seguimiento electoral", False),
    ("INGEMMET identifica zonas de alto riesgo por deslizamientos en Chosica", True),
    ("INDECI: lluvias intensas dejan 120 viviendas afectadas en Piura", True),
])
def test_siglas_de_instituciones_no_bastan(titulo, entra):
    assert criterios.evaluar(titulo).admitida is entra


def test_fuentes_configuradas_son_coherentes():
    ids = [f.id for f in fuentes.FUENTES]
    assert len(ids) == len(set(ids))
    for f in fuentes.FUENTES:
        assert f.url.startswith("https://") and f.origen in fuentes.ORIGENES
        assert f.formato in {"news_sitemap", "rss", "gobpe", "igp_sismos"}
    assert {f.origen for f in fuentes.FUENTES} == set(fuentes.ORIGENES)  # hay de todos los orígenes


def test_flujo_igp_con_datos_simulados(aislado):
    datos = [_igp("2026-0840", 4.8, "10 km al N de Lima - Lima", dias=40),   # antiguo: fuera
             _igp("2026-0845", 3.5, "Caravelí - Arequipa", dias=1),           # leve: fuera
             _igp("2026-0846", 4.6, "42 km al SO de Sechura, Sechura - Piura", pdf=False)]

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, json=datos)
    f = Fuente("igp_sismos", "IGP — sismos", "igp_sismos", "https://igp.test/api/{anio}", "monitoreo")
    r = news.run([f], transport=httpx.MockTransport(handler), pausa_s=0, dormir=lambda s: None)
    items = [json.loads(line) for line in (aislado / "news.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [i["codigo"] for i in items] == ["2026-0846"]
    i = items[0]
    assert i["type"] == "sismo" and i["origen"] == "monitoreo" and i["region"] == "piura" and i["magnitud"] == 4.6
    assert i["id"] == "igp-2026-0846"  # id estable aunque no haya PDF
    assert r["fuentes"]["igp_sismos"]["descartes"] == {"magnitud_menor": 1, "antigua": 1}
    # segunda corrida: el sismo ya guardado no se duplica
    r2 = news.run([f], transport=httpx.MockTransport(handler), pausa_s=0, dormir=lambda s: None)
    assert r2["nuevas"] == 0 and r2["total"] == 1


def test_items_llevan_origen(aislado):
    _correr([])
    items = [json.loads(line) for line in (aislado / "news.jsonl").read_text(encoding="utf-8").splitlines()]
    assert items and all(i.get("origen") for i in items)


@pytest.mark.parametrize("titulo,motivo", [
    ("Temblor en California EN VIVO hoy, 5 de diciembre 2026 - hora exacta", "excluida"),
    ("Fuerte sismo de magnitud 6.1 remeció el Pacífico Sur este sábado", "extranjero"),
    ("Terremoto en Japón deja daños en edificios", "extranjero"),
    ("Último temblor en Perú hoy: reportes del IGP, lugar exacto y magnitud de sismos", "excluida"),
    ("Temblor en Perú, hoy 5 de diciembre: magnitud y epicentro del sismo según IGP", "excluida"),
    ("ONPE reasigna 37 mesas de votación en Sullana por lluvias intensas", "excluida"),
])
def test_ruido_de_sismos_extranjeros_y_paginas_de_seguimiento(titulo, motivo):
    ev = criterios.evaluar(titulo)
    assert not ev.admitida and ev.motivo == motivo, (ev.motivo, ev.coincidencias)


@pytest.mark.parametrize("titulo", [
    "Sismo de magnitud 6.7 se registró en Junín",
    "Perú y Chile firman acuerdo para reducir el riesgo sísmico en viviendas",
    "Arequipa: sismo de 5,2 causa daños en viviendas de adobe",
])
def test_sismos_en_peru_si_entran(titulo):
    assert criterios.evaluar(titulo).admitida


def test_lluvias_en_el_agro_no_entran():
    assert not criterios.evaluar("SENAMHI promueve medidas de prevención entre productores de uva ante lluvias").admitida


def test_sismo_menor_pero_sentido_con_intensidad_iv_entra():
    assert criterios.intensidad_maxima("II-III Sechura") == 3
    assert criterios.intensidad_maxima("IV San Juan de Marcona") == 4
    assert criterios.evaluar_sismo("x", 4.1, "Lima - Lima", "IV Lima").admitida
    assert not criterios.evaluar_sismo("x", 4.1, "Lima - Lima", "III Lima").admitida


def test_sismos_con_misma_referencia_no_se_fusionan():
    a = {"id": "igp-1", "type": "sismo", "title": "Sismo de magnitud 4.6: 42 km al SO de Sechura", "published_at": _iso(0)}
    b = {"id": "igp-2", "type": "sismo", "title": "Sismo de magnitud 4.8: 30 km al SO de Sechura", "published_at": _iso(1)}
    feed, dup = news.fusionar([a], [b])
    assert len(feed) == 2 and dup == 0


@pytest.mark.parametrize("titulo", [
    "INDECI recomienda medidas de preparación ante precipitaciones en la costa norte y sierra",
    "686 distritos de la costa norte y sierra en riesgo por precipitaciones",
])
def test_avisos_de_precipitaciones_entran(titulo):
    ev = criterios.evaluar(titulo)
    assert ev.admitida and "prevencion" in ev.temas, (ev.motivo, ev.coincidencias)
