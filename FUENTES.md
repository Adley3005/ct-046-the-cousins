# Fuentes de datos

Estado: ✅ = confirmada en búsqueda del 4-dic-2026 · ⚠️ = conocida pero NO verificada hoy (confirma URL/acceso antes de depender de ella).

## Normas (Apartado Normativo)
| Fuente | Qué da | Acceso | Estado |
|---|---|---|---|
| RNE en gob.pe (Ministerio de Vivienda / SENCICO) | PDFs oficiales de E.030, E.050, E.060, E.070, etc. El RNE tiene 73 normas técnicas | Páginas "Informes y publicaciones" de gob.pe; ej. compendio RNE de municipalidades en gob.pe que alojan los PDF | ✅ |
| Diario El Peruano — Normas Legales (busquedas.elperuano.pe) | Resoluciones/decretos que MODIFICAN el RNE. La E.030 tuvo modificatorias en 2026: R.M. 183-2026-VIVIENDA y R.M. 217-2026-VIVIENDA | Búsqueda por dispositivo; resumen diario "principales normas legales" | ✅ |
| SENCICO — Normas y documentos | Normas, comentarios a la E.030, perfiles de suelo del Perú | gob.pe/institucion/sencico | ✅ |
| CENEPRED (documentos RNE y edificaciones seguras) | Relación norma ↔ peligro (sismo→E.030, derrumbes→E.050, lluvias→OS.060) | cenepred.gob.pe | ✅ |

## Suelos y peligros
| Fuente | Qué da | Acceso | Estado |
|---|---|---|---|
| INGEMMET GEOCATMIN — Peligros geológicos | Inventario de peligros (tipo, grado, actividad) por punto | ArcGIS REST, sin token: `https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/SERV_PELIGROS_GEOLOGICOS/MapServer` → `/identify` (capa 7 "Cartografía Peligros Fotointerpretado" es la más útil) | ✅ probado 4-dic-2026 (~0,5 s) |
| INGEMMET GEOCATMIN — Susceptibilidad a movimientos en masa | Nivel de susceptibilidad regional (`GRIDCODE`; mapear con la leyenda de `/1?f=json`) | ArcGIS REST, sin token: `https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/SERV_SUSCEPTIBLE_MOV_MASA_REGIONAL/MapServer/1/query` | ✅ probado 4-dic-2026 (~0,6 s) |
| INGEMMET GEOCATMIN — "Perú en Alerta" | Alertas vigentes (avisos meteorológicos, zonas críticas, activación de quebradas). No clasifica suelo | `https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/SERV_PERU_ALERTA/MapServer` (OJO: el host `geocatminapp` y el nombre `SERV_PERUALERTA` NO existen) | ✅ probado 4-dic-2026 |
| CENEPRED SIGRID | Capas de peligros, susceptibilidad, sismos históricos | ArcGIS REST: `https://sigrid.cenepred.gob.pe/arcgis/rest/services/sigrid/Cartografia_Peligros/MapServer` (carpeta `sigrid/`). **Requiere token** (`499 Token Required`; servidor con `isTokenBasedSecurity: true`, WMS también 499). Solo con credenciales solicitadas a CENEPRED | ❌ no usable sin credenciales (4-dic-2026) |
| SENCICO — Catálogo de Perfiles de Suelo | 2270 ensayos con coordenadas: microtremor (periodo T), MASW y MAM (Vs30), perforaciones. Se clasifica Vs30 con la Tabla N° 3 de la **E.030 2026** (SENCICO rotula con la 2018, cuyos límites cambiaron) | Visor `https://perfilessuelos.sencico.gob.pe/CatalogoWeb`; API GeoJSON sin token `https://perfilessuelosbackend.sencico.gob.pe/{microtremor,masw,mam,perforacion}.geojson` (sin barra final). Copia local con `backend/scripts/sencico_ensayos.py` | ✅ probado 5-dic-2026 |
| CISMID-UNI (microzonificación sísmica), IGP (sismos/aceleración), CNDG | Zonificación por distrito de Lima, catálogo sísmico | Sitios institucionales | ⚠️ |

