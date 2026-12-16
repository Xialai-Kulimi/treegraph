import { RUBRIC_NAMES } from '../demo'

export default function RubricBadge({ id }: { id: string }) {
  const bonus = !/^\d/.test(id)
  const name = RUBRIC_NAMES[id] ?? id
  return (
    <span className={`rubric-badge${bonus ? ' bonus' : ''}`} tabIndex={0} title={name} data-testid="rubric-badge" aria-label={`Rubric ${id}: ${name}`}>
      {bonus ? `BONUS ${id}` : `RUBRIC ${id}`}
      <span className="tip" aria-hidden="true">{name}</span>
    </span>
  )
}
