<p align="center"><img src="https://raw.githubusercontent.com/AECODE-ConstruThon/correo-assets/main/encabezado-construthon.jpg" alt="ConstruThon: un edificio dibujado con letras y símbolos de código" width="100%"></p>

# Consultor Preventivo de Autoconstrucción Sísmica

> **ConstruThon 2026** · Equipo **CT-046** · _The Cousins_
> Antes de gastar en su casa, una familia de Lima ve en un minuto qué riesgo tiene su terreno, qué exige la norma (con cita literal) y cuánto cuesta construir bien, para llegar preparada al ingeniero civil colegiado.

> **Orientación preventiva.** No reemplaza a un ingeniero civil colegiado (CIP), ni al Estudio de Mecánica de Suelos, ni a la licencia de edificación. La decisión final es de la persona.

## Antes de entregar

- [x] La solución abre y completa su caso de uso principal sin errores (6.5): 175 pruebas del backend, 6 de la web, 3 de integración real (Groq + GEOCATMIN) y los 3 lotes de demo.
- [x] Hay un enlace para probarla y seguirá disponible hasta el final del Demo Day (6.2 y 6.4): **https://construthon.onrender.com**.
- [ ] Agregué como miembro de este repositorio la cuenta de AECODE que indica el correo de habilitación (6.3).
- [x] No hay claves, contraseñas ni datos personales en el repositorio ni en su historial (7.5): revisado con grep de `gsk_`, `sk-ant-`, `GROQ_API_KEY=` y `.env` en todo el historial.
- [x] Usé solo datos de prueba o públicos (2.7).
- [x] Declaré la IA que usé y los componentes reutilizados (secciones 3 y 5).
- [ ] Envié el formulario de entrega con el enlace de este repositorio.

## 1. Problema e impacto — criterio A (25 puntos)

- **El problema real:** en Lima muchas familias construyen o amplían su vivienda de albañilería por su cuenta, piso por piso, sin estudio de suelos ni diseño de un ingeniero, en la zona sísmica más alta del país (zona 4, E.030 2026). No saben si su terreno tiene peligros geológicos, qué exige la norma para su caso ni cuánto cuesta hacerlo bien, y deciden con información incompleta.
- **Para quién es:** familias de Lima Metropolitana que van a construir o ampliar una casa de albañilería confinada de 1 a 5 pisos, y quien las orienta (maestro de obra, municipalidad, ONG de vivienda).
- **Qué cambia con ella:** antes la familia empezaba la obra sin saber qué preguntar. Ahora, en un minuto y sin registrarse, obtiene:
  - un semáforo de riesgo del terreno con datos oficiales de INGEMMET;
  - los requisitos del Reglamento Nacional de Edificaciones que aplican, cada uno con su cita literal y enlace a la página del PDF oficial;
  - rangos de costo para construir con prevención frente a su presupuesto;
  - 3 a 5 acciones priorizadas: contratar un CIP, hacer el estudio de suelos (EMS), tramitar la licencia.

## 2. Cómo probar la solución — criterio B (25 puntos)

