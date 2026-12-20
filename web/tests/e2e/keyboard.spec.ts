// 流用元: oulipo-s-7@b2c3771 web/tests/e2e/keyboard.spec.ts
import { type Locator, type Page, expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

async function pressUntilFocused(page: Page, key: string, target: Locator, limit = 15) {
  for (
    let i = 0;
    i < limit && !(await target.evaluate((el) => el === document.activeElement));
    i += 1
  ) {
    await page.keyboard.press(key);
  }
  await expect(target).toBeFocused();
}

test('キーボードだけで、変換・段の切り替え・まとまりの選択ができる', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');

  // 入力欄までTabで進んで入力し、変換ボタンまで進んで押す
  await pressUntilFocused(page, 'Tab', page.getByLabel('文章'));
  await page.keyboard.type('猫と名前。');
  await pressUntilFocused(page, 'Tab', page.getByRole('button', { name: '変換する' }));
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'ネコ科の動物、元の語は猫' })).toBeVisible();

  // 段のタブは Tab で1回で入り、矢印キーで移る
  const firstTab = page.getByRole('tab', { name: /^深さ1 · / });
  await pressUntilFocused(page, 'Tab', firstTab);
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('tab', { name: /^深さ2 · / })).toBeFocused();
  await expect(page.getByRole('region', { name: '深さ2' })).toBeVisible();
  await page.keyboard.press('End');
  await expect(page.getByRole('tab', { name: /^深さ3 · / })).toBeFocused();
  await page.keyboard.press('Home');
  await expect(firstTab).toBeFocused();

  // ページの先頭のスキップリンクまで戻り、結果へ移る。コピー、表示中の段の最初のまとまりの順
  const skipLink = page.getByRole('link', { name: '結果へ移動' });
  await pressUntilFocused(page, 'Shift+Tab', skipLink);
  await page.keyboard.press('Enter');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'コピー' })).toBeFocused();
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'ネコ科の動物、元の語は猫' })).toBeFocused();
  // まとまりの説明はフォーカスでも出る。矢印キーで次のまとまりへ
  await expect(page.getByRole('tooltip').filter({ hasText: '元の語: 猫' })).toBeVisible();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('button', { name: /元の語は名前$/ })).toBeFocused();
  // 次の Tab で前の段(原文)のパネルの最初の語へ
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: '猫、定義文に置き換え' })).toBeFocused();
});
