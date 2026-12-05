# Handoff para Codex · Consultor Preventivo de Autoconstrucción

El frontend del repositorio es el prototipo interactivo y la referencia de implementación. El rediseño toma los seis cambios del [PDF de auditoría](../Auditoria_UX_Consultor.pdf) y los aplica sobre la aplicación React, el contrato FastAPI y los datos existentes. Las [capturas de la auditoría final](./auditoria-ux/) documentan los estados recorridos. [screenshots_2](../screenshots_2/) conserva la línea de partida.

## Ejecutar y revisar

- Sigue [Inicio rápido](../README.md) para arrancar FastAPI en `127.0.0.1:8000` y Vite en `127.0.0.1:5190`. El proxy definido en [vite.config.ts](../frontend/vite.config.ts) publica las rutas del backend bajo `/api`.
- En el Consultor, «Ver caso de ejemplo» ejecuta la traza de [mock/trace-demo.jsonl](../mock/trace-demo.jsonl). El ejemplo corresponde a La Molina, 120 m², tres pisos, albañilería confinada y S/ 250 000.
- Para la referencia en vivo, usa La Molina, 120 m², tres pisos, albañilería confinada y S/ 180 000. La consulta auditada produjo 41 operaciones. Las operaciones, fuentes y cifras de futuras ejecuciones dependen de la respuesta del servidor.
- En Observatorio → Base normativa, busca «cimentación». En Actividad del sistema, completa primero una consulta en vivo para comparar datos agregados con los de la sesión.
- Comprueba compilación y lint con `npm --prefix frontend run build` y `npm --prefix frontend run lint`.

## Sistema visual

| Token | Valor | Uso |
| --- | --- | --- |
| `--ink` | `#1b2b36` | Texto principal |
| `--muted` | `#425d67` | Descripciones y metadatos |
| `--petrol` / `--petrol-dark` | `#124b59` / `#103d48` | Acción primaria, foco, navegación, vínculos y selección |
| `--paper` / `--wash` | `#f3f7f7` / `#e9f2f2` | Fondo de trabajo y contexto activo |
| `--line` / `--control-line` | `#d2dfe1` / `#718991` | División entre superficies y contorno de controles |
| Advertencia / crítico | `#a05a18` / `#a02d32` | Borde del resultado con texto explícito |
| Marcador de presupuesto | `#a14b20` | Referencia vertical y leyenda |

Tipografía Inter Variable local, con texto base de 14 px, etiquetas auxiliares de 13 px, títulos de sección de 17–18 px y título de página de 28–39 px. Las cifras comparables usan números tabulares. Se reutilizan los iconos de Lucide y el mapa vectorial real de Lima. El estilo se define en [index.css](../frontend/src/index.css). Las superficies blancas tienen borde de 1 px y radio de 8 px. Los controles principales tienen 44 px de altura mínima.

El encabezado y el área central comparten un ancho máximo de 2080 px y un margen interior horizontal fluido de 24 a 40 px en escritorio. Los párrafos del informe conservan un ancho de lectura de aproximadamente 85 caracteres. La configuración usa dos columnas de proporción 1.2:1 con 20 px de separación. La biblioteca usa dos columnas iguales. A 820 px o menos, ambas pasan a una columna y el inspector queda debajo del lienzo. A 520 px o menos, el progreso también pasa a una columna y las acciones del formulario ocupan el ancho disponible. En móvil se priorizan los campos antes del mapa. Las pestañas y la tabla normativa permiten desplazamiento dentro de su propio contenedor.

## Componentes e interacciones

