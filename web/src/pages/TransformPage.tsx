// 流用元: oulipo-s-7@b2c3771 web/src/pages/TransformPage.tsx
import { useCallback, useEffect, useRef, useState } from 'react';

import {
  charsBucketOf,
  createPageViewId,
  toEventErrorCode,
  trackEvent,
} from '../analytics/trackEvent';
import type { TransformResponse } from '../api/types';
import { CopyButton } from '../components/CopyButton';
import { DepthInput, isValidDepth } from '../components/DepthInput';
import { ErrorBoundary } from '../components/ErrorBoundary';
import { Legend } from '../components/Legend';
import { Panel } from '../components/Panel';
import { SiteHeader } from '../components/SiteHeader';
import { SkipLink } from '../components/SkipLink';
import { StageCompareView } from '../components/StageCompareView';
import { StageTabs } from '../components/StageTabs';
import { StatusBanner } from '../components/StatusBanner';
import { TextInput } from '../components/TextInput';
import { TransformButton } from '../components/TransformButton';
import { useApiClient } from '../hooks/apiClientContext';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useStageSelection } from '../hooks/useStageSelection';
import { type SettledTransform, type TransformState, useTransform } from '../hooks/useTransform';
import { countChars } from '../text/countChars';
import {
  EMPTY_TEXT_MESSAGE,
  NO_REPLACEMENT_MESSAGE,
  RENDER_FAILED_MESSAGE,
  STARTING_MESSAGE,
  TEXT_CHANGED_MESSAGE,
  errorMessage,
  firstStageTooLongMessage,
} from './messages';
import styles from './TransformPage.module.css';

const MAX_CHARS = 2_000;
const DEPTH_MIN = 1;
const DEPTH_MAX = 5;
const RESULT_ID = 'result';
const EMPTY_TEXT_ID = 'empty-text-message';

/**
 * 変換画面。フックと部品をつなぎ、解析のイベントを送る。
 * S+7との違い: モードとNの代わりに深さ。結果は段のタブと、前の段・表示中の段の2つのパネル。
 * 選んだ語の面(F5〜F7)は、それぞれの作業で足す。
 */
export function TransformPage() {
  useDocumentTitle();
  const client = useApiClient();
  const [pageViewId] = useState(createPageViewId);
  const transformSeq = useRef(0);
  const [shownSeq, setShownSeq] = useState(0);

  useEffect(() => {
    trackEvent(client, { event: 'page_view', pageViewId });
  }, [client, pageViewId]);

  const handleSettled = useCallback(
    (settled: SettledTransform) => {
      transformSeq.current += 1;
      const seq = transformSeq.current;
      const common = {
        event: 'transform' as const,
        pageViewId,
        transformSeq: seq,
        depth: settled.request.depth,
        charsBucket: charsBucketOf(countChars(settled.request.text)),
      };
      if (settled.ok) {
        setShownSeq(seq);
        const { meta } = settled.response;
        trackEvent(client, {
          ...common,
          success: true,
          reachedDepth: meta.reachedDepth,
          ...meta.firstStage,
        });
      } else {
        trackEvent(client, {
          ...common,
          success: false,
          errorCode: toEventErrorCode(settled.error.code),
        });
      }
    },
    [client, pageViewId],
  );

  const transform = useTransform(client, handleSettled);
  const { state, text, depth } = transform;

  const chars = countChars(text);
  const isTextEmpty = text.trim() === '';
  const isInputValid =
    !isTextEmpty && chars <= MAX_CHARS && isValidDepth(depth, DEPTH_MIN, DEPTH_MAX);
  const isLoading = state.status === 'loading';
  const isWaiting = transform.hasPendingRequest;

  // 変換し直している間と、文章を編集した後は、直前の結果を薄く残す
  const result = shownResultOf(state);
  const isStale = state.status !== 'success' && result !== undefined;
  // 選べる結果(変換し直している間の直前の結果を含む。本文を編集した後の古い結果は除く)
  const isSelectable = state.status === 'success' || state.status === 'loading';

  const handleFirstView = useCallback(
    (viewedDepth: number) => {
      trackEvent(client, {
        event: 'stage_view',
        pageViewId,
        transformSeq: shownSeq,
        depth: viewedDepth,
      });
    },
    [client, pageViewId, shownSeq],
  );
  const stage = useStageSelection(result, handleFirstView);

  const shownDepth = stage.depth;
  const handleCopy = useCallback(() => {
    trackEvent(client, { event: 'copy', pageViewId, transformSeq: shownSeq, depth: shownDepth });
  }, [client, pageViewId, shownSeq, shownDepth]);

  return (
    <div>
      {/* 結果が無い間は、行き先が無いためスキップリンクを出さない */}
      {result !== undefined && <SkipLink targetId={RESULT_ID} />}
      <SiteHeader isPageHeading />
      {/* 状態の変化を読み上げる領域。中身だけを差し替えるため、常に DOM に置く */}
      <p className={styles.visuallyHidden} aria-live="polite">
        {announcementOf(state, isWaiting, transform.isSlow)}
      </p>
      <main className={styles.main}>
        <Panel title="入力" tone="input">
          <TextInput value={text} maxChars={MAX_CHARS} onChange={transform.setText} />
          <div className={styles.controls}>
            <DepthInput
              value={depth}
              min={DEPTH_MIN}
              max={DEPTH_MAX}
              onChange={transform.setDepth}
            />
            {isTextEmpty && (
              <p id={EMPTY_TEXT_ID} className={styles.hint}>
                {EMPTY_TEXT_MESSAGE}
              </p>
            )}
            <TransformButton
              isDisabled={!isInputValid}
              isBusy={isLoading}
              isWaiting={isWaiting}
              isSlow={transform.isSlow}
              describedBy={isTextEmpty ? EMPTY_TEXT_ID : undefined}
              onClick={transform.submit}
            />
          </div>
        </Panel>
        {(state.status === 'starting' || (state.status === 'checking' && isWaiting)) && (
          <StatusBanner tone="notice" message={STARTING_MESSAGE} />
        )}
        {state.status === 'error' && (
          <StatusBanner tone="error" message={errorMessage(state.error)} />
        )}
        {state.status === 'idle' && isStale && (
          <StatusBanner tone="notice" message={TEXT_CHANGED_MESSAGE} />
        )}
        <Legend />
        {result !== undefined && (
          // 結果ごとに作り直す(前の結果の描画の失敗を、次の結果に持ち越さない)
          <ErrorBoundary key={resultKeyOf(result)} message={RENDER_FAILED_MESSAGE}>
            <ResultArea
              result={result}
              depth={stage.depth}
              isStale={isStale}
              isSelectable={isSelectable}
              onSelectDepth={stage.select}
              onCopy={handleCopy}
            />
          </ErrorBoundary>
        )}
      </main>
    </div>
  );
}

