# Consultor Preventivo de Autoconstrucción Sísmica — ConstruThon 2026

Web para familias que van a construir su casa en Lima (albañilería confinada, 1–5 pisos):

1. **Consultor preventivo** — formulario guiado (no es un chat). Al pulsar *Analizar*, varios agentes trabajan en paralelo y su razonamiento se dibuja **en vivo como un árbol**: qué exige la norma (con cita literal y enlace), qué peligros tiene el terreno (mapas oficiales de INGEMMET), cuánto cuesta construir bien (rangos con valores oficiales) y qué encontró el **verificador**. Termina en un **semáforo**, 3–5 acciones priorizadas y «qué no sabemos».
2. **Observatorio** — noticias, normas y sismos del sector (entidades públicas como SENCICO, Vivienda, INDECI, INGEMMET, IGP y SENAMHI; catálogo de sismos del IGP; medios como El Peruano, Andina, Gestión, El Comercio, RPP e Infobae; lista en `FUENTES.md`), métricas reales del sistema (latencia y costo por consulta, % de citas verificadas, conflictos detectados) y buscador de la base de normas.

> **Orientación preventiva.** No reemplaza a un ingeniero civil colegiado (CIP), ni al Estudio de Mecánica de Suelos, ni a la licencia de edificación. La decisión final es de la persona.

## Probar en 1 minuto
**URL pública:** `https://__________.onrender.com` ← completar tras el despliegue (el plan gratis tarda ~1 min en despertar).

1. Abre la URL. En **Datos del proyecto** pulsa uno de los **ejemplos guardados** (no usan IA, responden al instante):

   | Lote sugerido | Datos | Qué deberías ver |
   |---|---|---|
   | **San Isidro** | 120 m², 2 pisos, S/ 250 000 | Semáforo **verde**: riesgo bajo, EMS como buena práctica, presupuesto dentro del rango |
   | **La Molina** | 120 m², 3 pisos, S/ 180 000 | **Amarillo**: por 3 pisos el EMS es RECOMENDADO; presupuesto por debajo del mínimo |
   | **Chosica** (Lurigancho) | 100 m², 3 pisos, S/ 180 000 | **Rojo**: peligro geológico alto (INGEMMET), conflicto detectado y agentes relanzados |
2. Para una consulta **en vivo**, elige uno de esos distritos con los mismos datos y pulsa **Analizar proyecto** (20–80 s). Mira el árbol en *Flujo de análisis*, las citas en *Evidencias* (cada una abre el PDF oficial en su página) y el gráfico en *Presupuesto*.
3. En **Observatorio**: noticias del sector, búsqueda en las normas (prueba «albañilería confinada» o «capacidad de carga») y métricas reales de las consultas.

Límites de uso del servidor público: 2 análisis a la vez (el resto espera en cola con su posición visible) y 6 consultas en vivo por hora por IP. Los ejemplos guardados no cuentan.

## Cómo ejecutar
Requisitos: Windows, Python 3.12+, Node 20+.
```powershell
copy backend\.env.example backend\.env      # completa GROQ_API_KEY (nunca se sube al repo)
cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements-dev.txt; cd ..
cd frontend; npm install; cd ..
.\start.ps1     # backend :8000 + frontend :5190 y abre el navegador
.\stop.ps1      # detiene solo los procesos de este proyecto
```
- Regenerar la base de normas desde los PDF oficiales: `backend\.venv\Scripts\python backend\scripts\ingest_kb.py --download`
- Actualizar noticias: `cd backend; .venv\Scripts\python -m scraper.news` (`--dry-run -v` muestra qué entraría y por qué, sin escribir). Con el backend encendido: `POST /news/refresh`, o automático cada `NEWS_REFRESH_MIN` minutos (`backend/.env`)
- Pruebas: `backend\.venv\Scripts\python -m pytest` (deterministas, sin red) · `... -m pytest -m integracion` (3 casos reales contra Groq y GEOCATMIN, ~3 min)
- Capturas: `backend\.venv\Scripts\python tests\e2e_capturas.py` (Playwright; con `start.ps1` corriendo)
- Sin IA: botones **«Ver ejemplo guardado»** (trazas reales en `mock/ejemplos/`) o el modo **«Simulación»** (reproduce `mock/trace-demo.jsonl`).
- Imagen Docker local: `docker build -t construthon . ; docker run -p 8000:8000 --env-file backend/.env construthon` → http://127.0.0.1:8000

