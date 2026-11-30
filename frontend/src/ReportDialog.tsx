import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createPortal } from 'react-dom'

type Phase = 'input' | 'sending' | 'success' | 'failure'
type Kind = '' | '상호 연결' | '위반 기록' | '인증 정보'

export default function ReportDialog({ storeId, storeName, onClose, onSubmitted }: { storeId: string; storeName: string; onClose: () => void; onSubmitted: () => void }) {
  const [kind, setKind] = useState<Kind>('')
  const [content, setContent] = useState('')
  const [phase, setPhase] = useState<Phase>('input')
  const dialog = useRef<HTMLDialogElement>(null)
  const submitting = useRef(false)
  const length = Array.from(content.trim()).length
  const valid = Boolean(kind) && length >= 1 && length <= 1000
  useEffect(() => { dialog.current?.showModal() }, [])
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!valid || submitting.current) return
    submitting.current = true
    setPhase('sending')
    try {
      const response = await fetch('/api/report', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ storeId, kind, content: content.trim() }) })
      if (!response.ok) throw new Error('report failed')
      const data: { received?: boolean } = await response.json()
      if (data.received !== true) throw new Error('report not acknowledged')
      setPhase('success')
      onSubmitted()
    } catch { setPhase('failure') } finally { submitting.current = false }
  }
  return createPortal(<dialog ref={dialog} className="report-dialog" aria-labelledby="report-title" onClose={onClose} onCancel={(event) => { if (phase === 'sending') event.preventDefault() }}>
    {phase === 'success' ? <><h2 id="report-title">신고 완료</h2><p>오류 신고가 접수됐어요.</p><button autoFocus className="report-primary report-full" onClick={() => dialog.current?.close()}>확인</button></> : phase === 'failure' ? <><h2 id="report-title">신고 실패</h2><p role="alert">오류 신고를 접수하지 못했어요.<br />다시 시도해 주세요.</p><div className="report-actions"><button className="report-secondary" onClick={() => dialog.current?.close()}>닫기</button><button autoFocus className="report-primary" onClick={() => setPhase('input')}>다시 시도</button></div></> : <form onSubmit={(event) => void submit(event)}>
      <h2 id="report-title">오류 신고</h2>
      <div className="report-field"><span className="report-label">신고 대상</span><p>{storeName}</p></div>
      <div className="report-field"><label className="report-label" htmlFor="report-kind">신고 종류</label><select id="report-kind" value={kind} onChange={(event) => setKind(event.target.value as Kind)} disabled={phase === 'sending'}><option value="">신고 종류를 선택해 주세요</option><option>상호 연결</option><option>위반 기록</option><option>인증 정보</option></select></div>
      <div className="report-field"><label className="report-label" htmlFor="report-content">신고 내용</label><textarea id="report-content" placeholder="내용을 입력해 주세요" value={content} onChange={(event) => setContent(event.target.value)} disabled={phase === 'sending'} aria-describedby="report-length" /><p id="report-length" className={length > 1000 ? 'report-count report-count-error' : 'report-count'}>{length.toLocaleString()} / 1,000자</p></div>
      <div className="report-actions"><button type="button" className="report-secondary" onClick={() => dialog.current?.close()} disabled={phase === 'sending'}>취소</button><button type="submit" className="report-primary" disabled={!valid || phase === 'sending'}>{phase === 'sending' ? '접수 중···' : '신고하기'}</button></div>
    </form>}
  </dialog>, document.body)
}
