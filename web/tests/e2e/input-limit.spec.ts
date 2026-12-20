// 流用元: oulipo-s-7@b2c3771 web/tests/e2e/input-limit.spec.ts
import { expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

test('2,000文字を超えると変換ボタンを押せない', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  const button = page.getByRole('button', { name: '変換する' });

  await page.getByLabel('文章').fill('あ'.repeat(2_000));
  await expect(button).toBeEnabled();
  await expect(page.getByText('2,000 / 2,000')).toBeVisible();

  await page.getByLabel('文章').fill('あ'.repeat(2_001));
  await expect(button).toBeDisabled();
  await expect(
    page.getByText('文章は2,000文字以内で入力してください(現在: 2,001文字)'),
  ).toBeVisible();
});

test('空の文章と範囲外の深さでは、理由を出して変換ボタンを押せない', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');
  const button = page.getByRole('button', { name: '変換する' });

  await expect(button).toBeDisabled();
  await expect(page.getByText('文章を入力してください')).toBeVisible();

  await page.getByLabel('文章').fill('猫');
  await page.getByRole('textbox', { name: '深さ', exact: true }).fill('6');
  await expect(button).toBeDisabled();
  await expect(page.getByText('深さは1〜5の整数で指定してください')).toBeVisible();
});

test('絵文字は1文字として数える', async ({ page }) => {
  await mockApi(page);
  await page.goto('/');

  await page.getByLabel('文章').fill('猫🐈');

  await expect(page.getByText('2 / 2,000')).toBeVisible();
});
