// 流用元: oulipo-s-7@b2c3771 web/tests/e2e/transform-flow.spec.ts
import { type Page, expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

/** 深さ1「ネコ科の動物と人や物を呼ぶための言葉。」、深さ2「ネコ科の生きて動く生き物と…」。 */
const TEXT = '猫と名前。';
const CAT_CHUNK = 'ネコ科の動物、元の語は猫';

async function transform(page: Page, text = TEXT) {
  await page.getByLabel('文章').fill(text);
  await page.getByRole('button', { name: '変換する' }).click();
}

test('変換し、段を切り替え、まとまりの元の語を見て、表示中の段をコピーできる', async ({
  page,
  context,
  browserName,
}) => {
  const api = await mockApi(page);
  if (browserName === 'chromium') {
    await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  }
  await page.goto('/');
  await transform(page);

  // 深さ1と原文
  await expect(page.getByRole('region', { name: '深さ1' })).toBeVisible();
  await expect(page.getByRole('region', { name: '原文' })).toBeVisible();
  await expect(page.getByRole('button', { name: CAT_CHUNK })).toBeVisible();

  // 深さ2に切り替える(サーバーに問い合わせない)
  await page.getByRole('tab', { name: /^深さ2 · / }).click();
  await expect(page.getByRole('region', { name: '深さ2' })).toBeVisible();
  await expect(page.getByRole('region', { name: '深さ1' })).toBeVisible();
  expect(api.transformRequests).toHaveLength(1);

  // まとまりにカーソルを合わせると、元の語を出し、前の段の元の語を強調する
  const chunk = page.getByRole('button', { name: '生きて動く生き物、元の語は動物' });
  await chunk.hover();
  await expect(page.getByRole('tooltip').filter({ hasText: '元の語: 動物' })).toBeVisible();
  const original = page
    .getByRole('region', { name: '深さ1' })
    .getByRole('button', { name: '動物、定義文に置き換え' });
  await expect(original).toHaveClass(/linked/);

  // 表示中の段(深さ2)の文章をコピーする
  await page.getByRole('button', { name: 'コピー' }).click();
  await expect(page.getByText('コピーしました')).toBeVisible();
  if (browserName === 'chromium') {
    expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(
      'ネコ科の生きて動く生き物と人や物を呼ぶための話したり書いたりする語。',
    );
  }
  await expect
    .poll(() => api.events.map((e) => [e.event, e.depth]))
    .toEqual([
      ['page_view', undefined],
      ['transform', 3],
      ['stage_view', 1],
      ['stage_view', 2],
      ['copy', 2],
    ]);
  // 解析のイベントに本文や語を入れない
  expect(JSON.stringify(api.events)).not.toContain('猫');
});

test('深さを変えて変換し直しても、入力が残り、深さ1から表示する', async ({ page }) => {
  const api = await mockApi(page);
  await page.goto('/');
  await transform(page);
  await page.getByRole('tab', { name: /^深さ3 · / }).click();

  await page.getByRole('textbox', { name: '深さ', exact: true }).fill('5');
  await page.getByRole('button', { name: '変換する' }).click();

  await expect(page.getByRole('tab', { name: /^深さ5 · / })).toBeVisible();
  await expect(page.getByRole('tab', { name: /^深さ1 · / })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await expect(page.getByLabel('文章')).toHaveValue(TEXT);
  expect(api.transformRequests.at(-1)).toEqual({ text: TEXT, depth: 5 });
});

test('本文を編集して変換し直しても、表示中の段と前の段が描かれる', async ({ page }) => {
  // WebKit は content-visibility: auto の段落の中身を書き換えただけでは描き直さないことがあった
  await mockApi(page);
  await page.goto('/');
  await transform(page);
  await expect(page.getByRole('button', { name: CAT_CHUNK })).toBeVisible();

  await transform(page, '名前と猫。');

  await expect(page.getByRole('button', { name: /元の語は名前$/ })).toBeVisible();
  await expect(page.getByRole('button', { name: CAT_CHUNK })).toBeVisible();
  await expect(
    page
      .getByRole('region', { name: '原文' })
      .getByRole('button', { name: '名前、定義文に置き換え' }),
  ).toBeVisible();
});

test('打ち切りが起きたら、作らなかった深さを表示する', async ({ page }) => {
  await mockApi(page, { transform: { maxStageChars: 30 } });
  await page.goto('/');

  await transform(page);

  await expect(page.getByText('深さ2は30字を超えるため作っていません')).toBeVisible();
  await expect(page.getByRole('tab')).toHaveCount(1);
});

test('変換が1秒を超えたら処理中と表示し、二重に送らない', async ({ page }) => {
  const api = await mockApi(page, { transformDelayMs: 2_500 });
  await page.goto('/');
  await page.getByLabel('文章').fill(TEXT);
  const button = page.getByRole('button', { name: '変換する' });

  await button.click();
  // 変換中のボタンは aria-disabled のため、Playwright の待ちを外して押す(利用者の連打と同じ)
  await button.click({ force: true });

  await expect(page.getByRole('button', { name: '変換中…' })).toBeVisible();
  await page.getByRole('button', { name: '変換中…' }).click({ force: true });
  await expect(page.getByRole('button', { name: CAT_CHUNK })).toBeVisible();
  expect(api.transformRequests).toHaveLength(1);
});

test('失敗しても入力は残り、エラーを表示する', async ({ page }) => {
  await mockApi(page, { transformStatus: 500 });
  await page.goto('/');

  await transform(page);

  await expect(page.getByRole('alert')).toContainText('変換に失敗しました');
  await expect(page.getByLabel('文章')).toHaveValue(TEXT);
});

test('スマートフォン幅では、表示中の段を前の段より先に表示し、横にはみ出さない', async ({
  page,
}, testInfo) => {
  test.skip(!testInfo.project.name.startsWith('mobile-360'), 'スマートフォン幅だけ');
  await mockApi(page);
  await page.goto('/');
  await transform(page);

  // タップで選ぶと、選んだ語の面に元の語を出す(フォーカスが面に移るため、ツールチップは閉じる。S+7と同じ)
  await page.getByRole('button', { name: CAT_CHUNK }).tap();
  await expect(
    page.getByRole('region', { name: /^選んだまとまり/ }).getByText('元の語: 猫'),
  ).toBeVisible();
  await page.getByRole('tab', { name: /^深さ2 · / }).tap();
  const current = await page.getByRole('heading', { name: '深さ2' }).boundingBox();
  const previous = await page.getByRole('heading', { name: '深さ1' }).boundingBox();
  expect(current?.y).toBeLessThan(previous?.y ?? 0);
  const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(scrollWidth).toBeLessThanOrEqual(360);
});

test('ブラウザの拡大200%相当(幅を半分)でも、全操作ができ、横にはみ出さない', async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name.startsWith('mobile-360'), 'PC幅だけ');
  await page.setViewportSize({ width: 640, height: 400 });
  await mockApi(page);
  await page.goto('/');

  await transform(page);
  await page.getByRole('tab', { name: /^深さ2 · / }).click();
  await page.getByRole('button', { name: 'コピー' }).click();

  await expect(page.getByRole('region', { name: '深さ2' })).toBeVisible();
  const scrollWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(scrollWidth).toBeLessThanOrEqual(640);
});
