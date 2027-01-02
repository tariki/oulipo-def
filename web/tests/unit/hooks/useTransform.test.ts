// 流用元: oulipo-s-7@b2c3771 web/tests/unit/hooks/useTransform.test.ts
import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from '../../../src/api/ApiError';
import type { TransformResponse } from '../../../src/api/types';
import {
  MAX_EXCLUDED_LEMMAS,
  MAX_SENSE_OVERRIDES,
  SLOW_THRESHOLD_MS,
  type SettledTransform,
  useTransform,
} from '../../../src/hooks/useTransform';
import { CAT_SECOND_SENSE } from '../../support/fakeTransform';
import { createFakeApi, starting, transformResponse } from '../support/fakeApi';

beforeEach(() => {
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

async function settle() {
  await act(() => vi.advanceTimersByTimeAsync(0));
}

function setup(api = createFakeApi()) {
  const settled: SettledTransform[] = [];
  const hook = renderHook(() => useTransform(api.client, (s) => settled.push(s)));
  return { api, settled, ...hook };
}

describe('useTransform', () => {
  it('深さの初期値は3', () => {
    const { result } = setup();

    expect(result.current.depth).toBe(3);
  });

  it('確認中 → 入力待ち → 変換中 → 結果表示', async () => {
    const { api, result, settled } = setup();
    expect(result.current.state.status).toBe('checking');
    await settle();
    expect(result.current.state).toEqual({ status: 'idle' });

    act(() => {
      result.current.setText('吾輩は猫である。');
      result.current.setDepth(5);
    });
    act(() => {
      result.current.submit();
    });
    expect(result.current.state.status).toBe('loading');
    await settle();

    expect(api.transform).toHaveBeenCalledWith({ text: '吾輩は猫である。', depth: 5 });
    expect(result.current.state.status).toBe('success');
    expect(settled).toEqual([
      expect.objectContaining({
        ok: true,
        request: { text: '吾輩は猫である。', depth: 5 },
      }),
    ]);
  });

  it('変換が1秒を超えたら isSlow になる', async () => {
    const api = createFakeApi();
    let resolve: (value: TransformResponse) => void = () => undefined;
    api.transform.mockImplementation(() => new Promise((r) => (resolve = r)));
    const { result } = setup(api);
    await settle();
    act(() => {
      result.current.setText('猫');
      result.current.submit();
    });

    await act(() => vi.advanceTimersByTimeAsync(SLOW_THRESHOLD_MS - 1));
    expect(result.current.isSlow).toBe(false);
    await act(() => vi.advanceTimersByTimeAsync(1));
    expect(result.current.isSlow).toBe(true);

    await act(async () => {
      resolve(transformResponse('猫', 3));
      await Promise.resolve();
    });
    expect(result.current.isSlow).toBe(false);
  });

  it('変換中にもう一度押しても送らない(二重送信の防止)', async () => {
    const { api, result } = setup();
    await settle();
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
      result.current.submit();
    });
    await settle();

    expect(api.transform).toHaveBeenCalledTimes(1);
  });

  it('確認中に押した操作を保持し、準備ができ次第変換する', async () => {
    const api = createFakeApi();
    api.getMeta.mockRejectedValueOnce(starting());
    const { result } = setup(api);
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
    });
    expect(result.current.hasPendingRequest).toBe(true);
    await settle();
    expect(result.current.state.status).toBe('starting');
    expect(api.transform).not.toHaveBeenCalled();

    await act(() => vi.advanceTimersByTimeAsync(1_000));

    expect(api.transform).toHaveBeenCalledWith({ text: '猫', depth: 3 });
    expect(result.current.hasPendingRequest).toBe(false);
    expect(result.current.state.status).toBe('success');
  });

  it('待っている間に入力を変えたら、保持した操作を捨てる', async () => {
    const api = createFakeApi();
    api.getMeta.mockRejectedValueOnce(starting());
    const { result } = setup(api);
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
    });
    act(() => {
      result.current.setDepth(4);
    });
    expect(result.current.hasPendingRequest).toBe(false);

    await act(() => vi.advanceTimersByTimeAsync(2_000));

    expect(api.transform).not.toHaveBeenCalled();
    expect(result.current.state.status).toBe('idle');
  });

  it('20秒たっても準備できなければ、保持した操作を捨てて失敗にする', async () => {
    const api = createFakeApi();
    api.getMeta.mockRejectedValue(starting());
    const { result, settled } = setup(api);
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
    });

    await act(() => vi.advanceTimersByTimeAsync(20_000));

    expect(result.current.state.status).toBe('error');
    expect(result.current.hasPendingRequest).toBe(false);
    expect(settled).toEqual([expect.objectContaining({ ok: false })]);
    expect(api.transform).not.toHaveBeenCalled();
  });

  it('変換が503なら準備中に戻り、準備ができたら同じ操作をやり直す', async () => {
    const api = createFakeApi();
    api.transform.mockRejectedValueOnce(starting());
    const { result, settled } = setup(api);
    await settle();
    api.getMeta.mockRejectedValueOnce(starting());
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
    });
    await settle();
    expect(result.current.state.status).toBe('starting');
    expect(settled).toEqual([]); // 再試行の間は数えない

    await act(() => vi.advanceTimersByTimeAsync(2_000));

    expect(api.transform).toHaveBeenCalledTimes(2);
    expect(result.current.state.status).toBe('success');
    expect(settled).toHaveLength(1);
  });

  it('失敗しても入力は残る', async () => {
    const api = createFakeApi();
    api.transform.mockRejectedValueOnce(new ApiError('INTERNAL_ERROR', { status: 500 }));
    const { result, settled } = setup(api);
    await settle();
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
    });
    await settle();

    expect(result.current.state.status).toBe('error');
    expect(result.current.text).toBe('猫');
    expect(settled).toEqual([expect.objectContaining({ ok: false })]);
  });

  it('結果の表示中に文章を編集したら、古い結果を薄く残して入力待ちに戻る', async () => {
    const { result } = setup();
    await settle();
    act(() => {
      result.current.setText('吾輩は猫である。');
    });
    act(() => {
      result.current.submit();
    });
    await settle();

    act(() => {
      result.current.setText('吾輩は犬である。');
    });

    expect(result.current.state).toEqual({
      status: 'idle',
      staleResult: transformResponse('吾輩は猫である。', 3),
    });
  });

  it('変換中に深さが変わったら、届いた結果を古いものとして扱う(入力欄の深さと食い違うため)', async () => {
    const { result } = setup();
    await settle();
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
      result.current.setDepth(5);
    });
    await settle();

    expect(result.current.state).toEqual({
      status: 'idle',
      staleResult: transformResponse('猫', 3),
    });
  });

  it('変換中に文章が変わったら、届いた結果を古いものとして扱う', async () => {
    const { result } = setup();
    await settle();
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
      result.current.setText('犬');
    });
    await settle();

    expect(result.current.state).toEqual({
      status: 'idle',
      staleResult: transformResponse('猫', 3),
    });
  });

  it('meta の確認に失敗したら失敗を表示し、押せば変換を試す', async () => {
    const api = createFakeApi();
    api.getMeta.mockRejectedValue(new ApiError('NETWORK_ERROR'));
    const { result } = setup(api);
    await settle();
    expect(result.current.state.status).toBe('error');

    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
    });
    await settle();

    expect(result.current.state.status).toBe('success');
  });
});

