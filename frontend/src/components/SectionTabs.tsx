import { useId, type ReactNode } from 'react'

export function SectionTabs<T extends string>({ tabs, active, onChange, label, children, enabled = true }: {
  tabs: readonly T[]
  active: T
  onChange: (tab: T) => void
  label: string
  enabled?: boolean
  children: ReactNode
}) {
  const id = useId()
  const activeIndex = tabs.indexOf(active)
  return (
    <>
      <div className="section-tabs" hidden={!enabled} role="tablist" aria-label={label}>
        {tabs.map((tab, index) => (
          <button key={tab} type="button" role="tab" id={id + index}
            aria-selected={active === tab} aria-controls={id + '-panel'}
            tabIndex={active === tab ? 0 : -1}
            onClick={() => onChange(tab)}
            onKeyDown={(event) => {
              const targets: Record<string, number> = { ArrowRight: (index + 1) % tabs.length, ArrowLeft: (index + tabs.length - 1) % tabs.length, Home: 0, End: tabs.length - 1 }
              const next = targets[event.key]
              if (next === undefined) return
              event.preventDefault()
              onChange(tabs[next])
              document.getElementById(id + next)?.focus()
            }}>
            {tab}
          </button>
        ))}
      </div>
      <div role={enabled ? 'tabpanel' : undefined} id={id + '-panel'} aria-labelledby={enabled ? id + activeIndex : undefined} tabIndex={enabled ? 0 : undefined}>{children}</div>
    </>
  )
}
