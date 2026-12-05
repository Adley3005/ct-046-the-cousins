import { useEffect, useState } from 'react'

export interface ReplayControlsState {
  /** Nº de eventos visibles actualmente (0..total). */
  index: number
  playing: boolean
  speed: number
  setSpeed: (speed: number) => void
  play: () => void
  pause: () => void
  scrub: (index: number) => void
}

/**
 * Controla cuántos eventos de la traza se muestran.
 * Mientras el stream está en vivo, sigue el total automáticamente (todo se revela al llegar).
 * Al terminar, "play" reinicia desde 0 para poder reproducir el razonamiento paso a paso.
 */
export function useReplay(total: number): ReplayControlsState {
  const [index, setIndex] = useState(total)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)

  // Mientras no se esté reproduciendo manualmente, sigue el total (revelado en vivo por SSE).
  useEffect(() => {
    if (!playing) setIndex(total)
  }, [total, playing])

  useEffect(() => {
    if (!playing) return
    if (index >= total) {
      setPlaying(false)
      return
    }
    const timer = window.setTimeout(() => setIndex((i) => Math.min(i + 1, total)), 900 / speed)
    return () => window.clearTimeout(timer)
  }, [playing, index, total, speed])

  function play() {
    setIndex(0)
    setPlaying(true)
  }
  function pause() {
    setPlaying(false)
  }
  function scrub(i: number) {
    setPlaying(false)
    setIndex(Math.max(0, Math.min(i, total)))
  }

  return { index, playing, speed, setSpeed, play, pause, scrub }
}
