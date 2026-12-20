// 流用元: oulipo-s-7@b2c3771 web/src/analytics/trackEvent.ts
import type { ApiClient } from '../api/ApiClient';
import type { ApiErrorCode } from '../api/ApiError';
import type { AnalyticsEvent, TransformEvent } from '../api/types';

/**
 * 匿名のアクセス解析のイベントを送る(機能設計書「アクセス解析(匿名)」)。
 * 送信の失敗は利用者に表示せず、再送もしない(変換の操作を妨げないため)。
 * 本文や語は送らない(イベントの型に入る項目だけを送る)。
 */
export function trackEvent(client: ApiClient, event: AnalyticsEvent): void {
  client.postEvent(event).catch(() => undefined);
}

/** ページを開いたときに作る64ビットのランダム値(16桁の16進数)。メモリ上だけに持つ。 */
export function createPageViewId(): string {
  const bytes = crypto.getRandomValues(new Uint8Array(8));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

/** 文字数の区分(100以下 / 500以下 / 2,000以下。入力の上限に合わせる)。 */
export function charsBucketOf(chars: number): TransformEvent['charsBucket'] {
  if (chars <= 100) {
    return 'le100';
  }
  return chars <= 500 ? 'le500' : 'le2000';
}

/** 解析のイベントに入れるエラーコード(想定外の応答は INTERNAL_ERROR として数える)。 */
export function toEventErrorCode(code: ApiErrorCode): NonNullable<TransformEvent['errorCode']> {
  return code === 'UNEXPECTED_RESPONSE' ? 'INTERNAL_ERROR' : code;
}
