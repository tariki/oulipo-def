// 流用元: oulipo-s-7@b2c3771 web/src/components/Wordmark.tsx
import styles from './Wordmark.module.css';

/** 枠の幅と、各行の文字を広げる幅(lengthAdjust で幅いっぱいにそろえる)。 */
const WIDTH = 560;

/**
 * 見出しの帯の「Littérature définitionnelle」(プロダクト要求定義書「画面の見た目」。ウリポの手法の名前)。
 * ウェブフォントを読み込まずに済むよう、端末の字体の極太の文字を SVG に置き、2行とも枠の幅いっぱいに
 * 広げる。色は文字色に従う。読み上げ名は日本語のアプリ名。
 * S+7との違い: S+7は線で描いた「S+7」。長い文字列のため、線で描かずに文字を置く。
 */
export function Wordmark() {
  return (
    <svg
      className={styles.wordmark}
      viewBox={`0 0 ${String(WIDTH)} 160`}
      role="img"
      aria-label="定義文学メーカー"
    >
      <text x="0" y="70" textLength={WIDTH} lengthAdjust="spacingAndGlyphs" fill="currentColor">
        Littérature
      </text>
      <text x="0" y="148" textLength={WIDTH} lengthAdjust="spacingAndGlyphs" fill="currentColor">
        définitionnelle
      </text>
    </svg>
  );
}
