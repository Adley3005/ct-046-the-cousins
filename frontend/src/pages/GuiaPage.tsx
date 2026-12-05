import { BadgeCheck, Building2, ExternalLink, FileText, Globe, HandCoins, Printer, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { fetchJson } from '../lib/api'
import { LIMA_DISTRICTS } from '../lib/districts'
import { useNavegacion } from '../lib/navegacion'

interface Enlace { texto: string; url: string; tipo: 'tramite' | 'servicio' | 'busqueda' | 'informacion' | 'formulario' }
interface Fuente { source: string; url: string; quote: string; locator?: string; chunk_id?: string; verified?: boolean }
interface Paso {
  id: string
  etapa: 'antes' | 'durante' | 'despues'
  titulo: string
  que_es: string
  por_que: string
  entidad: string
  modo: string
  documentos: string[]
  enlaces: Enlace[]
  fuente?: Fuente
  fuente_b?: Fuente
  nota?: string
  para_ti?: string
}
interface Apoyo { id: string; titulo: string; que_es: string; requisitos: string[]; entidad: string; enlaces: Enlace[]; fuente: Fuente; nota?: string }
interface GuiaResponse {
  titulo: string
  consultado: string
  aviso: string
  pasos: Paso[]
  apoyos: Apoyo[]
  referencias: { texto: string; url: string }[]
  caso: { distrito: string | null; modalidad: { modalidad: string; texto: string } | null }
}

const ETAPAS = [['antes', 'Antes de construir'], ['durante', 'Durante la obra'], ['despues', 'Al terminar']] as const
const TIPO: Record<Enlace['tipo'], string> = { tramite: 'Trámite', servicio: 'Servicio en línea', busqueda: 'Buscar en gob.pe', informacion: 'Información', formulario: 'Formularios' }
const CLAVE_AVANCE = 'guia-tramites-avance'

function leerAvance(): string[] {
  try { return JSON.parse(localStorage.getItem(CLAVE_AVANCE) ?? '[]') } catch { return [] }
}

function Enlaces({ enlaces }: { enlaces: Enlace[] }) {
  if (!enlaces.length) return null
  return (
    <div className="guia-enlaces">
      {enlaces.map((e) => (
        <a key={e.url} href={e.url} target="_blank" rel="noopener noreferrer" className={`guia-enlace ${e.tipo}`}>
          {e.tipo === 'busqueda' ? <Search size={15} aria-hidden="true" /> : <Globe size={15} aria-hidden="true" />}
          <span><small>{TIPO[e.tipo]}</small>{e.texto}</span>
          <ExternalLink size={14} aria-hidden="true" />
        </a>
      ))}
    </div>
  )
}

function Cita({ f }: { f: Fuente }) {
  return (
    <blockquote className="guia-cita">
      «{f.quote}»
      <footer>
        {f.verified && <><BadgeCheck size={14} aria-hidden="true" /> Cita verificada en la base de normas · </>}
        <a href={f.url} target="_blank" rel="noopener noreferrer">{f.source}{f.locator ? `, ${f.locator}` : ''}</a>
      </footer>
    </blockquote>
  )
}

export function GuiaPage() {
  const { casoGuia, seccion } = useNavegacion()
  const [distrito, setDistrito] = useState('')
  const [area, setArea] = useState('')
  const [pisos, setPisos] = useState('')
  const [ems, setEms] = useState<boolean | undefined>(undefined)
  const [guia, setGuia] = useState<GuiaResponse | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [hechos, setHechos] = useState<string[]>(leerAvance)

  // Si se llega desde un resultado («Trámites para tu caso»), se adapta la guía a esa consulta
  useEffect(() => {
    if (!casoGuia) return
    setDistrito(casoGuia.distrito ?? '')
    setArea(casoGuia.area_m2 ? String(casoGuia.area_m2) : '')
    setPisos(casoGuia.pisos ? String(casoGuia.pisos) : '')
    setEms(casoGuia.requiere_ems)
  }, [casoGuia])

  useEffect(() => {
    if (seccion !== 'guia') return  // no pedir nada mientras la sección está oculta
    const params = new URLSearchParams()
    if (distrito) params.set('distrito', distrito)
    if (area && pisos) { params.set('area_m2', area); params.set('pisos', pisos) }
    if (ems !== undefined) params.set('requiere_ems', String(ems))
    const ctrl = new AbortController()
    fetchJson<GuiaResponse>(`/api/guia?${params}`, ctrl.signal).then((g) => { setGuia(g); setError(null) })
      .catch((e) => { if (!ctrl.signal.aborted) setError(e instanceof Error ? e.message : 'No se pudo cargar la guía') })
    return () => ctrl.abort()
  }, [seccion, distrito, area, pisos, ems])

  function marcar(id: string) {
    const nuevo = hechos.includes(id) ? hechos.filter((x) => x !== id) : [...hechos, id]
    setHechos(nuevo)
    localStorage.setItem(CLAVE_AVANCE, JSON.stringify(nuevo))  // solo en este navegador
  }

  const total = guia?.pasos.length ?? 0
  const listos = guia ? guia.pasos.filter((p) => hechos.includes(p.id)).length : 0
  let n = 0
  return (
    <>
      <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="page-heading">Trámites para construir</h1>
          <p className="lead-for">Qué documentos necesitas, en qué orden y dónde se piden, con enlace a la plataforma del Estado cuando el trámite está ahí. <strong>Cada paso muestra la fuente oficial consultada.</strong></p>
        </div>
        <button type="button" className="action-button" onClick={() => window.print()}><Printer size={16} aria-hidden="true" /> Imprimir mi guía</button>
      </header>

      <form className="surface guia-caso" onSubmit={(e) => e.preventDefault()} aria-label="Adaptar la guía a tu caso">
        <p className="guia-caso-titulo">Adapta la guía a tu caso <span className="field-hint">Opcional</span></p>
        <div className="guia-caso-campos project-fields">
          <label>Distrito
            <select value={distrito} onChange={(e) => setDistrito(e.target.value)}>
              <option value="">Cualquiera</option>
              {LIMA_DISTRICTS.map((d) => <option key={d.id} value={d.label}>{d.label}</option>)}
            </select>
          </label>
          <label>Área del lote (m²)
            <input type="number" min={30} max={2000} value={area} placeholder="Ej. 120" onChange={(e) => setArea(e.target.value)} />
          </label>
          <label>Pisos
            <select value={pisos} onChange={(e) => setPisos(e.target.value)}>
              <option value="">—</option>
              {[1, 2, 3, 4, 5].map((x) => <option key={x}>{x}</option>)}
            </select>
          </label>
        </div>
        {guia?.caso.modalidad && <p className="guia-modalidad"><Building2 size={16} aria-hidden="true" /> {guia.caso.modalidad.texto}</p>}
      </form>

      {error && <p role="alert" className="comparar-error">{error}</p>}
      {guia && (
        <>
          <div className="guia-avance" role="status">
            <span>Mi avance: <strong>{listos} de {total}</strong> pasos</span>
            <span className="guia-barra" aria-hidden="true"><span style={{ width: `${total ? (listos / total) * 100 : 0}%` }} /></span>
            <span className="field-hint">Se guarda solo en este navegador.</span>
          </div>

          {ETAPAS.map(([etapa, nombre]) => (
            <section key={etapa} className="guia-etapa" aria-labelledby={`etapa-${etapa}`}>
              <h2 id={`etapa-${etapa}`} className="guia-etapa-titulo">{nombre}</h2>
              <ol className="guia-pasos">
                {guia.pasos.filter((p) => p.etapa === etapa).map((p) => {
                  n += 1
                  const hecho = hechos.includes(p.id)
                  return (
                    <li key={p.id} className={`surface guia-paso${hecho ? ' hecho' : ''}`}>
                      <div className="guia-paso-cabecera">
                        <span className="guia-numero" aria-hidden="true">{n}</span>
                        <h3>{p.titulo}</h3>
                        <label className="guia-check"><input type="checkbox" checked={hecho} onChange={() => marcar(p.id)} /> Hecho</label>
                      </div>
                      <p>{p.que_es}</p>
                      <p className="guia-porque"><strong>Por qué importa:</strong> {p.por_que}</p>
                      {p.para_ti && <p className="guia-para-ti"><strong>Para tu caso:</strong> {p.para_ti}</p>}
                      <p className="guia-donde"><span><Building2 size={14} aria-hidden="true" /> {p.entidad}</span><span><Globe size={14} aria-hidden="true" /> {p.modo}</span></p>
                      {p.documentos.length > 0 && (
                        <div className="guia-docs"><p><FileText size={14} aria-hidden="true" /> Lo que necesitas</p><ul>{p.documentos.map((d) => <li key={d}>{d}</li>)}</ul></div>
                      )}
                      <Enlaces enlaces={p.enlaces} />
                      {p.fuente && <Cita f={p.fuente} />}
                      {p.fuente_b && <Cita f={p.fuente_b} />}
                      {p.nota && <p className="field-hint guia-nota">{p.nota}</p>}
                    </li>
                  )
                })}
              </ol>
            </section>
          ))}

          <section className="guia-etapa" aria-labelledby="apoyos">
            <h2 id="apoyos" className="guia-etapa-titulo"><HandCoins size={18} aria-hidden="true" /> Apoyo del Estado</h2>
            {guia.apoyos.map((a) => (
              <article key={a.id} className="surface guia-paso">
                <h3>{a.titulo}</h3>
                <p>{a.que_es}</p>
                <div className="guia-docs"><p><FileText size={14} aria-hidden="true" /> Requisitos principales</p><ul>{a.requisitos.map((r) => <li key={r}>{r}</li>)}</ul></div>
                <p className="guia-donde"><span><Building2 size={14} aria-hidden="true" /> {a.entidad}</span></p>
                <Enlaces enlaces={a.enlaces} />
                <Cita f={a.fuente} />
                {a.nota && <p className="field-hint guia-nota">{a.nota}</p>}
              </article>
            ))}
          </section>

          <p className="saved-note" role="note">{guia.aviso} Fuentes consultadas el {new Date(`${guia.consultado}T12:00:00`).toLocaleDateString('es-PE')}.
            {' '}{guia.referencias.map((r) => <a key={r.url} href={r.url} target="_blank" rel="noopener noreferrer" className="underline">{r.texto}</a>)}</p>
        </>
      )}
    </>
  )
}
