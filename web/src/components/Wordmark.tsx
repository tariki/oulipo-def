// 流用元: oulipo-s-7@b2c3771 web/src/components/Wordmark.tsx
import styles from './Wordmark.module.css';

/**
 * 見出しの帯の「定義」(プロダクト要求定義書「画面の見た目」)。ウェブフォントを読み込まずに済むよう、
 * 端末の字体の極太の文字を SVG に置き、枠いっぱいに広げる。色は文字色に従う。
 * S+7との違い: S+7は線で描いた「S+7」。漢字は線で描くと読みにくいため、文字を置く。
 */
export function Wordmark() {
  return (
    <svg className={styles.wordmark} viewBox="0 0 280 160" role="img" aria-label="定義文学メーカー">
      <text
        x="0"
        y="138"
        textLength="280"
        lengthAdjust="spacingAndGlyphs"
        fill="currentColor"
        fontSize="148"
        fontWeight="900"
        fontFamily="var(--font-body)"
      >
        定義
      </text>
    </svg>
  );
}
