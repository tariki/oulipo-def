// 流用元: oulipo-s-7@b2c3771 web/src/hooks/useTransform.ts
import { useCallback, useEffect, useReducer, useRef, useState } from 'react';

import type { ApiClient } from '../api/ApiClient';
import { ApiError } from '../api/ApiError';
import type { LemmaKey, SenseOverride, TransformRequest, TransformResponse } from '../api/types';
import { type Readiness, type ReadinessStatus, useServerReadiness } from './useServerReadiness';

/** 深さの初期値(PRDのF3)。 */
export const DEFAULT_DEPTH = 3;

/** 「変換中…」を出すまでの時間(二重送信の防止は即時)。 */
export const SLOW_THRESHOLD_MS = 1_000;

/** 変換画面の状態(用語集「変換画面の状態」、機能設計書「画面遷移図」)。 */
export type TransformState =
  | { status: 'checking' }
  | { status: 'starting' }
  | { status: 'idle'; staleResult?: TransformResponse }
  /** previousResult: 変換し直している間も薄く残す、直前の結果。 */
  | { status: 'loading'; previousResult?: TransformResponse }
  | { status: 'success'; result: TransformResponse }
  | { status: 'error'; error: ApiError };

/**
 * 変換の操作のきっかけ。submit は「変換する」、spec は置き換えない指定の変更([P1: F6])による
 * 変換し直し(画面は表示していた段を保ち、stage_view を送らない)。
 */
export type TransformTrigger = 'submit' | 'spec';

/** 1回の変換の操作の結果(準備中の自動の再試行を含めて1回と数える)。解析のイベントに使う。 */
export type SettledTransform =
  | { request: TransformRequest; trigger: TransformTrigger; ok: true; response: TransformResponse }
  | { request: TransformRequest; trigger: TransformTrigger; ok: false; error: ApiError };

export interface UseTransformResult {
  text: string;
  /** 深さ。空や数字でなければ NaN(変換ボタンは画面が押せなくする)。 */
  depth: number;
  setText: (text: string) => void;
  setDepth: (depth: number) => void;
  /** [P1: F6] 置き換えない見出し語(同じ入力文の間だけ保つ)。 */
  excludedLemmas: readonly LemmaKey[];
  /** [P1: F6] 見出し語の置き換えない指定を切り替え、すぐ変換し直す。 */
  toggleExclusion: (lemma: LemmaKey) => void;
  /** [P1: F7] 見出し語ごとに使う語義(同じ入力文の間だけ保つ。見出し語ごとに1つ)。 */
  senseOverrides: readonly SenseOverride[];
  /** [P1: F7] 見出し語の語義を選び直し、すぐ変換し直す。 */
  overrideSense: (lemma: LemmaKey, synsetId: string) => void;
  state: TransformState;
  /** サーバーの準備の状態(準備中の表示に使う)。 */
  readiness: Readiness;
  /** 準備中に押された変換の操作を保持しているか。 */
  hasPendingRequest: boolean;
  /** 変換が1秒を超えたか(「変換中…」を出す)。 */
  isSlow: boolean;
  submit: () => void;
}

type Operation =
  | { phase: 'idle'; staleResult?: TransformResponse }
  | { phase: 'loading'; previousResult?: TransformResponse }
  | { phase: 'success'; result: TransformResponse }
  | { phase: 'error'; error: ApiError };

type Action =
  | { type: 'started'; previousResult?: TransformResponse }
  | { type: 'succeeded'; result: TransformResponse }
  | { type: 'failed'; error: ApiError }
  | { type: 'reset'; staleResult?: TransformResponse };

function withOptional<T extends object, K extends string, V>(
  base: T,
  key: K,
  value: V | undefined,
): T | (T & Record<K, V>) {
  return value === undefined ? base : { ...base, [key]: value };
}

function reduce(_: Operation, action: Action): Operation {
  switch (action.type) {
    case 'started':
      return withOptional({ phase: 'loading' as const }, 'previousResult', action.previousResult);
    case 'succeeded':
      return { phase: 'success', result: action.result };
    case 'failed':
      return { phase: 'error', error: action.error };
    case 'reset':
      return withOptional({ phase: 'idle' as const }, 'staleResult', action.staleResult);
  }
}