| Componente | Especificación y estados |
| --- | --- |
| [App](../frontend/src/App.tsx) y [SectionTabs](../frontend/src/components/SectionTabs.tsx) | El encabezado distingue Consultor y Observatorio. Cambiar de sección conserva los estados de ambos. Las pestañas internas exponen selección, panel asociado y navegación con flechas, Inicio y Fin. El enlace de salto enfoca el contenido principal. |
| [ConsultaForm](../frontend/src/components/consultor/ConsultaForm.tsx) y [DistrictMap](../frontend/src/components/consultor/DistrictMap.tsx) | Distrito, área de 30–2000 m², uno a cinco pisos, sistema y presupuesto opcional mayor o igual a cero. Mapa y selector comparten el identificador del distrito. Los distritos fuera de cobertura y los sistemas incompatibles tienen texto explícito. Pulsar Analizar valida los campos y enfoca el primer error mediante el formulario nativo. Editar recupera los valores. Ejemplo y consulta en vivo tienen acciones diferenciadas. |
| [ConsultorPage](../frontend/src/pages/ConsultorPage.tsx) y [RunProgress](../frontend/src/components/consultor/RunProgress.tsx) | Configuración → envío → ejecución → resultado. Si falla la conexión o el análisis, mostrar mensaje, edición y opción de simulación desde el modo en vivo. Las operaciones recibidas siguen disponibles cuando el stream falla después de haber emitido eventos. El progreso muestra estados por agente y hallazgos seleccionables, con advertencias y conflictos primero. Durante la ejecución se anuncia la cantidad registrada. El total aparece al terminar. |
| [TraceCanvas](../frontend/src/components/consultor/TraceCanvas.tsx), [TraceNode](../frontend/src/components/consultor/TraceNode.tsx) y [layout](../frontend/src/lib/layout.ts) | Una columna por agente y un grupo colapsado por defecto. Abrir un grupo conserva el encuadre. Las operaciones de 212 × 124 px tienen hasta tres líneas de título y el inspector muestra el texto completo. Zoom de 0.86 a 1.65 y controles de encuadre, zoom y minimapa. Las dependencias se agrupan por extremos visibles sin duplicar aristas equivalentes. Al seleccionar, se destacan las dependencias de la operación visible o del grupo colapsado que la contiene. |
| Índice e inspector | El índice permite localizar todas las operaciones por agente con teclado o toque, incluidas las que quedan fuera del lienzo. Seleccionar abre el inspector sin alterar el zoom. «Localizar operación» expande su grupo y centra la cámara con el zoom actual. Cerrar o pulsar Esc devuelve el foco al control de origen, si sigue disponible. El enlace «Ver operación de origen» sigue el `parent_id` del evento cuando se conoce. |
| Inspector y [EvidencePanel](../frontend/src/components/consultor/EvidencePanel.tsx) | Primero estado y hallazgo. Si el contrato identifica fallo o necesidad de revisión humana, se indica su implicación. Las fuentes muestran norma, edición, localizador, página y cita en la medida en que existen en `Evidence`. Los enlaces abren el original y el fragmento indexado. La verificación indica coincidencia, imposibilidad de comprobarla o revisión pendiente. Costo, latencia y tokens se despliegan bajo demanda. |
| [ReplayControls](../frontend/src/components/consultor/ReplayControls.tsx) | Reproducir, pausar, cambiar velocidad y mover la posición. Estado de cámara independiente. El seguimiento se activa a petición del usuario y un gesto sobre el lienzo lo desactiva. Los cambios de encuadre se aplican sin animación. Mantener el lienzo montado entre vistas conserva zoom, grupos y selección hasta iniciar una consulta nueva. |
| [VeredictoBanner](../frontend/src/components/consultor/VeredictoBanner.tsx) e [InformePanel](../frontend/src/components/consultor/InformePanel.tsx) | Orientación preventiva seguida de la primera acción y su motivo. Las restantes se despliegan en orden de prioridad. Resultado y acciones quedan por encima de Resumen, Flujo de análisis, Evidencias y Presupuesto. El resumen conserva datos desconocidos y un desplegable con tiempos y costos técnicos. La simulación muestra una primera acción y sus detalles corresponden al caso fijo. La exportación abre el informe imprimible del navegador. |
| Presupuesto | Escenarios en una escala común desde cero hasta el mayor valor entre máximos y presupuesto declarado. Las barras muestran intervalos y la línea vertical representa el presupuesto disponible. Valores, diferencia y supuestos siguen visibles como texto. Prever estado sin presupuesto, sin escenarios y sin informe. La simulación presenta el rango textual porque la traza de ejemplo trae una sola estimación en texto. |
| [ObservatorioPage](../frontend/src/pages/ObservatorioPage.tsx) | Actualidad combina filtros por tema, fuente y fecha con diez publicaciones iniciales y carga por bloques de la lista recibida. Fecha original y última sincronización se muestran por separado, en hora de Lima para la sincronización. Base normativa coloca buscador y catálogo en superficies distintas. Actividad identifica el origen de cada bloque y agrupa tiempos por agente en filas compactas. Se conservan carga, error y estados vacíos. |

## Contratos y recursos

