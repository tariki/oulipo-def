// 流用元: oulipo-s-7@b2c3771 web/tests/e2e/performance.spec.ts
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { gzipSync } from 'node:zlib';

import { type Page, expect, test } from '@playwright/test';

import { mockApi } from './fixtures/api';

/**
 * 画面の性能テスト(docs/architecture.md「レスポンスタイム」)。PC幅の Chromium だけで、ほかの
 * テストと並べずに1つずつ測る(npm run e2e:performance)。
 *
 * - 変換: 入力2,000文字・深さ5で、「変換する」を押してから深さ1の最後のまとまりが DOM に出るまで
 *   3秒以内(20回の95パーセンタイル。最初の3回は空回し)
 * - 段の切り替え: 100,000文字近くの段のタブを押してから、最初の画面分を描画するまで0.5秒以内
 * - スクロール: 100,000文字近くの段を、マウスのホイールで末尾までスクロールしたときの Long Task
 *   (目標は50ミリ秒を超えるものが無いこと。テストでは250ミリ秒を超えたら失敗。テストの中の説明)
 *
 * サーバーの処理はモックで返す(サーバーの時間は server/tests/performance/ で測る)。通信は
 * 下り10Mbps・往復遅延50msとみなし、gzip で縮めた応答の大きさから待ち時間を足す(page.route で
 * 返した応答には、ブラウザの回線の制限が効かないため)。応答は、標準の文章の漢字の続きを語とみなし、
 * 各段で決まった定義文に置き換えて作る(本物の辞書の段の伸び方に近づける。2,000文字で深さ1が約
 * 5,500〜7,500文字)。スマートフォン相当(CPU 4倍減速)は、公開の作業で本番相当の環境で測る
 */

// 記録(trace)は DOM の写しを取るため、時間を大きく伸ばす。性能のテストでは取らない
test.use({ trace: 'off' });

const TEXTS_DIR = join(import.meta.dirname, '../../../data/standard-texts');
const RUNS = 20;
/**
 * 上限に掛ける倍率(環境変数 E2E_PERF_LIMIT_FACTOR。既定1)。CIは速さのばらつきが大きいため2にし、
 * 性能の大きな劣化を見つけるための値にする(S+7と同じ考え方)。
 */
const LIMIT_FACTOR = Number(process.env.E2E_PERF_LIMIT_FACTOR ?? '1');
if (!(LIMIT_FACTOR >= 1)) {
  throw new Error(
    `E2E_PERF_LIMIT_FACTOR は1以上の数にしてください: ${String(process.env.E2E_PERF_LIMIT_FACTOR)}`,
  );
}
const WARMUP_RUNS = 3;
const DOWNLOAD_BYTES_PER_SECOND = (10 * 1_000_000) / 8;
const ROUND_TRIP_MS = 50;
const INPUT_CHARS = 2_000;
const MAX_STAGE_CHARS = 100_000;
/** スクロールで失敗にする処理の長さ(下の「スクロール」のテストの説明)。 */
const SCROLL_FAILURE_MS = 250;

/** 標準の文章の本文(冒頭の '#' の行と、その直後の空行を除く)。 */
function readStandardTexts(): string {
  return readdirSync(TEXTS_DIR)
    .filter((name) => name.endsWith('.txt'))
    .sort()
    .map((name) => {
      const lines = readFileSync(join(TEXTS_DIR, name), 'utf8').split('\n');
      let start = 0;
      while (start < lines.length && lines[start]?.startsWith('#') === true) {
        start += 1;
      }
      while (start < lines.length && lines[start] === '') {
        start += 1;
      }
      return lines.slice(start).join('\n').trimEnd();
    })
    .join('\n');
}

/** 標準の文章の冒頭から、ちょうど chars 文字(コードポイント数)。 */
function textOf(chars: number): string {
  return Array.from(readStandardTexts()).slice(0, chars).join('');
}

interface Seg {
  type: 'text' | 'word';
  text: string;
  wordIndex?: number;
  origin?: number;
  carriedFrom?: number;
}

