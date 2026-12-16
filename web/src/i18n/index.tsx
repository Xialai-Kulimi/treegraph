import { createContext, Fragment, useContext, useEffect, useLayoutEffect, useCallback, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import en from './en'
import zh from './zh'

export type MessageKey = keyof typeof en
type Lang = 'en' | 'zh'
const storageKey = 'treegraph-lang'
const Context = createContext<{ lang: Lang; setLang: (lang: Lang) => void } | null>(null)

function translator(messages: typeof en, locale: string) {
  const numbers = new Intl.NumberFormat(locale)
  const format = (value: unknown) => typeof value === 'number' ? numbers.format(value) : String(value ?? '')
  function t(key: MessageKey, vars: Record<string, unknown> = {}) {
    return messages[key].replace(/\{(\w+)\}/g, (_, name) => format(vars[name]))
  }
  // Keep inline components (links, highlighted counts) reorderable without injecting HTML.
  t.rich = (key: MessageKey, vars: Record<string, ReactNode>) =>
    messages[key].split(/\{(\w+)\}/g).map((part, i) => {
      if (i % 2 === 0) return part
      const value = vars[part]
      return <Fragment key={i}>{typeof value === 'number' ? format(value) : value}</Fragment>
    })
  return t
}

const translations = { en: translator(en, 'en-US'), zh: translator(zh, 'zh-TW') }

export function LangProvider({ children }: { children: ReactNode }) {
  const location = useLocation()
  const navigate = useNavigate()
  const saved = localStorage.getItem(storageKey) === 'zh' ? 'zh' : 'en'
  const query = new URLSearchParams(location.search).get('lang')
  const lang = query === 'zh' || query === 'en' ? query : saved

  const setLang = useCallback((next: Lang) => {
    const params = new URLSearchParams(location.search)
    params.set('lang', next)
    navigate({ ...location, search: params.toString() }, { replace: true, state: location.state })
  }, [location, navigate])

  useLayoutEffect(() => {
    document.documentElement.lang = lang === 'zh' ? 'zh-Hant' : 'en'
  }, [lang])

  useEffect(() => {
    localStorage.setItem(storageKey, lang)
    if (query !== lang) setLang(lang)
  }, [query, lang, setLang])

  return <Context.Provider value={{ lang, setLang }}>{children}</Context.Provider>
}

export function useLang() {
  const context = useContext(Context)
  if (!context) throw new Error('Missing LangProvider')
  return context
}

export function useT() {
  return translations[useLang().lang]
}
