import { renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { useDocumentTitle } from '../../../src/hooks/useDocumentTitle';

interface Props {
  page?: string;
}

describe('useDocumentTitle', () => {
  it('ページ名を付けた題名にし、ページ名が無ければアプリ名だけにする', () => {
    const initialProps: Props = { page: 'このアプリについて' };
    const { rerender } = renderHook(
      ({ page }: Props) => {
        useDocumentTitle(page);
      },
      { initialProps },
    );
    expect(document.title).toBe('このアプリについて - 定義文学メーカー');

    rerender({});
    expect(document.title).toBe('定義文学メーカー');
  });
});
