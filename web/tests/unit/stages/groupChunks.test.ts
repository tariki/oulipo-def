import { describe, expect, it } from 'vitest';

import type { Segment, WordSegment } from '../../../src/api/types';
import { groupChunks, previousItems, wordsByIndex } from '../../../src/stages/groupChunks';
import { transformResponse } from '../support/fakeApi';

function word(wordIndex: number, value: string, extra: Partial<WordSegment> = {}): WordSegment {
  return { type: 'word', wordIndex, text: value, pos: 'n', status: 'replaced', ...extra };
}

describe('groupChunks', () => {
  it('同じ origin の連続した区切りを1つのまとまりにし、引き継いだものは文字列にする', () => {
    const segments: Segment[] = [
      word(0, 'ネコ科', { origin: 0 }),
      { type: 'text', text: 'の', origin: 0 },
      word(1, '動物', { origin: 0 }),
      { type: 'text', text: 'が' },
      word(2, '鳥', { carriedFrom: 1 }),
      word(3, '速く', { origin: 2 }),
    ];

    expect(groupChunks(segments)).toEqual([
      { origin: 0, text: 'ネコ科の動物' },
      'が',
      '鳥',
      { origin: 2, text: '速く' },
    ]);
  });

  it('同じ origin でも、間に別の区切りがあれば別のまとまりにする', () => {
    const segments: Segment[] = [
      { type: 'text', text: 'あ', origin: 0 },
      { type: 'text', text: 'い' },
      { type: 'text', text: 'う', origin: 0 },
      { type: 'text', text: 'え', origin: 1 },
    ];

    expect(groupChunks(segments)).toEqual([
      { origin: 0, text: 'あ' },
      'い',
      { origin: 0, text: 'う' },
      { origin: 1, text: 'え' },
    ]);
  });

  it('つなげると段の文章に戻る', () => {
    const stage = transformResponse('猫と名前と早さ。\n猫', 3).stages[2];

    const joined = groupChunks(stage?.segments ?? [])
      .map((item) => (typeof item === 'string' ? item : item.text))
      .join('');

    expect(joined).toBe(stage?.text);
  });
});

describe('previousItems・wordsByIndex', () => {
  it('前の段の文字列と語の並び、wordIndex で引く表を作る', () => {
    const segments: Segment[] = [word(0, '猫'), { type: 'text', text: 'が' }, word(1, '鳥')];

    expect(previousItems(segments)).toEqual([word(0, '猫'), 'が', word(1, '鳥')]);
    expect(wordsByIndex(segments).get(1)?.text).toBe('鳥');
  });
});