## Despliegue en Render (una imagen Docker: web + API)
1. Render → **New → Blueprint** → conectar este repo. Usa `render.yaml` (runtime `docker`, `Dockerfile` multi-etapa: compila `frontend/dist` con Node y lo sirve FastAPI junto a la API en `/api`).
2. En el servicio `construthon`, cargar la variable secreta **`GROQ_API_KEY`**. `LLM_PROVIDER=groq` ya viene en `render.yaml`. No hace falta nada más (web y API comparten origen, sin CORS).
3. Probar: `https://<servicio>.onrender.com/` (la web), `/health` y `/api/metrics`.

Notas: la base de normas (`kb/normas.sqlite`, 2,9 MB, datos públicos) va en el repo, así que el build no descarga PDF. El plan *free* se duerme tras 15 min sin uso (el primer pedido tarda ~1 min): despertarlo antes de la demo. `out/` (trazas e informes) es efímero en Render.

## IA usada y qué corre dónde
**En el producto:** LLMs de **Groq** (API compatible con OpenAI) a través de `backend/app/llm.py`, una capa independiente del proveedor con reintentos, timeout y registro de tokens/latencia/costo por llamada (`out/llm_calls.jsonl` y `TraceEvent.metrics`). Modelos por *tier* en `backend/app/llm_models.yaml`; Anthropic (Claude) es proveedor opcional (`LLM_PROVIDER=anthropic`).

| Componente | ¿Usa IA? | Modelo (Groq) | Qué hace la IA | Qué hace el código |
|---|---|---|---|---|
| Orquestador | Sí (tier fuerte) | `openai/gpt-oss-120b` | Redacta resumen, acciones y «qué no sabemos» a partir de resultados ya verificados | Plan, ejecución en paralelo (asyncio), detección de conflicto y relanzamiento, **semáforo por reglas**, filtro final de promesas |
| Normativo | Sí (tier medio) | `openai/gpt-oss-120b` | Elige qué oraciones de los fragmentos recuperados respaldan cada requisito y lo explica en lenguaje simple | Búsqueda FTS5, **extracción literal de la cita** (la IA solo indica el número de oración), zona sísmica (Anexo II E.030) y disposición transitoria R.M. 217-2026 |
| Suelos | Sí (tier rápido) | `openai/gpt-oss-20b` | Explica el resultado en 2–3 frases, sin agregar hechos | Consultas ArcGIS REST a GEOCATMIN con caché, suelo estimado por distrito, **clasificación de riesgo por reglas** |
| Presupuesto | Sí (tier rápido) | `openai/gpt-oss-20b` | Explica los rangos en 2 frases | **Todo el cálculo** (CVU 2026 × IUPC, 3 escenarios) |
| Verificador | Sí (tier fuerte), solo para promesas | `openai/gpt-oss-120b` | Detecta sobre-afirmaciones («cumple», «seguro», «aprobado») y propone reescritura | **Sin IA:** cita ↔ texto de la norma (`app.kb.quote_in_chunk`), vigencia contra el manifiesto, aritmética recalculada con implementación independiente, consistencia de pisos/zona/suelo |
| Base de normas | No | — | — | SQLite FTS5 (bm25) sobre el texto literal de los PDF oficiales |
| Scraper de noticias | No | — | — | Sitemaps de Google News, RSS, listados de gob.pe y la API JSON de sismos del IGP (15 fuentes, ver `FUENTES.md`); cada ítem dice su origen: entidad pública, medio estatal, medio privado o dato de monitoreo; robots.txt, 1 req/s por dominio, reintentos. **Criterios explicables** en `backend/scraper/criterios.py` (tema obligatorio, puntaje por términos con más peso en el título, penalización de macroeconomía y agro, exclusiones, sismos de otros países fuera; los sismos del IGP entran por magnitud o intensidad, no por palabras); fecha solo si es verificable; deduplicación por URL y título; estado por fuente |
| Árbol de razonamiento | No | — | — | React Flow dibuja los TraceEvents (layout propio en columnas) |

Costo medido: **≈ US$ 0,003 por consulta** (precios de Groq tomados de fuentes secundarias, ver `llm_models.yaml`).

**Para construir el código:** Claude Code (Anthropic) con los subagentes de `.claude/agents/` (Opus para orquestar/verificar, Sonnet para dominio y frontend, Haiku para scraping e ingesta).

