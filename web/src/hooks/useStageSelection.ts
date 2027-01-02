import { useCallback, useEffect, useRef, useState } from 'react';

import type { TransformResponse } from '../api/types';

export interface StageSelection {
  /** 表示中の段の深さ。結果が無い、または段が深さ0だけ(深さ1で打ち切り)なら0。 */
  depth: number;
  /** 段を切り替える(作れた最も深い段までに収める)。 */
  select: (depth: number) => void;
}

/** 結果の、作れた最も深い段の深さ。 */
function reachedOf(result: TransformResponse | undefined): number {
  return result === undefined ? 0 : result.stages.length - 1;
}

/**
 * 表示中の段(F4、機能設計書「段の切り替え」)。新しい結果が届いたら深さ1に戻す。
 * onFirstView は、結果ごと・深さごとに最初に表示したときだけ呼ぶ(画面が stage_view を送る)。
 * 結果が届いて深さ1を表示したときも呼ぶ。
 *
 * preserveDepth が真の結果([P1: F6] 指定の変更による変換し直し)では、表示していた深さを保ち
 * (作れた最も深い段より深ければ、最も深い段にする)、その深さでは onFirstView を呼ばない
 * (利用者の操作ではないため。機能設計書「アクセス解析(匿名)」)。
 */
export function useStageSelection(
  result: TransformResponse | undefined,
  onFirstView: (depth: number) => void,
  preserveDepth = false,
): StageSelection {
  // 結果と、その結果で選んでいる深さを組で持つ。結果が変わったら描画中に深さ1に戻す
  // (前の結果の深さで1回描画しないように。React の「前の値と比べて状態を直す」の形)
  const [selection, setSelection] = useState({ result, depth: 1, isPreserved: false });
  let current = selection;
  if (selection.result !== result) {
    current = preserveDepth
      ? {
          result,
          depth: Math.max(1, Math.min(selection.depth, reachedOf(result))),
          isPreserved: true,
        }
      : { result, depth: 1, isPreserved: false };
    setSelection(current);
  }
  const depth = Math.min(current.depth, reachedOf(result));

  const select = useCallback(
    (next: number) => {
      setSelection({
        result,
        depth: Math.max(1, Math.min(next, reachedOf(result))),
        isPreserved: false,
      });
    },
    [result],
  );

  // 表示した深さを、結果ごとに覚える(同じ結果で同じ深さを2回送らない)
  const viewed = useRef<{ result: TransformResponse | undefined; depths: Set<number> }>({
    result: undefined,
    depths: new Set(),
  });
  const listener = useRef(onFirstView);
  useEffect(() => {
    listener.current = onFirstView;
  }, [onFirstView]);
  const isPreserved = current.isPreserved;
  useEffect(() => {
    if (result === undefined || depth < 1) {
      return;
    }
    if (viewed.current.result !== result) {
      viewed.current = { result, depths: new Set() };
    }
    if (isPreserved) {
      // 保った深さは、利用者が表示したものではないため数えない(利用者が切り替えたら送る)
      return;
    }
    if (!viewed.current.depths.has(depth)) {
      viewed.current.depths.add(depth);
      listener.current(depth);
    }
  }, [result, depth, isPreserved]);

  return { depth, select };
}
