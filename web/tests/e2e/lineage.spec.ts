import { expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

/** 深さ2「ネコ科の生きて動く生き物と人や物を呼ぶための話したり書いたりする語。」。 */
const TEXT = '猫と名前。';

test('[P1: F5] まとまりを選ぶと、原文の語からの系譜を見られる', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  await page.getByLabel('文章').fill(TEXT);
  await page.getByRole('button', { name: '変換する' }).click();
  await page.getByRole('tab', { name: /^深さ2 · / }).click();

  await page.getByRole('button', { name: '生きて動く生き物、元の語は動物' }).click();

  const detail = page.getByRole('region', { name: '選んだまとまり: 生きて動く生き物' });
  await expect(detail.getByRole('heading', { level: 2 })).toBeFocused();
  await expect(detail.getByRole('region', { name: '系譜' }).getByRole('listitem')).toHaveText([
    '猫(原文)',
    '定義文(猫)ネコ科の動物(深さ1)',
    '動物(深さ1)',
    '定義文(動物)生きて動く生き物(深さ2)',
  ]);
  await detail.getByRole('button', { name: '閉じる' }).click();
  await expect(detail).toBeHidden();
  await expect(page.getByRole('button', { name: '生きて動く生き物、元の語は動物' })).toBeFocused();
});

test('[P1: F5] キーボードだけで前の段の語を選び、Esc で閉じて元の語に戻る', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  await page.getByLabel('文章').fill(TEXT);
  await page.getByRole('button', { name: '変換する' }).click();
  const original = page.getByRole('button', { name: '猫、定義文に置き換え' });
  await expect(original).toBeVisible();

  await original.focus();
  await page.keyboard.press('Enter');

  const detail = page.getByRole('region', { name: '選んだ語: 猫' });
  await expect(detail.getByRole('heading', { level: 2 })).toBeFocused();
  await expect(detail.getByText('定義文に置き換え')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(detail).toBeHidden();
  await expect(original).toBeFocused();
});
