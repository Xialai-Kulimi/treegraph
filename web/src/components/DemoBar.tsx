import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { DEMO_STEPS, RUBRIC, demoIndexFor } from '../demo'

export default function DemoBar({ onExit }: { onExit: () => void }) {
  const loc = useLocation()
  const navigate = useNavigate()
  const [showNote, setShowNote] = useState(true)
  const idx = demoIndexFor(loc.pathname)
  const total = DEMO_STEPS.length

  const go = (i: number) => {
    if (i < 0 || i >= total) return
    navigate(DEMO_STEPS[i].path)
    window.scrollTo({ top: 0 })
  }

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null
      if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable)) return
      if (e.metaKey || e.ctrlKey || e.altKey) return
      if (e.key === 'ArrowRight') { e.preventDefault(); go(idx < 0 ? 0 : idx + 1) }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); go(idx - 1) }
      else if (e.key === 'h' || e.key === 'H') setShowNote((v) => !v)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  const step = idx >= 0 ? DEMO_STEPS[idx] : null
  return (
    <div className="demo-bar" role="region" aria-label="Demo controls" data-testid="demo-bar">
      <button className="btn small" onClick={() => go(idx - 1)} disabled={idx <= 0}>Prev</button>
      <span className="step" data-testid="demo-step">{idx >= 0 ? `Step ${idx + 1} / ${total}` : `Off route / ${total}`}</span>
      <div className="demo-dots" aria-hidden="true">
        {DEMO_STEPS.map((_, i) => <i key={i} className={i === idx ? 'on' : i < idx ? 'done' : ''} />)}
      </div>
      <div className="note" data-testid="demo-note">
        {showNote && step && (
          <>
            <span className="badge-list">{RUBRIC[step.page].map((r) => (/^\d/.test(r) ? `Rubric ${r}` : `Bonus ${r}`)).join('  ')}</span>
            {step.note}
          </>
        )}
        {showNote && !step && <span>This page is outside the demo route. Press Next to return to step 1.</span>}
      </div>
      <span className="hint">← → to move, H hides notes</span>
      <button className="btn small primary" onClick={() => go(idx < 0 ? 0 : idx + 1)} disabled={idx === total - 1}>Next</button>
      <button className="btn small" onClick={onExit} aria-label="Exit demo mode">Exit</button>
    </div>
  )
}