const charsOf = (segments: readonly Seg[]) =>
  segments.reduce((sum, s) => sum + Array.from(s.text).length, 0);

/** 深さ0: 漢字の続きを語にする。 */
function analyze(text: string): Seg[] {
  const segments: Seg[] = [];
  let wordIndex = 0;
  let last = 0;
  for (const match of text.matchAll(/[一-鿿々]+/gu)) {
    if (match.index > last) {
      segments.push({ type: 'text', text: text.slice(last, match.index) });
    }
    segments.push({ type: 'word', text: match[0], wordIndex });
    wordIndex += 1;
    last = match.index + match[0].length;
  }
  if (last < text.length) {
    segments.push({ type: 'text', text: text.slice(last) });
  }
  return segments;
}

/** 次の段: 語を「種類の物事を示す(tail)」の定義文(語2つ)に置き換える。 */
function expand(previous: readonly Seg[], tail: string): Seg[] {
  const next: Seg[] = [];
  let wordIndex = 0;
  for (const segment of previous) {
    if (segment.type === 'text') {
      next.push({ type: 'text', text: segment.text });
      continue;
    }
    const origin = segment.wordIndex;
    next.push({ type: 'word', text: '種類', wordIndex, origin });
    next.push({ type: 'text', text: 'の', origin });
    next.push({ type: 'word', text: '物事', wordIndex: wordIndex + 1, origin });
    next.push({ type: 'text', text: `を示す${tail}`, origin });
    wordIndex += 2;
  }
  return next;
}

/** 深さ5までの段(1段の上限を超えたら打ち切る)。 */
function stagesOf(text: string, tail: string): Seg[][] {
  const stages = [analyze(text)];
  for (let depth = 1; depth <= 5; depth += 1) {
    const next = expand(stages[depth - 1] ?? [], tail);
    if (charsOf(next) > MAX_STAGE_CHARS) {
      break;
    }
    stages.push(next);
  }
  return stages;
}

/** 応答の本文(TransformResponse の形)。 */
function responseOf(stages: readonly Seg[][]): string {
  const reached = stages.length - 1;
  const first = stages[0] ?? [];
  const wordCount = first.filter((s) => s.type === 'word').length;
  return JSON.stringify({
    stages: stages.map((segments, depth) => ({
      depth,
      text: segments.map((s) => s.text).join(''),
      charCount: charsOf(segments),
      segments: segments.map((s) => {
        const extra = s.origin === undefined ? {} : { origin: s.origin };
        if (s.type === 'text') {
          return { type: 'text', text: s.text, ...extra };
        }
        return {
          type: 'word',
          wordIndex: s.wordIndex,
          text: s.text,
          pos: 'n',
          lemma: s.text,
          status: depth === reached ? 'unexpanded' : 'replaced',
          ...(depth === reached ? {} : { synsetId: '00000000-n', representativeLemma: s.text }),
          ...extra,
        };
      }),
    })),
    meta: {
      depth: 5,
      reachedDepth: reached,
      truncation:
        reached < 5
          ? { depth: reached + 1, reason: 'stage_too_long', maxStageChars: MAX_STAGE_CHARS }
          : null,
      firstStage: {
        wordCount,
        excludedCount: 0,
        replacedCount: wordCount,
        cannotInflectCount: 0,
        inflectableCount: 0,
      },
      ignoredExcludedLemmas: [],
      ignoredSenseOverrides: [],
      dictionaryVersion: '2026.12.0',
      attribution: '出典',
    },
  });
}

/** 最も深い段が100,000文字に最も近くなる定義文の末尾(段の切り替えとスクロールの計測用)。 */
function largestStages(text: string): Seg[][] {
  let best: Seg[][] = [];
  for (let n = 0; n <= 30; n += 1) {
    const stages = stagesOf(text, 'も'.repeat(n));
    if (charsOf(stages.at(-1) ?? []) > charsOf(best.at(-1) ?? [])) {
      best = stages;
    }
  }
  return best;
}

