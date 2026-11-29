import { expect, test } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await page.route('**/api/about', (route) => route.fulfill({ json: { coverage: [{ gu: '성북구' }, { gu: '강동구' }] } }))
  await page.route('**/api/store/1', (route) => route.fulfill({ json: { store: { storeId: '1', name: '빽다방 월계점', roadAddress: '서울 성북구', lotAddress: null, lat: null, lng: null }, score: null, scoreStatus: 'DATA_NOT_READY', violationStatus: 'UNVERIFIED', certificationStatus: 'UNVERIFIED', reviewPending: { storeLink: null, violations: null, certifications: null }, violations: [], goodRecords: [], notice: '과거 기록 안내' } }))
  await page.route('**/api/store/1/kitchen', (route) => route.fulfill({ json: { status: 'none', exclusionReason: null, message: '', stores: [] } }))
})

test('추천 선택 후 검색 결과와 상세 선택 및 복귀', async ({ page }) => {
  await page.route('**/api/suggest?*', (route) => route.fulfill({ json: ['빽다방 월계점'] }))
  await page.route('**/api/search?*', (route) => route.fulfill({ json: [{ storeId: '1', name: '빽다방 월계점', roadAddress: '서울 성북구', lat: null, lng: null, score: null, scoreStatus: 'INSUFFICIENT_COVERAGE' }] }))
  await page.goto('/')
  await page.getByLabel('상호 검색').fill('빽다방')
  await page.getByRole('button', { name: '빽다방 월계점' }).click()
  await expect(page.getByRole('heading', { name: '검색 결과' })).toBeVisible()
  await expect(page.getByText('확보한 자료의 범위가 충분하지 않아 판단할 수 없어요.')).toHaveCount(0)
  await page.getByRole('button', { name: /빽다방 월계점/ }).click()
  await expect(page.getByText('좌표 정보를 확인할 수 없습니다.')).toBeVisible()
  await page.getByRole('button', { name: '‹ 검색 결과' }).click()
  await expect(page.getByRole('heading', { name: '검색 결과' })).toBeVisible()
})

test('검색 빈 결과 및 실패 후 재시도', async ({ page }) => {
  let count = 0
  await page.route('**/api/suggest?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/search?*', (route) => { count++; return count === 1 ? route.fulfill({ status: 500 }) : route.fulfill({ json: [] }) })
  await page.goto('/')
  await page.getByLabel('상호 검색').fill('없는가게')
  await page.getByRole('button', { name: '검색', exact: true }).click()
  await expect(page.getByText('검색 결과를 불러오지 못했어요.')).toBeVisible()
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByText('해당 상호가 없습니다.')).toBeVisible()
})

test('검색 결과에서 산출된 점수만 표시', async ({ page }) => {
  const states = [
    { storeId: '1', name: '점수 있음', score: 8.44, scoreStatus: 'AVAILABLE' },
    { storeId: '2', name: '점수 계산 전', score: null, scoreStatus: 'DATA_NOT_READY' },
    { storeId: '3', name: '대상 기록 없음', score: null, scoreStatus: 'NO_SCORABLE_RECORD' },
    { storeId: '4', name: '자료 부족', score: null, scoreStatus: 'INSUFFICIENT_COVERAGE' },
  ]
  await page.route('**/api/suggest?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/search?*', (route) => route.fulfill({ json: states.map((store) => ({ ...store, roadAddress: '서울 성북구', lat: null, lng: null })) }))
  await page.goto('/')
  await page.getByLabel('상호 검색').fill('가게')
  await page.getByRole('button', { name: '검색', exact: true }).click()
  await expect(page.getByRole('button', { name: /점수 있음/ })).toContainText('점수 8.44점')
  await expect(page.getByText('점수 정보를 준비 중입니다.')).toHaveCount(0)
  await expect(page.getByText('점수 대상 기록 없음')).toHaveCount(0)
  await expect(page.getByText('확보한 자료의 범위가 충분하지 않아 판단할 수 없어요.')).toHaveCount(0)
})

test('키보드로 선택한 항목에서 상세를 열고 돌아가기', async ({ page }) => {
  await page.route('**/api/suggest?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/search?*', (route) => route.fulfill({ json: [{ storeId: '1', name: '테스트 가게', roadAddress: '서울 성북구', lat: null, lng: null, score: null, scoreStatus: 'DATA_NOT_READY' }] }))
  await page.goto('/')
  await page.getByLabel('상호 검색').fill('테스트')
  await page.getByLabel('상호 검색').press('Enter')
  const result = page.getByRole('button', { name: /테스트 가게/ })
  await result.focus()
  await expect(result).toBeFocused()
  await page.keyboard.press('Enter')
  const back = page.getByRole('button', { name: '‹ 검색 결과' })
  await expect(back).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(result).toBeFocused()
})
