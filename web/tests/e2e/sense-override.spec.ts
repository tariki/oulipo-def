import { expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

const TEXT = '猫と名前。';

test('[P1: F7] 語義を選び直すと、見出し語単位で次の段から変わり、深さを変えても保つ', async ({
  page,
}) => {
  const api = await mockApi(page);
  await page.goto('/');
  await page.getByLabel('文章').fill(TEXT);
  await page.getByRole('button', { name: '変換する' }).click();

  await page.getByRole('button', { name: '猫、定義文に置き換え' }).click();
  const detail = page.getByRole('region', { name: '選んだ語: 猫' });
  const group = detail.getByRole('group', { name: '語義を選び直す' });
  await expect(group.getByRole('radio', { name: /^猫\s*ネコ科の動物/ })).toBeChecked();
  // 自動では選ばれない語義も選べ、そのことが分かる
  const second = group.getByRole('radio', { name: /^猫\s*三味線を弾く芸者/ });
  await expect(group).toContainText('自動では選ばれない語義(選べば使えます)');
  await second.check();

  // 原文は同じまま、深さ1の猫が選んだ語義の定義文になる
  await expect(page.getByRole('region', { name: '深さ1' })).toContainText('三味線を弾く芸者と');
  await expect(page.getByRole('region', { name: '原文' })).toContainText('猫と');
  await expect(second).toBeChecked();
  expect(api.transformRequests.at(-1)).toEqual({
    text: TEXT,
    depth: 3,
    senseOverrides: [{ lemma: '猫', pos: 'n', synsetId: '10000002-n' }],
  });

  // 深さを変えて変換し直しても、選び直した語義を保つ
  await page.getByRole('textbox', { name: '深さ', exact: true }).fill('2');
  await page.getByRole('button', { name: '変換する' }).click();
  await expect(page.getByRole('tab', { name: /^深さ2 · / })).toBeVisible();
  await expect(page.getByRole('tab', { name: /^深さ3 · / })).toHaveCount(0);
  await expect(page.getByRole('region', { name: '深さ1' })).toContainText('三味線を弾く芸者と');
  expect(api.transformRequests.at(-1)?.senseOverrides).toEqual([
    { lemma: '猫', pos: 'n', synsetId: '10000002-n' },
  ]);
});