- **Enlace de prueba:** **https://construthon.onrender.com** (Render, plan gratis: el primer pedido tarda ~1 min en despertar el servicio).
- **Acceso:** abierto, sin usuario ni clave.
- **Caso de uso principal, paso a paso («Probar en 1 minuto»):**
  1. Abre el enlace. En **Datos del proyecto**, pulsa uno de los **ejemplos guardados**. Son consultas reales ya hechas, responden al instante y no usan IA:

     | Lote de prueba | Datos | Qué debe verse |
     |---|---|---|
     | **San Isidro** | 120 m², 2 pisos, S/ 250 000 | Semáforo **verde**: riesgo bajo, EMS como buena práctica, presupuesto dentro del rango |
     | **La Molina** | 120 m², 3 pisos, S/ 180 000 | **Amarillo**: por tener 3 pisos el EMS es RECOMENDADO; presupuesto por debajo del mínimo |
     | **Chosica** (Lurigancho) | 100 m², 3 pisos, S/ 180 000 | **Rojo**: peligro geológico alto (INGEMMET), conflicto detectado y agentes relanzados |
  2. Para una consulta **en vivo**, elige uno de esos distritos con los mismos datos. Opcional: marca el **punto exacto del lote** (en el mapa, buscando la dirección o pegando coordenadas como `-12.08, -76.95`). Verás los ensayos de suelo de SENCICO cercanos. Luego pulsa **Analizar proyecto** (20–80 s). Los agentes trabajan en paralelo y su razonamiento se dibuja en vivo como un árbol.
  3. Revisa el resultado: semáforo y acciones arriba; en *Evidencias*, cada cita abre el PDF oficial en su página; en *Presupuesto*, los rangos frente a tu monto; en *Flujo de análisis*, el árbol completo con el inspector de cada operación. *Exportar informe PDF* genera la versión imprimible.
  4. En la ubicación del lote, activa las **capas del mapa**: susceptibilidad y peligros geológicos de INGEMMET, suelo medido y periodo del suelo de SENCICO. Cada una con su leyenda y su fuente.
  5. En **Comparar**, pulsa «Mismo lote: ¿2 o 3 pisos?» o «Dos terrenos: San Isidro o Chosica» y luego **Comparar escenarios** (responde en segundos y no usa IA). Verás qué cambia en riesgo, suelo, EMS y costo, con las filas diferentes resaltadas.
  6. En **Trámites**, o con el botón «Trámites para tu caso» del resultado: los 8 pasos para construir con licencia (propiedad, parámetros, profesionales, EMS, licencia, obra, conformidad y declaratoria de fábrica) y el bono Techo Propio. Cada paso dice dónde se hace, qué documentos pide y enlaza al trámite en gob.pe o Sunarp. Con área y pisos indica la modalidad de licencia probable. El avance se marca y se guarda en el navegador.
  7. En **Observatorio**: noticias, normas y sismos del sector, con su origen indicado (entidades públicas como SENCICO, Vivienda, INDECI, INGEMMET, IGP y SENAMHI; catálogo de sismos del IGP; medios como El Peruano, Andina, Gestión, El Comercio, RPP e Infobae; lista en `FUENTES.md`). También búsqueda en las normas (prueba «albañilería confinada» o «capacidad de carga») y métricas reales de las consultas.
- **Qué hace la solución con la información:** **guía una decisión**. Da un semáforo con su motivo, recomienda el EMS cuando la regla lo exige (3 pisos o más, riesgo medio o mayor, suelo blando o riesgo desconocido) y prioriza acciones. Además avisa cuando el presupuesto no alcanza para construir con prevención.
- **Límites de uso del servidor público:** 2 análisis a la vez (el resto espera en cola con su posición visible) y 6 consultas en vivo por hora por IP. Los ejemplos guardados no cuentan.

### Ejecución con Docker (recomendada, igual que en producción)
Requisitos: Docker. Desde un clon limpio:
```bash
git clone https://github.com/Adley3005/ct-046-the-cousins.git
cd ct-046-the-cousins
docker build -t construthon .
docker run --rm -p 8000:8000 -e LLM_PROVIDER=groq -e GROQ_API_KEY=<tu_clave> construthon
```
Abre http://127.0.0.1:8000. Sin `GROQ_API_KEY` la web abre igual y los **ejemplos guardados** funcionan; una consulta en vivo sin clave termina con aviso honesto y respaldo determinista (sin texto de IA).

### Ejecución local para desarrollo (Windows)
Requisitos: Python 3.12+, Node 20+. Variables en `backend/.env.example` (`GROQ_API_KEY`, `LLM_PROVIDER`).
```powershell
copy backend\.env.example backend\.env      # completa GROQ_API_KEY (nunca se sube al repo)
cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements-dev.txt; cd ..
cd frontend; npm install; cd ..
.\start.ps1     # backend :8000 + frontend :5190 y abre el navegador
.\stop.ps1      # detiene solo los procesos de este proyecto
```
- Pruebas de la web: `npm --prefix frontend test` (Vitest + jsdom, sin red).
- Pruebas: `backend\.venv\Scripts\python -m pytest` (deterministas, sin red) · `... -m pytest -m integracion` (3 casos reales contra Groq y GEOCATMIN).
- Capturas: `backend\.venv\Scripts\python tests\e2e_capturas.py 1366 768` (Playwright, con `start.ps1` corriendo).
- Regenerar la base de normas: `backend\.venv\Scripts\python backend\scripts\ingest_kb.py --download`.
- Actualizar noticias: `cd backend; .venv\Scripts\python -m scraper.news` (`--dry-run -v` muestra qué entraría y por qué, sin escribir). Con el backend encendido: `POST /api/news/refresh`, o automático cada `NEWS_REFRESH_MIN` minutos (30 en `render.yaml`).

