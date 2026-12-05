import { APIProvider, AdvancedMarker, Map, Pin, useMap, useMapsLibrary } from '@vis.gl/react-google-maps'
import { Crosshair, MapPinned, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { fetchJson } from '../../lib/api'
import { colorPunto, tituloPunto, urlImagenCapa, type CapaId, type CapasResponse, type PuntoSencico } from '../../lib/capas'
import type { DistrictOption } from '../../lib/districts'
import type { EnsayoSuelo, EnsayosCercanosResponse } from '../../types'

export interface Punto {
  lat: number
  lon: number
  /** Cómo se marcó: mapa, dirección buscada, coordenadas pegadas o GPS del teléfono. */
  origen: 'mapa' | 'direccion' | 'coordenadas' | 'gps'
  etiqueta?: string
}

// La clave de Google Maps se lee al compilar (frontend/.env.local o variable de Render). Es pública por diseño:
// se protege restringiéndola por dominio en Google Cloud. Sin clave, el lote se marca pegando coordenadas.
const GOOGLE_KEY = import.meta.env.VITE_GOOGLE_MAPS_API_KEY as string | undefined
const MAP_ID = (import.meta.env.VITE_GOOGLE_MAPS_MAP_ID as string | undefined) || 'DEMO_MAP_ID'
const LIMA_BOUNDS = { north: -11.5, south: -12.6, west: -77.4, east: -76.5 }

const COLOR_TIPO: Record<string, string> = { MASW: '#b45309', MAM: '#b45309', Microtremor: '#0e7490', 'Perforación': '#6d28d9' }

/** "-12.08, -76.95" o "-12.08 -76.95" → punto, si está dentro del Perú. */
export function parsearCoordenadas(texto: string): { lat: number; lon: number } | null {
  const m = texto.trim().match(/^(-?\d{1,2}(?:[.,]\d+)?)\s*[,;\s]\s*(-?\d{2,3}(?:[.,]\d+)?)$/)
  if (!m) return null
  const [lat, lon] = [Number(m[1].replace(',', '.')), Number(m[2].replace(',', '.'))]
  return lat > -19 && lat < 0 && lon > -82 && lon < -68 ? { lat, lon } : null
}

export function LotePicker({ district, punto, onPunto, capas }: {
  district: DistrictOption | null
  punto: Punto | null
  capas?: { activas: CapaId[]; meta: CapasResponse | null; puntos: PuntoSencico[] }
  /** Devuelve un aviso si el punto no se pudo usar (fuera de Lima o de la cobertura). */
  onPunto: (punto: Punto | null) => string | null
}) {
  const [coords, setCoords] = useState('')
  const [aviso, setAviso] = useState<string | null>(null)
  const [cercanos, setCercanos] = useState<EnsayosCercanosResponse | null>(null)

  // Ensayos de SENCICO cerca del punto: lo mismo que usará el agente de suelos
  useEffect(() => {
    if (!punto) return
    const ctrl = new AbortController()
    fetchJson<EnsayosCercanosResponse>(`/api/suelos/ensayos?lat=${punto.lat}&lon=${punto.lon}`, ctrl.signal)
      .then(setCercanos)
      .catch(() => setCercanos(null))
    return () => ctrl.abort()
  }, [punto])

  /** Pasa el punto al formulario (que fija el distrito) y muestra su aviso si lo rechaza. */
  function marcar(p: Punto) {
    setAviso(onPunto(p))
  }

  function marcarCoordenadas() {
    const p = parsearCoordenadas(coords)
    if (!p) return setAviso('Escribe latitud y longitud, por ejemplo: -12.0800, -76.9500')
    marcar({ ...p, origen: 'coordenadas' })
  }

  function usarGps() {
    if (!navigator.geolocation) return setAviso('Este navegador no permite obtener tu ubicación.')
    setAviso('Buscando tu ubicación…')
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude: lat, longitude: lon, accuracy } = pos.coords
        setCoords(`${lat.toFixed(5)}, ${lon.toFixed(5)}`)  // que la persona vea qué se marcó
        marcar({ lat, lon, origen: 'gps', etiqueta: `Precisión ±${Math.round(accuracy)} m` })
      },
      () => setAviso('No se pudo obtener tu ubicación. Márcala en el mapa o pega las coordenadas.'),
      { enableHighAccuracy: true, timeout: 10000 },
    )
  }

  const ensayos = punto ? cercanos?.ensayos ?? [] : []
  return (
    <div className="lote-picker">
      {GOOGLE_KEY ? (
        <APIProvider apiKey={GOOGLE_KEY} language="es" region="PE">
          <BuscadorDireccion onPunto={marcar} />
          <div className="lote-map">
            <Map
              mapId={MAP_ID}
              defaultCenter={{ lat: district?.lat ?? -12.06, lng: district?.lon ?? -77.03 }}
              defaultZoom={district ? 14 : 11}
              gestureHandling="greedy"
              disableDefaultUI
              zoomControl
              clickableIcons={false}
              onClick={(e) => e.detail.latLng && marcar({ lat: e.detail.latLng.lat, lon: e.detail.latLng.lng, origen: 'mapa' })}
            >
              <Recentrar district={district} punto={punto} />
              {capas && <CapasGoogle {...capas} />}
              {punto && (
                <AdvancedMarker position={{ lat: punto.lat, lng: punto.lon }} title="Tu lote">
                  <Pin background="#0f3b44" borderColor="#0b2a31" glyphColor="#ffffff" />
                </AdvancedMarker>
              )}
              {ensayos.map((e) => (
                <AdvancedMarker key={e.id} position={{ lat: e.lat, lng: e.lon }} title={tituloEnsayo(e)}>
                  <span className="ensayo-dot" style={{ background: COLOR_TIPO[e.tipo] ?? '#475569' }} />
                </AdvancedMarker>
              ))}
            </Map>
          </div>
          <p className="field-hint">Toca el mapa en el lugar exacto de tu lote, o busca la dirección.</p>
        </APIProvider>
      ) : (
        <p className="field-hint">Mapa detallado no configurado: puedes pegar las coordenadas de tu lote (en Google Maps, mantén presionado el punto y copia los números).</p>
      )}

      <div className="lote-manual">
        <label>Coordenadas del lote <span className="field-hint">Opcional</span>
          <span className="lote-manual-row">
            <input type="text" inputMode="decimal" placeholder="-12.0800, -76.9500" value={coords}
              onChange={(e) => setCoords(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); marcarCoordenadas() } }} />
            <button type="button" className="action-button" onClick={marcarCoordenadas}>Marcar</button>
            <button type="button" className="action-button" onClick={usarGps} title="Usar mi ubicación actual">
              <Crosshair size={16} aria-hidden="true" /> <span className="sr-only">Usar mi ubicación</span>
            </button>
          </span>
        </label>
        {aviso && <p className="field-hint" role="status">{aviso}</p>}
      </div>

      {punto ? (
        <div className="lote-estado" role="status">
          <p><MapPinned size={16} aria-hidden="true" /> <strong>Lote marcado</strong> ({punto.lat.toFixed(5)}, {punto.lon.toFixed(5)})
            {punto.etiqueta && <> · {punto.etiqueta}</>}
            <button type="button" className="lote-quitar" onClick={() => { onPunto(null); setCercanos(null); setCoords('') }} aria-label="Quitar el punto del lote"><X size={14} /></button>
          </p>
          <ResumenEnsayos datos={cercanos} />
        </div>
      ) : (
        <p className="field-hint">Al marcar el punto se elige solo su distrito. Sin el punto exacto se usa el centro del distrito, y el suelo queda como estimación general.</p>
      )}
    </div>
  )
}