describe('useTransform(検証の指摘への対応)', () => {
  it('時間切れの後に押すと、変換のリクエストを送る', async () => {
    const api = createFakeApi();
    api.getMeta.mockRejectedValue(starting());
    const { result } = setup(api);
    await act(() => vi.advanceTimersByTimeAsync(20_000));
    expect(result.current.readiness.status).toBe('timedOut');

    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
    });
    await settle();

    expect(api.transform).toHaveBeenCalledTimes(1);
    expect(result.current.state.status).toBe('success');
  });

  it('時間切れの後に文章を編集したら、エラーの表示を消して入力待ちに戻る', async () => {
    const api = createFakeApi();
    api.getMeta.mockRejectedValue(starting());
    const { result } = setup(api);
    await act(() => vi.advanceTimersByTimeAsync(20_000));
    expect(result.current.state.status).toBe('error');

    act(() => {
      result.current.setText('猫');
    });

    expect(result.current.state.status).toBe('idle');
  });

  it('変換中に入力を変えてから503が返ったら、古い操作を保持しない', async () => {
    const api = createFakeApi();
    let reject: (error: unknown) => void = () => undefined;
    api.transform.mockImplementationOnce(() => new Promise((_, r) => (reject = r)));
    const { result } = setup(api);
    await settle();
    act(() => {
      result.current.setText('猫');
    });
    act(() => {
      result.current.submit();
    });
    act(() => {
      result.current.setDepth(2);
    });

    api.getMeta.mockRejectedValueOnce(starting());
    await act(async () => {
      reject(starting());
      await Promise.resolve();
    });
    await act(() => vi.advanceTimersByTimeAsync(3_000));

    expect(result.current.hasPendingRequest).toBe(false);
    expect(api.transform).toHaveBeenCalledTimes(1); // n=7 の操作を送り直さない
  });

  it('変換し直している間も、直前の結果を残す', async () => {
    const api = createFakeApi();
    const { result } = setup(api);
    await settle();
    act(() => {
      result.current.setText('吾輩は猫である。');
    });
    act(() => {
      result.current.submit();
    });
    await settle();
    api.transform.mockImplementationOnce(() => new Promise(() => undefined));

    act(() => {
      result.current.setDepth(5);
    });
    act(() => {
      result.current.submit();
    });

    expect(result.current.state).toEqual({
      status: 'loading',
      previousResult: transformResponse('吾輩は猫である。', 3),
    });
  });
});