interface ResultAreaProps {
  result: TransformResponse;
  depth: number;
  isStale: boolean;
  isSelectable: boolean;
  onSelectDepth: (depth: number) => void;
  onCopy: () => void;
}

/** 結果の表示(段のタブ、置き換えが無いときの知らせ、2つのパネル)。 */
function ResultArea({
  result,
  depth,
  isStale,
  isSelectable,
  onSelectDepth,
  onCopy,
}: ResultAreaProps) {
  const { meta, stages } = result;
  const shown = stages[depth];
  if (shown === undefined || depth < 1) {
    // 深さ1で打ち切った(深さ0しか作れなかった)
    return (
      <StatusBanner
        tone="notice"
        message={firstStageTooLongMessage(meta.truncation?.maxStageChars ?? 0)}
      />
    );
  }
  return (
    <>
      {meta.firstStage.replacedCount === 0 && (
        <StatusBanner tone="notice" message={NO_REPLACEMENT_MESSAGE} />
      )}
      <StageTabs
        stages={stages}
        depth={depth}
        truncation={meta.truncation}
        panelId={RESULT_ID}
        onSelect={onSelectDepth}
      />
      <StageCompareView
        id={RESULT_ID}
        result={result}
        depth={depth}
        isStale={isStale}
        isSelectable={isSelectable}
        actions={isStale ? undefined : <CopyButton text={shown.text} onCopy={onCopy} />}
      />
    </>
  );
}

/** 結果ごとの番号(ErrorBoundary を結果ごとに作り直すための key)。 */
const resultKeys = new WeakMap<TransformResponse, number>();
let nextResultKey = 0;
function resultKeyOf(result: TransformResponse): number {
  let key = resultKeys.get(result);
  if (key === undefined) {
    key = nextResultKey;
    nextResultKey += 1;
    resultKeys.set(result, key);
  }
  return key;
}

/** 表示する結果(成功、変換し直している間の直前の結果、文章を編集した後の古い結果)。 */
function shownResultOf(state: TransformState) {
  switch (state.status) {
    case 'success':
      return state.result;
    case 'loading':
      return state.previousResult;
    case 'idle':
      return state.staleResult;
    default:
      return undefined;
  }
}

/** 読み上げ用の領域に出す文言(エラーは StatusBanner の alert が読み上げる)。 */
function announcementOf(state: TransformState, isWaiting: boolean, isSlow: boolean): string {
  if (state.status === 'starting' || (state.status === 'checking' && isWaiting)) {
    return STARTING_MESSAGE;
  }
  if (state.status === 'loading') {
    return isSlow ? '変換中です' : '';
  }
  if (state.status === 'success') {
    const { reachedDepth, firstStage, truncation } = state.result.meta;
    if (reachedDepth === 0) {
      return firstStageTooLongMessage(truncation?.maxStageChars ?? 0);
    }
    return (
      `変換しました。深さ${String(reachedDepth)}まで作りました。` +
      `原文の語${String(firstStage.wordCount)}個のうち${String(firstStage.replacedCount)}個を置き換えました`
    );
  }
  if (state.status === 'idle' && state.staleResult !== undefined) {
    return TEXT_CHANGED_MESSAGE;
  }
  return '';
}
