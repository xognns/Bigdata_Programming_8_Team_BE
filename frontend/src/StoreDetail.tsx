import { useEffect, useRef, useState, type RefObject } from 'react'
import { createPortal } from 'react-dom'
import { getJson, scoreLabel, type Kitchen, type Store, type StoreDetail as StoreDetailResponse, type Violation } from './api'
import ScoreInfoPage from './ScoreInfoPage'
import ReportDialog from './ReportDialog'

type LoadState<T> = { status: 'loading' } | { status: 'error' } | { status: 'success'; data: T }
const pendingText = '이 정보에 대한 오류 신고를 검토 중이에요.'

function ViolationList({ records }: { records: Violation[] }) {
  return <ul className="record-list">{records.map((record, index) => <li key={`${record.date}-${record.reason}-${index}`}>
    <strong>{record.reason || '위반 사유 미확인'}</strong>
    <span>처분일: {record.date || '미확인'}</span>
    <span>처분: {record.action || '미확인'}</span>
    {record.nth != null && <span>차수: {record.nth}차</span>}
    <span>출처: {record.source || '미확인'}</span>
  </li>)}</ul>
}

function KitchenSection({ state, retry, reviewPending }: { state: LoadState<Kitchen>; retry: () => void; reviewPending: boolean | null }) {
  return <section className="detail-section" aria-labelledby="kitchen-heading">
    <h2 id="kitchen-heading">샵인샵 관계 상호</h2>
    <div className="kitchen-card">
      {state.status === 'loading' && <p role="status">관계 상호를 불러오는 중···</p>}
      {state.status === 'error' && <div role="alert"><p>관계 상호를 불러오지 못했어요.</p><button className="retry" onClick={retry}>다시 시도</button></div>}
      {state.status === 'success' && (state.data.status === 'none' ? <p>샵인샵 관계의 상호가 없습니다!</p> : state.data.status === 'excluded' ? <p>{state.data.exclusionReason === 'MISSING_UNIT' ? '주소의 호수 정보가 부족해 샵인샵 관계를 확인할 수 없어요.' : state.data.message}</p> : <>
        <ul className="related-list">{state.data.stores.map((store) => <li key={store.storeId}>
          <strong>{store.name}</strong><p>{store.roadAddress || '주소 정보를 확인할 수 없습니다.'}</p>
          <h3>위반 기록</h3>
          {store.violations.length ? <ViolationList records={store.violations} /> : <p>위반 기록을 확인할 수 없습니다.</p>}
        </li>)}</ul>
        <p className="kitchen-note">관계 상호의 기록은 선택한 상호의 점수에 합산하지 않아요.</p>
      </>)}
      {reviewPending === true && <p className="review-notice">{pendingText}</p>}
    </div>
  </section>
}

