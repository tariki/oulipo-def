import { useEffect } from 'react';

/** アプリ名(ページの題名の末尾。index.html の title と同じ)。 */
export const APP_NAME = '定義文学メーカー';

/**
 * ページの題名(WCAG 2.4.2)。page を渡すと「page - 定義文学メーカー」、渡さなければアプリ名だけ。
 * 1画面のアプリのため、ページを切り替えても index.html の title のままになるのを防ぐ。
 */
export function useDocumentTitle(page?: string): void {
  useEffect(() => {
    document.title = page === undefined ? APP_NAME : `${page} - ${APP_NAME}`;
  }, [page]);
}