### Despliegue en Render
`render.yaml` (Blueprint, `runtime: docker`) construye el `Dockerfile` multi-etapa: Node compila `frontend/dist` y FastAPI lo sirve junto a la API (en `/` y `/api`). Solo hay que cargar `GROQ_API_KEY` en el panel; `LLM_PROVIDER=groq` y `NEWS_REFRESH_MIN=30` ya vienen en el archivo. Chequeo de salud: `/health`.

## 3. Uso de IA — criterio C (15 puntos)

| Herramienta o modelo | Para qué se usa | Dónde corre |
|---|---|---|
| Groq · `openai/gpt-oss-120b` (tier fuerte/medio) | Orquestador: redacta resumen, acciones y «qué no sabemos» desde resultados ya verificados. Normativo: elige qué oración de cada fragmento respalda un requisito y lo explica en lenguaje simple. Verificador: detecta promesas indebidas («cumple», «seguro», «aprobado») | Parte de la solución (API de Groq, desde el backend) |
| Groq · `openai/gpt-oss-20b` (tier rápido) | Explica en 2 frases los rangos de presupuesto; respaldo automático cuando el modelo grande se queda sin cuota | Parte de la solución |
| Anthropic Claude (opcional, `LLM_PROVIDER=anthropic`) | Proveedor alternativo por la misma capa `backend/app/llm.py` | Parte de la solución (desactivado por defecto) |
| Claude Code (Anthropic) con los subagentes de `.claude/agents/` | Construir el código, pruebas y auditoría | Apoyo para construirla |

**Qué NO usa IA:** la clasificación de riesgo del terreno y la regla del EMS, el **semáforo**, la **comparación de escenarios** (mismo agente de suelos, regla del EMS, presupuesto y semáforo, marcados como preliminares porque no pasan por el verificador de citas), las **capas del mapa** y la **guía de trámites** (contenido fijo en `kb/guia/tramites.json`, con una cita literal de cada ficha oficial consultada el 5-dic-2026; la cita de la E.050 se verifica contra la base de normas), la extracción de la cita literal, la zona sísmica, todo el cálculo de presupuesto, la verificación de citas, vigencia y aritmética, el chequeo de coherencia, la búsqueda en normas (SQLite FTS5), el árbol y el **scraper**. El scraper lee 15 fuentes (sitemaps de Google News, RSS, listados de gob.pe y la API JSON de sismos del IGP) e indica el origen de cada ítem: entidad pública, medio estatal, medio privado o dato de monitoreo. Usa **criterios explicables** en `backend/scraper/criterios.py`:
  - tema obligatorio y puntaje por términos, con más peso en el título;
  - exclusiones y penalización de macroeconomía y agro;
  - los sismos del IGP entran por magnitud o intensidad, y los de otros países quedan fuera;
  - fecha solo si es verificable y deduplicación por URL y título.

  Respeta robots.txt con 1 pedido por segundo por dominio.

- **Flujos de automatización o agentes:** un **orquestador** lanza en paralelo tres agentes:
  - **normativo:** RAG sobre el texto literal del RNE (E.030 2026, E.050, E.060, E.070) y la R.M. 217-2026;
  - **suelos:** peligros geológicos y susceptibilidad a movimientos en masa de INGEMMET GEOCATMIN. El suelo probable sale de los ensayos públicos de SENCICO (MASW/MAM) a menos de 1 km del punto exacto del lote, clasificados por código con la Tabla N° 3 de la E.030 2026; se toma el más desfavorable. Si no hay ensayo cerca, o no se marcó el punto, se usa la estimación por distrito;
  - **presupuesto:** valores oficiales CVU 2026 ajustados con los índices IUPC del INEI.

  Si el terreno cambia los supuestos, el orquestador marca un **conflicto** y relanza normativo y presupuesto. Después pasa todo por el **verificador** y emite el veredicto. Cada paso es un evento (`schemas/trace-event.schema.json`) que la web dibuja en vivo.