describe('useTransform(置き換えない指定、P1: F6)', () => {
  const CAT = { lemma: '猫', pos: 'n' } as const;

  async function transformed(api = createFakeApi()) {
    const hook = setup(api);
    await settle();
    act(() => {
      hook.result.current.setText('猫と名前。');
    });
    act(() => {
      hook.result.current.submit();
    });
    await settle();
    return hook;
  }

  it('指定を切り替えるとすぐ変換し直し、外すと項目ごと省く。きっかけは spec', async () => {
    const { api, result, settled } = await transformed();

    act(() => {
      result.current.toggleExclusion(CAT);
    });
    await settle();
    expect(api.transform).toHaveBeenLastCalledWith({
      text: '猫と名前。',
      depth: 3,
      excludedLemmas: [CAT],
    });
    expect(result.current.excludedLemmas).toEqual([CAT]);
    expect(settled.at(-1)).toMatchObject({ ok: true, trigger: 'spec' });

    act(() => {
      result.current.toggleExclusion(CAT);
    });
    await settle();
    expect(api.transform).toHaveBeenLastCalledWith({ text: '猫と名前。', depth: 3 });
    expect(result.current.excludedLemmas).toEqual([]);
  });

  it('深さを変えて変換し直しても指定を保ち、本文を編集したら消す', async () => {
    const { api, result, settled } = await transformed();
    act(() => {
      result.current.toggleExclusion(CAT);
    });
    await settle();

    act(() => {
      result.current.setDepth(5);
    });
    act(() => {
      result.current.submit();
    });
    await settle();
    expect(api.transform).toHaveBeenLastCalledWith({
      text: '猫と名前。',
      depth: 5,
      excludedLemmas: [CAT],
    });
    expect(settled.at(-1)).toMatchObject({ trigger: 'submit' });

    act(() => {
      result.current.setText('猫。');
    });
    expect(result.current.excludedLemmas).toEqual([]);
  });

  it('辞書に無いため使われなかった指定は消す', async () => {
    const { result } = await transformed();
    const unknown = { lemma: '辞書に無い語', pos: 'n' } as const;

    act(() => {
      result.current.toggleExclusion(unknown);
    });
    await settle();

    expect(result.current.excludedLemmas).toEqual([]);
    expect(result.current.state.status).toBe('success');
  });

  it('辞書の版が変わったら、指定を消して、指定なしで1回だけ変換し直す', async () => {
    const api = createFakeApi();
    const { result, settled } = await transformed(api);
    act(() => {
      result.current.toggleExclusion(CAT);
    });
    await settle();

    const response = transformResponse('猫と名前。', 3);
    api.transform.mockResolvedValueOnce({
      ...response,
      meta: { ...response.meta, dictionaryVersion: '2027.01.0' },
    });
    act(() => {
      result.current.submit();
    });
    await settle();
    await settle();

    expect(result.current.excludedLemmas).toEqual([]);
    expect(api.transform).toHaveBeenLastCalledWith({ text: '猫と名前。', depth: 3 });
    expect(settled.at(-1)?.request).toEqual({ text: '猫と名前。', depth: 3 });
  });

  it('指定の変更による変換が準備中(503)なら、準備ができ次第、同じきっかけ(spec)でやり直す', async () => {
    const api = createFakeApi();
    const { result, settled } = await transformed(api);
    api.transform.mockRejectedValueOnce(starting());

    act(() => {
      result.current.toggleExclusion(CAT);
    });
    await settle();
    expect(result.current.hasPendingRequest).toBe(true);
    await act(() => vi.advanceTimersByTimeAsync(1_500));

    expect(api.transform).toHaveBeenLastCalledWith({
      text: '猫と名前。',
      depth: 3,
      excludedLemmas: [CAT],
    });
    expect(settled.at(-1)).toMatchObject({ ok: true, trigger: 'spec' });
  });

  it('変換中は指定を変えない(二重送信の防止)。200個を超える指定は足さない', async () => {
    const api = createFakeApi();
    const { result } = await transformed(api);
    api.transform.mockImplementationOnce(() => new Promise(() => undefined));
    act(() => {
      result.current.submit();
    });

    act(() => {
      result.current.toggleExclusion(CAT);
    });

    expect(result.current.excludedLemmas).toEqual([]);
    expect(MAX_EXCLUDED_LEMMAS).toBe(200);
  });
});