function ResumenEnsayos({ datos }: { datos: EnsayosCercanosResponse | null }) {
  if (!datos) return null
  const vs = datos.ensayos.filter((e) => e.vs30_m_s)
  const t = datos.ensayos.find((e) => e.periodo_s)
  if (!vs.length && !t) {
    return <p className="field-hint">SENCICO no tiene ensayos a menos de {datos.radio_vs_m} m: se usará la estimación del distrito.</p>
  }
  return (
    <ul className="lote-ensayos">
      {vs.length > 0 && (
        <li>
          <strong>Suelo probable {datos.perfil}</strong> según {vs.length} ensayo{vs.length > 1 ? 's' : ''} de velocidad a menos de {datos.radio_vs_m} m
          (el más cercano a {vs[0].distancia_m} m). Es una referencia: tu lote necesita su propio estudio de suelos.
        </li>
      )}
      {t && <li>Periodo del suelo medido a {t.distancia_m} m: {t.periodo_s} s (microtremor).</li>}
      <li className="field-hint">Fuente: <a href={datos.url} target="_blank" rel="noopener noreferrer">{datos.fuente}</a></li>
    </ul>
  )
}

function tituloEnsayo(e: EnsayoSuelo): string {
  const dato = e.vs30_m_s ? `Vs30 ${e.vs30_m_s} m/s (${e.perfil ?? ''})` : e.periodo_s ? `periodo ${e.periodo_s} s` : ''
  return `${e.tipo} a ${e.distancia_m} m · ${dato} · ${e.fuente ?? ''}`
}

