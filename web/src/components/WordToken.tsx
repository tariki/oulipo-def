// 流用元: oulipo-s-7@b2c3771 web/src/components/NounToken.tsx
import type { WordSegment } from '../api/types';
import { TokenButton } from './TokenButton';
import styles from './WordToken.module.css';

interface WordTokenProps {
  segment: WordSegment;
  /** 古い結果(文章を編集した後)なら選べなくする。 */
  isSelectable: boolean;
}

interface Appearance {
  className: string | undefined;
  mark: string | null;
  /** 読み上げ名(機能設計書「語の表示」の表)。null ならボタンにしない。 */
  label: string | null;
  /** ツールチップに出す説明。 */
  description: string;
}

function appearanceOf(segment: WordSegment): Appearance {
  const { text } = segment;
  switch (segment.status) {
    case 'replaced':
      return {
        className: styles.replaced,
        mark: null,
        label: `${text}、定義文に置き換え`,
        description: '定義文に置き換え',
      };
    case 'cannot_inflect':
      return {
        className: styles.unchanged,
        mark: '×',
        label: `${text}、置き換えなし、活用を合わせられない`,
        description: '置き換えなし: 定義文の末尾を、この語の活用形に合わせられません',
      };
    case 'no_usable_sense':
      return {
        className: styles.unchanged,
        mark: '・',
        label: `${text}、置き換えなし、使える語義が無い`,
        description: '置き換えなし: 自動で選べる語義がありません',
      };
    case 'excluded':
      return {
        className: styles.excluded,
        mark: null,
        label: `${text}、置き換えない指定`,
        description: '置き換えない指定',
      };
    case 'not_in_dictionary':
      return { className: styles.notInDictionary, mark: null, label: null, description: '' };
    case 'unexpanded':
      // 最も深い段の語(前の段には出ない)
      return { className: undefined, mark: null, label: null, description: '' };
  }
}

/** 語の状態の説明(ツールチップと、選んだ語の面で使う。辞書に無い語などは空)。 */
export function statusDescriptionOf(segment: WordSegment): string {
  return appearanceOf(segment).description;
}

/**
 * 前の段の語1つ(F4)。色に加えて下線の種類と印で状態を示す(機能設計書「語の表示」)。
 * 辞書に無い語以外はボタンにし、ホバー・フォーカス・タップで状態の説明を出す(StageCompareView)。
 * S+7の NounToken との違い: 状態と文言、表示する文字は語そのもの(置き換え後は表示中の段に出す)。
 */
export function WordToken({ segment, isSelectable }: WordTokenProps) {
  const appearance = appearanceOf(segment);
  const mark =
    appearance.mark === null ? null : (
      <span className={styles.mark} aria-hidden="true">
        {appearance.mark}
      </span>
    );
  if (appearance.label === null || !isSelectable) {
    return (
      <span className={appearance.className} data-word-index={segment.wordIndex}>
        {segment.text}
        {mark}
      </span>
    );
  }
  return (
    <TokenButton
      className={appearance.className}
      label={appearance.label}
      description={appearance.description}
      data={{ 'data-word-index': segment.wordIndex }}
    >
      {segment.text}
      {mark}
    </TokenButton>
  );
}
