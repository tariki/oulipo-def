import { act, renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import type { TransformResponse } from '../../../src/api/types';
import { useStageSelection } from '../../../src/hooks/useStageSelection';
import { transformResponse } from '../support/fakeApi';

function setup(initial: TransformResponse | undefined) {
  const onFirstView = vi.fn<(depth: number) => void>();
  const hook = renderHook(
    ({ result }: { result: TransformResponse | undefined }) =>
      useStageSelection(result, onFirstView),
    { initialProps: { result: initial } },
  );
  return { ...hook, onFirstView };
}

describe('useStageSelection', () => {
  it('結果が無ければ深さ0で、stage_view を送らない', () => {
    const { result, onFirstView } = setup(undefined);

    expect(result.current.depth).toBe(0);
    expect(onFirstView).not.toHaveBeenCalled();
  });

  it('結果が届いたら深さ1を表示し、深さ1の表示を1回知らせる', () => {
    const { result, onFirstView } = setup(transformResponse('猫', 3));

    expect(result.current.depth).toBe(1);
    expect(onFirstView.mock.calls).toEqual([[1]]);
  });

  it('段を切り替えると、深さごとに最初の1回だけ知らせる', () => {
    const { result, onFirstView } = setup(transformResponse('猫', 3));

    act(() => {
      result.current.select(3);
    });
    act(() => {
      result.current.select(1);
    });
    act(() => {
      result.current.select(3);
    });

    expect(result.current.depth).toBe(3);
    expect(onFirstView.mock.calls).toEqual([[1], [3]]);
  });

  it('作れた範囲の外は、端の段にする', () => {
    const { result } = setup(transformResponse('猫', 2));

    act(() => {
      result.current.select(5);
    });
    expect(result.current.depth).toBe(2);
    act(() => {
      result.current.select(0);
    });
    expect(result.current.depth).toBe(1);
  });

  it('新しい結果が届いたら深さ1に戻し、改めて知らせる', () => {
    const { result, rerender, onFirstView } = setup(transformResponse('猫', 3));
    act(() => {
      result.current.select(2);
    });

    rerender({ result: transformResponse('猫', 3) });

    expect(result.current.depth).toBe(1);
    expect(onFirstView.mock.calls).toEqual([[1], [2], [1]]);
  });

  it('同じ結果で描き直しても、深さを保ち、知らせ直さない', () => {
    const first = transformResponse('猫', 3);
    const { result, rerender, onFirstView } = setup(first);
    act(() => {
      result.current.select(2);
    });

    rerender({ result: first });

    expect(result.current.depth).toBe(2);
    expect(onFirstView).toHaveBeenCalledTimes(2);
  });

  it('深さ1で打ち切った結果(深さ0だけ)は深さ0で、知らせない', () => {
    const { result, onFirstView } = setup(transformResponse('猫', 3, { maxStageChars: 1 }));

    expect(result.current.depth).toBe(0);
    expect(onFirstView).not.toHaveBeenCalled();
  });
});
