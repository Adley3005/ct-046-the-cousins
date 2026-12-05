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
cp .env.example .env            # completa ANTHROPIC_API_KEY
cd backend && python -m venv .venv && .venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python -m uvicorn app.main:app --port 8000
cd ../frontend && npm install && npm run dev   # http://localhost:5173 (proxy /api → :8000)
```

## IA usada y qué corre dónde
| Componente | IA / modelo | Dónde corre |
|---|---|---|
| Orquestador | Claude Opus (`claude-opus-5-5`) vía API de Anthropic | Backend FastAPI |
| Verificador | Claude Opus | Backend FastAPI |
| Normativo, Suelos, Presupuesto | Claude Sonnet (`claude-sonnet-5`) | Backend FastAPI |
| Scraper de noticias, ingesta KB y métricas | Claude Haiku (`claude-haiku-4-5-20251001`) donde se necesita resumir/clasificar; el resto es código determinista | Backend / scripts |
| Construcción del código | Claude Code (Anthropic) con subagentes de `.claude/agents/` | Equipo de desarrollo |
| Árbol de razonamiento | Sin IA: React Flow renderiza los TraceEvents | Navegador |

Cada afirmación normativa o de precio lleva una cita verificable (fuente + artículo/capa + enlace + fecha de consulta). El Verificador compara cada cita contra el texto de la KB.

## Datos y fuentes
Solo datos públicos o de prueba (ver `FUENTES.md`): RNE (E.030, E.050, E.060, E.070), El Peruano, INGEMMET GEOCATMIN (ArcGIS REST público), INEI (IUPC/IPMC). CENEPRED SIGRID requiere token y no se usa sin credenciales oficiales.

## Librerías abiertas reutilizadas
FastAPI, Uvicorn, sse-starlette, httpx, python-dotenv, Anthropic Python SDK, Pydantic · React, Vite, @xyflow/react (React Flow), @dagrejs/dagre, Tailwind CSS. SQLite FTS5 para búsqueda.

## Preparación previa al evento (declaración, bases 6.6 / 7.3)
Material de preparación reutilizado: prompts de subagentes, esquema TraceEvent, traza mock, inventario de fuentes y pruebas de conectividad de servicios públicos. Las fechas de cada componente constan en el historial de git.

## Seguridad
Sin claves en el repo: usar `.env` (ignorado por git). Ver `.env.example`.
