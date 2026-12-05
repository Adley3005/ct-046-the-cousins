// @vitest-environment jsdom
/**
 * Regresión del bug de producción (5-dic-2026): con 0 consultas, GET /api/metrics devuelve null en
 * latencia_media_ms, costo_medio_usd y pct_evidencia_verificada, y el Observatorio hacía null.toFixed()
 * → pantalla en blanco. El Observatorio debe dibujarse igual y decir «sin datos aún».
 */
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ObservatorioPage } from '../pages/ObservatorioPage'
import { ErrorBoundary } from '../components/ErrorBoundary'
import { TraceHistoryProvider } from '../lib/traceHistoryContext'
import { formatMs, formatPct, formatSoles, formatSolesRange, formatUsd, SIN_DATO } from '../lib/format'

const METRICAS_SIN_CONSULTAS = {
  n_normas: 5, n_chunks: 470, ultima_actualizacion: '2026-12-05T03:53:25+00:00', n_noticias: 0, n_noticias_hoy: 0,
  normas: [],
  consultas: { n: 0, latencia_media_ms: null, costo_medio_usd: null, latencia_por_agente: {},
               pct_evidencia_verificada: null, conflictos_detectados: 0 },
}

function respuesta(body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }))
}

describe('Observatorio con métricas en null (0 consultas)', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn((url: string) => {
      if (url.startsWith('/api/metrics')) return respuesta(METRICAS_SIN_CONSULTAS)
      if (url.startsWith('/api/news')) return respuesta({ items: [], updated_at: null })
      return respuesta({})
    }))
  })
  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('se dibuja sin lanzar y muestra «sin datos aún»', async () => {
    const errores = vi.spyOn(console, 'error')
    render(<TraceHistoryProvider><ErrorBoundary area="el Observatorio"><ObservatorioPage /></ErrorBoundary></TraceHistoryProvider>)
    await waitFor(() => expect(screen.getByText(/Sin datos aún/)).toBeTruthy())
    expect(screen.getByRole('heading', { name: 'Observatorio' })).toBeTruthy()
    expect(screen.queryByText(/No se pudo mostrar/)).toBeNull()  // ningún ErrorBoundary activado
    expect(errores).not.toHaveBeenCalled()
  })
})

describe('formateos numéricos', () => {
  it.each([null, undefined, Number.NaN])('aceptan %s sin lanzar', (valor) => {
    expect(formatMs(valor)).toBe(SIN_DATO)
    expect(formatUsd(valor)).toBe(SIN_DATO)
    expect(formatPct(valor)).toBe(SIN_DATO)
    expect(formatSoles(valor)).toBe(SIN_DATO)
    expect(formatSolesRange(valor, 100)).toBe(SIN_DATO)
  })
  it('siguen formateando valores reales', () => {
    expect(formatMs(3736)).toBe('3.7 s')
    expect(formatUsd(0.000259)).toBe('US$ 0.0003')
    expect(formatPct(100)).toBe('100%')
  })
})

describe('ErrorBoundary', () => {
  afterEach(() => { cleanup(); vi.restoreAllMocks() })
  it('un panel que falla no deja la página en blanco', () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    function Roto(): never { throw new TypeError("Cannot read properties of null (reading 'toFixed')") }
    render(<div><h1>Página</h1><ErrorBoundary area="las métricas"><Roto /></ErrorBoundary></div>)
    expect(screen.getByRole('heading', { name: 'Página' })).toBeTruthy()
    expect(screen.getByRole('alert').textContent).toContain('No se pudo mostrar las métricas')
  })
})