/** 表示している結果(成功、または薄く残している古い結果)。 */
function shownResult(operation: Operation): TransformResponse | undefined {
  switch (operation.phase) {
    case 'success':
      return operation.result;
    case 'idle':
      return operation.staleResult;
    case 'loading':
      return operation.previousResult;
    case 'error':
      return undefined;
  }
}

const NO_EXCLUSIONS: readonly LemmaKey[] = [];
const NO_OVERRIDES: readonly SenseOverride[] = [];

/** 置き換えない指定(F6)と語義の指定(F7)。どちらも見出し語単位で、同じ入力文の間だけ保つ。 */
interface Specs {
  excludedLemmas: readonly LemmaKey[];
  senseOverrides: readonly SenseOverride[];
}

const NO_SPECS: Specs = { excludedLemmas: NO_EXCLUSIONS, senseOverrides: NO_OVERRIDES };

function specsOf(request: TransformRequest): Specs {
  return {
    excludedLemmas: request.excludedLemmas ?? NO_EXCLUSIONS,
    senseOverrides: request.senseOverrides ?? NO_OVERRIDES,
  };
}

function hasSpecs(specs: Specs): boolean {
  return specs.excludedLemmas.length > 0 || specs.senseOverrides.length > 0;
}

/** 確認中・準備中に保持した変換の操作。 */
interface PendingOperation {
  request: TransformRequest;
  trigger: TransformTrigger;
}

/** 指定の最大の数(機能設計書「8. 除外と語義の指定の検証」)。超える指定は足さない。 */
export const MAX_EXCLUDED_LEMMAS = 200;
export const MAX_SENSE_OVERRIDES = 200;

function isSameLemma(a: LemmaKey, b: LemmaKey): boolean {
  return a.lemma === b.lemma && a.pos === b.pos;
}

function isSameSpecs(a: Specs, b: Specs): boolean {
  const sameExclusions =
    a.excludedLemmas.length === b.excludedLemmas.length &&
    a.excludedLemmas.every((key, i) => {
      const other = b.excludedLemmas[i];
      return other !== undefined && isSameLemma(key, other);
    });
  const sameOverrides =
    a.senseOverrides.length === b.senseOverrides.length &&
    a.senseOverrides.every((key, i) => {
      const other = b.senseOverrides[i];
      return other !== undefined && isSameLemma(key, other) && key.synsetId === other.synsetId;
    });
  return sameExclusions && sameOverrides;
}

function isSameRequest(a: TransformRequest, b: TransformRequest): boolean {
  return a.text === b.text && a.depth === b.depth && isSameSpecs(specsOf(a), specsOf(b));
}

/** 変換のリクエスト。指定は、空なら項目ごと省く(指定の無いリクエストの形を変えない)。 */
function buildRequest(text: string, depth: number, specs: Specs): TransformRequest {
  return {
    text,
    depth,
    ...(specs.excludedLemmas.length === 0 ? {} : { excludedLemmas: [...specs.excludedLemmas] }),
    ...(specs.senseOverrides.length === 0 ? {} : { senseOverrides: [...specs.senseOverrides] }),
  };
}

/** 使えなかった指定(meta.ignored*)を除いた指定。 */
function withoutIgnored(specs: Specs, meta: TransformResponse['meta']): Specs {
  const ignoredLemmas = meta.ignoredExcludedLemmas;
  const ignoredOverrides = meta.ignoredSenseOverrides;
  return {
    excludedLemmas: specs.excludedLemmas.filter(
      (key) => !ignoredLemmas.some((other) => isSameLemma(key, other)),
    ),
    senseOverrides: specs.senseOverrides.filter(
      (key) =>
        !ignoredOverrides.some(
          (other) => isSameLemma(key, other) && key.synsetId === other.synsetId,
        ),
    ),
  };
}

