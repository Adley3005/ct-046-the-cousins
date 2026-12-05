/** Coordenadas aproximadas que el consultor usa para cada distrito admitido. */
export interface DistrictOption {
  id: string
  label: string
  lat: number
  lon: number
  ubigeo: string
}

export const LIMA_DISTRICTS: DistrictOption[] = [
  { id: 'puente-piedra', label: 'Puente Piedra', lat: -11.8639, lon: -77.0758, ubigeo: '150125' },
  { id: 'comas', label: 'Comas', lat: -11.9535, lon: -77.0617, ubigeo: '150110' },
  { id: 'los-olivos', label: 'Los Olivos', lat: -11.9789, lon: -77.0714, ubigeo: '150117' },
  { id: 'san-martin-de-porres', label: 'San Martín de Porres', lat: -12.0089, lon: -77.0858, ubigeo: '150135' },
  { id: 'san-juan-de-lurigancho', label: 'San Juan de Lurigancho', lat: -11.9718, lon: -77.0 , ubigeo: '150132' },
  { id: 'rimac', label: 'Rímac', lat: -12.0318, lon: -77.0397, ubigeo: '150128' },
  { id: 'cercado-de-lima', label: 'Cercado de Lima', lat: -12.0464, lon: -77.0428, ubigeo: '150101' },
  { id: 'lurigancho-chosica', label: 'Lurigancho (Chosica)', lat: -11.94, lon: -76.69, ubigeo: '150118' },
  { id: 'chaclacayo', label: 'Chaclacayo', lat: -11.98, lon: -76.77, ubigeo: '150107' },
  { id: 'ate', label: 'Ate', lat: -12.0267, lon: -76.9183, ubigeo: '150103' },
  { id: 'la-molina', label: 'La Molina', lat: -12.08, lon: -76.95, ubigeo: '150114' },
  { id: 'san-isidro', label: 'San Isidro', lat: -12.0969, lon: -77.0364, ubigeo: '150131' },
  { id: 'san-borja', label: 'San Borja', lat: -12.1083, lon: -76.9983, ubigeo: '150130' },
  { id: 'santiago-de-surco', label: 'Santiago de Surco', lat: -12.1358, lon: -76.9933, ubigeo: '150140' },
  { id: 'miraflores', label: 'Miraflores', lat: -12.1211, lon: -77.0286, ubigeo: '150122' },
  { id: 'san-juan-de-miraflores', label: 'San Juan de Miraflores', lat: -12.1575, lon: -76.9689, ubigeo: '150133' },
  { id: 'villa-maria-del-triunfo', label: 'Villa María del Triunfo', lat: -12.1639, lon: -76.935, ubigeo: '150143' },
  { id: 'villa-el-salvador', label: 'Villa El Salvador', lat: -12.2114, lon: -76.9342, ubigeo: '150142' },
]
