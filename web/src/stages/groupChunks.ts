import type { Segment, WordSegment } from '../api/types';

/** 表示中の段の、定義文のまとまり1つ(前の段の1語から開いた、同じ origin の連続した区切り)。 */
export interface Chunk {
  /** 元の語(前の段の語)の wordIndex。 */
  origin: number;
  /** まとまりの文字列(区切りの text をつなげたもの)。 */
  text: string;
}

/** 表示中の段の描画単位。文字列は引き継いだ文字列と、引き継いだ語の文字。 */
export type StageItem = string | Chunk;

/**
 * 表示中の段の区切りを、定義文のまとまりと、引き継いだ文字列に分ける(機能設計書「語の表示」)。
 * 同じ origin でも、間に別の区切りが入れば別のまとまりにする。つなげると段の文章に戻る。
 */
export function groupChunks(segments: readonly Segment[]): StageItem[] {
  const items: StageItem[] = [];
  let current = null as Chunk | null;
  for (const segment of segments) {
    const origin = segment.origin;
    if (origin === undefined) {
      current = null;
      items.push(segment.text);
    } else if (current?.origin === origin) {
      current.text += segment.text;
    } else {
      current = { origin, text: segment.text };
      items.push(current);
    }
  }
  return items;
}

/** 前の段の描画単位。文字列と、語(状態ごとに表示する)。 */
export type PreviousItem = string | WordSegment;

/** 前の段の区切りを、文字列と語の並びにする。 */
export function previousItems(segments: readonly Segment[]): PreviousItem[] {
  return segments.map((segment) => (segment.type === 'word' ? segment : segment.text));
}

/** 前の段の語を wordIndex で引く表(まとまりの元の語を出すため)。 */
export function wordsByIndex(segments: readonly Segment[]): ReadonlyMap<number, WordSegment> {
  const words = new Map<number, WordSegment>();
  for (const segment of segments) {
    if (segment.type === 'word') {
      words.set(segment.wordIndex, segment);
    }
  }
  return words;
}