/** Capas en el mapa de Google: imágenes de INGEMMET como GroundOverlay y ensayos de SENCICO en la capa Data
 *  (un solo objeto para ~1500 puntos, en vez de un marcador por ensayo). */
function CapasGoogle({ activas, meta, puntos }: { activas: CapaId[]; meta: CapasResponse | null; puntos: PuntoSencico[] }) {
  const map = useMap()
  useEffect(() => {
    if (!map || !meta) return
    const [oeste, sur, este, norte] = meta.bbox
    const overlays = meta.capas.filter((c) => c.tipo === 'imagen' && activas.includes(c.id)).map((c) =>
      new google.maps.GroundOverlay(urlImagenCapa(c.id), { north: norte, south: sur, east: este, west: oeste }, { opacity: 0.6, clickable: false }))
    overlays.forEach((o) => o.setMap(map))
    return () => overlays.forEach((o) => o.setMap(null))
  }, [map, meta, activas])
  useEffect(() => {
    if (!map) return
    const capa = activas.includes('suelo_medido') ? 'suelo_medido' : activas.includes('periodo') ? 'periodo' : null
    if (!capa) return
    const data = new google.maps.Data({ map })
    for (const p of puntos) {
      const color = colorPunto(p, capa)
      if (color) data.add({ geometry: new google.maps.LatLng(p.lat, p.lon), properties: { color, titulo: tituloPunto(p) } })
    }
    data.setStyle((f) => ({
      title: f.getProperty('titulo') as string,
      icon: { path: google.maps.SymbolPath.CIRCLE, scale: 5, fillColor: f.getProperty('color') as string, fillOpacity: 0.95, strokeColor: '#fff', strokeWeight: 1 },
    }))
    return () => data.setMap(null)
  }, [map, activas, puntos])
  return null
}

/** Centra el mapa en el distrito elegido o en el punto marcado. */
function Recentrar({ district, punto }: { district: DistrictOption | null; punto: Punto | null }) {
  const map = useMap()
  useEffect(() => {
    if (!map) return
    if (punto) map.panTo({ lat: punto.lat, lng: punto.lon })
    else if (district) { map.panTo({ lat: district.lat, lng: district.lon }); map.setZoom(14) }
  }, [map, district, punto])
  return null
}

/** Buscador de direcciones de Google (Places API New), limitado al Perú y con preferencia por Lima. */
function BuscadorDireccion({ onPunto }: { onPunto: (p: Punto) => void }) {
  const places = useMapsLibrary('places')
  const contenedor = useRef<HTMLDivElement>(null)
  const onPuntoRef = useRef(onPunto)
  useEffect(() => { onPuntoRef.current = onPunto }, [onPunto])

  useEffect(() => {
    if (!places || !contenedor.current) return
    const el = new places.PlaceAutocompleteElement({ includedRegionCodes: ['pe'], locationBias: LIMA_BOUNDS })
    el.setAttribute('placeholder', 'Busca la dirección de tu lote')
    // 'gmp-select' (actual) trae una predicción; 'gmp-placeselect' (anterior) trae el lugar
    const alElegir = async (ev: Event) => {
      const det = ev as Event & { placePrediction?: google.maps.places.PlacePrediction; place?: google.maps.places.Place }
      const place = det.placePrediction?.toPlace() ?? det.place
      if (!place) return
      await place.fetchFields({ fields: ['location', 'formattedAddress'] })
      if (place.location) {
        onPuntoRef.current({ lat: place.location.lat(), lon: place.location.lng(), origen: 'direccion', etiqueta: place.formattedAddress ?? undefined })
      }
    }
    el.addEventListener('gmp-select', alElegir)
    el.addEventListener('gmp-placeselect', alElegir)
    const host = contenedor.current
    host.appendChild(el)
    return () => { el.removeEventListener('gmp-select', alElegir); el.removeEventListener('gmp-placeselect', alElegir); el.remove() }
  }, [places])

  return <div ref={contenedor} className="lote-buscador" />
}
