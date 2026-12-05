import { useEffect, useState } from 'react'
import lima from '../../data/lima-distritos.json'
import { colorPunto, tituloPunto, urlImagenCapa, type CapaId, type CapasResponse, type PuntoSencico } from '../../lib/capas'
import { LIMA_DISTRICTS, type DistrictOption } from '../../lib/districts'

const supported = new Map(LIMA_DISTRICTS.map((district) => [district.ubigeo, district]))
const longitudeScale = Math.cos(12 * Math.PI / 180)

function project([longitude, latitude]: number[]) {
  return [(longitude + 78) * longitudeScale * 1000, (-latitude - 11) * 1000]
}

const districts = lima.features.map(({ geometry, properties }) => {
  const rings = (geometry.type === 'Polygon'
    ? geometry.coordinates
    : (geometry.coordinates as number[][][][]).flat()) as number[][][]
  const projected = rings.map((ring) => ring.map(project))
  return {
    ...properties,
    option: supported.get(properties.ubigeo),
    coordinates: projected.flat(),
    path: projected.map((ring) => `M${ring.map((point) => point.join(',')).join('L')}Z`).join(' '),
  }
})

const points = districts.flatMap((district) => district.coordinates)
const left = Math.min(...points.map(([x]) => x)) - 20
const top = Math.min(...points.map(([, y]) => y)) - 20
const width = Math.max(...points.map(([x]) => x)) + 20 - left
const height = Math.max(...points.map(([, y]) => y)) + 20 - top

interface DistrictMapProps {
  selected: DistrictOption | null
  /** Punto exacto del lote, si se marcó: se dibuja y el mapa se acerca a él. */
  punto?: { lat: number; lon: number } | null
  onSelect: (id: string) => void
  /** Capas activas (CapasControl): imágenes de INGEMMET debajo de los bordes y puntos de SENCICO encima. */
  capas?: { activas: CapaId[]; meta: CapasResponse | null; puntos: PuntoSencico[] }
}

