/**
 * Distritos de Lima con posición aproximada (x/y en % para un selector visual tipo mapa)
 * y centroide aproximado en lat/lon. Solo para fines de demo del hackathon: no sustituye
 * una geocodificación real.
 */
export interface DistrictOption {
  id: string
  label: string
  lat: number
  lon: number
  x: number
  y: number
}

export const LIMA_DISTRICTS: DistrictOption[] = [
  { id: 'puente-piedra', label: 'Puente Piedra', lat: -11.8639, lon: -77.0758, x: 18, y: 8 },
  { id: 'comas', label: 'Comas', lat: -11.9535, lon: -77.0617, x: 32, y: 16 },
  { id: 'los-olivos', label: 'Los Olivos', lat: -11.9789, lon: -77.0714, x: 34, y: 24 },
  { id: 'san-martin-de-porres', label: 'San Martín de Porres', lat: -12.0089, lon: -77.0858, x: 36, y: 33 },
  { id: 'san-juan-de-lurigancho', label: 'San Juan de Lurigancho', lat: -11.9718, lon: -77.0 , x: 56, y: 22 },
  { id: 'rimac', label: 'Rímac', lat: -12.0318, lon: -77.0397, x: 44, y: 38 },
  { id: 'cercado-de-lima', label: 'Cercado de Lima', lat: -12.0464, lon: -77.0428, x: 42, y: 44 },
  { id: 'ate', label: 'Ate', lat: -12.0267, lon: -76.9183, x: 68, y: 46 },
  { id: 'la-molina', label: 'La Molina', lat: -12.08, lon: -76.95, x: 70, y: 56 },
  { id: 'san-isidro', label: 'San Isidro', lat: -12.0969, lon: -77.0364, x: 44, y: 58 },
  { id: 'san-borja', label: 'San Borja', lat: -12.1083, lon: -76.9983, x: 52, y: 60 },
  { id: 'santiago-de-surco', label: 'Santiago de Surco', lat: -12.1358, lon: -76.9933, x: 54, y: 68 },
  { id: 'miraflores', label: 'Miraflores', lat: -12.1211, lon: -77.0286, x: 44, y: 66 },
  { id: 'san-juan-de-miraflores', label: 'San Juan de Miraflores', lat: -12.1575, lon: -76.9689, x: 50, y: 78 },
  { id: 'villa-maria-del-triunfo', label: 'Villa María del Triunfo', lat: -12.1639, lon: -76.935, x: 56, y: 84 },
  { id: 'villa-el-salvador', label: 'Villa El Salvador', lat: -12.2114, lon: -76.9342, x: 48, y: 92 },
]