## Arquitectura
```
Web (React + React Flow) ──POST /consulta──▶ Orquestador
        ▲                                     ├─▶ normativo ─▶ KB normas (SQLite FTS5)
        │  SSE /consulta/{id}/stream          ├─▶ suelos ────▶ INGEMMET GEOCATMIN (ArcGIS REST, caché)
        │  (TraceEvents en vivo)              ├─▶ presupuesto ▶ CVU 2026 + IUPC INEI (CSV con fuente)
        └─────────────────────────────────────┴─▶ verificador ▶ veredicto + informe JSON
Scraper ─▶ data/news.jsonl ─▶ GET /news      Métricas reales ─▶ GET /metrics
```
Contrato único entre agentes y UI: `schemas/trace-event.schema.json`. Cada consulta se guarda en `out/trace-<id>.jsonl` y `out/informe-<id>.json`.

| Endpoint | Qué devuelve |
|---|---|
| `POST /consulta` | `{id}` |
| `GET /consulta/{id}/stream` | SSE: `trace` (TraceEvent), `end` (`{id, semaforo}`), `error` |
| `GET /consulta/{id}/informe` | Informe final (semáforo, acciones, verificación, presupuesto, métricas) |
| `GET /kb/search?q=` · `GET /kb/chunk/{id}` | Búsqueda en normas · texto literal de un fragmento |
| `GET /news?tag=&tipo=` · `GET /metrics` | Noticias y normas · métricas reales |
| `GET /news/status` · `POST /news/refresh` | Estado del scraper por fuente · lanzar una actualización (202; 409 si corre; 429 si corrió hace < 5 min) |

## Datos y fuentes (solo públicos)
| Dato | Fuente | Estado |
|---|---|---|
| E.030 Diseño Sismorresistente **2026** | R.M. 183-2026-VIVIENDA (PDF oficial gob.pe) | Verificado. La R.M. 217-2026-VIVIENDA solo cambia la disposición transitoria (trámites en curso pueden usar la versión anterior); también está en la KB |
| E.050 Suelos y Cimentaciones 2018 | R.M. 406-2018-VIVIENDA | Verificado |
| E.060 Concreto Armado 2009 · E.070 Albañilería 2006 | D.S. 010-2009 / D.S. 011-2006-VIVIENDA (PDF en gob.pe) | Sin revisar modificatorias posteriores |
| Peligros geológicos y susceptibilidad a movimientos en masa | INGEMMET GEOCATMIN (`SERV_PELIGROS_GEOLOGICOS`, `SERV_SUSCEPTIBLE_MOV_MASA_REGIONAL`) | Verificado; respuestas de los lotes de demo en `cache/` |
| Valores por m² | Cuadro de Valores Unitarios Oficiales de Edificación 2026, Lima (R.D. 015-2025-VIVIENDA/VMVU-DGPRVU) | Verificado |
| Ajuste de precios | IUPC oct-2026, Área 4 Lima (R.J. 244-2026-INEI, base dic-2025=100) | Verificado; extraído del PDF por `backend/scripts/extract_iupc.py` |
| CENEPRED SIGRID | — | **Descartado**: requiere token |

## Límites conocidos
- **Tipo de suelo S1–S4 = ESTIMADO por distrito** (`kb/suelos/distritos.csv`, supuesto del equipo, confianza ≤ 0,35). Solo un EMS da el dato real.
- **Supuestos del equipo en el presupuesto** (sin fuente verificable, marcados y con confianza baja): área techada por piso, margen entre valor oficial y costo real, costo del EMS, honorarios de diseño y supervisión, ajustes de cimentación por suelo, medidas por peligro alto, escenarios ilustrativos de «no prevenir» y los pesos del índice INEI compuesto.
- El CVU es un valor oficial de edificación, **no un presupuesto de obra**.
- **E.070 (2006) usa la numeración antigua de zonas sísmicas (1–3)**, distinta de la E.030 2026 (zonas 1–4). Las fórmulas de la E.070 salen ilegibles del PDF: no se citan, se remite al artículo.
- Ubicación por centroide aproximado de distrito si no se ingresan coordenadas.
- Cobertura: solo Lima Metropolitana y albañilería confinada.
- Groq (plan on_demand) limita `gpt-oss-120b` a 8 000 tokens/min: dos consultas seguidas pueden esperar unos segundos (reintentos automáticos).
- El verificador basado en IA a veces marca como «promesa» frases prudentes (falsos positivos; solo generan advertencias).
- Scraper: los criterios son reglas por palabras clave (sin IA): pueden dejar fuera notas relevantes redactadas con otras palabras. Solo lee la primera página de cada fuente (robots.txt de gob.pe no permite paginar) y abre como máximo 12 artículos por fuente y corrida (8 en INDECI, CENEPRED, INGEMMET, IGP y SENAMHI); lo pendiente se completa en la siguiente. Una noticia sin fecha verificable no se publica. Una fuente que falla 3 veces seguidas se pausa 6 h. En Render el disco es efímero: el estado y la memoria de descartes se pierden al reiniciar.

