import { useT } from '../i18n'
import type { ReactNode } from 'react'
import { RUBRIC, pageMeta, type PageKey } from '../demo'
import RubricBadge from './RubricBadge'

/** The "specimen label": index tab, page title, a one-sentence finding, rubric stamps. */
export default function PageHeader({ page, lede, intro, title }: { page: PageKey; lede: ReactNode; intro?: ReactNode; title?: string }) {
  const tr = useT()
  const meta = pageMeta(page)
  return (
    <header className="page-head">
      <div className="page-head-top">
        <div className="page-tab">
          <span className="tab-num">{meta.num}</span>
          <h1 className="page-title">{title ?? tr(meta.title)}</h1>
        </div>
        <div className="badges">
          {RUBRIC[page].map((id) => <RubricBadge key={id} id={id} />)}
        </div>
      </div>
      <p className="page-lede">{lede}</p>
      {intro && <div className="page-intro">{intro}</div>}
    </header>
  )
}

/** A number inside a lede sentence. */
export function N({ children }: { children: ReactNode }) {
  return <span className="num">{children}</span>
}