- **Cómo se verifica el resultado:**
  - **Citas:** la IA nunca copia texto. Solo indica el número de oración y el sistema extrae la cita literal. El verificador comprueba **por código** que la cita esté en el fragmento y que la norma y el artículo mostrados sean los correctos; si no, aparece en el árbol como «Cita rechazada: <motivo>».
  - **Presupuesto y coherencia:** el verificador recalcula la aritmética del presupuesto con una implementación independiente. Un chequeo de coherencia bloquea el informe si riesgo, pisos, EMS y semáforo se contradicen.
  - **Supuestos marcados:** la confianza del suelo se limita a 0,35, y cada supuesto sin fuente se marca como «supuesto del equipo».
  - **Lo que ve la persona:** cada resultado muestra su fuente (enlace a la página del PDF oficial o al servicio de INGEMMET), su confianza, y el tiempo, tokens y costo de cada agente.
- **Quién decide al final:** la persona. El veredicto se marca como «decisión humana necesaria», el aviso del CIP está fijo en pantalla y la primera acción siempre es contratar a un ingeniero civil colegiado. Un filtro determinista reescribe cualquier promesa (aprobar, certificar, garantizar, asegurar, «seguro», «cumple») como orientación preventiva.

## 4. Viabilidad — criterio D (10 puntos)

- **Costo de operación (estimación):**
  - **Medido:** la IA costó entre US$ 0,0005 y US$ 0,0011 por consulta en las corridas del 5-dic-2026. Se puede revisar en *Tiempo y costo por agente* de cada informe.
  - **Por volumen:** con ≈ US$ 0,001 por consulta, **1 000 consultas ≈ US$ 1 de IA**. Los precios de Groq salen de fuentes secundarias, ver `backend/app/llm_models.yaml`.
  - **Sin costo por consulta:** GEOCATMIN, la base de normas y el cálculo de presupuesto. El hosting en el plan gratis de Render es US$ 0.
  - **Límite real:** no es el dinero sino la cuota de Groq (8 000 tokens/min y 200 000 tokens/día por modelo en el plan gratuito). Por eso hay una cola de 2 consultas, un límite por IP, y un respaldo con plantillas fijas que mantiene el semáforo y las citas literales aunque la IA no responda.
- **Límites:**
  - El **tipo de suelo (S1–S4) es estimado por distrito** (supuesto del equipo, confianza ≤ 0,35). Solo un EMS da el dato real.
  - Ubicación por centroide del distrito; cobertura de 18 distritos de Lima y solo albañilería confinada.
  - **Supuestos del equipo en el presupuesto** (marcados, con confianza baja): área techada por piso, margen entre valor oficial y costo real, costo del EMS, honorarios de diseño y supervisión, ajuste de cimentación por suelo, medidas por peligro alto, escenarios ilustrativos de «no prevenir» y pesos del índice INEI compuesto. El CVU es un valor oficial de edificación, **no un presupuesto de obra**.
  - La E.070 (2006) usa la numeración antigua de zonas sísmicas (1–3). Sus fórmulas salen ilegibles del PDF, así que no se citan y se remite al artículo.
  - El buscador de normas acierta el artículo en 17 de 20 consultas de prueba como primer resultado (20 de 20 entre los 3 primeros).
  - En Render el plan gratis se duerme a los 15 min y `out/` (informes) es efímero.
  - **Scraper:**
    - Los criterios son reglas por palabras clave, sin IA: pueden dejar fuera notas relevantes redactadas con otras palabras.
    - Lee solo la primera página de cada fuente (el robots.txt de gob.pe no permite paginar) y abre como máximo 12 artículos por fuente y corrida (8 en INDECI, CENEPRED, INGEMMET, IGP y SENAMHI).
    - Una noticia sin fecha verificable no se publica, y una fuente que falla 3 veces seguidas se pausa 6 h.