| Recurso o interfaz | Referencia |
| --- | --- |
| Crear consulta, recibir SSE, obtener informe | [api.ts](../frontend/src/lib/api.ts), [useTraceStream.ts](../frontend/src/hooks/useTraceStream.ts) y [types.ts](../frontend/src/types.ts). `POST /api/consulta`, `GET /api/consulta/{id}/stream` y `GET /api/consulta/{id}/informe`. |
| Traza | [trace-event.schema.json](../schemas/trace-event.schema.json), `GET /api/trace/demo`. El stream actualiza una operación por `id`; `parent_id` identifica la dependencia. Los reintentos internos del proveedor carecen de identificador explícito en el stream, por lo que la interfaz muestra la relación de origen cuando el dato existe. |
| Publicaciones, búsqueda, fragmento, métricas | `GET /api/news`, `GET /api/kb/search`, `GET /api/kb/chunk/{chunk_id}`, `GET /api/metrics`. Ver [hooks](../frontend/src/hooks/) y [api.ts](../frontend/src/lib/api.ts). |
| Geografía y cobertura | [Procedencia del mapa](../frontend/src/data/README.md), [GeoJSON de Lima](../frontend/src/data/lima-distritos.json) y [distritos admitidos](../frontend/src/lib/districts.ts). |
| Fuentes, revisión previa y evidencia visual | [FUENTES.md](../FUENTES.md), [Auditoría UX](../Auditoria_UX_Consultor.pdf), [capturas previas](../screenshots_2/) y [capturas finales](./auditoria-ux/). |
| Exportación | [exportReport.ts](../frontend/src/lib/exportReport.ts). Abre una vista imprimible con la traza y sus fuentes. Guardar como PDF es una acción del navegador. |

## Auditoría de la versión entregada

| Hallazgo revisado | Corrección y evidencia |
| --- | --- |
| El mapa empujaba los campos fuera del primer encuadre móvil | Formulario primero en móvil y dos columnas en escritorio. [Escritorio](./auditoria-ux/01-configuracion.png), [móvil](./auditoria-ux/11-configuracion-movil.png). |
| Contador de ejecución con poco contexto | Lista de agentes con estado textual y hallazgos disponibles. [Ejecución](./auditoria-ux/02-ejecucion.png), [interrupción controlada](./auditoria-ux/14-error-movil.png). |
| Operaciones pequeñas, estados recortados y líneas que competían con el texto | Altura fija revisada, límite de zoom, agrupación, índice accesible, selección con dependencias destacadas e inspector con título completo. [41 operaciones](./auditoria-ux/05-grafo-inspector.png), [móvil](./auditoria-ux/13-grafo-movil.png). |
| Etiqueta de semáforo y métricas competían con las recomendaciones | Orientación redactada como decisión preventiva, primera acción visible y detalles técnicos plegados. [Simulación](./auditoria-ux/03-resultado-simulado.png), [vivo](./auditoria-ux/04-resultado-vivo.png). |
| Barras de confianza y rangos sin referencia común | Verificación textual con alcance explícito, enlaces documentales, una escala de presupuesto y un marcador del monto declarado. [Evidencia](./auditoria-ux/06-evidencia.png), [presupuesto](./auditoria-ux/07-presupuesto.png). |
| Listado extenso y métricas fuera de contexto en el Observatorio | Publicaciones por bloques, dos fechas diferenciadas, biblioteca con buscador y catálogo independientes, métricas con origen explícito. [Actualidad](./auditoria-ux/08-actualidad.png), [biblioteca](./auditoria-ux/09-biblioteca.png), [actividad](./auditoria-ux/10-actividad.png). |

Se revisaron capturas de Chrome a 1440 y 390 px. Se verificaron recorridos con teclado para el enlace de salto, el mapa, las pestañas y el inspector, además de reflujo sin desplazamiento horizontal de la página a 390 px, validación de campos, recuperación ante HTTP 503 y búsqueda sin resultados. También se comprobaron preservación de grupos entre vistas, reproducción mediante el deslizador, consulta en vivo, enlaces literales de fuentes en la interfaz y apertura del informe imprimible.

Ratios medidos para los pares de color de la interfaz. Texto principal sobre el fondo 13.46:1, texto secundario sobre el fondo 6.50:1, blanco sobre la acción primaria 9.65:1, enlace sobre superficie activa 8.48:1 y borde de controles sobre blanco 3.69:1. Esta revisión cubre esos pares y el recorrido descrito. Queda pendiente una prueba con lector de pantalla real y la revisión en otros navegadores.

Compilación y lint terminan con advertencias de dependencias, tamaño del bundle y patrones ya presentes en los hooks y el feed.
