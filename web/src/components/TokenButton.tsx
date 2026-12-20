// 流用元: oulipo-s-7@b2c3771 web/src/components/NounToken.tsx(ボタンの部分)
import type { ReactNode } from 'react';

import styles from './WordToken.module.css';

interface TokenButtonProps {
  className: string | undefined;
  /** 読み上げ名(機能設計書「語の表示」の表)。 */
  label: string;
  /** ツールチップに出す説明(StageCompareView が data-description から読む)。 */
  description: string;
  /** 強調表示の対応に使う data 属性(data-word-index・data-origin)。 */
  data: Record<`data-${string}`, string | number>;
  children: ReactNode;
}

/** 結果の要素を探すための属性(ロービングタブインデックスとツールチップの対象)。 */
export const TOKEN_SELECTOR = '[data-token]';

/**
 * 結果の中のボタン1つ(前の段の語、表示中の段のまとまり)。状態も操作の処理も持たない。
 * ツールチップ・強調表示・矢印キーの移動は、StageCompareView がパネルでまとめて受ける
 * (10万文字の段では1万個を超えるため、1つずつに状態とツールチップの要素を持たせない)。
 * 定義文のまとまりは行をまたいで折り返すため、button 要素(行の中で折り返せない箱になる)ではなく、
 * role="button" の span にする。Tab では入らず(tabIndex=-1)、パネルのロービングタブインデックスで移る。
 * S+7の NounToken との違い: 上のとおり。
 */
export function TokenButton({ className, label, description, data, children }: TokenButtonProps) {
  return (
    <span
      role="button"
      className={`${styles.token ?? ''} ${className ?? ''}`}
      aria-label={label}
      tabIndex={-1}
      data-token=""
      data-description={description}
      {...data}
    >
      {children}
    </span>
  );
}
