/** En qué distrito de la provincia de Lima cae un punto: prueba de punto en polígono sobre los límites del MINAM
 * (src/data/lima-distritos.json, los mismos del mapa). Todo en el navegador, sin servicios externos. */
import lima from '../data/lima-distritos.json'
import { LIMA_DISTRICTS, type DistrictOption } from './districts'

type Anillo = number[][] // [[lon, lat], ...]

const porUbigeo = new Map(LIMA_DISTRICTS.map((d) => [d.ubigeo, d]))

const poligonos = lima.features.map(({ geometry, properties }) => ({
  ubigeo: properties.ubigeo,
  nombre: properties.nombre,
  // Polygon → [anillos]; MultiPolygon → [[anillos], ...]
  partes: (geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates) as Anillo[][],
}))

/** Rayo hacia el este: un punto está dentro si cruza un número impar de bordes (los huecos se restan solos). */
function dentroDeParte(lon: number, lat: number, anillos: Anillo[]): boolean {
  let dentro = false
  for (const anillo of anillos) {
    for (let i = 0, j = anillo.length - 1; i < anillo.length; j = i++) {
      const [xi, yi] = anillo[i]
      const [xj, yj] = anillo[j]
      if ((yi > lat) !== (yj > lat) && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) dentro = !dentro
    }
  }
  return dentro
}

export interface DistritoDelPunto {
  ubigeo: string
  nombre: string
  /** Presente solo si el distrito está dentro de la cobertura del consultor. */
  option?: DistrictOption
}

/** Distrito que contiene el punto, o null si está fuera de la provincia de Lima. */
export function ubicarDistrito(lat: number, lon: number): DistritoDelPunto | null {
  const hit = poligonos.find((p) => p.partes.some((anillos) => dentroDeParte(lon, lat, anillos)))
  return hit ? { ubigeo: hit.ubigeo, nombre: hit.nombre, option: porUbigeo.get(hit.ubigeo) } : null
}
