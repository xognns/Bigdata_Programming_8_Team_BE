import { expect, test } from '@playwright/test'

const store = { storeId: '1', name: '테스트 가게', roadAddress: '서울', lotAddress: null, lat: null, lng: null, score: null, scoreStatus: 'DATA_NOT_READY' }
const detail = { store, score: null, scoreStatus: 'DATA_NOT_READY', violationStatus: 'UNVERIFIED', certificationStatus: 'UNVERIFIED', reviewPending: { storeLink: null, violations: null, certifications: null }, violations: [], goodRecords: [], notice: '참고 안내' }
test.beforeEach(async ({ page }) => {
  await page.route('**/api/about', (route) => route.fulfill({ json: { coverage: [{ gu: '성북구' }] } }))
  await page.route('**/api/search?*', (route) => route.fulfill({ json: [store] }))
  await page.route('**/api/store/1', (route) => route.fulfill({ json: detail }))
  await page.route('**/api/store/1/kitchen', (route) => route.fulfill({ json: { status: 'none', exclusionReason: null, message: '', stores: [] } }))
  await page.goto('/', { waitUntil: 'domcontentloaded' })
  await page.getByLabel('상호 검색').fill('테스트')
  await page.getByRole('button', { name: '검색', exact: true }).click()
  await page.getByRole('button', { name: /테스트 가게/ }).click()
  await page.getByRole('button', { name: '오류 신고' }).click()
})
test('신고 종류와 내용 검증, 공백 제거 후 접수', async ({ page }) => {
  let payload: unknown
  await page.route('**/api/report', async (route) => { payload = route.request().postDataJSON(); await route.fulfill({ json: { received: true } }) })
  const submit = page.getByRole('button', { name: '신고하기' })
  await expect(submit).toBeDisabled()
  await page.getByLabel('신고 종류').selectOption({ label: '위반 기록' })
  await page.getByLabel('신고 내용').fill('   ')
  await expect(submit).toBeDisabled()
  await page.getByLabel('신고 내용').fill('가'.repeat(1001))
  await expect(submit).toBeDisabled()
  await page.getByLabel('신고 내용').fill('  처분일 확인  ')
  await submit.click()
  await expect(page.getByText('오류 신고가 접수됐어요.')).toBeVisible()
  expect(payload).toEqual({ storeId: '1', kind: '위반 기록', content: '처분일 확인' })
  await page.getByRole('button', { name: '확인' }).click()
  await expect(page.getByRole('heading', { name: '테스트 가게' })).toBeVisible()
  await expect(page.getByRole('button', { name: '오류 신고' })).toBeFocused()
})
test('실패 시 입력을 보존하고 다시 시도', async ({ page }) => {
  let fail = true
  await page.route('**/api/report', (route) => fail ? route.fulfill({ status: 500 }) : route.fulfill({ json: { received: true } }))
  await page.getByLabel('신고 종류').selectOption({ label: '인증 정보' })
  await page.getByLabel('신고 내용').fill('인증 정보를 확인해 주세요')
  await page.getByRole('button', { name: '신고하기' }).click()
  await expect(page.getByText('오류 신고를 접수하지 못했어요.')).toBeVisible()
  fail = false
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByLabel('신고 내용')).toHaveValue('인증 정보를 확인해 주세요')
  await page.getByRole('button', { name: '신고하기' }).click()
  await expect(page.getByText('오류 신고가 접수됐어요.')).toBeVisible()
})
test('신고 취소 시 기존 상세 화면으로 복귀', async ({ page }) => {
  await page.getByRole('button', { name: '취소' }).click()
  await expect(page.getByRole('heading', { name: '테스트 가게' })).toBeVisible()
  await expect(page.getByRole('button', { name: '오류 신고' })).toBeFocused()
})