- **Datos necesarios:** todos públicos.
  - **Normas:** RNE E.030 2026 (R.M. 183-2026-VIVIENDA), R.M. 217-2026-VIVIENDA, E.050 2018 (R.M. 406-2018-VIVIENDA), E.060 2009 y E.070 2006 (PDF oficiales de gob.pe).
  - **Terreno:** INGEMMET GEOCATMIN (`SERV_PELIGROS_GEOLOGICOS`, `SERV_SUSCEPTIBLE_MOV_MASA_REGIONAL`), con caché de los lotes de demo.
  - **Costos:** Cuadro de Valores Unitarios Oficiales de Edificación 2026 (R.D. 015-2025-VIVIENDA/VMVU-DGPRVU) e IUPC oct-2026, Área 4 Lima (R.J. 244-2026-INEI).
  - **Mapa:** límites distritales MINAM/INEI 2017.
  - **Para un piloto real harían falta:** microzonificación sísmica oficial (CISMID/MVCS), credenciales de CENEPRED SIGRID (hoy descartado: requiere token) y precios unitarios con fuente.
- **Qué falta para un piloto:**
  1. **Validar con ingenieros CIP** los requisitos y el semáforo sobre una muestra de casos reales.
  2. **Reemplazar los supuestos** por datos oficiales: microzonificación sísmica (suelo real por zona) y una tabla de precios unitarios con fuente (CAPECO u OSCE).
  3. **Operación:** proveedor de IA con más cuota, persistencia de informes, geocodificación de direcciones, registro de uso y consentimiento informado.
- **Mantenimiento de la base de normas:**
  1. El scraper (`python -m scraper.news` o `POST /api/news/refresh`) revisa las 15 fuentes de `FUENTES.md`, entre ellas las normas legales del Ministerio de Vivienda. Las normas técnicas (RNE, E.0xx) que aún no están en `kb/normas_manifest.json` aparecen en el Observatorio con el aviso «pendiente de cargar en la base de normas».
  2. Una persona revisa si una publicación cambia el texto técnico o solo plazos (caso de la R.M. 217-2026).
  3. Si cambia el texto, se actualiza `kb/normas_manifest.json` y se corre `ingest_kb.py --download`.
  4. `pytest` (`test_citas_fijas_siguen_siendo_literales`) comprueba que las citas fijas siguen siendo literales, y el verificador marca como «vigencia» las citas a versiones antiguas.

## 5. Componentes reutilizados y licencias

La solución se construye durante el hackathon (6.6). Todas las librerías son abiertas y existían antes del evento; sus licencias se tomaron de los metadatos de cada paquete instalado (PyPI / npm). El código propio está fechado en el historial de git.

