// 流用元: oulipo-s-7@b2c3771 web/src/components/NInput.tsx
import { useId, useState } from 'react';

import styles from './Controls.module.css';

interface DepthInputProps {
  value: number;
  min: number;
  max: number;
  onChange: (depth: number) => void;
}

/**
 * 深さを数値に直す。全角数字は半角に直す。空や数字でなければ NaN
 * (範囲外の値・小数もそのまま返し、呼び出し側で判定する)。
 */
export function parseDepth(raw: string): number {
  const normalized = raw
    .trim()
    .replace(/[０-９]/g, (digit) => String.fromCharCode(digit.charCodeAt(0) - 0xfee0));
  return normalized === '' ? Number.NaN : Number(normalized);
}

/** 深さが整数で範囲内か。 */
export function isValidDepth(depth: number, min: number, max: number): boolean {
  return Number.isInteger(depth) && depth >= min && depth <= max;
}

/**
 * 深さの入力(F3)。範囲外なら知らせる(変換ボタンは呼び出し側で押せなくする)。
 * S+7の NInput との違い: 名前と文言、全角数字を受け付ける(type="text" と inputMode="numeric")。
 */
export function DepthInput({ value, min, max, onChange }: DepthInputProps) {
  const id = useId();
  const isValid = isValidDepth(value, min, max);
  // 入力したままの文字(全角数字や小数も、直さずに見せる)。外から値が変わったら合わせる
  const [raw, setRaw] = useState(String(value));
  if (parseDepth(raw) !== value && !(Number.isNaN(value) && Number.isNaN(parseDepth(raw)))) {
    setRaw(Number.isNaN(value) ? '' : String(value));
  }
  return (
    <div className={styles.depthField}>
      <label htmlFor={id}>深さ</label>
      <input
        id={id}
        className={styles.depthInput}
        // 全角数字を受け付けるため type="text" にする(type="number" は全角数字を空として渡す)
        type="text"
        inputMode="numeric"
        autoComplete="off"
        value={raw}
        aria-invalid={!isValid}
        aria-describedby={isValid ? undefined : `${id}-error`}
        onChange={(event) => {
          setRaw(event.target.value);
          onChange(parseDepth(event.target.value));
        }}
      />
      {!isValid && (
        <span id={`${id}-error`} className={styles.error} role="alert">
          深さは{min}〜{max}の整数で指定してください
        </span>
      )}
    </div>
  );
}