function percentile95(values: readonly number[]): number {
  const ordered = [...values].sort((a, b) => a - b);
  return ordered[Math.ceil(ordered.length * 0.95) - 1] ?? Number.NaN;
}

async function routeTransform(page: Page, body: string): Promise<number> {
  const transferMs = ROUND_TRIP_MS + (gzipSync(body).length / DOWNLOAD_BYTES_PER_SECOND) * 1_000;
  await mockApi(page);
  // mockApi の変換より後に登録したものが先に使われる
  await page.route('**/api/v1/transform', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, transferMs));
    await route.fulfill({ status: 200, contentType: 'application/json', body });
  });
  return transferMs;
}

function report(testInfo: { annotations: { type: string; description?: string }[] }, line: string) {
  testInfo.annotations.push({ type: 'performance', description: line });
  // 測った値を残す(性能に効く変更のプルリクエストに書くため)
  process.stdout.write(`${line}\n`);
}

test('入力2,000文字・深さ5の変換が、3秒以内に深さ1まで表示される', async ({ page }, testInfo) => {
  test.setTimeout(300_000);
  const text = textOf(INPUT_CHARS);
  const stages = stagesOf(text, '言葉の一つ');
  const body = responseOf(stages);
  const transferMs = await routeTransform(page, body);
  const lastOrigin = (stages[0] ?? []).filter((s) => s.type === 'word').length - 1;
  await page.goto('/');

  /** 押してから、深さ1の最後のまとまりが出るまで(新しい結果でだけ出るコピーのボタンも待つ)。 */
  const measure = async () => {
    await page.getByLabel('文章').fill('');
    await page.getByLabel('文章').fill(text);
    const copy = page.getByRole('button', { name: 'コピー' });
    await expect(copy).toHaveCount(0);
    const started = Date.now();
    await page.getByRole('button', { name: '変換する' }).click();
    await copy.waitFor({ state: 'attached' });
    await page
      .locator(`#result [data-origin="${String(lastOrigin)}"]`)
      .waitFor({ state: 'attached' });
    return Date.now() - started;
  };
  for (let i = 0; i < WARMUP_RUNS; i += 1) {
    await measure();
  }
  const durations: number[] = [];
  for (let i = 0; i < RUNS; i += 1) {
    durations.push(await measure());
  }

  const p95 = percentile95(durations);
  const limit = 3_000 * LIMIT_FACTOR;
  report(
    testInfo,
    `変換: 段の文字数 ${stages.map(charsOf).join(' → ')}、応答 ${String(Math.round(body.length / 1024))}KB` +
      `(gzip ${String(Math.round(gzipSync(body).length / 1024))}KB)、通信のみなし${transferMs.toFixed(0)}ms、` +
      `測定 ${durations.join(', ')}ms(95パーセンタイル ${String(p95)}ms、上限 ${String(limit)}ms)`,
  );
  expect(p95).toBeLessThanOrEqual(limit);
});

/** 結果を表示して、最も深い段の深さと、その段の文字数を返す。 */
async function showLargest(page: Page): Promise<{ deepest: number; chars: number }> {
  const stages = largestStages(textOf(INPUT_CHARS));
  await routeTransform(page, responseOf(stages));
  await page.goto('/');
  await page.getByLabel('文章').fill(textOf(INPUT_CHARS));
  await page.getByRole('button', { name: '変換する' }).click();
  await page.getByRole('button', { name: 'コピー' }).waitFor();
  return { deepest: stages.length - 1, chars: charsOf(stages.at(-1) ?? []) };
}

