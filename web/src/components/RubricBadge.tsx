import { RUBRIC_NAMES } from '../demo'
import { useT } from '../i18n'

export default function RubricBadge({ id }: { id: string }) {
  const tr = useT()
  const bonus = !/^\d/.test(id)
  const name = tr(RUBRIC_NAMES[id])
  const label = tr(bonus ? 'rubric.bonus' : 'rubric.label', { id })
  return (
    <span className={`rubric-badge${bonus ? ' bonus' : ''}`} tabIndex={0} data-testid="rubric-badge" aria-label={`${label}: ${name}`}>
      {label}
      <span className="tip" aria-hidden="true">{name}</span>
    </span>
  )
}
