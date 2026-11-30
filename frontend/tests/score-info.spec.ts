import { expect, test } from '@playwright/test'

const store = { storeId: '1', name: '테스트 가게', roadAddress: '서울', lotAddress: null, lat: null, lng: null, score: null, scoreStatus: 'DATA_NOT_READY' }
const detail = { store, score: null, scoreStatus: 'DATA_NOT_READY', violationStatus: 'UNVERIFIED', certificationStatus: 'UNVERIFIED', reviewPending: { storeLink: null, violations: null, certifications: null }, violations: [], goodRecords: [], notice: '참고 안내' }
const about = { coverage: [{ gu: '성북구', coverage: '영업정지 이상만', note: '범위 설명', startDate: '2024-01-01', endDate: null }], sources: [{ data: '위반 기록', provider: '구청', method: '정보공개청구' }], collectedAt: '2026-11', notices: ['자료 안내'] }
const info = { criteria: [{ title: '반복 위반', description: '같은 위반은 2배' }], weightFormula: '가중치 공식', weights: [{ reason: '해충', question: 'A11', surveyMean: 4.5, weight: 10 }], excluded: ['위생교육'], survey: { respondents: 80, period: '기간', scale: '1~5점' }, sample: { openStores: 100, recordsUsed: 5, scoredStores: 2, comparedStores: 2 }, stats: null }
async function openDetail(page: import('@playwright/test').Page) {
  await page.route('**/api/about', (route) => route.fulfill({ json: about }))
  await page.route('**/api/search?*', (route) => route.fulfill({ json: [store] }))
  await page.route('**/api/store/1', (route) => route.fulfill({ json: detail }))
  await page.route('**/api/store/1/kitchen', (route) => route.fulfill({ json: { status: 'none', exclusionReason: null, message: '', stores: [] } }))
  await page.goto('/')
  await page.getByLabel('상호 검색').fill('테스트')
  await page.getByRole('button', { name: '검색', exact: true }).click()
  await page.getByRole('button', { name: /테스트 가게/ }).click()
  await page.getByRole('button', { name: '자세히 보기' }).click()
}
test('점수 안내와 자료 범위를 확인한 뒤 기존 상세로 돌아가기', async ({ page }) => {
  await page.route('**/api/score-info', (route) => route.fulfill({ json: info }))
  await openDetail(page)
  await expect(page.getByText('비교 통계를 확인할 수 없습니다.')).toBeVisible()
  await expect(page.getByText('같은 위반은 2배')).toBeVisible()
  await expect(page.getByText('10.00점')).toBeVisible()
  await page.getByRole('button', { name: '자료 범위·출처 보기 ›' }).click()
  await expect(page.getByText('확보 기간　2024-01-01 ~ —')).toBeVisible()
  await expect(page.getByText('위반 기록 · 구청 · 정보공개청구')).toBeVisible()
  await page.getByRole('button', { name: '점수 자세히 보기로 돌아가기' }).click()
  await expect(page.getByRole('heading', { name: '점수 자세히 보기' })).toBeVisible()
  await page.getByRole('button', { name: '상호 상세로 돌아가기' }).click()
  await expect(page.getByRole('heading', { name: '테스트 가게' })).toBeVisible()
  await expect(page.getByRole('button', { name: '자세히 보기' })).toBeFocused()
})
test('점수 안내 오류 후 재시도', async ({ page }) => {
  let fail = true
  await page.route('**/api/score-info', (route) => fail ? route.fulfill({ status: 500 }) : route.fulfill({ json: info }))
  await openDetail(page)
  await expect(page.getByText('점수 정보를 불러오지 못했어요.')).toBeVisible()
  fail = false
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByText('가중치 공식')).toBeVisible()
})
