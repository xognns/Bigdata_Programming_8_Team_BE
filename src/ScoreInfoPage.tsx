import { useEffect, useRef, useState } from 'react'
import { getJson, type AboutInfo, type ScoreInfo } from './api'

type LoadState<T> = { status: 'loading' } | { status: 'error' } | { status: 'success'; data: T }

function useInfo<T>(path: string) {
  const [state, setState] = useState<LoadState<T>>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    getJson<T>(path, controller.signal).then((data) => setState({ status: 'success', data })).catch(() => { if (!controller.signal.aborted) setState({ status: 'error' }) })
    return () => controller.abort()
  }, [path, attempt])
  return { state, retry: () => { setState({ status: 'loading' }); setAttempt((value) => value + 1) } }
}

function AboutPage({ onBack }: { onBack: () => void }) {
  const { state, retry } = useInfo<AboutInfo>('/about')
  const back = useRef<HTMLButtonElement>(null)
  useEffect(() => { back.current?.focus() }, [])
  return <section className="info-page" aria-label="자료 범위·출처 안내">
    <header className="info-header"><button ref={back} className="info-back" onClick={onBack} aria-label="점수 자세히 보기로 돌아가기">‹</button><h1>자료 범위·출처 안내</h1></header>
    <div className="info-scroll">
      {state.status === 'loading' && <p role="status">자료를 불러오는 중···</p>}
      {state.status === 'error' && <div role="alert"><p>자료를 불러오지 못했어요.</p><button className="retry" onClick={retry}>다시 시도</button></div>}
      {state.status === 'success' && <><p>구마다 확보한 처분 자료의 범위와 기간이 달라요.</p><h2>자치구별 자료 범위</h2>
        {state.data.coverage.map((item) => <article className="coverage-card" key={item.gu}><h3>{item.gu}</h3><p>자료 범위　{item.coverage || '미확인'}</p><p>확보 기간　{item.startDate || '—'} ~ {item.endDate || '—'}</p>{item.note && <p>{item.note}</p>}</article>)}
        <h2>자료 출처</h2><ul className="info-list">{state.data.sources.map((item, index) => <li key={`${item.data}-${item.provider}-${index}`}>{item.data} · {item.provider} · {item.method}</li>)}</ul>
        <p>수집 시점: {state.data.collectedAt || '미확인'}</p><h2>자료 이용 안내</h2><ul className="info-list">{state.data.notices.map((notice, index) => <li key={`${notice}-${index}`}>{notice}</li>)}</ul>
      </>}
    </div>
  </section>
}

export default function ScoreInfoPage({ onClose }: { onClose: () => void }) {
  const { state, retry } = useInfo<ScoreInfo>('/score-info')
  const [about, setAbout] = useState(false)
  const back = useRef<HTMLButtonElement>(null)
  const aboutButton = useRef<HTMLButtonElement>(null)
  useEffect(() => { back.current?.focus() }, [])
  function closeAbout() { setAbout(false); requestAnimationFrame(() => aboutButton.current?.focus()) }
  return <>
    <section className="info-page" aria-label="점수 자세히 보기" hidden={about}>
      <header className="info-header"><button ref={back} className="info-back" onClick={onClose} aria-label="상호 상세로 돌아가기">‹</button><h1>점수 자세히 보기</h1></header>
      <div className="info-scroll">
        <p>확보된 과거 기록으로 계산한 참고 정보예요.</p><p>점수는 높을수록 위생 수준이 좋지 않은 방향이에요.</p>
        {state.status === 'loading' && <p role="status">점수 정보를 불러오는 중···</p>}
        {state.status === 'error' && <div role="alert"><p>점수 정보를 불러오지 못했어요.</p><button className="retry" onClick={retry}>다시 시도</button></div>}
        {state.status === 'success' && <><h2>비교 기준과 통계</h2>
          {state.data.stats ? <><p>{state.data.stats.basis}</p><p>비교 대상 {state.data.stats.storeCount.toLocaleString()}곳 · 평균 {state.data.stats.average ?? '—'}점<br />중앙값 {state.data.stats.median ?? '—'}점 · 최소 {state.data.stats.min ?? '—'} / 최대 {state.data.stats.max ?? '—'}점</p></> : <p>비교 통계를 확인할 수 없습니다.</p>}
          <p>자치구마다 확보한 처분 자료의 범위가 달라 비교에 한계가 있어요.</p>
          <button ref={aboutButton} className="text-link" onClick={() => setAbout(true)}>자료 범위·출처 보기 ›</button>
          <h2>점수는 어떻게 계산하나요?</h2>{state.data.criteria.map((item, index) => <div key={`${item.title}-${index}`} className="criterion"><h3>{item.title}</h3><p>{item.description}</p></div>)}
          <h2>설문과 가중치</h2><p>설문 {state.data.survey.respondents.toLocaleString()}명 참여 · {state.data.survey.period}<br />{state.data.survey.scale}</p><p>{state.data.weightFormula}</p>
          <ul className="weight-list">{state.data.weights.map((item) => <li key={item.question}><span>{item.reason}<small> ({item.question} · 설문 평균 {item.surveyMean})</small></span><strong>{item.weight.toFixed(2)}점</strong></li>)}</ul>
          <h2>자료 규모</h2><p>영업 중 가게 {state.data.sample.openStores.toLocaleString()}곳<br />점수 계산에 쓴 위반 기록 {state.data.sample.recordsUsed.toLocaleString()}건<br />점수가 산출된 가게 {state.data.sample.scoredStores.toLocaleString()}곳<br />비교 대상 {state.data.sample.comparedStores.toLocaleString()}곳</p><p>자료가 갱신되면 수치는 달라질 수 있어요.</p>
        </>}
      </div>
    </section>
    {about && <AboutPage onBack={closeAbout} />}
  </>
}
