import { useEffect, useRef, useState } from 'react'
import { getJson, scoreLabel, type Coverage, type Store } from './api'
import StoreMap from './StoreMap'

type SearchState = 'idle' | 'loading' | 'success' | 'error'
function App() {
  const [districts, setDistricts] = useState<string[]>([])
  const [districtError, setDistrictError] = useState(false)
  const [districtAttempt, setDistrictAttempt] = useState(0)
  const [gu, setGu] = useState('')
  const [query, setQuery] = useState('')
  const [suggestions, setSuggestions] = useState<string[]>([])
  const [showSuggestions, setShowSuggestions] = useState(false)
  const [results, setResults] = useState<Store[]>([])
  const [lastSearch, setLastSearch] = useState({ gu: '', query: '' })
  const [status, setStatus] = useState<SearchState>('idle')
  const [selected, setSelected] = useState<Store | null>(null)
  const searchId = useRef(0)
  const backButton = useRef<HTMLButtonElement>(null)
  const lastSelectedId = useRef<string | null>(null)
  const resultButtons = useRef(new Map<string, HTMLButtonElement>())
  useEffect(() => {
    if (selected) {
      lastSelectedId.current = selected.storeId
      backButton.current?.focus()
    } else if (lastSelectedId.current) {
      resultButtons.current.get(lastSelectedId.current)?.focus()
      lastSelectedId.current = null
    }
  }, [selected])
  useEffect(() => {
    const controller = new AbortController()
    getJson<{ coverage: Coverage[] }>('/about', controller.signal).then((data) => {
      const names = data.coverage.map((item) => item.gu).sort((a, b) => a.localeCompare(b, 'ko'))
      setDistricts(names)
      setGu((current) => current || (names.includes('성북구') ? '성북구' : names[0] || ''))
    }).catch(() => { if (!controller.signal.aborted) setDistrictError(true) })
    return () => controller.abort()
  }, [districtAttempt])
  useEffect(() => {
    if (!gu || !query.trim() || !showSuggestions) return
    const controller = new AbortController()
    const timer = window.setTimeout(() => {
      const params = new URLSearchParams({ gu, q: query.trim() })
      getJson<string[]>(`/suggest?${params}`, controller.signal).then(setSuggestions).catch(() => { if (!controller.signal.aborted) setSuggestions([]) })
    }, 200)
    return () => { window.clearTimeout(timer); controller.abort() }
  }, [gu, query, showSuggestions])
  async function search(term = query, region = gu) {
    const trimmed = term.trim()
    if (!region || !trimmed) return
    const id = ++searchId.current
    setQuery(trimmed); setShowSuggestions(false); setSuggestions([]); setSelected(null)
    setLastSearch({ gu: region, query: trimmed }); setStatus('loading')
    try {
      const data = await getJson<Store[]>(`/search?${new URLSearchParams({ gu: region, q: trimmed })}`)
      if (id === searchId.current) { setResults(data); setStatus('success') }
    } catch { if (id === searchId.current) { setResults([]); setStatus('error') } }
  }
  return <main className="app-shell">
    <header className="search-header">
      <label className="sr-only" htmlFor="district">자치구 선택</label>
      <select id="district" value={gu} onChange={(event) => { setSuggestions([]); setGu(event.target.value) }} disabled={!districts.length}>
        {!districts.length && <option value="">자치구</option>}{districts.map((name) => <option key={name}>{name}</option>)}
      </select>
      <div className="search-wrapper"><form className="search-form" onSubmit={(event) => { event.preventDefault(); void search() }}>
        <label className="sr-only" htmlFor="query">상호 검색</label>
        <input id="query" autoComplete="off" value={query} placeholder="궁금한 가게를 찾아보세요!" onFocus={() => setShowSuggestions(true)} onChange={(event) => { setSuggestions([]); setQuery(event.target.value); setShowSuggestions(true) }} onKeyDown={(event) => { if (event.key === 'Escape') setShowSuggestions(false) }} />
        <button type="submit" disabled={!gu || !query.trim()}>검색</button>
      </form>
      {showSuggestions && suggestions.length > 0 && <ul className="suggestions">{suggestions.map((name) => <li key={name}><button type="button" onClick={() => void search(name)}>{name}</button></li>)}</ul>}</div>
    </header>
    {districtError && <div className="district-error" role="alert">자치구 정보를 불러오지 못했어요. <button onClick={() => { setDistrictError(false); setDistrictAttempt((value) => value + 1) }}>다시 시도</button></div>}
    {status === 'success' && results.length > 0 && <a className="skip-results" href="#search-results">검색 결과로 바로 이동</a>}
    <StoreMap stores={results} selected={selected} onSelect={setSelected} />
    <section id="search-results" tabIndex={-1} className={`panel ${status === 'idle' ? 'panel--closed' : ''}`} aria-label="검색 결과">
      <div className="handle" />
      {selected ? <div className="panel-content"><button ref={backButton} className="back" onClick={() => setSelected(null)}>‹ 검색 결과</button><h1>{selected.name}</h1><p className="muted">{selected.roadAddress || '주소 정보를 확인할 수 없습니다.'}</p><p>{scoreLabel(selected)}</p>{(selected.lat === null || selected.lng === null) && <p>좌표 정보를 확인할 수 없습니다.</p>}<p className="muted">상세 정보 화면은 준비 중입니다.</p></div> : status === 'loading' ? <div className="state-message" role="status">불러오는 중<span className="dots"> ···</span></div> : status === 'error' ? <div className="state-message" role="alert"><p>검색 결과를 불러오지 못했어요.</p><button onClick={() => void search(lastSearch.query, lastSearch.gu)}>다시 시도</button></div> : status === 'success' ? <div className="panel-content"><h1>검색 결과</h1><p className="muted">{lastSearch.gu} · {lastSearch.query}</p>{results.length === 0 ? <p className="empty">해당 상호가 없습니다.</p> : <ul className="results">{results.map((store) => <li key={store.storeId}><button ref={(node) => { if (node) resultButtons.current.set(store.storeId, node); else resultButtons.current.delete(store.storeId) }} onClick={() => setSelected(store)}><strong>{store.name}</strong><span className="muted">{store.roadAddress || '주소 정보를 확인할 수 없습니다.'}</span><span>{scoreLabel(store)}</span></button></li>)}</ul>}</div> : null}
    </section>
  </main>
}
export default App