## Capas del mapa y guía de trámites
| Fuente | Qué da | Acceso | Estado |
|---|---|---|---|
| INGEMMET GEOCATMIN — exportación de mapas | Imagen PNG transparente de la provincia de Lima (EPSG:4326) de la susceptibilidad a movimientos en masa (capa 1) y de los peligros fotointerpretados (capa 7), con su leyenda (`/legend?f=json`) | `.../MapServer/export?bbox=-77.22,-12.54,-76.6,-11.55&bboxSR=4326&imageSR=4326&format=png32&transparent=true&layers=show:N`. Copia en `cache/geocatmin/capas/`, renovada cada 30 días | ✅ probado 5-dic-2026 |
| gob.pe — fichas de trámites | Licencia de edificación modalidad A (vivienda hasta 120 m², ampliación hasta 200 m²) y B (hasta 5 pisos), certificado de parámetros urbanísticos, revalidación de licencia | `gob.pe/20996`, `gob.pe/63946`, `gob.pe/64216`, `gob.pe/20997`, `gob.pe/23360`, `gob.pe/47525`. El detalle por municipalidad se busca con `gob.pe/busquedas?term=` | ✅ consultadas 5-dic-2026 |
| Sunarp en gob.pe | Consulta gratuita de partidas, certificado literal en línea, nota sobre la declaratoria de fábrica, formularios registrales | `gob.pe/50685`, `gob.pe/360`, noticia 1067177 e informe 3996832 de `gob.pe/institucion/sunarp` | ✅ consultadas 5-dic-2026 |
| Ministerio de Vivienda — Techo Propio 2026 | Requisitos del bono de Construcción en Sitio Propio (convocatoria 2026) | Noticia 1377652 de `gob.pe/institucion/vivienda` | ✅ consultada 5-dic-2026 |
| CIPVirtual — Búsqueda de Colegiados | Verificar si un ingeniero está colegiado (por DNI o nombre). El CIP es un colegio profesional, no una entidad del Estado | `https://cipvirtual.cip.org.pe/sicecolegiacionweb/externo/consultaCol/` | ✅ consultada 5-dic-2026 |

## Presupuesto
| Fuente | Qué da | Acceso | Estado |
|---|---|---|---|
| INEI — Índices Unificados de Precios de la Construcción (IUPC) | Índice mensual por 13 áreas geográficas, base dic-2025=100; aprobado por Resolución Jefatural (la de oct-2026: R.J. 244-2026-INEI, 17-nov-2026) | gob.pe/inei y El Peruano | ✅ |
| INEI — Índice de Precios de Materiales de Construcción (IPMC) | Variación mensual de materiales en Lima Metropolitana | Informes técnicos INEI | ✅ |
| CAPECO / Gestión | Contexto de precios (acero, cemento, ladrillo) | gestion.pe/noticias/Capeco | ✅ (noticias, no API) |
| Precios unitarios por partida y ratios por m² | Base del cálculo | Publicaciones de CAPECO/revistas de costos/OSCE | ⚠️ — no hay API gratuita confirmada; para el hackathon arma una tabla propia con fuente declarada |

## Noticias en tiempo real
| Fuente | Uso | Estado |
|---|---|---|
Configuradas en `backend/scraper/fuentes.py`. Origen = quién publica (filtro "Origen" del Observatorio).

| Fuente | Origen | Formato | Uso | Estado |
|---|---|---|---|---|
| IGP — catálogo de sismos (`ultimosismo.igp.gob.pe/api/ultimo-sismo/ajaxb/{año}`) | Dato de monitoreo | JSON | Sismos M ≥ 4,5 o intensidad ≥ IV, con enlace al reporte acelerométrico | ✅ |
| SENCICO, Ministerio de Vivienda (noticias y normas legales) | Entidad pública | gob.pe | Vivienda, capacitación, normas | ✅ |
| INDECI, CENEPRED, INGEMMET, IGP, SENAMHI (noticias en gob.pe) | Entidad pública | gob.pe | Emergencias, peligros geológicos, lluvias, prevención | ✅ |
| El Peruano (news-sitemap), Andina (RSS) | Medio estatal | sitemap / RSS | Noticias y normas | ✅ |
| Gestión, El Comercio, RPP, Infobae Perú (RSS) | Medio privado | RSS | Sector construcción, precios, emergencias | ✅ |
| USGS (FDSN, sismos M ≥ 4 en Perú) | Monitoreo internacional | GeoJSON | Duplica al IGP; el IGP es la fuente oficial peruana | ❌ no se usa |
| El Peruano normas legales (diariooficial.elperuano.pe) | — | HTML con JavaScript | robots.txt prohíbe `/NormasElperuano/` | ❌ no se usa |
| La República | — | — | sin news-sitemap (404) | ❌ |
| CISMID, MiVivienda, Municipalidad de Lima en gob.pe | — | — | listados en 404 | ❌ |

**Cómo scrapear sin meterte en problemas:** primero RSS/sitemap; luego HTML; respeta robots.txt; 1 req/seg; guarda título + resumen propio + enlace (no copies artículos completos); registra la fecha de captura.

## Nota de verificación
Las búsquedas confirmaron existencia y contenido de las fuentes ✅, El 4-dic-2026 (22:00) se probaron consultas de punto en La Molina (-76.95, -12.08): GEOCATMIN responde sin token (ver URLs arriba); SIGRID exige token. Repetir la prueba el sábado temprano y cachear 3 lotes de demo.
