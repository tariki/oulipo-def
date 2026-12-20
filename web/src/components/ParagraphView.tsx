// 流用元: oulipo-s-7@b2c3771 web/src/components/ParagraphView.tsx
import { type CSSProperties, Fragment, memo } from 'react';

import type { WordSegment } from '../api/types';
import type { Chunk } from '../stages/groupChunks';
import type { Paragraph } from '../stages/splitParagraphs';
import { DefinitionChunk } from './DefinitionChunk';
import styles from './StageCompareView.module.css';
import { WordToken } from './WordToken';

type ParagraphViewProps = {
  isSelectable: boolean;
} & (
  | {
      /** 表示中の段: 定義文のまとまりと、引き継いだ文字列。 */
      side: 'current';
      paragraph: Paragraph<Chunk>;
      /** まとまりの元の語(前の段の語を wordIndex で引く)。 */
      previousWords: ReadonlyMap<number, WordSegment>;
    }
  | {
      /** 前の段: 状態ごとに表示する語と、文字列。 */
      side: 'previous';
      paragraph: Paragraph<WordSegment>;
    }
);

/** 段落の文字数(描画を省いている間の高さの見積もりに使う。CSS の --chars)。 */
function sizeStyleOf(paragraph: Paragraph<{ text: string }>): CSSProperties {
  const chars = paragraph.items.reduce(
    (sum, item) => sum + (typeof item === 'string' ? item.length : item.text.length),
    0,
  );
  return { '--chars': chars } as CSSProperties;
}

/**
 * 段落1つ。memo して、ほかの段落の変化で描き直さない。
 * 画面外の段落は content-visibility: auto で描画を省く(機能設計書「長文の表示」)。
 * S+7との違い: 表示中の段はまとまり、前の段は語を描く。
 */
export const ParagraphView = memo(function ParagraphView(props: ParagraphViewProps) {
  const { isSelectable } = props;
  // 位置は段落の中で変わらないため、添字を key にしてよい
  if (props.side === 'current') {
    const { previousWords } = props;
    return (
      <div className={styles.paragraph} style={sizeStyleOf(props.paragraph)}>
        {props.paragraph.items.map((item, i) =>
          typeof item === 'string' ? (
            <Fragment key={i}>{item}</Fragment>
          ) : (
            <DefinitionChunk
              key={i}
              chunk={item}
              originalWord={previousWords.get(item.origin)}
              isSelectable={isSelectable}
            />
          ),
        )}
      </div>
    );
  }
  return (
    <div className={styles.paragraph} style={sizeStyleOf(props.paragraph)}>
      {props.paragraph.items.map((item, i) =>
        typeof item === 'string' ? (
          <Fragment key={i}>{item}</Fragment>
        ) : (
          <WordToken key={i} segment={item} isSelectable={isSelectable} />
        ),
      )}
    </div>
  );
});
