import { expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

const TEXT = '猫と名前。';

test('[P1: F6] 見出し語を置き換えない指定にすると、すべての段で残り、指定を外せる', async ({
  page,
}) => {
  const api = await mockApi(page);
  await page.goto('/');
  await page.getByLabel('文章').fill(TEXT);
  await page.getByRole('button', { name: '変換する' }).click();
  await page.getByRole('tab', { name: /^深さ2 · / }).click();

  // 深さ2の「生きて動く生き物」(元の語は深さ1の「動物」)から、動物を置き換えない
  await page.getByRole('button', { name: '生きて動く生き物、元の語は動物' }).click();
  await page.getByRole('button', { name: 'この見出し語は置き換えない' }).click();

  // 表示していた深さ2のまま、動物は置き換えずに残る
  await expect(page.getByRole('tab', { name: /^深さ2 · / })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(page.getByRole('button', { name: '動物、置き換えない指定' })).toBeVisible();
  const current = page.getByRole('region', { name: '深さ2' });
  await expect(current).toContainText('ネコ科の動物と');
  expect(api.transformRequests.at(-1)).toEqual({
    text: TEXT,
    depth: 3,
    excludedLemmas: [{ lemma: '動物', pos: 'n' }],
  });

  // 深さを変えて変換し直しても、指定は残る
  await page.getByRole('textbox', { name: '深さ', exact: true }).fill('4');
  await page.getByRole('button', { name: '変換する' }).click();
  await expect(page.getByRole('tab', { name: /^深さ4 · / })).toBeVisible();
  expect(api.transformRequests.at(-1)?.excludedLemmas).toEqual([{ lemma: '動物', pos: 'n' }]);

  // 指定を外す
  await page.getByRole('tab', { name: /^深さ2 · / }).click();
  await page.getByRole('button', { name: '動物、置き換えない指定' }).click();
  await page.getByRole('button', { name: '置き換える(指定を外す)' }).click();
  await expect(page.getByRole('button', { name: '生きて動く生き物、元の語は動物' })).toBeVisible();
  expect(api.transformRequests.at(-1)).toEqual({ text: TEXT, depth: 4 });
});