## Qué falta para un piloto (criterio D)
1. Validación con **ingenieros CIP** de los requisitos y del semáforo (muestra de casos reales).
2. **Microzonificación sísmica** oficial (CISMID/MVCS) para reemplazar el suelo estimado por distrito.
3. Credenciales de **CENEPRED SIGRID** e integración de mapas de inundación.
4. Tabla de **precios unitarios** con fuente (CAPECO u OSCE) para reemplazar los supuestos del equipo.
5. Geocodificación real de direcciones y cobertura de otras regiones.
6. Plan de pago o proveedor con mayor límite de tokens; caché de consultas repetidas.
7. Registro de uso y consentimiento informado; persistencia de informes (hoy `out/` es efímero en Render).

### Costo estimado (estimación, no presupuesto)
- **IA por consulta, medido:** entre US$ 0,0005 y US$ 0,0011 en las corridas del 5-dic-2026 (casos de demo; ver *Tiempo y costo por agente* en cada informe y `out/llm_calls.jsonl`). Usamos **≈ US$ 0,001 por consulta**.
- **1 000 consultas ≈ US$ 1 de IA** (estimación con el costo medido; puede subir si se usan modelos más grandes o si hay reintentos). GEOCATMIN, la base de normas y el cálculo de presupuesto no tienen costo por consulta.
- El límite real hoy no es el dinero sino la **cuota de Groq** (tokens por minuto): por eso la cola de 2 y el respaldo con plantillas fijas.

### Mantenimiento de la base de normas
1. El **scraper** (`python -m scraper.news`, o `POST /news/refresh`) revisa las 15 fuentes de `FUENTES.md`, entre ellas las normas legales del Ministerio de Vivienda. Las normas técnicas (RNE, E.0xx) que aún no están en `kb/normas_manifest.json` aparecen en el Observatorio con el aviso «pendiente de cargar en la base de normas» (`requiere_ingesta_kb`).
2. Una persona revisa si la publicación **modifica el texto técnico** o solo plazos o disposiciones transitorias (caso de la R.M. 217-2026-VIVIENDA).
3. Si cambia el texto: se actualiza la entrada en `kb/normas_manifest.json` (versión, dispositivo, URL oficial, fecha de verificación) y se corre `scripts/ingest_kb.py --download`, que regenera `kb/normas.sqlite`.
4. `pytest` comprueba que las citas fijas (zona sísmica, R.M. 217) siguen siendo literales (`test_citas_fijas_siguen_siendo_literales`). El verificador marca como **vigencia** cualquier cita a una versión distinta de la del manifiesto.
5. Se versiona `normas.sqlite` y Render vuelve a desplegar solo.

## Librerías abiertas reutilizadas
Licencias tomadas de los metadatos de cada paquete instalado (PyPI / npm).

| Parte | Librería | Licencia |
|---|---|---|
| Backend | FastAPI, PyYAML, Pydantic, truststore, BeautifulSoup | MIT |
| Backend | Uvicorn, sse-starlette, httpx, python-dotenv, pypdf, lxml | BSD-3-Clause |
| Backend | feedparser | BSD-2-Clause |
| Backend | certifi (certificados raíz) | MPL-2.0 |
| Backend | Anthropic SDK (opcional) | Apache-2.0 |
| Pruebas | pytest | MIT |
| Pruebas | pytest-asyncio, Playwright | Apache-2.0 |
| Frontend | React, Vite, @xyflow/react (React Flow), Tailwind CSS, oxlint | MIT |
| Frontend | TypeScript | Apache-2.0 |
| Frontend | lucide-react (iconos) | ISC |
| Frontend | Inter (@fontsource-variable) | OFL-1.1 |
| Búsqueda | SQLite FTS5 | Dominio público |

Despliegue: Docker con las imágenes oficiales `node` y `python`.

## Preparación previa al evento (bases 6.6 / 7.3)
Material de preparación reutilizado: prompts de subagentes, esquema TraceEvent, traza mock, inventario de fuentes y pruebas de conectividad de servicios públicos. Las fechas de cada componente constan en el historial de git.

## Seguridad
Sin claves en el repo: `backend/.env` está en `.gitignore` (ver `backend/.env.example`). Los registros de llamadas guardan modelo, tokens, latencia y costo, nunca la clave ni el contenido.
