import { useT } from '../i18n'
import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { DEMO_STEPS, RUBRIC, demoIndexFor } from '../demo'

export default function DemoBar({ onExit }: { onExit: () => void }) {
  const tr = useT()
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
    <div className="demo-bar" role="region" aria-label={tr('demoBar.demoControls')} data-testid="demo-bar">
      <button className="btn small" onClick={() => go(idx - 1)} disabled={idx <= 0}>{tr('demoBar.prev')}</button>
      <span className="step" data-testid="demo-step">{idx >= 0 ? tr('demoBar.step', { step: idx + 1, total: total }) : tr('demoBar.offRoute', { total: total })}</span>
      <div className="demo-dots" aria-hidden="true">
        {DEMO_STEPS.map((_, i) => <i key={i} className={i === idx ? 'on' : i < idx ? 'done' : ''} />)}
      </div>
      <div className="note" data-testid="demo-note">
        {showNote && step && (
          <>
            <span className="badge-list">{RUBRIC[step.page].map((r) => (/^\d/.test(r) ? tr('demoBar.rubric', { id: r }) : tr('demoBar.bonus', { id: r }))).join('  ')}</span>
            {tr(step.note)}
          </>
        )}
        {showNote && !step && <span>{tr('demoBar.thisPageIsOutsideTheDemo')}</span>}
      </div>
      <span className="hint">{tr('demoBar.toMoveHHidesNotes')}</span>
      <button className="btn small primary" onClick={() => go(idx < 0 ? 0 : idx + 1)} disabled={idx === total - 1}>{tr('demoBar.next')}</button>
      <button className="btn small" onClick={onExit} aria-label={tr('demoBar.exitDemoMode')}>{tr('demoBar.exit')}</button>
    </div>
  )
}