/**
 * 変換画面の状態と、変換の操作の順序(準備中の保持、503後の再試行、古い結果)を持つ。
 * サーバーの準備の確認(useServerReadiness)も内側で使う。表示は持たない。
 * S+7との違い: モードとNの代わりに深さを持つ。置き換えない指定(F6)は見出し語(表記と品詞)で持つ
 * (S+7は nounIndex)。語義の指定(F7)も見出し語単位で持つ。
 */
export function useTransform(
  client: ApiClient,
  onSettled?: (settled: SettledTransform) => void,
): UseTransformResult {
  const [text, setTextState] = useState('');
  const [depth, setDepthState] = useState(DEFAULT_DEPTH);
  // [P1: F6] 置き換えない見出し語。同じ入力文の間だけ保つ(本文の編集・辞書の版の変化で消す)
  // [P1: F7] 見出し語ごとに使う語義。置き換えない指定と同じく、同じ入力文の間だけ保つ
  const [specs, setSpecsState] = useState<Specs>(NO_SPECS);
  const { excludedLemmas, senseOverrides } = specs;
  // 指定をしたときの辞書の版(見出し語の番号は辞書の版が変わると変わりうる)
  const specVersion = useRef<string | null>(null);
  const [operation, dispatch] = useReducer(reduce, { phase: 'idle' });
  // 保持した操作。描画用の state と、通知の中から読む ref の両方に持つ
  // きっかけも持つ(指定の変更による操作を、準備ができた後も同じきっかけで実行するため)
  const [pending, setPendingState] = useState<PendingOperation | null>(null);
  const pendingRef = useRef<PendingOperation | null>(null);
  const [isSlow, setIsSlow] = useState(false);
  // 準備の確認の失敗・時間切れの後に文章を編集したら、エラーの表示を消す(失敗 → 入力待ち)。
  // 編集した時点の準備の状態を覚え、いまの状態と同じときだけ消す(失敗の前の編集では消さない)
  const [statusAtLastEdit, setStatusAtLastEdit] = useState<ReadinessStatus | null>(null);
  // 非同期の処理の中から最新の値を見るための参照
  const latestInput = useRef<TransformRequest>({ text, depth });
  const operationRef = useRef(operation);
  const runCounter = useRef(0);
  const isRunning = useRef(false);
  const settledCallback = useRef(onSettled);
  useEffect(() => {
    settledCallback.current = onSettled;
    operationRef.current = operation;
  }, [onSettled, operation]);

  const setPending = useCallback((operation: PendingOperation | null) => {
    pendingRef.current = operation;
    setPendingState(operation);
  }, []);

  // run と準備の通知は互いを参照するため、run は ref を通して呼ぶ
  const runRef = useRef<(request: TransformRequest, trigger?: TransformTrigger) => Promise<void>>(
    () => Promise.resolve(),
  );

  const handleReadinessChange = useCallback(
    (status: ReadinessStatus) => {
      const held = pendingRef.current;
      if (held === null) {
        return;
      }
      const { request, trigger } = held;
      if (status === 'ready' || status === 'failed') {
        // 準備ができたら、保持した操作を実行する
        setPending(null);
        void runRef.current(request, trigger);
      } else if (status === 'timedOut') {
        // 20秒たっても準備ができなければ捨てる(この操作は失敗として1回数える)
        setPending(null);
        settledCallback.current?.({
          request,
          trigger,
          ok: false,
          error: new ApiError('SERVICE_STARTING'),
        });
      }
    },
    [setPending],
  );

  const readiness = useServerReadiness(client, handleReadinessChange);
  const { status: readinessStatus, markStarting } = readiness;
  const readinessStatusRef = useRef(readinessStatus);
  useEffect(() => {
    readinessStatusRef.current = readinessStatus;
  }, [readinessStatus]);

  // 指定を変える(run の中からも呼ぶため ref の値と state の両方を直す)
  const setSpecs = useCallback((next: Specs) => {
    latestInput.current = buildRequest(latestInput.current.text, latestInput.current.depth, next);
    setSpecsState(next);
    if (!hasSpecs(next)) {
      specVersion.current = null;
    } else if (specVersion.current === null) {
      specVersion.current = shownResult(operationRef.current)?.meta.dictionaryVersion ?? null;
    }
  }, []);

  const run = useCallback(
    async (request: TransformRequest, trigger: TransformTrigger = 'submit') => {
      if (isRunning.current) {
        return;
      }
      isRunning.current = true;
      const previous = shownResult(operationRef.current);
      dispatch({ type: 'started', previousResult: previous });
      runCounter.current += 1;
      const id = runCounter.current;
      const slowTimer = setTimeout(() => {
        if (runCounter.current === id) {
          setIsSlow(true);
        }
      }, SLOW_THRESHOLD_MS);
      // 辞書の版が変わっていたときに、指定なしでやり直すリクエスト
      let retryWithoutSpecs: TransformRequest | null = null;
      try {
        const result = await client.transform(request);
        const isVersionChanged =
          specVersion.current !== null && specVersion.current !== result.meta.dictionaryVersion;
        if (isVersionChanged) {
          // 辞書の版が変わったら、指定が別の見出し語・語義を指しうるため消す
          setSpecs(NO_SPECS);
        }
        if (isVersionChanged && hasSpecs(specsOf(request))) {
          // 古い指定で作った結果は使わず、指定なしで1回だけ変換し直す(1回の操作として数える)
          retryWithoutSpecs = { text: request.text, depth: request.depth };
        } else {
          const { meta } = result;
          if (meta.ignoredExcludedLemmas.length > 0 || meta.ignoredSenseOverrides.length > 0) {
            // 使えなかった指定は消す(機能設計書「エラーの分類」)
            setSpecs(withoutIgnored(specsOf(latestInput.current), meta));
            request = buildRequest(
              request.text,
              request.depth,
              withoutIgnored(specsOf(request), meta),
            );
          }
          if (isSameRequest(request, latestInput.current)) {
            dispatch({ type: 'succeeded', result });
          } else {
            // 変換中に入力(文章・深さ・指定)が変わった: 結果は古いものとして薄く出す(S+7は文章だけ)
            dispatch({ type: 'reset', staleResult: result });
          }
          settledCallback.current?.({ request, trigger, ok: true, response: result });
        }
      } catch (caught) {
        const error = ApiError.from(caught);
        if (error.code !== 'SERVICE_STARTING') {
          dispatch({ type: 'failed', error });
          settledCallback.current?.({ request, trigger, ok: false, error });
        } else if (isSameRequest(request, latestInput.current)) {
          // 準備中に戻り、同じ操作を保持して、準備ができ次第やり直す
          markStarting(error.retryAfterSeconds);
          setPending({ request, trigger });
          dispatch({ type: 'reset', staleResult: previous });
        } else {
          // 変換中に入力が変わっていたら、古い操作は保持しない(操作を捨てる)
          markStarting(error.retryAfterSeconds);
          dispatch({ type: 'reset', staleResult: previous });
        }
      } finally {
        clearTimeout(slowTimer);
        setIsSlow(false);
        isRunning.current = false;
      }
      if (retryWithoutSpecs !== null) {
        void runRef.current(retryWithoutSpecs, trigger);
      }
    },
    [client, markStarting, setPending, setSpecs],
  );
  useEffect(() => {
    runRef.current = run;
  }, [run]);

  const updateInput = useCallback(
    (change: Partial<TransformRequest>) => {
      latestInput.current = { ...latestInput.current, ...change };
      // 待っている間に入力を変えたら、保持した操作を捨てる
      setPending(null);
    },
    [setPending],
  );

  const setText = useCallback(
    (value: string) => {
      updateInput({ text: value });
      setTextState(value);
      // 置き換えない指定は、同じ入力文の間だけ保つ
      setSpecs(NO_SPECS);
      setStatusAtLastEdit(readinessStatusRef.current);
      // 結果の表示中・失敗の後に文章を編集したら、入力待ちに戻す(結果は薄く残す)
      if (operation.phase === 'success') {
        dispatch({ type: 'reset', staleResult: operation.result });
      } else if (operation.phase === 'error') {
        dispatch({ type: 'reset' });
      }
    },
    [operation, updateInput, setSpecs],
  );

  const setDepth = useCallback(
    (value: number) => {
      updateInput({ depth: value });
      setDepthState(value);
    },
    [updateInput],
  );

  const send = useCallback(
    (request: TransformRequest, trigger: TransformTrigger = 'submit') => {
      if (isRunning.current) {
        return; // 二重送信の防止
      }
      if (readinessStatus === 'checking' || readinessStatus === 'starting') {
        // 確認中・準備中は、その時点の入力の写しを1件だけ保持する
        setPending({ request, trigger });
        return;
      }
      // 準備済み、確認の失敗、時間切れの後: そのまま送る(503なら準備中に戻る)
      void run(request, trigger);
    },
    [readinessStatus, run, setPending],
  );

  const submit = useCallback(() => {
    send(buildRequest(text, depth, specs));
  }, [send, text, depth, specs]);

  const toggleExclusion = useCallback(
    (lemma: LemmaKey) => {
      if (isRunning.current) {
        return;
      }
      const isExcluded = excludedLemmas.some((key) => isSameLemma(key, lemma));
      if (!isExcluded && excludedLemmas.length >= MAX_EXCLUDED_LEMMAS) {
        return;
      }
      const next = {
        ...specs,
        excludedLemmas: isExcluded
          ? excludedLemmas.filter((key) => !isSameLemma(key, lemma))
          : [...excludedLemmas, { lemma: lemma.lemma, pos: lemma.pos }],
      };
      setSpecs(next);
      send(buildRequest(text, depth, next), 'spec');
    },
    [specs, excludedLemmas, setSpecs, send, text, depth],
  );

  const overrideSense = useCallback(
    (lemma: LemmaKey, synsetId: string) => {
      if (isRunning.current) {
        return;
      }
      const others = senseOverrides.filter((key) => !isSameLemma(key, lemma));
      if (others.length === senseOverrides.length && others.length >= MAX_SENSE_OVERRIDES) {
        return;
      }
      // 見出し語ごとに1つ。選び直したら置き換える
      const next = {
        ...specs,
        senseOverrides: [...others, { lemma: lemma.lemma, pos: lemma.pos, synsetId }],
      };
      setSpecs(next);
      send(buildRequest(text, depth, next), 'spec');
    },
    [specs, senseOverrides, setSpecs, send, text, depth],
  );

  return {
    text,
    depth,
    setText,
    setDepth,
    excludedLemmas,
    toggleExclusion,
    senseOverrides,
    overrideSense,
    state: toState(operation, readiness, statusAtLastEdit === readinessStatus),
    readiness,
    hasPendingRequest: pending !== null,
    isSlow: operation.phase === 'loading' && isSlow,
    submit,
  };
}

/** 変換の操作の状態と、サーバーの準備の状態から、画面の状態を決める。 */
function toState(
  operation: Operation,
  readiness: Readiness,
  isReadinessErrorDismissed: boolean,
): TransformState {
  switch (operation.phase) {
    case 'loading':
      return withOptional(
        { status: 'loading' as const },
        'previousResult',
        operation.previousResult,
      );
    case 'success':
      return { status: 'success', result: operation.result };
    case 'error':
      return { status: 'error', error: operation.error };
    case 'idle':
      break;
  }
  const idle = withOptional({ status: 'idle' as const }, 'staleResult', operation.staleResult);
  switch (readiness.status) {
    case 'checking':
      return { status: 'checking' };
    case 'starting':
      return { status: 'starting' };
    case 'timedOut':
      return isReadinessErrorDismissed
        ? idle
        : { status: 'error', error: new ApiError('SERVICE_STARTING') };
    case 'failed':
      return isReadinessErrorDismissed
        ? idle
        : { status: 'error', error: readiness.error ?? new ApiError('NETWORK_ERROR') };
    case 'ready':
      return idle;
  }
}
