import { describe, expect, it } from 'vitest';

import type { Stage } from '../../../src/api/types';
import { buildLineage } from '../../../src/stages/buildLineage';
import { transformResponse } from '../support/fakeApi';

/**
 * 深さ0「猫と早さ。」
 * 深さ1「ネコ科の動物と早さ。」(猫 → ネコ科の動物、早さは引き継ぎ)
 * 深さ2「ネコ科の生きて動く生き物と早さ。」(動物 → 生きて動く生き物)
 * 深さ3「ネコ科の生きて動く命のある物と早さ。」(生き物 → 命のある物)
 */
const STAGES = transformResponse('猫と早さ。', 3).stages;

function summary(items: ReturnType<typeof buildLineage>): string[] {
  return items.map((item) => {
    switch (item.kind) {
      case 'word':
        return `${String(item.depth)}:${item.segment.text}`;
      case 'definition':
        return `${String(item.depth)}:〔${item.representativeLemma ?? ''}:${item.text}〕`;
      case 'carried':
        return `${String(item.depth)}:引き継ぎ`;
    }
  });
}

function wordIndexOf(stage: Stage | undefined, text: string): number {
  const word = stage?.segments.find((s) => s.type === 'word' && s.text === text);
  if (word?.type !== 'word') {
    throw new Error(`${text} がありません`);
  }
  return word.wordIndex;
}

describe('buildLineage', () => {
  it('まとまりから、原文の語までの各段の語と定義文を、深さ0から並べる', () => {
    // 深さ3の「命のある物」は、深さ2の「生き物」の定義文
    const origin = wordIndexOf(STAGES[2], '生き物');

    expect(summary(buildLineage(STAGES, { kind: 'chunk', depth: 3, origin }))).toEqual([
      '0:猫',
      '1:〔猫:ネコ科の動物〕',
      '1:動物',
      '2:〔動物:生きて動く生き物〕',
      '2:生き物',
      '3:〔生き物:命のある物〕',
    ]);
  });

  it('深さ1のまとまりは、原文の語と定義文だけ', () => {
    expect(summary(buildLineage(STAGES, { kind: 'chunk', depth: 1, origin: 0 }))).toEqual([
      '0:猫',
      '1:〔猫:ネコ科の動物〕',
    ]);
  });

  it('前の段の語は、その語までの系譜(引き継いだ段は「引き継ぎ」)', () => {
    const wordIndex = wordIndexOf(STAGES[2], '早さ');

    expect(summary(buildLineage(STAGES, { kind: 'word', depth: 2, wordIndex }))).toEqual([
      '0:早さ',
      '1:引き継ぎ',
      '1:早さ',
      '2:引き継ぎ',
      '2:早さ',
    ]);
  });

  it('深さ0の語は、その語だけ', () => {
    expect(summary(buildLineage(STAGES, { kind: 'word', depth: 0, wordIndex: 0 }))).toEqual([
      '0:猫',
    ]);
  });

  it('見つからない語・段からは作らない。途中で辿れなければ、そこまでにする', () => {
    expect(buildLineage(STAGES, { kind: 'word', depth: 0, wordIndex: 99 })).toEqual([]);
    expect(buildLineage(STAGES, { kind: 'chunk', depth: 9, origin: 0 })).toEqual([]);
    const broken: Stage[] = [
      { depth: 0, text: 'x', charCount: 1, segments: [] },
      {
        depth: 1,
        text: '鳥',
        charCount: 1,
        segments: [
          { type: 'word', wordIndex: 0, text: '鳥', pos: 'n', status: 'unexpanded', origin: 5 },
        ],
      },
    ];
    expect(summary(buildLineage(broken, { kind: 'word', depth: 1, wordIndex: 0 }))).toEqual([
      '1:鳥',
    ]);
  });
});
