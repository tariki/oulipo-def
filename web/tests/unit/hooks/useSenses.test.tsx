// 流用元: oulipo-s-7@b2c3771 web/tests/unit/hooks/useSenses.test.tsx
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { describe, expect, it } from 'vitest';

import { ApiError } from '../../../src/api/ApiError';
import { ApiClientProvider } from '../../../src/hooks/apiClientContext';
import { useSenses } from '../../../src/hooks/useSenses';
import type { LemmaKey } from '../../../src/api/types';
import { fakeSenses } from '../../support/fakeTransform';
import { createFakeApi } from '../support/fakeApi';

const CAT: LemmaKey = { lemma: '猫', pos: 'n' };
const CAT_SENSES = (fakeSenses('猫') as { senses: unknown[] }).senses;

function setup(initial: { lemma: LemmaKey | undefined; version: string }) {
  const api = createFakeApi();
  const wrapper = ({ children }: { children: ReactNode }) => (
    <ApiClientProvider client={api.client}>{children}</ApiClientProvider>
  );
  const hook = renderHook(({ lemma, version }) => useSenses(lemma, version).state, {
    wrapper,
    initialProps: initial,
  });
  return { api, ...hook };
}

describe('useSenses', () => {
  it('見出し語が無ければ取りに行かない', () => {
    const { api, result } = setup({ lemma: undefined, version: '1' });

    expect(result.current).toEqual({ status: 'idle' });
    expect(api.getSenses).not.toHaveBeenCalled();
  });

  it('語義の一覧を取り、同じ語を選び直しても取り直さない', async () => {
    const { api, result, rerender } = setup({ lemma: CAT, version: '1' });
    expect(result.current.status).toBe('loading');

    await waitFor(() => {
      expect(result.current).toEqual({ status: 'success', senses: CAT_SENSES });
    });
    rerender({ lemma: undefined, version: '1' });
    rerender({ lemma: CAT, version: '1' });

    expect(result.current.status).toBe('success');
    expect(api.getSenses).toHaveBeenCalledTimes(1);
  });

  it('見出し語と品詞を本文で送る。同じ表記でも品詞が違えば別に取る。描き直しでは取り直さない', async () => {
    const { api, result, rerender } = setup({ lemma: CAT, version: '1' });
    await waitFor(() => {
      expect(result.current.status).toBe('success');
    });
    // 描画のたびに新しいオブジェクトで渡されても取り直さない
    rerender({ lemma: { lemma: '猫', pos: 'n' }, version: '1' });
    expect(api.getSenses).toHaveBeenCalledTimes(1);
    expect(api.getSenses).toHaveBeenCalledWith({ lemma: '猫', pos: 'n' });

    rerender({ lemma: { lemma: '猫', pos: 'v' }, version: '1' });
    await waitFor(() => {
      expect(api.getSenses).toHaveBeenCalledTimes(2);
    });
    expect(api.getSenses).toHaveBeenLastCalledWith({ lemma: '猫', pos: 'v' });
  });

  it('辞書の版が変わったら取り直す', async () => {
    const { api, result, rerender } = setup({ lemma: CAT, version: '1' });
    await waitFor(() => {
      expect(result.current.status).toBe('success');
    });

    rerender({ lemma: CAT, version: '2' });

    await waitFor(() => {
      expect(api.getSenses).toHaveBeenCalledTimes(2);
    });
  });

  it('失敗したら retry で取り直す。取り直している間は前の失敗を出さない', async () => {
    const api = createFakeApi();
    api.getSenses.mockRejectedValueOnce(new ApiError('NETWORK_ERROR'));
    const wrapper = ({ children }: { children: ReactNode }) => (
      <ApiClientProvider client={api.client}>{children}</ApiClientProvider>
    );
    const { result } = renderHook(() => useSenses(CAT, '1'), { wrapper });
    await waitFor(() => {
      expect(result.current.state.status).toBe('error');
    });

    act(() => {
      result.current.retry();
    });

    expect(result.current.state.status).toBe('loading');
    await waitFor(() => {
      expect(result.current.state.status).toBe('success');
    });
    expect(api.getSenses).toHaveBeenCalledTimes(2);
  });

  it('失敗した語を閉じて選び直したら、取り直している間は前の失敗を出さない', async () => {
    const { api, result, rerender } = setup({ lemma: undefined, version: '1' });
    api.getSenses.mockRejectedValueOnce(new ApiError('NETWORK_ERROR'));
    rerender({ lemma: CAT, version: '1' });
    await waitFor(() => {
      expect(result.current.status).toBe('error');
    });

    rerender({ lemma: undefined, version: '1' });
    rerender({ lemma: CAT, version: '1' });

    expect(result.current.status).toBe('loading');
    await waitFor(() => {
      expect(result.current.status).toBe('success');
    });
  });

  it('失敗したら理由を返し、語を選び直すと取り直す', async () => {
    const { api, result, rerender } = setup({ lemma: undefined, version: '1' });
    api.getSenses.mockRejectedValueOnce(new ApiError('LEMMA_NOT_FOUND', { status: 404 }));

    rerender({ lemma: CAT, version: '1' });
    await waitFor(() => {
      expect(result.current.status).toBe('error');
    });
    expect(result.current).toMatchObject({ error: { code: 'LEMMA_NOT_FOUND' } });

    rerender({ lemma: undefined, version: '1' });
    rerender({ lemma: CAT, version: '1' });
    await waitFor(() => {
      expect(result.current.status).toBe('success');
    });
    expect(api.getSenses).toHaveBeenCalledTimes(2);
  });
});