export default function StoreDetail({ store, onBack, backRef }: { store: Store; onBack: () => void; backRef: RefObject<HTMLButtonElement | null> }) {
  const [detail, setDetail] = useState<LoadState<StoreDetailResponse>>({ status: 'loading' })
  const [kitchen, setKitchen] = useState<LoadState<Kitchen>>({ status: 'loading' })
  const [detailAttempt, setDetailAttempt] = useState(0)
  const [kitchenAttempt, setKitchenAttempt] = useState(0)
  const [showScore, setShowScore] = useState(false)
  const [showReport, setShowReport] = useState(false)
  const scoreButton = useRef<HTMLButtonElement>(null)
  const reportButton = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    const controller = new AbortController()
    getJson<StoreDetailResponse>(`/store/${encodeURIComponent(store.storeId)}`, controller.signal)
      .then((data) => setDetail({ status: 'success', data }))
      .catch(() => { if (!controller.signal.aborted) setDetail({ status: 'error' }) })
    return () => controller.abort()
  }, [store.storeId, detailAttempt])
  useEffect(() => {
    const controller = new AbortController()
    getJson<Kitchen>(`/store/${encodeURIComponent(store.storeId)}/kitchen`, controller.signal)
      .then((data) => setKitchen({ status: 'success', data }))
      .catch(() => { if (!controller.signal.aborted) setKitchen({ status: 'error' }) })
    return () => controller.abort()
  }, [store.storeId, kitchenAttempt])
  const data = detail.status === 'success' ? detail.data : null
  const score = data?.score
  return <div className="panel-content detail-content">
    <button ref={backRef} className="back" onClick={onBack}>‹ 검색 결과</button>
    {detail.status === 'loading' && <div className="detail-state" role="status">상세 정보를 불러오는 중···</div>}
    {detail.status === 'error' && <div className="detail-state" role="alert"><p>상세 정보를 불러오지 못했어요.</p><button className="retry" onClick={() => { setDetail({ status: 'loading' }); setDetailAttempt((count) => count + 1) }}>다시 시도</button></div>}
    {data && <>
      <div className="detail-title"><h1>{data.store.name}</h1><button ref={reportButton} className="report-open" onClick={() => setShowReport(true)}>오류 신고</button></div>
      <p className="detail-address">{data.store.roadAddress || data.store.lotAddress || '주소 정보를 확인할 수 없습니다.'}</p>
      {(data.store.lat === null || data.store.lng === null) && <p className="detail-address">좌표 정보를 확인할 수 없습니다.</p>}
      <section className="score-card" aria-label="자체 점수와 백분위">
        <div className="score-heading"><h2>자체 점수 · 백분위</h2><button ref={scoreButton} className="score-more" onClick={() => setShowScore(true)}>자세히 보기</button></div>
        {score ? <><p>점수 {score.score}점　 백분위 {score.percentile ?? '—'}</p>{score.diff != null && <p>{score.diff === 0 ? '평균과 점수가 같아요.' : <>평균 대비 {Math.abs(score.diff)}점이 더 {score.diff > 0 ? '높아서' : '낮아서'} 평균적인 가게들보다 위생이 <strong>{score.diff > 0 ? '더 안 좋아요' : '더 좋아요'}</strong>.</>}</p>}</> : <p>{scoreLabel({ ...store, score: null, scoreStatus: data.scoreStatus })}</p>}
        <p className="score-caption">점수가 <strong>높을수록</strong> 위생 수준이 <strong>좋지 않은 방향</strong>이에요.<br />과거 기록을 바탕으로 하며 현재 상태를 확정하지 않아요.</p>
      </section>
    </>}
    <KitchenSection state={kitchen} reviewPending={data?.reviewPending?.storeLink ?? null} retry={() => { setKitchen({ status: 'loading' }); setKitchenAttempt((count) => count + 1) }} />
    {data && <>
      <div className="record-grid">
        <section className="record-card record-good" aria-labelledby="good-heading"><h2 id="good-heading">좋은 기록</h2>
          {data.certificationStatus === 'HAS_RECORD' && data.goodRecords.length > 0 && <><p>공식 위생 인증·지정</p><p>위생등급, 모범음식점 등의 공식 지정 정보를 보여드려요.</p></>}
          {data.certificationStatus === 'HAS_RECORD' && data.goodRecords.length ? <ul className="record-list">{data.goodRecords.map((record, index) => <li key={`${record.kind}-${record.startDate}-${index}`}><strong>{record.kind || '인증 종류 미확인'}</strong>{record.grade && <span>등급: {record.grade}</span>}<span>지정일: {record.startDate || '미확인'}</span><span>만료일: {record.endDate || '미확인'}</span></li>)}</ul> : <p>좋은 기록을 확인할 수 없어요.</p>}
          {data.reviewPending?.certifications === true && <p className="review-notice">{pendingText}</p>}
        </section>
        <section className="record-card record-bad" aria-labelledby="bad-heading"><h2 id="bad-heading">나쁜 기록</h2>
          {data.violationStatus === 'HAS_RECORD' && data.violations.length ? <ViolationList records={data.violations} /> : <p>위반 기록을 확인할 수 없습니다.</p>}
          {data.reviewPending?.violations === true && <p className="review-notice">{pendingText}</p>}
        </section>
      </div>
      <p className="detail-notice">{data.notice}</p>
    </>}
    {showScore && createPortal(<ScoreInfoPage onClose={() => { setShowScore(false); requestAnimationFrame(() => scoreButton.current?.focus()) }} />, document.querySelector('.app-shell')!)}
    {showReport && <ReportDialog storeId={data?.store.storeId ?? store.storeId} storeName={data?.store.name ?? store.name} onClose={() => { setShowReport(false); requestAnimationFrame(() => reportButton.current?.focus()) }} onSubmitted={() => setDetailAttempt((count) => count + 1)} />}
  </div>
}
