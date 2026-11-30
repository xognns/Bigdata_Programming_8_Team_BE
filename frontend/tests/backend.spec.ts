import { expect, test } from '@playwright/test'

test('공유 DB의 실제 검색 API를 화면에 표시', async ({ page }) => {
  test.skip(!process.env.RUN_BACKEND_E2E, '로컬 백엔드와 공유 DB가 필요합니다.')
  await page.goto('/')
  await expect(page.getByLabel('자치구 선택')).toHaveValue('성북구')
  await page.getByLabel('상호 검색').fill('빽다방')
  await page.getByRole('button', { name: '검색', exact: true }).click()
  await expect(page.getByRole('heading', { name: '검색 결과' })).toBeVisible()
  await expect(page.locator('.results li').first()).toBeVisible()
  await page.getByLabel('상호 검색').fill('없는가게불가능검색어123456789')
  await page.getByRole('button', { name: '검색', exact: true }).click()
  await expect(page.getByText('해당 상호가 없습니다.')).toBeVisible()
})
