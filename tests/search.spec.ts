import { expect, test } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await page.route('**/api/about', (route) => route.fulfill({ json: { coverage: [{ gu: '성북구' }, { gu: '강동구' }] } }))
})

test('추천 선택 후 검색 결과와 상세 선택 및 복귀', async ({ page }) => {
  await page.route('**/api/suggest?*', (route) => route.fulfill({ json: ['빽다방 월계점'] }))
  await page.route('**/api/search?*', (route) => route.fulfill({ json: [{ storeId: '1', name: '빽다방 월계점', roadAddress: '서울 성북구', lat: null, lng: null, score: null, scoreStatus: 'DATA_NOT_READY' }] }))
  await page.goto('/')
  await page.getByLabel('상호 검색').fill('빽다방')
  await page.getByRole('button', { name: '빽다방 월계점' }).click()
  await expect(page.getByRole('heading', { name: '검색 결과' })).toBeVisible()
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

test('키보드로 결과에 바로 이동하고 선택한 항목으로 돌아가기', async ({ page }) => {
  await page.route('**/api/suggest?*', (route) => route.fulfill({ json: [] }))
  await page.route('**/api/search?*', (route) => route.fulfill({ json: [{ storeId: '1', name: '테스트 가게', roadAddress: '서울 성북구', lat: null, lng: null, score: null, scoreStatus: 'DATA_NOT_READY' }] }))
  await page.goto('/')
  await page.getByLabel('상호 검색').fill('테스트')
  await page.getByLabel('상호 검색').press('Enter')
  const skip = page.getByRole('link', { name: '검색 결과로 바로 이동' })
  await skip.focus()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Tab')
  const result = page.getByRole('button', { name: /테스트 가게/ })
  await expect(result).toBeFocused()
  await page.keyboard.press('Enter')
  const back = page.getByRole('button', { name: '‹ 검색 결과' })
  await expect(back).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(result).toBeFocused()
})
