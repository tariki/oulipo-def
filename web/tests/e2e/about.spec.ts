// 流用元: oulipo-s-7@b2c3771 web/tests/e2e/transform-flow.spec.ts(このアプリについての部分)
import { expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

test('目次から節へ移り、ページの題名が付く', async ({ page }) => {
  await mockApi(page);
  await page.goto('/about');
  await expect(page).toHaveTitle('このアプリについて - 定義文学メーカー');

  await page
    .getByRole('navigation', { name: '目次' })
    .getByRole('link', { name: 'プライバシーポリシー' })
    .click();

  await expect(page).toHaveURL(/#privacy$/);
  await expect(
    page.getByRole('heading', { level: 2, name: 'プライバシーポリシー' }),
  ).toBeInViewport();
});

test('節を指して開くと、その節へ移る(ページは開いたときに読み込む)', async ({ page }) => {
  await mockApi(page);
  await page.goto('/about#privacy');

  await expect(
    page.getByRole('heading', { level: 2, name: 'プライバシーポリシー' }),
  ).toBeInViewport();
});

test('ライセンスの全文を開ける', async ({ page }) => {
  await mockApi(page);
  await page.goto('/about#credits');

  await page.getByText('日本語WordNet 1.1', { exact: true }).click();

  await expect(page.getByText(/Japanese WordNet/).first()).toBeVisible();
});

test('変換画面とこのアプリについてを、メニューで行き来できる', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  await expect(page).toHaveTitle('定義文学メーカー');

  await page
    .getByRole('navigation', { name: 'ページ' })
    .getByRole('link', { name: 'このアプリについて' })
    .click();
  await expect(page.getByRole('heading', { level: 1, name: 'このアプリについて' })).toBeVisible();
  await page
    .getByRole('navigation', { name: 'ページ' })
    .getByRole('link', { name: '変換する' })
    .click();

  await expect(page.getByRole('heading', { level: 1, name: '定義文学メーカー' })).toBeVisible();
});

test('スマートフォン幅では、このアプリについても横にはみ出さない', async ({ page }, testInfo) => {
  test.skip(!testInfo.project.name.startsWith('mobile-360'), 'スマートフォン幅だけ');
  await mockApi(page);
  await page.goto('/about');
  await expect(page.getByRole('heading', { level: 1, name: 'このアプリについて' })).toBeVisible();

  const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(scrollWidth).toBeLessThanOrEqual(360);
  // 帯の文字(Littérature définitionnelle)も、幅に収まる
  const wordmark = await page.getByRole('img', { name: '定義文学メーカー' }).boundingBox();
  expect((wordmark?.x ?? 0) + (wordmark?.width ?? 0)).toBeLessThanOrEqual(360);
});
