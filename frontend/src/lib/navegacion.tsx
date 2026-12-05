/** Navegación entre secciones sin router: la cabecera y los botones «ver guía para tu caso» usan este contexto. */
import { createContext, useContext, useState, type ReactNode } from 'react'

export type Seccion = 'consultor' | 'comparar' | 'guia' | 'observatorio'

/** Datos de una consulta que adaptan la guía de trámites (modalidad de licencia, EMS). */
export interface CasoGuia {
  distrito?: string
  area_m2?: number
  pisos?: number
  requiere_ems?: boolean
}

interface Navegacion {
  seccion: Seccion
  casoGuia: CasoGuia | null
  ir: (seccion: Seccion, caso?: CasoGuia) => void
}

const Ctx = createContext<Navegacion | null>(null)

export function NavegacionProvider({ children }: { children: ReactNode }) {
  const [seccion, setSeccion] = useState<Seccion>('consultor')
  const [casoGuia, setCasoGuia] = useState<CasoGuia | null>(null)
  const ir = (destino: Seccion, caso?: CasoGuia) => {
    if (caso) setCasoGuia(caso)
    setSeccion(destino)
    window.scrollTo({ top: 0 })  // en el teléfono la barra inferior queda lejos del contenido nuevo
  }
  return <Ctx.Provider value={{ seccion, casoGuia, ir }}>{children}</Ctx.Provider>
}

// eslint-disable-next-line react-refresh/only-export-components
export function useNavegacion(): Navegacion {
  const nav = useContext(Ctx)
  if (!nav) throw new Error('useNavegacion fuera de NavegacionProvider')
  return nav
}
