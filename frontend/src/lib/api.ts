/** Helper mínimo de fetch JSON, usado por los hooks de datos (Apartado 2). */
export async function fetchJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { signal })
  if (!res.ok) {
    throw new Error(`HTTP ${res.status} al pedir ${url}`)
  }
  return (await res.json()) as T
}
