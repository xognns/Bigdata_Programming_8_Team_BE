export type ScoreStatus = 'AVAILABLE' | 'DATA_NOT_READY' | 'NO_SCORABLE_RECORD' | 'INSUFFICIENT_COVERAGE'
export interface Store { storeId: string; name: string; roadAddress: string | null; lat: number | null; lng: number | null; score: number | null; scoreStatus: ScoreStatus }
export interface Coverage { gu: string }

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
