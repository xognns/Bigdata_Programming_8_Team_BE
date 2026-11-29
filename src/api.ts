export type ScoreStatus = 'AVAILABLE' | 'DATA_NOT_READY' | 'NO_SCORABLE_RECORD' | 'INSUFFICIENT_COVERAGE'
export interface Store { storeId: string; name: string; roadAddress: string | null; lat: number | null; lng: number | null; score: number | null; scoreStatus: ScoreStatus }
export interface Coverage { gu: string }
export interface Violation { date: string | null; action: string | null; reason: string | null; source: string | null; nth?: number | null }
export interface GoodRecord { kind: string | null; grade: string | null; startDate: string | null; endDate: string | null }
export interface StoreDetail {
  store: { storeId: string; name: string; roadAddress: string | null; lotAddress: string | null; lat: number | null; lng: number | null }
  score: { score: number; percentile: number | null; average: number | null; diff: number | null } | null
  scoreStatus: ScoreStatus
  violationStatus: 'HAS_RECORD' | 'UNVERIFIED'
  certificationStatus: 'HAS_RECORD' | 'UNVERIFIED'
  reviewPending: { storeLink: boolean | null; violations: boolean | null; certifications: boolean | null }
  violations: Violation[]
  goodRecords: GoodRecord[]
  notice: string
}
export interface Kitchen {
  status: 'shared' | 'none' | 'excluded'
  exclusionReason: 'MISSING_UNIT' | 'NOT_OPERATING' | null
  message: string
  stores: { storeId: string; name: string; roadAddress: string | null; violations: Violation[] }[]
}

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api${path}`, { signal })
  if (!response.ok) throw new Error(`HTTP ${response.status}`)
  return response.json() as Promise<T>
}
export function scoreLabel(store: Store): string {
  if (store.scoreStatus === 'AVAILABLE' && store.score !== null) return `점수 ${store.score}점`
  if (store.scoreStatus === 'NO_SCORABLE_RECORD') return '점수 대상 기록 없음'
  if (store.scoreStatus === 'INSUFFICIENT_COVERAGE') return '판단 불가'
  return '점수 정보를 준비 중입니다.'
}
