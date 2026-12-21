// 流用元: oulipo-s-7@b2c3771 web/tests/e2e/accessibility.spec.ts
import { AxeBuilder } from '@axe-core/playwright';
import { type Page, expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

async function expectNoViolations(page: Page) {
  const results = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
    .analyze();
  expect(results.violations).toEqual([]);
}

test('入力待ち', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  await expect(page.getByRole('button', { name: '変換する' })).toBeVisible();

  await expectNoViolations(page);
});

test('結果表示(深さ2、まとまりの強調)', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  await page.getByLabel('文章').fill('猫と名前と早さと物。');
  await page.getByRole('button', { name: '変換する' }).click();
  await page.getByRole('tab', { name: /^深さ2 · / }).click();
  await page.getByRole('button', { name: '生きて動く生き物、元の語は動物' }).hover();

  await expectNoViolations(page);
});

test('置き換えられる語が無いときの表示', async ({ page }) => {
  await mockApi(page, { transform: { maxStageChars: 30 } });
  await page.goto('/');
  await page.getByLabel('文章').fill('ネコ科と語。');
  await page.getByRole('button', { name: '変換する' }).click();
  await expect(page.getByText('置き換えられる語がありませんでした')).toBeVisible();

  await expectNoViolations(page);
});

test('[P1: F5] 選んだ語の面(系譜)', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  await page.getByLabel('文章').fill('猫と名前。');
  await page.getByRole('button', { name: '変換する' }).click();
  await page.getByRole('tab', { name: /^深さ2 · / }).click();
  await page.getByRole('button', { name: '生きて動く生き物、元の語は動物' }).click();
  await expect(page.getByRole('region', { name: '系譜' })).toBeVisible();

  await expectNoViolations(page);
});

test('[P1: F6] 置き換えない指定をした語の面', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  await page.getByLabel('文章').fill('猫と名前。');
  await page.getByRole('button', { name: '変換する' }).click();
  await page.getByRole('button', { name: '猫、定義文に置き換え' }).click();
  await page.getByRole('button', { name: 'この見出し語は置き換えない' }).click();
  await expect(page.getByRole('button', { name: '置き換える(指定を外す)' })).toBeVisible();

  await expectNoViolations(page);
});

test('[P1: F7] 語義の一覧を開いた面', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  await page.getByLabel('文章').fill('猫と名前。');
  await page.getByRole('button', { name: '変換する' }).click();
  await page.getByRole('button', { name: '猫、定義文に置き換え' }).click();
  await expect(page.getByRole('group', { name: '語義を選び直す' })).toBeVisible();

  await expectNoViolations(page);
});

test('エラー', async ({ page }) => {
  await mockApi(page, { transformStatus: 500 });
  await page.goto('/');
  await page.getByLabel('文章').fill('猫');
  await page.getByRole('button', { name: '変換する' }).click();
  await expect(page.getByRole('alert')).toBeVisible();

  await expectNoViolations(page);
});

test('このアプリについて', async ({ page }) => {
  await mockApi(page);
  await page.goto('/about');
  await expect(page.getByRole('heading', { level: 1, name: 'このアプリについて' })).toBeVisible();
  // ライセンス全文(スクロールする領域)を開いた状態も確かめる
  await page.getByText('日本語WordNet 1.1', { exact: true }).click();

  await expectNoViolations(page);
});