test('100,000文字近くの段への切り替えが、0.5秒以内に最初の画面分を描画する', async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  const { deepest, chars } = await showLargest(page);

  /** タブを押してから、DOM を更新し、次の描画(最初の画面分)が終わるまで。 */
  const switchTo = (depth: number) =>
    page.evaluate(async (target) => {
      const tab = document.querySelector<HTMLElement>(
        `[role="tab"][data-depth="${String(target)}"]`,
      );
      if (tab === null) {
        throw new Error(`深さ${String(target)}のタブがありません`);
      }
      const started = performance.now();
      tab.click();
      // React はクリックの更新をその場で DOM に反映する。次の描画の後まで待つ
      await new Promise((resolve) => {
        requestAnimationFrame(() => {
          setTimeout(resolve, 0);
        });
      });
      return performance.now() - started;
    }, depth);

  for (let i = 0; i < WARMUP_RUNS; i += 1) {
    await switchTo(deepest - 1);
    await switchTo(deepest);
  }
  const durations: number[] = [];
  for (let i = 0; i < RUNS; i += 1) {
    await switchTo(deepest - 1);
    durations.push(Math.round(await switchTo(deepest)));
  }
  await expect(page.getByRole('region', { name: `深さ${String(deepest)}` })).toBeVisible();

  const p95 = percentile95(durations);
  const limit = 500 * LIMIT_FACTOR;
  report(
    testInfo,
    `段の切り替え: 深さ${String(deepest)}(${String(chars)}文字)、` +
      `測定 ${durations.join(', ')}ms(95パーセンタイル ${String(p95)}ms、上限 ${String(limit)}ms)`,
  );
  expect(p95).toBeLessThanOrEqual(limit);
});

test('100,000文字近くの段を末尾までスクロールしても、明らかな劣化(250ミリ秒を超える処理)が無い(目標の50ミリ秒は実機で測る)', async ({
  page,
}, testInfo) => {
  test.setTimeout(300_000);
  const { deepest, chars } = await showLargest(page);
  await page.getByRole('tab', { name: new RegExp(`^深さ${String(deepest)} · `) }).click();
  await expect(page.getByRole('region', { name: `深さ${String(deepest)}` })).toBeVisible();

  await page.evaluate(() => {
    const longTasks: number[] = [];
    new PerformanceObserver((list) => {
      for (const entry of list.getEntries()) {
        longTasks.push(Math.round(entry.duration));
      }
    }).observe({ type: 'longtask' });
    (window as unknown as { longTasks: number[] }).longTasks = longTasks;
  });
  // マウスのホイールで、1回約3行分(120px)ずつ末尾まで進める(利用者の操作に近い形。スクリプトで
  // 位置を読み書きすると、配置の計算を毎回強いるため)。画面の中央にポインターを置く
  await page.mouse.move(640, 360);
  let steps = 0;
  const atEnd = () =>
    page.evaluate(
      () => window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 1,
    );
  while (!(await atEnd())) {
    for (let i = 0; i < 20; i += 1) {
      await page.mouse.wheel(0, 120);
    }
    steps += 20;
  }
  await page.waitForTimeout(500);
  const result = await page.evaluate(() => ({
    longTasks: (window as unknown as { longTasks: number[] }).longTasks,
    height: document.documentElement.scrollHeight,
  }));

  report(
    testInfo,
    `スクロール: 深さ${String(deepest)}(${String(chars)}文字)、高さ${String(result.height)}px、` +
      `ホイール${String(steps)}回、Long Task ${result.longTasks.length === 0 ? 'なし' : result.longTasks.join(', ') + 'ms'}`,
  );
  // 目標は「50ミリ秒を超える Long Task が無い」(PRD)。ただし GPU の無い開発コンテナ・CI の
  // ヘッドレスの Chromium では、ブラウザ自身の描画の処理(交差の判定・描画の準備・合成)で
  // 50〜150ミリ秒の処理が1回の計測で数回、位置を変えて出る(2026-12-20 に記録で確認)。目標は
  // 公開の作業で実機の PC の Chrome で測って記録し、ここでは測った値を残したうえで、明らかな劣化
  // (操作が止まったと感じる長さ)だけを失敗にする
  expect(result.longTasks.filter((ms) => ms > SCROLL_FAILURE_MS * LIMIT_FACTOR)).toEqual([]);
});
