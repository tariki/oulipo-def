import { Component, type ReactNode } from 'react';

import styles from './StatusBanner.module.css';

interface ErrorBoundaryProps {
  /** 描画に失敗したときに出す文言。 */
  message: string;
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

/**
 * 描画中の例外を受け止め、画面を真っ白にせずに文言を出す(想定外の形の応答など。機能設計書
 * 「エラーの分類」の想定外のエラー)。React の仕組み上、クラスで書く(関数とフックだけを使う規約の例外)。
 * 例外の中身は表示に使わない。
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  override state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  override render() {
    if (this.state.hasError) {
      return (
        <p className={styles.error} role="alert">
          {this.props.message}
        </p>
      );
    }
    return this.props.children;
  }
}
