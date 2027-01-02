// 流用元: oulipo-s-7@b2c3771 web/src/hooks/useSenses.ts
import { useCallback, useEffect, useState } from 'react';

import { ApiError } from '../api/ApiError';
import type { LemmaKey, SenseItem } from '../api/types';
import { useApiClient } from './apiClientContext';

/** 語義の一覧の取得の状態([P1: F7])。 */
export type SensesState =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'success'; senses: readonly SenseItem[] }
  | { status: 'error'; error: ApiError };

export interface UseSensesResult {
  state: SensesState;
  /** 失敗したあと、同じ語の一覧を取り直す。 */
  retry: () => void;
}

interface Fetched {
  key: string;
  attempt: number;
  result: { ok: true; senses: readonly SenseItem[] } | { ok: false; error: ApiError };
}

/** 覚えておく鍵。辞書の版が変わったら語義も変わりうるため、版も含める。同じ表記でも品詞が違えば別。 */
function keyOf(lemma: LemmaKey, dictionaryVersion: string): string {
  return `${dictionaryVersion}\n${lemma.pos}\n${lemma.lemma}`;
}

/**
 * 見出し語の語義の一覧を取る。取れた一覧は辞書の版と見出し語ごとに覚え、同じ語を選び直しても取り直さない。
 * 失敗は覚えない(retry か、語を選び直せば取り直す)。S+7との違い: 見出し語を品詞つきで渡す。
 */
export function useSenses(lemma: LemmaKey | undefined, dictionaryVersion: string): UseSensesResult {
  const client = useApiClient();
  const [cache, setCache] = useState<ReadonlyMap<string, readonly SenseItem[]>>(new Map());
  // 最後に届いた結果。エフェクトの中で同期的に状態を変えないよう、どの鍵の結果かを一緒に持つ
  const [latest, setLatest] = useState<Fetched | null>(null);
  // 取り直した回数(増やすとエフェクトが走り直す)
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => {
    setAttempt((value) => value + 1);
  }, []);
  const key = lemma === undefined ? null : keyOf(lemma, dictionaryVersion);
  // 語を選んでいない間は、最後の失敗を忘れる(同じ語を選び直したとき、取り直している間に古い失敗を
  // 出さないため)。描画中に前の値と比べて状態を直す形
  if (key === null && latest !== null) {
    setLatest(null);
  }
  const cached = key === null ? undefined : cache.get(key);

  // 見出し語は表記と品詞の値で見る(描画のたびに新しいオブジェクトが渡されても取り直さない)
  const surface = lemma?.lemma;
  const pos = lemma?.pos;
  useEffect(() => {
    if (surface === undefined || pos === undefined || key === null || cached !== undefined) {
      return;
    }
    let isCurrent = true;
    client.getSenses({ lemma: surface, pos }).then(
      (response) => {
        setCache((previous) => new Map(previous).set(key, response.senses));
        if (isCurrent) {
          setLatest({ key, attempt, result: { ok: true, senses: response.senses } });
        }
      },
      (caught: unknown) => {
        if (isCurrent) {
          setLatest({ key, attempt, result: { ok: false, error: ApiError.from(caught) } });
        }
      },
    );
    return () => {
      isCurrent = false;
    };
  }, [client, surface, pos, key, cached, attempt]);

  return { state: stateOf(key, cached, latest, attempt), retry };
}

function stateOf(
  key: string | null,
  cached: readonly SenseItem[] | undefined,
  latest: Fetched | null,
  attempt: number,
): SensesState {
  if (key === null) {
    return { status: 'idle' };
  }
  if (cached !== undefined) {
    return { status: 'success', senses: cached };
  }
  // 取り直している間は、前の失敗を出さない
  if (latest?.key === key && latest.attempt === attempt && !latest.result.ok) {
    return { status: 'error', error: latest.result.error };
  }
  return { status: 'loading' };
}
