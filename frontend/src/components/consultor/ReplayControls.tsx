import { Pause, Play } from 'lucide-react'
import type { ReplayControlsState } from '../../hooks/useReplay'

interface ReplayControlsProps {
  replay: ReplayControlsState
  total: number
}

/** "Reproducir razonamiento": timeline scrub con play/pausa y velocidad. */
export function ReplayControls({ replay, total }: ReplayControlsProps) {
  const { index, playing, speed, setSpeed, play, pause, scrub } = replay

  return (
    <div className="flex flex-wrap items-center gap-3">
      <button
        type="button"
        onClick={playing ? pause : play}
        className="action-button"
      >
        {playing ? <Pause size={14} /> : <Play size={14} />}
        {playing ? 'Pausar' : 'Reproducir'}
      </button>
      <input
        type="range"
        aria-label="Posición de la reproducción"
        min={0}
        max={total}
        value={index}
        onChange={(e) => scrub(Number(e.target.value))}
        className="w-40 accent-slate-700"
      />
      <span className="text-base tabular-nums text-slate-500">
        {index}/{total}
      </span>
      <select
        aria-label="Velocidad de reproducción"
        value={speed}
        onChange={(e) => setSpeed(Number(e.target.value))}
        className="rounded-lg border border-slate-300 px-2 py-1 text-base"
      >
        <option value={0.5}>0.5x</option>
        <option value={1}>1x</option>
        <option value={2}>2x</option>
        <option value={4}>4x</option>
      </select>
    </div>
  )
}