describe('useTransform(語義の指定、P1: F7)', () => {
  const CAT = { lemma: '猫', pos: 'n' } as const;

  async function transformed(api = createFakeApi()) {
    const hook = setup(api);
    await settle();
    act(() => {
      hook.result.current.setText('猫と名前。');
    });
    act(() => {
      hook.result.current.submit();
    });
    await settle();
    return hook;
  }

  it('語義を選ぶとすぐ変換し直し、同じ見出し語を選び直したら置き換える。除外と一緒に送る', async () => {
    const { api, result, settled } = await transformed();

    act(() => {
      result.current.overrideSense(CAT, CAT_SECOND_SENSE);
    });
    await settle();
    expect(api.transform).toHaveBeenLastCalledWith({
      text: '猫と名前。',
      depth: 3,
      senseOverrides: [{ ...CAT, synsetId: CAT_SECOND_SENSE }],
    });
    expect(settled.at(-1)).toMatchObject({ ok: true, trigger: 'spec' });

    act(() => {
      result.current.overrideSense(CAT, '10000001-n');
    });
    await settle();
    expect(result.current.senseOverrides).toEqual([{ ...CAT, synsetId: '10000001-n' }]);

    act(() => {
      result.current.toggleExclusion({ lemma: '名前', pos: 'n' });
    });
    await settle();
    expect(api.transform).toHaveBeenLastCalledWith({
      text: '猫と名前。',
      depth: 3,
      excludedLemmas: [{ lemma: '名前', pos: 'n' }],
      senseOverrides: [{ ...CAT, synsetId: '10000001-n' }],
    });
  });

  it('深さを変えても保ち、本文を編集したら消す。使えなかった指定は消す', async () => {
    const { api, result } = await transformed();
    act(() => {
      result.current.overrideSense(CAT, CAT_SECOND_SENSE);
    });
    await settle();

    act(() => {
      result.current.setDepth(5);
    });
    act(() => {
      result.current.submit();
    });
    await settle();
    expect(api.transform).toHaveBeenLastCalledWith(
      expect.objectContaining({
        depth: 5,
        senseOverrides: [{ ...CAT, synsetId: CAT_SECOND_SENSE }],
      }),
    );

    // その見出し語の語義でない概念は、使われずに消える
    act(() => {
      result.current.overrideSense({ lemma: '名前', pos: 'n' }, '99999999-n');
    });
    await settle();
    expect(result.current.senseOverrides).toEqual([{ ...CAT, synsetId: CAT_SECOND_SENSE }]);

    act(() => {
      result.current.setText('猫。');
    });
    expect(result.current.senseOverrides).toEqual([]);
  });

  it('辞書の版が変わったら、語義の指定も消して指定なしで変換し直す', async () => {
    const api = createFakeApi();
    const { result } = await transformed(api);
    act(() => {
      result.current.overrideSense(CAT, CAT_SECOND_SENSE);
    });
    await settle();

    const response = transformResponse('猫と名前。', 3);
    api.transform.mockResolvedValueOnce({
      ...response,
      meta: { ...response.meta, dictionaryVersion: '2027.01.0' },
    });
    act(() => {
      result.current.submit();
    });
    await settle();
    await settle();

    expect(result.current.senseOverrides).toEqual([]);
    expect(api.transform).toHaveBeenLastCalledWith({ text: '猫と名前。', depth: 3 });
    expect(MAX_SENSE_OVERRIDES).toBe(200);
  });
});
