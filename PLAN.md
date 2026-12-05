# Plan ConstruThon — Consultor Preventivo de Autoconstrucción Sísmica

> Hackathon: sábado 5 dic 2026, 9:00–17:00 (Lima). Entrega: solución funcionando + enlace/bot + repo GitHub (obligatorio) + video ≤3 min (opcional). Demo: 5 min + 3 min de preguntas.

## 0. Antes de las 9:00 (reglas de las bases)
- Las bases (6.6) dicen que la solución se construye DURANTE el sábado 5. Antes solo se practica y se conforman equipos. Este paquete (prompts de agentes, esquema, fuentes) es preparación; **declara en el README del repo** qué componentes y librerías abiertas reutilizas (6.6, 7.3).
- Inscripción cerraba el viernes 4 a las 12:00 (4.3). Confirma que tu equipo está registrado; si no, escribe ya a coordinador@aecode.ai.
- Agrega la cuenta de AECODE como miembro del repo (6.3). No subas claves ni datos personales (7.5). Solo datos públicos/de prueba (2.7).

## 1. Problema y propuesta
**Problema:** la autoconstrucción en Perú se hace sin saber qué exige la norma sísmica, qué suelo hay debajo, ni cuánto cuesta hacerlo bien. Es informalidad + terremotos (ejemplos del reto, 2.2).
**Solución:** una web con dos apartados:
1. **Consultor preventivo** (no es un chat): formulario guiado → el agente muestra en vivo su **árbol de razonamiento** con 3 skills (Normativo, Suelos, Presupuesto) y un Verificador. Termina en semáforo + acciones, y la decisión queda en la persona (2.3).
2. **Observatorio**: noticias/normas en tiempo real (scraping), métricas del sistema y base de conocimiento consultable.

## 2. Mapeo a la rúbrica (100 pts)
| Criterio | Pts | Cómo lo cubrimos |
|---|---|---|
| A Problema e impacto | 25 | Usuario: autoconstructor/familia + municipalidades. Cambio: pasa de "no sé" a lista de riesgos y acciones citadas. |
| B Producto que funciona | 25 | Caso completo: lote → veredicto sin errores; avisa/recomienda/guía (no solo tablero). Probar desde un enlace público. |
| C Uso de IA | 15 | Agentes + flujos en paralelo, cada afirmación con cita verificable, Verificador independiente, decisión final humana. |
| D Viabilidad | 10 | Costo por consulta (métrica en vivo), límites declarados, datos necesarios, qué falta para piloto. |
| E Demo | 25 | El árbol cuenta la historia solo. Guion de 5 min abajo. |

## 3. Arquitectura
```
Usuario ─▶ [Web: Apartado 1] ─▶ POST /consulta ─▶ ORQUESTADOR (Opus)
                                        ├─▶ normativo (Sonnet) ─▶ KB normas (RAG por artículo)
                                        ├─▶ suelos (Sonnet) ─▶ GEOCATMIN / SIGRID (REST)
                                        └─▶ presupuesto (Sonnet) ─▶ KB precios + índice INEI
                                  ▶ verificador (Opus) ▶ veredicto
Todos emiten TraceEvent (JSONL) ─▶ SSE ─▶ React Flow (árbol en vivo)
scraper (Haiku) ─▶ data/news.jsonl ─▶ [Web: Apartado 2]; normas nuevas ─▶ kb-metricas (Haiku) ─▶ KB
```
**Reparto de modelos (costo/calidad):** Opus solo donde un error es caro (orquestar, verificar). Sonnet para el trabajo de dominio. Haiku para tareas repetitivas (scraping, ingesta, métricas).

## 4. Cronograma sábado (equipo de 3–4)
| Hora | Hito | Responsable sugerido |
|---|---|---|
| 9:00–9:30 | Escuchar ejes del reto (2.6), fijar alcance: 1 caso de uso (vivienda 2–3 pisos albañilería confinada en Lima) | Todos |
| 9:30–11:00 | KB: bajar E.030/E.050/E.060/E.070, trocear por artículo (`kb-metricas`). Esqueleto web + esquema TraceEvent | A: datos · B: front |
| 11:00–13:00 | Agentes normativo y suelos funcionando con citas. Árbol React Flow con eventos mock | A+C · B |
| 13:00–14:00 | Almuerzo + integración orquestador → SSE → árbol en vivo | Todos |
| 14:00–15:00 | Presupuesto + verificador. Scraper y feed del Apartado 2 | C · D |
| 15:00–16:00 | Métricas, pulido, probar con 3 casos (bajo/medio/alto riesgo). Repo y README (IA usada, qué corre dónde) | Todos |
| 16:00–corte | Desplegar, probar el enlace desde otro dispositivo, subir formulario de entrega, video opcional | Todos |
*(Confirma la hora exacta de corte en los canales oficiales, 6.1.)*

**Recorte si falla el tiempo (en este orden):** 1) presupuesto en rango simple sin ajuste de índice · 2) scraper con 3 fuentes · 3) exportar PDF · 4) replay del árbol. **No recortar:** árbol en vivo, citas verificables, verificador.

## 5. Guion de demo (5 min)
1. (30 s) Problema: foto/dato de autoconstrucción y sismos. Quién sufre.
2. (60 s) Ingresar un lote real de prueba. El árbol se arma solo.
3. (90 s) Clic en un nodo: la cita del artículo + enlace. "No confíes en mí, verifica".
4. (60 s) Momento wow: un nodo `conflicto` (el suelo cambia lo que pide la norma y el presupuesto) y el Verificador lo marca.
5. (30 s) Veredicto con semáforo + "la decisión es tuya, consulta a un CIP".
6. (30 s) Apartado 2: noticia nueva que apareció hace minutos + métricas (costo/consulta).
7. (30 s) Viabilidad: costo por consulta, límites, qué falta para piloto.

## 6. Riesgos
- Servicios GEOCATMIN/SIGRID caídos o lentos → cachear respuestas de 3 lotes de demo y mostrar `retrieved_at`.
- Norma desactualizada (E.030 cambió en 2026) → verificar versión vigente en El Peruano antes de cargar.
- Alucinación de citas → el Verificador compara `quote` contra el chunk; sin match no pasa.
- Sobre-promesa → siempre "orientación preventiva, no reemplaza ingeniero CIP ni licencia".

## 7. Cómo usar este paquete
Abre la carpeta con Claude Code: los agentes en `.claude/agents/` quedan disponibles como subagentes (`orquestador`, `normativo`, etc.). Empieza con: *"Usa el agente kb-metricas para cargar E.030 y E.050 desde FUENTES.md"* y luego *"frontend-arbol: crea el esqueleto con el mock de trace"*.
