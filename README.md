# Consultor Preventivo de Autoconstrucción Sísmica — ConstruThon 2026

Web con dos apartados:
1. **Consultor preventivo**: formulario guiado → el agente muestra en vivo su árbol de razonamiento (Normativo, Suelos, Presupuesto + Verificador) y termina en un semáforo con acciones. La decisión final es de la persona; siempre se recomienda un ingeniero civil colegiado (CIP).
2. **Observatorio**: noticias y normas nuevas, métricas del sistema y buscador de la base de conocimiento.

> Orientación preventiva. No reemplaza a un ingeniero CIP, un estudio de mecánica de suelos ni la licencia de edificación.

## Estructura
| Carpeta | Qué contiene |
|---|---|
| `backend/` | API Python (FastAPI) + SSE. Agentes y orquestador |
| `frontend/` | Vite + React + TypeScript + `@xyflow/react` + dagre + Tailwind |
| `kb/` | Base de conocimiento de normas (SQLite FTS5, por artículo) |
| `data/` | Datos generados: noticias (`news.jsonl`), precios con fuente |
| `cache/` | Respuestas cacheadas de servicios públicos para la demo |
| `out/` | Salidas temporales (no se versionan) |
| `schemas/trace-event.schema.json` | **Contrato único** de eventos entre agentes y UI |
| `mock/trace-demo.jsonl` | Traza de ejemplo (datos ilustrativos) |
| `.claude/agents/` | Prompts de los subagentes (preparación previa al evento) |

## Cómo correr
```bash
cp backend/.env.example backend/.env   # completa GROQ_API_KEY
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python -m uvicorn app.main:app --port 8000
cd ../frontend && npm install && npm run dev   # http://localhost:5173 (proxy /api → :8000)
```

## IA usada y qué corre dónde
**En el producto (en ejecución):** LLMs servidos por **Groq** (API compatible con OpenAI) a través de `backend/app/llm.py`, una capa independiente del proveedor. Los modelos se eligen por tier en `backend/app/llm_models.yaml`; Anthropic (Claude) queda como proveedor opcional con `LLM_PROVIDER=anthropic`.

| Componente | Tier | Modelo (Groq) | Dónde corre |
|---|---|---|---|
| Orquestador | fuerte | `openai/gpt-oss-120b` (razonamiento alto) | Backend FastAPI |
| Verificador — consistencia entre agentes y sobre-afirmaciones | fuerte | `openai/gpt-oss-120b` (razonamiento alto) | Backend FastAPI |
| Verificador — citas, vigencia y aritmética | — | **Sin IA**: código determinista (`app.kb.quote_in_chunk`, manifiesto de normas) | Backend FastAPI |
| Normativo, Suelos, Presupuesto | medio | `openai/gpt-oss-120b` (razonamiento medio) | Backend FastAPI |
| Scraper de noticias | rápido (previsto) | `openai/gpt-oss-20b` para resúmenes; **hoy** resumen extractivo y etiquetas por palabras clave, sin IA | Backend / scripts |
| Búsqueda en normas (KB) | — | Sin IA: SQLite FTS5 (bm25) sobre texto literal de los PDF oficiales | Backend |
| Consultas de suelo | — | Sin IA: ArcGIS REST de INGEMMET GEOCATMIN | Backend |
| Árbol de razonamiento | — | Sin IA: React Flow renderiza los TraceEvents | Navegador |

Cada llamada registra modelo, tokens, latencia y costo estimado (`out/llm_calls.jsonl` y `TraceEvent.metrics`). Precios de Groq tomados de fuentes secundarias (ver `llm_models.yaml`), a confirmar en la consola de Groq.

**Para construir el código:** Claude Code (Anthropic) con los subagentes de `.claude/agents/` (Opus para orquestar/verificar, Sonnet para dominio y frontend, Haiku para scraping e ingesta).

Cada afirmación normativa o de precio lleva una cita verificable (fuente + artículo/capa + enlace + fecha de consulta).

## Datos y fuentes
Solo datos públicos o de prueba (ver `FUENTES.md`): RNE (E.030, E.050, E.060, E.070), El Peruano, INGEMMET GEOCATMIN (ArcGIS REST público), INEI (IUPC/IPMC). CENEPRED SIGRID requiere token y no se usa sin credenciales oficiales.

## Librerías abiertas reutilizadas
FastAPI, Uvicorn, sse-starlette, httpx, python-dotenv, PyYAML, pypdf, BeautifulSoup, feedparser, lxml, Anthropic Python SDK (opcional), Pydantic · React, Vite, @xyflow/react (React Flow), @dagrejs/dagre, Tailwind CSS. SQLite FTS5 para búsqueda.

## Preparación previa al evento (declaración, bases 6.6 / 7.3)
Material de preparación reutilizado: prompts de subagentes, esquema TraceEvent, traza mock, inventario de fuentes y pruebas de conectividad de servicios públicos. Las fechas de cada componente constan en el historial de git.

## Seguridad
Sin claves en el repo: usar `backend/.env` (ignorado por git). Ver `backend/.env.example`.