| Componente | Origen y licencia | ¿Existía antes del 5 de diciembre? |
|---|---|---|
| FastAPI, Pydantic, PyYAML, BeautifulSoup | MIT ([fastapi](https://github.com/fastapi/fastapi), [pydantic](https://github.com/pydantic/pydantic), [pyyaml](https://github.com/yaml/pyyaml), [beautifulsoup4](https://www.crummy.com/software/BeautifulSoup/)) | Sí |
| Uvicorn, sse-starlette, httpx, python-dotenv, pypdf, lxml | BSD-3-Clause | Sí |
| feedparser | BSD-2-Clause | Sí |
| certifi (certificados raíz) | MPL-2.0 | Sí |
| Anthropic SDK (opcional) | Apache-2.0 | Sí |
| pytest · pytest-asyncio · Playwright (solo pruebas) | MIT · Apache-2.0 · Apache-2.0 | Sí |
| Vitest · jsdom · Testing Library (solo pruebas de la web) | MIT · MIT · MIT | Sí |
| React, Vite, @xyflow/react (React Flow), Tailwind CSS, oxlint | MIT | Sí |
| TypeScript | Apache-2.0 | Sí |
| lucide-react (iconos) | ISC | Sí |
| @vis.gl/react-google-maps (mapa del lote) · @types/google.maps | MIT · MIT | Sí |
| Google Maps JavaScript API y Places API (New) | Servicio de Google con sus [condiciones de uso](https://cloud.google.com/maps-platform/terms); clave propia restringida por dominio, solo si se configura | Sí |
| Ensayos geofísicos de suelo (microtremor, MASW, MAM, perforación) | [SENCICO — Catálogo de Perfiles de Suelo](https://perfilessuelos.sencico.gob.pe/CatalogoWeb), copia en `kb/suelos/sencico_ensayos.json` extraída el 5-dic-2026 | Dato público |
| Inter (@fontsource-variable/inter) | SIL OFL 1.1 | Sí |
| SQLite FTS5 | Dominio público | Sí |
| Imágenes Docker `node:22-slim` y `python:3.12-slim` | Imágenes oficiales de Docker Hub | Sí |
| Límites distritales de Lima (GeoJSON) | [MINAM, basado en INEI 2017](https://geoservidorperu.minam.gob.pe/arcgis/rest/services/GEOLOMAS_final/MapServer/0), extraído el 5-dic-2026 (ver `frontend/src/data/README.md`) | Dato público |
| Código propio: primera versión | Esquema TraceEvent, prompts de subagentes, inventario de fuentes, esqueleto backend/frontend y primera versión de agentes, KB y tests: commits del **4-dic-2026, 22:12–23:31 (hora de Lima)**, ver `git log` | Sí (4-dic, noche) |
| Código propio: versión entregada | Rediseño de la interfaz, mapa, comparación de presupuesto, auditoría y robustez (cola, límites, ejemplos guardados, Docker): commits del 5-dic-2026 | No |

## 6. Equipo

| Nombre | Rol |
|---|---|
| _Completar_ | _Completar_ |
| _Completar_ | _Completar_ |
| _Completar_ | _Completar_ |

## 7. Demo (opcional)

_Enlace a un video de hasta 3 minutos._

---

### Anexo técnico

**Arquitectura**
```
Web (React + React Flow) ──POST /api/consulta──▶ Orquestador
        ▲                                         ├─▶ normativo ─▶ KB normas (SQLite FTS5)
        │  SSE /api/consulta/{id}/stream          ├─▶ suelos ────▶ INGEMMET GEOCATMIN (ArcGIS REST, caché)
        │  (TraceEvents en vivo)                  ├─▶ presupuesto ▶ CVU 2026 + IUPC INEI (CSV con fuente)
        └─────────────────────────────────────────┴─▶ verificador ▶ veredicto + informe JSON
Scraper ─▶ data/news.jsonl ─▶ GET /api/news      Métricas reales ─▶ GET /api/metrics
```

| Endpoint (también sin el prefijo `/api`) | Qué devuelve |
|---|---|
| `POST /api/consulta` | `{id}` (422 si los datos no son válidos, 429 si se supera el límite por IP) |
| `GET /api/consulta/{id}/stream` | SSE: `trace` (TraceEvent), `end` (`{id, semaforo}`), `error`. Con `id = ejemplo-san-isidro`, `ejemplo-la-molina` o `ejemplo-chosica` reproduce una traza guardada |
| `GET /api/consulta/{id}/informe` | Informe final (semáforo, acciones, verificación, presupuesto, métricas) |
| `GET /api/kb/search?q=` · `GET /api/kb/chunk/{id}` | Búsqueda en normas · texto literal de un fragmento |
| `GET /api/news?tag=&tipo=` · `GET /api/metrics` · `GET /health` | Noticias y normas · métricas reales · salud |
| `GET /api/news/status` · `POST /api/news/refresh` | Estado del scraper por fuente · lanzar una actualización (202; 409 si ya corre; 429 si corrió hace menos de 5 min) |

**Seguridad:** sin claves en el repositorio ni en su historial; `backend/.env` está en `.gitignore` (ver `backend/.env.example`) y la imagen Docker no contiene secretos (se pasan como variables de entorno). Los registros de llamadas guardan modelo, tokens, latencia y costo, nunca la clave ni el contenido.
