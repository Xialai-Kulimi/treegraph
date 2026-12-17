import type { ReactNode } from 'react'

// Render only the formatting used in model answers. All content stays in React text nodes.
function inline(text: string) {
  return text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g).map((part, i) => {
    if (i % 2 === 0) return part
    if (part.startsWith('**')) return <strong key={i}>{part.slice(2, -2)}</strong>
    if (part.startsWith('`')) return <code key={i}>{part.slice(1, -1)}</code>
    return <em key={i}>{part.slice(1, -1)}</em>
  })
}

export default function Answer({ text }: { text: string }) {
  const blocks: ReactNode[] = []
  let items: ReactNode[] = []
  let ordered = false
  function flush() {
    if (!items.length) return
    const List = ordered ? 'ol' : 'ul'
    blocks.push(<List key={blocks.length} style={{ marginBlock: 4 }}>{items}</List>)
    items = []
  }
  for (const line of text.split(/\r?\n/)) {
    const match = line.match(/^\s*(?:[-*+]|(\d+)[.)])\s+(.+)$/)
    if (!match || ordered !== !!match[1]) flush()
    if (match) {
      ordered = !!match[1]
      items.push(<li key={items.length}>{inline(match[2])}</li>)
    } else {
      blocks.push(<div key={blocks.length}>{line ? inline(line) : <br />}</div>)
    }
  }
  flush()
  return <>{blocks}</>
}
