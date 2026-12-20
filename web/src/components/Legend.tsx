// 流用元: oulipo-s-7@b2c3771 web/src/components/Legend.tsx
import styles from './Legend.module.css';
import tokenStyles from './WordToken.module.css';

/**
 * 語の表示の凡例(機能設計書「語の表示」)。色に加えて下線の種類と印で区別する。
 * S+7との違い: このアプリの語の状態と、定義文のまとまり。
 */
export function Legend() {
  return (
    <dl className={styles.legend} aria-label="語の表示の凡例">
      <div>
        <dt>
          <span className={tokenStyles.replaced}>語</span>
        </dt>
        <dd>置き換えた語と、その定義文のまとまり(実線)</dd>
      </div>
      <div>
        <dt>
          <span className={tokenStyles.unchanged}>
            語<span className={tokenStyles.mark}>×</span>
          </span>
        </dt>
        <dd>活用を合わせられず置き換えなかった語</dd>
      </div>
      <div>
        <dt>
          <span className={tokenStyles.unchanged}>
            語<span className={tokenStyles.mark}>・</span>
          </span>
        </dt>
        <dd>使える語義が無く置き換えなかった語</dd>
      </div>
      <div>
        <dt>
          <span className={tokenStyles.notInDictionary}>語</span>
        </dt>
        <dd>辞書に無い語(点線)</dd>
      </div>
    </dl>
  );
}
