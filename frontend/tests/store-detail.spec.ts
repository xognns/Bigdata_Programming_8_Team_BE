import { expect, test } from '@playwright/test'

const store = { storeId: '1', name: '선택 상호', roadAddress: '서울 성북구', lat: null, lng: null, score: 8.44, scoreStatus: 'AVAILABLE' }
const detail = { store: { ...store, lotAddress: null }, score: { score: 8.44, percentile: 85.6, average: 6.15, diff: 2.29 }, scoreStatus: 'AVAILABLE', violationStatus: 'HAS_RECORD', certificationStatus: 'HAS_RECORD', reviewPending: { storeLink: null, violations: true, certifications: false }, violations: [{ date: '2025-03-02', action: '과태료', reason: '건강진단 미실시', source: '정보공개청구', nth: 2 }], goodRecords: [{ kind: '위생등급', grade: '매우우수', startDate: '2025-03-10', endDate: '2027-03-09' }], notice: '과거 기록은 현재 상태를 확정하지 않습니다.' }

async function openStore(page: import('@playwright/test').Page) {
  await page.route('**/api/about', (route) => route.fulfill({ json: { coverage: [{ gu: '성북구' }] } }))
  await page.route('**/api/search?*', (route) => route.fulfill({ json: [store] }))
  await page.goto('/')
  await page.getByLabel('상호 검색').fill('선택')
  await page.getByRole('button', { name: '검색', exact: true }).click()
  await page.getByRole('button', { name: /선택 상호/ }).click()
}

test('상세 기록과 관계 상호의 기록을 구분해서 표시', async ({ page }) => {
  await page.route('**/api/store/1', (route) => route.fulfill({ json: detail }))
  await page.route('**/api/store/1/kitchen', (route) => route.fulfill({ json: { status: 'shared', exclusionReason: null, message: '', stores: [{ storeId: '2', name: '관계 상호', roadAddress: '같은 주소', violations: [{ date: '2024-01-01', action: '시정명령', reason: '해충', source: '공개 자료' }] }] } }))
  await openStore(page)
  await expect(page.getByText('평균 대비 2.29점이 더 높아서 평균적인 가게들보다 위생이 더 안 좋아요.')).toBeVisible()
  await expect(page.getByText('평균 점수', { exact: false })).toHaveCount(0)
  await expect(page.getByText('매우우수')).toBeVisible()
  await expect(page.getByText('건강진단 미실시')).toBeVisible()
  await expect(page.getByText('차수: 2차')).toBeVisible()
  await expect(page.getByText('관계 상호', { exact: true })).toBeVisible()
  await expect(page.getByText('해충', { exact: true })).toBeVisible()
  await expect(page.getByText('관계 상호의 기록은 선택한 상호의 점수에 합산하지 않아요.')).toBeVisible()
  await expect(page.getByText('이 정보에 대한 오류 신고를 검토 중이에요.')).toHaveCount(1)
  await expect(page.getByText('좌표 정보를 확인할 수 없습니다.')).toBeVisible()
  await page.getByRole('button', { name: '‹ 검색 결과' }).click()
  await expect(page.getByRole('heading', { name: '검색 결과' })).toBeVisible()
})

for (const [diff, expected] of [
  [-2.29, '평균 대비 2.29점이 더 낮아서 평균적인 가게들보다 위생이 더 좋아요.'],
  [0, '평균과 점수가 같아요.'],
  [null, null],
] as const) {
  test(`평균 대비 차이 ${diff ?? '없음'} 표시`, async ({ page }) => {
    await page.route('**/api/store/1', (route) => route.fulfill({ json: { ...detail, score: { ...detail.score, diff } } }))
    await page.route('**/api/store/1/kitchen', (route) => route.fulfill({ json: { status: 'none', exclusionReason: null, message: '', stores: [] } }))
    await openStore(page)
    if (expected) await expect(page.getByText(expected)).toBeVisible()
    else await expect(page.getByText('평균 대비', { exact: false })).toHaveCount(0)
  })
}

test('정보 미확인, 관계 판정 제외와 개별 실패 후 재시도', async ({ page }) => {
  let fail = true
  await page.route('**/api/store/1', (route) => route.fulfill({ json: { ...detail, score: null, scoreStatus: 'INSUFFICIENT_COVERAGE', violationStatus: 'UNVERIFIED', certificationStatus: 'UNVERIFIED', reviewPending: { storeLink: null, violations: null, certifications: null }, violations: [], goodRecords: [] } }))
  await page.route('**/api/store/1/kitchen', (route) => fail ? route.fulfill({ status: 503 }) : route.fulfill({ json: { status: 'excluded', exclusionReason: 'MISSING_UNIT', message: '', stores: [] } }))
  await openStore(page)
  await expect(page.getByText('확보한 자료의 범위가 충분하지 않아 판단할 수 없어요.')).toBeVisible()
  await expect(page.getByText('위반 기록을 확인할 수 없습니다.')).toBeVisible()
  await expect(page.getByText('좋은 기록을 확인할 수 없어요.')).toBeVisible()
  await expect(page.getByText('공식 위생 인증·지정')).toHaveCount(0)
  await expect(page.getByText('위생등급, 모범음식점 등의 공식 지정 정보를 보여드려요.')).toHaveCount(0)
  await expect(page.getByText('이 정보에 대한 오류 신고를 검토 중이에요.')).toHaveCount(0)
  await expect(page.getByText('관계 상호를 불러오지 못했어요.')).toBeVisible()
  fail = false
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByText('주소의 호수 정보가 부족해 샵인샵 관계를 확인할 수 없어요.')).toBeVisible()
})

test('상세 실패 시 관계 결과를 유지하고 상세만 재시도', async ({ page }) => {
  let fail = true
  await page.route('**/api/store/1', (route) => fail ? route.fulfill({ status: 503 }) : route.fulfill({ json: detail }))
  await page.route('**/api/store/1/kitchen', (route) => route.fulfill({ json: { status: 'none', exclusionReason: null, message: '', stores: [] } }))
  await openStore(page)
  await expect(page.getByText('상세 정보를 불러오지 못했어요.')).toBeVisible()
  await expect(page.getByText('샵인샵 관계의 상호가 없습니다!')).toBeVisible()
  fail = false
  await page.getByRole('button', { name: '다시 시도' }).click()
  await expect(page.getByRole('heading', { name: '선택 상호' })).toBeVisible()
})
