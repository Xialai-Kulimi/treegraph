import { useT, useLang } from './i18n'
import { useEffect, useState } from 'react'
import { NavLink, Route, Routes, useLocation, useNavigate, Link } from 'react-router-dom'
import { PAGES, DEMO_STEPS } from './demo'
import { STATIC } from './api'
import DemoBar from './components/DemoBar'
import Search from './components/Search'
import Overview from './pages/Overview'
import Sources from './pages/Sources'
import Eda from './pages/Eda'
import EntityResolution from './pages/EntityResolution'
import Ontology from './pages/Ontology'
import Construction from './pages/Construction'
import Explorer from './pages/Explorer'
import Reasoning from './pages/Reasoning'
import Ask from './pages/Ask'
import Comparison from './pages/Comparison'
import GraphMl from './pages/GraphMl'
import Discoveries from './pages/Discoveries'
import Species from './pages/Species'
import Campus from './pages/Campus'
import About from './pages/About'

const DEMO_KEY = 'treegraph-demo'

function Mark() {
  return (
    <svg width="26" height="26" viewBox="0 0 32 32" aria-hidden="true">
      <circle cx="16" cy="16" r="15" fill="#2f5d3a" />
      <path d="M16 25V12M16 17l-5-4M16 15l5-4M16 20l4-3" stroke="#f5f2ea" strokeWidth="1.8" strokeLinecap="round" fill="none" />
      <circle cx="11" cy="13" r="1.6" fill="#c9852b" /><circle cx="21" cy="11" r="1.6" fill="#7fa35b" /><circle cx="20" cy="17" r="1.6" fill="#7fa35b" />
    </svg>
  )
}

function Sidebar({ open, onNavigate }: { open: boolean; onNavigate: () => void }) {
  const tr = useT()
  const groups: { name: typeof PAGES[number]['group']; pages: typeof PAGES }[] = []
  for (const p of PAGES) {
    const g = groups.find((x) => x.name === p.group && p.group !== '')
    if (g) g.pages.push(p)
    else groups.push({ name: p.group, pages: [p] })
  }
  const loc = useLocation()
  return (
    <nav className={`sidebar${open ? ' open' : ''}`} aria-label={tr('app.pages')}>
      <Link to="/" className="brand" onClick={onNavigate}>
        <div className="brand-mark"><Mark /><span className="brand-name">{tr('app.taiwanTreeGraph')}</span></div>
        <div className="brand-sub">{tr('app.tagline')}</div>
      </Link>
      <div className="nav">
        {groups.map((g, gi) => (
          <div className="nav-group" key={gi}>
            {g.name && <div className="nav-group-title">{tr(g.name)}</div>}
            {g.pages.map((p) => (
              <NavLink
                key={p.key} to={p.path} end={p.path === '/'} onClick={onNavigate}
                className={({ isActive }) => `nav-link${isActive || (p.key === 'species' && loc.pathname.startsWith('/species/')) ? ' active' : ''}`}
              >
                <span className="num">{p.num}</span><span>{tr(p.title)}</span>
              </NavLink>
            ))}
          </div>
        ))}
      </div>
      <div className="sidebar-foot">{tr('app.credit')}{STATIC && <><br />{tr('app.offlineCopyStaticExport')}</>}</div>
    </nav>
  )
}

export default function App() {
  const tr = useT()
  const loc = useLocation()
  const navigate = useNavigate()
  const { lang, setLang } = useLang()
  const [menu, setMenu] = useState(false)
  const [demo, setDemo] = useState<boolean>(() => {
    const p = new URLSearchParams(window.location.search).get('demo')
    if (p === '1') return true
    if (p === '0') return false
    return sessionStorage.getItem(DEMO_KEY) === '1'
  })

  useEffect(() => {
    document.body.classList.toggle('demo', demo)
    sessionStorage.setItem(DEMO_KEY, demo ? '1' : '0')
  }, [demo])

  useEffect(() => { setMenu(false) }, [loc.pathname])

  useEffect(() => {
    const meta = PAGES.find((p) => p.path === loc.pathname)
    const brand = tr('app.taiwanTreeGraph')
    document.title = meta && meta.key !== 'overview' ? `${tr(meta.title)} — ${brand}` : brand
    document.querySelector('meta[name="description"]')?.setAttribute('content', tr('app.description'))
  }, [loc.pathname, tr])

  const toggleDemo = () => {
    if (!demo) { setDemo(true); navigate(DEMO_STEPS[0].path) }
    else setDemo(false)
  }

  return (
    <div className="shell">
      <Sidebar open={menu} onNavigate={() => setMenu(false)} />
      <div className={`scrim${menu ? ' open' : ''}`} onClick={() => setMenu(false)} />
      <div className="main-col">
        <div className="topbar">
          <button className="btn small menu-btn" onClick={() => setMenu((m) => !m)} aria-label={tr('app.openPageList')}>☰</button>
          <Search />
          <span className="topbar-spacer" />
          <button className={`btn small demo-toggle${demo ? ' on' : ''}`} onClick={toggleDemo} aria-pressed={demo} data-testid="demo-toggle">
            <svg width="12" height="12" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 1.5v9l7-4.5z" fill="currentColor" /></svg>
            <span className="lbl">{demo ? tr('app.demoOn') : tr('app.demo')}</span>
          </button>
          <div className="language" role="group" aria-label={tr('app.language')}>
            <button lang="en" aria-pressed={lang === 'en'} onClick={() => setLang('en')}>EN</button>
            <span aria-hidden="true"> | </span>
            <button lang="zh-Hant" aria-pressed={lang === 'zh'} onClick={() => setLang('zh')}>中文</button>
          </div>
        </div>
        <main className="content">
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/sources" element={<Sources />} />
            <Route path="/eda" element={<Eda />} />
            <Route path="/entity-resolution" element={<EntityResolution />} />
            <Route path="/ontology" element={<Ontology />} />
            <Route path="/construction" element={<Construction />} />
            <Route path="/explorer" element={<Explorer />} />
            <Route path="/reasoning" element={<Reasoning />} />
            <Route path="/ask" element={<Ask demo={demo} />} />
            <Route path="/comparison" element={<Comparison />} />
            <Route path="/graph-ml" element={<GraphMl />} />
            <Route path="/discoveries" element={<Discoveries />} />
            <Route path="/species/:taxonId" element={<Species />} />
            <Route path="/campus" element={<Campus />} />
            <Route path="/about" element={<About />} />
            <Route path="*" element={<div className="nodata" style={{ marginTop: 40 }}>{tr('app.thisPageDoesNotExist')} <Link to="/">{tr('app.goToTheOverview')}</Link>.</div>} />
          </Routes>
        </main>
      </div>
      {demo && <DemoBar onExit={() => setDemo(false)} />}
    </div>
  )
}
