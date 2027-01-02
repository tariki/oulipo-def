// 流用元: oulipo-s-7@b2c3771 web/tests/unit/support/fakeApi.ts
import { vi } from 'vitest';

import type { ApiClient } from '../../../src/api/ApiClient';
import { ApiError } from '../../../src/api/ApiError';
import type {
  AnalyticsEvent,
  MetaResponse,
  SenseListRequest,
  SenseListResponse,
  TransformRequest,
  TransformResponse,
} from '../../../src/api/types';
import {
  FAKE_DICTIONARY_VERSION,
  type FakeTransformOptions,
  fakeSenses,
  fakeTransform,
} from '../../support/fakeTransform';

export const META: MetaResponse = {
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

/**
 * 変換の応答(tests/support/fakeTransform.ts の小さな辞書)。既定は「猫が走った。」の深さ2:
 * 深さ1「ネコ科の動物が走った。」、深さ2「ネコ科の生きて動く生き物が走った。」。
 */
export function transformResponse(
  text = '猫が走った。',
  depth = 2,
  options: FakeTransformOptions = {},
): TransformResponse {
  return fakeTransform(text, depth, options) as unknown as TransformResponse;
}

export const starting = () =>
  new ApiError('SERVICE_STARTING', { status: 503, retryAfterSeconds: 1 });

export interface FakeApi {
  client: ApiClient;
  getMeta: ReturnType<typeof vi.fn<() => Promise<MetaResponse>>>;
  transform: ReturnType<typeof vi.fn<(request: TransformRequest) => Promise<TransformResponse>>>;
  postEvent: ReturnType<typeof vi.fn<(event: AnalyticsEvent) => Promise<void>>>;
  getSenses: ReturnType<typeof vi.fn<(request: SenseListRequest) => Promise<SenseListResponse>>>;
}

/** ApiClient の偽物。既定では meta も変換も成功する。 */
export function createFakeApi(): FakeApi {
  const getMeta = vi.fn<() => Promise<MetaResponse>>(() => Promise.resolve(META));
  const transform = vi.fn<(request: TransformRequest) => Promise<TransformResponse>>((request) =>
    Promise.resolve(
      transformResponse(request.text, request.depth, {
        excludedLemmas: request.excludedLemmas ?? [],
        senseOverrides: request.senseOverrides ?? [],
      }),
    ),
  );
  const postEvent = vi.fn<(event: AnalyticsEvent) => Promise<void>>(() => Promise.resolve());
  const getSenses = vi.fn<(request: SenseListRequest) => Promise<SenseListResponse>>((request) => {
    const senses = fakeSenses(request.lemma);
    return senses === undefined
      ? Promise.reject(new ApiError('LEMMA_NOT_FOUND', { status: 404 }))
      : Promise.resolve(senses as unknown as SenseListResponse);
  });
  const client = { getMeta, transform, postEvent, getSenses } as unknown as ApiClient;
  return { client, getMeta, transform, postEvent, getSenses };
}
