// 流用元: oulipo-s-7@b2c3771 web/tests/e2e/fixtures/api.ts
import type { Page, Route } from '@playwright/test';

import {
  FAKE_DICTIONARY_VERSION,
  type FakeTransformOptions,
  fakeSenses,
  fakeTransform,
} from '../../support/fakeTransform';

const META = {
  dictionaryVersion: FAKE_DICTIONARY_VERSION,
  limits: {
    maxChars: 2_000,
    depthMin: 1,
    depthMax: 5,
    depthDefault: 3,
    maxStageChars: 100_000,
    maxExcludedLemmas: 200,
    maxSenseOverrides: 200,
    transformRequestsPerMinute: 30,
    senseRequestsPerMinute: 60,
    auxiliaryRequestsPerMinute: 120,
    generatedCharsPerMinute: 1_000_000,
  },
  attribution: '出典',
};

export interface TransformBody {
  text: string;
  depth: number;
  excludedLemmas?: { lemma: string; pos: string }[];
  senseOverrides?: { lemma: string; pos: string; synsetId: string }[];
}

export interface MockOptions {
  /** meta に返すステータスの列(使い切ったら200)。例: [503, 503] で2回準備中。 */
  metaStatuses?: number[];
  /** 変換に返すステータス(既定は200)。 */
  transformStatus?: number;
  /** 変換の応答を返すまでの時間(ミリ秒)。 */
  transformDelayMs?: number;
  /** 偽物の変換の設定(1段の上限など。tests/support/fakeTransform.ts)。 */
  transform?: FakeTransformOptions;
}

export interface MockApi {
  transformRequests: TransformBody[];
  events: Record<string, unknown>[];
}

function json(route: Route, status: number, body: unknown, headers: Record<string, string> = {}) {
  return route.fulfill({
    status,
    contentType: 'application/json',
    headers,
    body: JSON.stringify(body),
  });
}

/**
 * /api/v1/* をモックにする。送られた変換とイベントを記録する。変換の応答は、ユニットテストと
 * 同じ小さな辞書の偽物(tests/support/fakeTransform.ts)で作る。
 */
export async function mockApi(page: Page, options: MockOptions = {}): Promise<MockApi> {
  const metaStatuses = [...(options.metaStatuses ?? [])];
  const mock: MockApi = { transformRequests: [], events: [] };
  await page.route('**/api/v1/meta', (route) => {
    const status = metaStatuses.shift() ?? 200;
    if (status === 503) {
      return json(
        route,
        503,
        { error: { code: 'SERVICE_STARTING', message: '準備中です' } },
        { 'Retry-After': '1' },
      );
    }
    return json(route, 200, META);
  });
  await page.route('**/api/v1/transform', async (route) => {
    const body = route.request().postDataJSON() as TransformBody;
    mock.transformRequests.push(body);
    if (options.transformDelayMs !== undefined) {
      await new Promise((resolve) => setTimeout(resolve, options.transformDelayMs));
    }
    const status = options.transformStatus ?? 200;
    if (status !== 200) {
      return json(route, status, { error: { code: 'INTERNAL_ERROR', message: '失敗' } });
    }
    return json(
      route,
      200,
      fakeTransform(body.text, body.depth, {
        ...options.transform,
        excludedLemmas: body.excludedLemmas ?? [],
        senseOverrides: body.senseOverrides ?? [],
      }),
    );
  });
  await page.route('**/api/v1/senses', (route) => {
    const body = route.request().postDataJSON() as { lemma: string };
    const senses = fakeSenses(body.lemma);
    if (senses === undefined) {
      return json(route, 404, { error: { code: 'LEMMA_NOT_FOUND', message: '辞書にありません' } });
    }
    return json(route, 200, senses);
  });
  await page.route('**/api/v1/events', (route) => {
    mock.events.push(route.request().postDataJSON() as Record<string, unknown>);
    return route.fulfill({ status: 204 });
  });
  return mock;
}
