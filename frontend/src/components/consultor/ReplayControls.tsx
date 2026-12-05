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
      <span className="text-base font-bold text-slate-700">Reproducir razonamiento</span>
      <button
        type="button"
        onClick={playing ? pause : play}
        className="rounded-lg bg-slate-800 px-3 py-1.5 text-base font-semibold text-white hover:bg-slate-700"
      >
        {playing ? '⏸ Pausar' : '▶ Reproducir'}
      </button>
      <input
        type="range"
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
