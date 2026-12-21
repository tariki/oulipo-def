import type { Segment, Stage, WordSegment } from '../api/types';

/** 系譜の始まり(選んだもの)。 */
export type LineageTarget =
  /** 表示中の段(深さ depth)の、定義文のまとまり(前の段の語 origin から開いた)。 */
  | { kind: 'chunk'; depth: number; origin: number }
  /** 深さ depth の段の語。 */
  | { kind: 'word'; depth: number; wordIndex: number };

/** 系譜の1項目(深さ0から順に並べる)。 */
export type LineageItem =
  /** 各段の語。 */
  | { kind: 'word'; depth: number; segment: WordSegment }
  /** 前の段の語を置き換えた定義文(深さ depth の段に入った)。代表語は選んだ語義の代表的な見出し語。 */
  | { kind: 'definition'; depth: number; representativeLemma: string | undefined; text: string }
  /** 前の段の語を、置き換えずに深さ depth の段へ引き継いだ。 */
  | { kind: 'carried'; depth: number };

function wordAt(stage: Stage | undefined, wordIndex: number): WordSegment | undefined {
  return stage?.segments.find(
    (segment): segment is WordSegment => segment.type === 'word' && segment.wordIndex === wordIndex,
  );
}

/**
 * 段の中の、origin が同じ最初の連続した区切りをつなげた文字列(前の段の語を置き換えた定義文)。
 * 機能設計書「選んだ語の面」の「定義文は次の段の同じ origin の区切りをつなげたもの」。
 */
function definitionText(segments: readonly Segment[], origin: number): string {
  const start = segments.findIndex((segment) => segment.origin === origin);
  if (start < 0) {
    return '';
  }
  let text = '';
  for (let i = start; i < segments.length && segments[i]?.origin === origin; i += 1) {
    text += segments[i]?.text ?? '';
  }
  return text;
}

/**
 * 選んだものから、原文(深さ0)の語まで、origin(定義文から来た)と carriedFrom(引き継いだ)を辿って
 * 系譜を作る(PRDのF5、機能設計書「選んだ語の面」)。深さ0から順に返す。
 * 段や語が見つからない(崩れた応答)ときは、そこで辿るのをやめる。
 */
export function buildLineage(stages: readonly Stage[], target: LineageTarget): LineageItem[] {
  const items: LineageItem[] = [];
  let depth: number;
  let word: WordSegment | undefined;
  if (target.kind === 'chunk') {
    word = wordAt(stages[target.depth - 1], target.origin);
    if (word === undefined) {
      return [];
    }
    items.push({
      kind: 'definition',
      depth: target.depth,
      representativeLemma: word.representativeLemma,
      text: definitionText(stages[target.depth]?.segments ?? [], target.origin),
    });
    depth = target.depth - 1;
  } else {
    word = wordAt(stages[target.depth], target.wordIndex);
    depth = target.depth;
  }

  while (word !== undefined) {
    items.push({ kind: 'word', depth, segment: word });
    if (depth === 0) {
      break;
    }
    const from = word.origin ?? word.carriedFrom;
    const previous = from === undefined ? undefined : wordAt(stages[depth - 1], from);
    if (previous === undefined) {
      break;
    }
    if (word.origin !== undefined) {
      items.push({
        kind: 'definition',
        depth,
        representativeLemma: previous.representativeLemma,
        text: definitionText(stages[depth]?.segments ?? [], word.origin),
      });
    } else {
      items.push({ kind: 'carried', depth });
    }
    word = previous;
    depth -= 1;
  }
  return items.reverse();
}