export function DistrictMap({ selected, punto, onSelect, capas }: DistrictMapProps) {
  const [zoom, setZoom] = useState(1)
  const [hovered, setHovered] = useState<string | null>(null)
  // Al marcar un punto nuevo, acercar para que se vea dentro de su distrito (la persona puede alejar después)
  useEffect(() => { if (punto) setZoom((z) => Math.max(z, 4)) }, [punto])
  const pin = punto ? project([punto.lon, punto.lat]) : null
  const [centerX, centerY] = pin
    ?? (selected ? project([selected.lon, selected.lat]) : [left + width / 2, top + height / 2])
  const viewWidth = width / zoom
  const viewHeight = height / zoom
  const viewLeft = Math.min(Math.max(centerX - viewWidth / 2, left), left + width - viewWidth)
  const viewTop = Math.min(Math.max(centerY - viewHeight / 2, top), top + height - viewHeight)
  // Las imágenes vienen en grados (EPSG:4326) y la proyección del mapa es lineal: basta estirarlas a su caja
  const imagenes = capas?.meta ? capas.meta.capas.filter((c) => c.tipo === 'imagen' && capas.activas.includes(c.id)) : []
  const [x0, y0] = capas?.meta ? project([capas.meta.bbox[0], capas.meta.bbox[3]]) : [0, 0]
  const [x1, y1] = capas?.meta ? project([capas.meta.bbox[2], capas.meta.bbox[1]]) : [0, 0]
  const capaPuntos = capas?.activas.filter((id) => id === 'suelo_medido' || id === 'periodo') ?? []

  return (
    <div className="overflow-hidden rounded-xl border border-slate-300">
      <div className="relative bg-[#edf5f6]">
        <svg
          role="group"
          aria-label="Mapa de distritos de la provincia de Lima"
          viewBox={`${viewLeft} ${viewTop} ${viewWidth} ${viewHeight}`}
          className="block h-80 w-full sm:h-96"
        >
          {districts.map(({ ubigeo, nombre, option, path }) => {
            const label = option?.label ?? nombre
            const detail = option ? label : `${label} · Fuera de cobertura`
            const isSelected = option !== undefined && selected?.id === option.id
            return (
              <path
                key={ubigeo}
                d={path}
                fillRule="evenodd"
                vectorEffect="non-scaling-stroke"
                role={option ? 'button' : undefined}
                tabIndex={option ? 0 : undefined}
                aria-label={detail}
                aria-pressed={option ? isSelected : undefined}
                onMouseEnter={() => setHovered(detail)}
                onMouseLeave={() => setHovered(null)}
                onFocus={() => setHovered(detail)}
                onBlur={() => setHovered(null)}
                onClick={option ? () => onSelect(option.id) : undefined}
                onKeyDown={option ? (event) => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    event.preventDefault()
                    onSelect(option.id)
                  }
                } : undefined}
                className={isSelected
                  ? 'cursor-pointer fill-blue-700 stroke-blue-950 focus-visible:stroke-[3]'
                  : option
                    ? 'cursor-pointer fill-[#abd0d4] stroke-blue-800 hover:fill-[#80b8c0] focus-visible:fill-[#80b8c0] focus-visible:stroke-[3]'
                    : 'fill-slate-200 stroke-slate-500'}
              >
                <title>{detail}</title>
              </path>
            )
          })}
          {imagenes.map((c) => (
            <image key={c.id} href={urlImagenCapa(c.id)} x={x0} y={y0} width={x1 - x0} height={y1 - y0}
              preserveAspectRatio="none" opacity={0.7} pointerEvents="none" />
          ))}
          {imagenes.length > 0 && districts.map(({ ubigeo, path, option }) => {
            const elegido = option !== undefined && selected?.id === option.id
            return (
              <path key={`borde-${ubigeo}`} d={path} fill="none" className="stroke-blue-950" strokeOpacity={elegido ? 1 : 0.55}
                strokeWidth={elegido ? 3 : 1} vectorEffect="non-scaling-stroke" pointerEvents="none" />
            )
          })}
          {capaPuntos.flatMap((capa) => capas!.puntos.map((p, i) => {
            const color = colorPunto(p, capa)
            if (!color) return null
            const [cx, cy] = project([p.lon, p.lat])
            return (
              <circle key={`${capa}-${i}`} cx={cx} cy={cy} r={capa === 'suelo_medido' ? 3.2 / Math.sqrt(zoom) : 2.2 / Math.sqrt(zoom)}
                fill={color} stroke="white" strokeWidth={0.6 / Math.sqrt(zoom)}>
                <title>{tituloPunto(p)}</title>
              </circle>
            )
          }))}
          {pin && (
            <g transform={`translate(${pin[0]} ${pin[1]}) scale(${1 / zoom})`} pointerEvents="none" aria-label="Tu lote" role="img">
              <circle r="14" fill="#0d9488" opacity=".22" />
              <circle r="6.5" fill="#0f5260" stroke="white" strokeWidth="2.5" />
            </g>
          )}
        </svg>
        <div className="absolute right-3 top-3 flex flex-col overflow-hidden rounded-md border border-slate-300 bg-white shadow-sm">
          <button type="button" aria-label="Ampliar mapa" disabled={zoom === 4} onClick={() => setZoom(zoom * 2)}
            className="size-10 border-b border-slate-200 font-semibold disabled:text-slate-400">+</button>
          <button type="button" aria-label="Alejar mapa" disabled={zoom === 1} onClick={() => setZoom(zoom / 2)}
            className="size-10 font-semibold disabled:text-slate-400">−</button>
        </div>
        <p className="pointer-events-none absolute bottom-2 left-2 rounded bg-white px-2 py-1 text-sm font-medium text-slate-800">
          {hovered && hovered.includes('Fuera de cobertura') ? hovered : selected ? `${selected.label}${punto ? ' · tu lote' : ''}` : hovered ?? 'Provincia de Lima'}
        </p>
      </div>
      <div className="flex flex-wrap gap-x-4 gap-y-1 px-3 py-2 text-sm text-slate-600">
        <span className="flex items-center gap-2"><span className="size-3 rounded-sm border border-blue-800 bg-[#abd0d4]" /> Disponible</span>
        <span className="flex items-center gap-2"><span className="size-3 rounded-sm border border-slate-500 bg-slate-200" /> Fuera de cobertura</span>
      </div>
    </div>
  )
}
