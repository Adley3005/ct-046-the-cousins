# ¿Cómo hacer visible el razonamiento del agente? (sin chat genérico)

## Idea central
Cada agente emite **TraceEvents** (ver `schemas/trace-event.schema.json`). La web los pinta como un **árbol de decisión vivo**: nodos = pasos (pregunta, plan, herramienta, evidencia, conflicto, veredicto); aristas = dependencias. Al hacer clic en un nodo ves el razonamiento en lenguaje simple + la cita exacta + el enlace a la norma.

Esto responde directamente al criterio C de la rúbrica ("se puede explicar dónde se usa la IA y el resultado se puede verificar") y a las bases 2.3.

## Opción recomendada para el hackathon: UI propia con React Flow
- Librería: `@xyflow/react` (React Flow) + `dagre`/`elkjs` para auto-layout. Es la forma más rápida de tener nodos animados y clicables con control total del diseño.
- Streaming: Server-Sent Events (SSE) desde el backend; un evento = un nodo nuevo.
- Plan B sin backend: reproducir `mock/trace-demo.jsonl` con `setTimeout`.
- Elementos visuales que suman puntos en la demo: color por agente · badge de modelo · borde por estado · nodos `conflicto` en rojo · replay con slider · panel de evidencia · semáforo final.
- Alternativa ligera si no hay tiempo: Mermaid (`flowchart`) generado desde los eventos (menos pulido, 20 minutos).

## Herramientas de observabilidad (para el equipo y para mostrar en "viabilidad")
Úsalas como complemento (debugging y métricas), no como la UI principal para el jurado.

| Herramienta | Para qué | Notas verificadas |
|---|---|---|
| **Langfuse** | Trazas, costos, latencia, evaluaciones de agentes; auto-hospedable | Licencia MIT según su propia página de comparación; SDK Python/JS |
| **Arize Phoenix** | Trazas con OpenTelemetry/OpenInference, evaluaciones, vistas de trayectoria de agentes | Hay desacuerdo entre fuentes sobre su licencia (Langfuse dice Elastic License 2.0; Arize dice MIT). Revisa el repo antes de usarlo si importa |
| **LangSmith / LangGraph Studio** | Visual debugging del "run tree" si usas LangChain/LangGraph | Muy integrado con LangGraph; propietario |
| **OpenTelemetry** | Estándar para emitir spans desde cualquier agente | Phoenix es compatible con Claude Agent SDK, LangGraph, CrewAI, etc. según Arize |

**Recomendación:** emite TraceEvents propios para la UI del jurado, y en paralelo envía spans a Langfuse (o Phoenix) para tener costo/latencia reales en el panel de métricas del Apartado 2 y poder decir "esto es medible" en el criterio D.

## Qué mostrar en cada nodo
`título corto` · icono del agente · estado · confianza (barra) · ⏱ latencia · 💲 costo · 📎 nº de evidencias. Clic → detalle.
