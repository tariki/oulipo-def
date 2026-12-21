// 流用元: oulipo-s-7@b2c3771 web/src/components/WordDetail.tsx
import { type Ref, useEffect, useRef } from 'react';

import type { LineageItem } from '../stages/buildLineage';
import { LineagePanel } from './LineagePanel';
import { SensePicker, type SensePickerState } from './SensePicker';
import styles from './WordDetail.module.css';

/** [P1: F6] 置き換えない指定の操作。 */
export interface ExclusionControl {
  /** 指定の対象の見出し語(すべての段に当てはまることを書く)。 */
  lemma: string;
  isExcluded: boolean;
  /** 指定が上限(200個)に達していて、足せない。 */
  isLimitReached: boolean;
  /**
   * 入力欄の文章か深さが正しくなく、変換し直せない(指定はいまの入力で変換し直すため)。
   * 変換ボタンと同じ条件。
   */
  isInputInvalid: boolean;
  /** 変換中。操作を受け付けない(フォーカスは失わせない)。 */
  isBusy: boolean;
  onToggle: () => void;
}

/** [P1: F7] 語義の選び直し。 */
export interface SenseControl {
  /** 語義の一覧の取得の状態。 */
  state: SensePickerState;
  /** いま使っている語義(選び直した語義、無ければその語の語義)。 */
  selectedSynsetId: string | undefined;
  /** 変換中。選び直しを受け付けない。 */
  isBusy: boolean;
  /** 選び直せない理由(語義の指定が上限に達した、入力欄が正しくない)。 */
  unavailableReason?: string;
  onSelect: (synsetId: string) => void;
  onRetry: () => void;
}

interface WordDetailProps {
  /** 面の見出し(「選んだ語: 猫」「選んだまとまり: ネコ科の動物」)。 */
  title: string;
  /** 選んだものの説明(元の語、置き換えなかった理由など)。 */
  description: string;
  lineage: readonly LineageItem[];
  /** [P1: F6] 置き換えない指定。見出し語のある語のときだけ渡す。 */
  exclusion?: ExclusionControl;
  /** [P1: F7] 語義の選び直し。置き換えない指定をした語には渡さない(除外が優先)。 */
  senses?: SenseControl;
  /** 面を開いたときにフォーカスを移す見出し。 */
  headingRef: Ref<HTMLHeadingElement>;
  onClose: () => void;
}

/**
 * 選んだ語の面([P1] F5〜F7)。置き換えない指定(F6)、語義の選び直し(F7)、系譜(F5)を置く。
 * 結果の下に置く。面の中の Esc で閉じる(フォーカスは画面が元の要素に戻す)。
 * S+7との違い: 置換経路の代わりに系譜。指定は見出し語単位。見出しと説明は画面が作って渡す。
 */
export function WordDetail({
  title,
  description,
  lineage,
  exclusion,
  senses,
  headingRef,
  onClose,
}: WordDetailProps) {
  const sectionRef = useRef<HTMLElement>(null);
  // 面の中で Esc を押したら閉じる(面の中のどの部品にフォーカスがあっても)
  useEffect(() => {
    const section = sectionRef.current;
    if (section === null) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
      }
    };
    section.addEventListener('keydown', handleKeyDown);
    return () => {
      section.removeEventListener('keydown', handleKeyDown);
    };
  }, [onClose]);
  return (
    <section className={styles.detail} aria-labelledby="word-detail-heading" ref={sectionRef}>
      <div className={styles.header}>
        <h2 id="word-detail-heading" className={styles.heading} ref={headingRef} tabIndex={-1}>
          {title}
        </h2>
        <button type="button" className={styles.close} onClick={onClose}>
          閉じる
        </button>
      </div>
      {description !== '' && <p className={styles.description}>{description}</p>}
      {exclusion !== undefined && <ExclusionToggle control={exclusion} />}
      {senses !== undefined && (
        <SensePicker
          state={senses.state}
          selectedSynsetId={senses.selectedSynsetId}
          isBusy={senses.isBusy}
          unavailableReason={senses.unavailableReason}
          onSelect={senses.onSelect}
          onRetry={senses.onRetry}
        />
      )}
      {lineage.length > 0 && <LineagePanel items={lineage} />}
    </section>
  );
}

/** 置き換えない指定の切り替え。指定は見出し語単位で、すべての段に当てはまる(機能設計書「選んだ語の面」)。 */
function ExclusionToggle({ control }: { control: ExclusionControl }) {
  const { lemma, isExcluded, isLimitReached, isInputInvalid, isBusy, onToggle } = control;
  const isUnavailable = isBusy || isLimitReached || isInputInvalid;
  return (
    <div className={styles.actions}>
      <button
        type="button"
        className={styles.toggle}
        aria-disabled={isUnavailable}
        aria-describedby="exclusion-note"
        onClick={() => {
          if (!isUnavailable) {
            onToggle();
          }
        }}
      >
        {isExcluded ? '置き換える(指定を外す)' : 'この見出し語は置き換えない'}
      </button>
      <p id="exclusion-note" className={styles.note}>
        {noteOf(control, lemma)}
      </p>
    </div>
  );
}

function noteOf(control: ExclusionControl, lemma: string): string {
  if (control.isInputInvalid) {
    return '入力欄の文章か深さを直すと、指定を変えられます';
  }
  if (control.isLimitReached) {
    return '置き換えない指定は200個までです';
  }
  return `この指定は、すべての段の「${lemma}」に当てはまります`;
}
