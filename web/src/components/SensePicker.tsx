// 流用元: oulipo-s-7@b2c3771 web/src/components/SensePicker.tsx
import { useId } from 'react';

import type { SenseItem } from '../api/types';
import styles from './SensePicker.module.css';

/** 語義の一覧の状態(取得は画面が行い、表示に要る分だけを受け取る)。 */
export type SensePickerState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'success'; senses: readonly SenseItem[] };

interface SensePickerProps {
  state: SensePickerState;
  /** いま使っている語義の概念ID。 */
  selectedSynsetId: string | undefined;
  /** 変換中。選び直しを受け付けない(ラジオボタンのフォーカスは失わせない)。 */
  isBusy: boolean;
  /**
   * 選び直せない理由(語義の指定が上限に達した、入力欄が正しくない)。あれば説明を出し、選び直しを
   * 受け付けない。
   */
  unavailableReason?: string;
  onSelect: (synsetId: string) => void;
  /** 一覧を取れなかったときに取り直す。 */
  onRetry: () => void;
}

/**
 * 語義の選び直し([P1: F7])。語義ごとに見出し語と定義文を出し、選ぶとその語義で置き換え直す。
 * 自動では選ばれない語義(定義文に置換先から除外する語を含む)も出して選べるようにし、印で示す。
 * S+7との違い: 自動では選ばれない語義の印。定義文は必ずある。
 */
export function SensePicker({
  state,
  selectedSynsetId,
  isBusy,
  unavailableReason,
  onSelect,
  onRetry,
}: SensePickerProps) {
  const isUnavailable = isBusy || unavailableReason !== undefined;
  const name = useId();
  if (state.status === 'loading') {
    return <p className={styles.message}>語義の一覧を読み込んでいます…</p>;
  }
  if (state.status === 'error') {
    return (
      <div className={styles.failed}>
        <p className={styles.error} role="alert">
          {state.message}
        </p>
        <button type="button" className={styles.retry} onClick={onRetry}>
          もう一度読み込む
        </button>
      </div>
    );
  }
  return (
    <fieldset className={styles.picker}>
      <legend className={styles.legend}>語義を選び直す</legend>
      {state.senses.length === 1 && <p className={styles.message}>この語の語義は1つだけです。</p>}
      {selectedSynsetId === undefined && (
        <p className={styles.message}>
          この語は置き換わっていません。語義を選ぶと、その語義の定義文で置き換えを試します。
        </p>
      )}
      {unavailableReason !== undefined && <p className={styles.message}>{unavailableReason}</p>}
      {state.senses.map((sense, i) => (
        <label key={sense.synsetId} className={styles.option} htmlFor={`${name}-${String(i)}`}>
          <input
            id={`${name}-${String(i)}`}
            type="radio"
            name={name}
            value={sense.synsetId}
            checked={sense.synsetId === selectedSynsetId}
            aria-disabled={isUnavailable}
            onChange={() => {
              if (!isUnavailable) {
                onSelect(sense.synsetId);
              }
            }}
          />
          <span className={styles.lemmas}>{sense.lemmas.join('・')}</span>
          <span className={styles.definition}>
            {sense.definition === '' ? '(定義文なし)' : sense.definition}
          </span>
          {!sense.autoSelectable && (
            <span className={styles.manual}>自動では選ばれない語義(選べば使えます)</span>
          )}
        </label>
      ))}
    </fieldset>
  );
}
