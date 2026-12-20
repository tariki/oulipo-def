import type { WordSegment } from '../api/types';
import type { Chunk } from '../stages/groupChunks';
import { TokenButton } from './TokenButton';
import styles from './WordToken.module.css';

interface DefinitionChunkProps {
  chunk: Chunk;
  /** 元の語(前の段の、chunk.origin の語)。 */
  originalWord: WordSegment | undefined;
  /** 古い結果(文章を編集した後)なら選べなくする。 */
  isSelectable: boolean;
}

/** 元の語の表記(見出し語があれば見出し語。活用した形より分かりやすいため)。 */
function originalTextOf(word: WordSegment | undefined): string {
  return word?.lemma ?? word?.text ?? '';
}

/**
 * 読み上げ名「(まとまりの全文)、元の語は猫」(機能設計書「語の表示」)。role="button" の子は
 * 読み上げられないため、名前に全文を入れる(変換後の文章を読み上げでも読めるように)。
 */
export function chunkLabelOf(chunk: Chunk, originalWord: WordSegment | undefined): string {
  return `${chunk.text}、元の語は${originalTextOf(originalWord)}`;
}

/**
 * 表示中の段の、定義文のまとまり1つ(F4)。背景色と実線の下線で示し、ホバー・フォーカス・タップで
 * 元の語をツールチップに出す。前の段の元の語の強調表示は StageCompareView が行う(data-origin)。
 */
export function DefinitionChunk({ chunk, originalWord, isSelectable }: DefinitionChunkProps) {
  if (!isSelectable) {
    return (
      <span className={styles.replaced} data-origin={chunk.origin}>
        {chunk.text}
      </span>
    );
  }
  return (
    <TokenButton
      className={styles.replaced}
      label={chunkLabelOf(chunk, originalWord)}
      description={`元の語: ${originalTextOf(originalWord)}`}
      data={{ 'data-origin': chunk.origin }}
    >
      {chunk.text}
    </TokenButton>
  );
}
