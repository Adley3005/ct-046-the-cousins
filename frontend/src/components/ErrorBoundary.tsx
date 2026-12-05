import { Component, type ErrorInfo, type ReactNode } from 'react'

/**
 * Evita la pantalla en blanco: si un panel lanza un error al dibujarse, se muestra un aviso en su lugar
 * y el resto de la página sigue funcionando. Se usa en la raíz y alrededor de cada sección.
 */
export class ErrorBoundary extends Component<{ children: ReactNode; area?: string }, { error: Error | null }> {
  state: { error: Error | null } = { error: null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error(`Error en ${this.props.area ?? 'la aplicación'}:`, error, info.componentStack)
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div role="alert" className="surface m-4 p-5">
        <h2 className="text-lg font-bold">No se pudo mostrar {this.props.area ?? 'esta sección'}</h2>
        <p className="mt-1 text-slate-600">
          Ocurrió un error inesperado al dibujar esta parte. El resto de la página sigue funcionando.
        </p>
        <button type="button" className="action-button mt-3" onClick={() => this.setState({ error: null })}>
          Reintentar
        </button>
      </div>
    )
  }
}
