import type { TraceEvent } from '../types'
import { AGENT_LABELS, STATUS_LABELS } from './agentStyles'

/**
 * "Exportar informe PDF": abre una ventana imprimible con el flujo de análisis
 * y las fuentes citadas; el usuario usa "Guardar como PDF" del diálogo de impresión
 * del navegador. Evita depender de una librería pesada de generación de PDF para el demo.
 */
export function exportTraceReport(events: TraceEvent[]): void {
  const win = window.open('', '_blank', 'width=900,height=1000')
  if (!win) return

  const veredicto = [...events].reverse().find((e) => e.kind === 'veredicto')

  const rows = events
    .map((e) => {
      const evidenceHtml = (e.evidence ?? [])
        .map(
          (ev) =>
            `<li><strong>${escapeHtml(ev.source)}</strong> ${escapeHtml(ev.locator)}${
              ev.quote ? ` — &ldquo;${escapeHtml(ev.quote)}&rdquo;` : ''
            }${ev.url ? ` (<a href="${escapeHtml(ev.url)}">${escapeHtml(ev.url)}</a>)` : ''}</li>`,
        )
        .join('')
      return `
        <div class="node">
          <p class="meta">${AGENT_LABELS[e.agent]} · ${STATUS_LABELS[e.status]}${e.model ? ` · ${e.model}` : ''}</p>
          <h3>${escapeHtml(e.title)}</h3>
          ${e.detail ? `<p>${escapeHtml(e.detail)}</p>` : ''}
          ${evidenceHtml ? `<ul>${evidenceHtml}</ul>` : ''}
        </div>`
    })
    .join('')

  win.document.write(`<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8" />
<title>Informe de consulta preventiva</title>
<style>
  body { font-family: system-ui, sans-serif; max-width: 760px; margin: 24px auto; color: #0f172a; }
  h1 { font-size: 22px; }
  h3 { font-size: 17px; margin: 4px 0; }
  .node { border: 1px solid #cbd5e1; border-radius: 10px; padding: 10px 14px; margin-bottom: 10px; }
  .meta { font-size: 12px; text-transform: uppercase; color: #64748b; margin: 0; }
  .veredicto { border: 2px solid #0f172a; padding: 14px; border-radius: 12px; margin-bottom: 16px; }
  footer { margin-top: 20px; font-size: 13px; color: #334155; border-top: 1px solid #cbd5e1; padding-top: 10px; }
</style>
</head>
<body>
  <h1>Informe de consulta preventiva — ConstruThon 2026</h1>
  ${veredicto ? `<div class="veredicto"><p class="meta">Resultado de la evaluación</p><h3>${escapeHtml(veredicto.title)}</h3>${veredicto.detail ? `<p>${escapeHtml(veredicto.detail)}</p>` : ''}</div>` : ''}
  <h2>Flujo de análisis</h2>
  ${rows}
  <footer>Orientación preventiva generada por IA. La decisión final es tuya. Consulta a un ingeniero civil colegiado (CIP) antes de construir.</footer>
</body>
</html>`)
  win.document.close()
  win.focus()
  win.print()
}

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}
