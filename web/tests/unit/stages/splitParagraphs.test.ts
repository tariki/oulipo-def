// 流用元: oulipo-s-7@b2c3771 web/tests/unit/segments/segments.test.ts
import { describe, expect, it } from 'vitest';

import { splitParagraphs } from '../../../src/stages/splitParagraphs';

/** 分けない単位(まとまり・語の代わり)。 */
interface Unit {
  text: string;
}

const unit = (value: string): Unit => ({ text: value });

function joinItems(items: (string | Unit)[]): string {
  return items.map((i) => (typeof i === 'string' ? i : i.text)).join('');
}

describe('splitParagraphs', () => {
  it('改行ごとに段落に分け、改行は段落の末尾に残す', () => {
    const units = ['一行目の', unit('猫'), '\n二行目\n\n三行目'];

    const paragraphs = splitParagraphs(units);

    expect(paragraphs.map((p) => joinItems(p.items))).toEqual([
      '一行目の猫\n',
      '二行目\n',
      '\n',
      '三行目',
    ]);
    expect(paragraphs.map((p) => p.index)).toEqual([0, 1, 2, 3]);
  });

  it('長い段落は、上限を超える前の句点の直後で分ける', () => {
    const paragraphs = splitParagraphs(['あいう。えお。', unit('猫'), 'かき。'], 6);

    expect(paragraphs.map((p) => joinItems(p.items))).toEqual(['あいう。', 'えお。', '猫かき。']);
  });

  it('句点が無ければ上限を超えても分けない(分けない単位も、改行や句点を含んでも切らない)', () => {
    const paragraphs = splitParagraphs(['あいうえおかきくけこ', unit('猫。\n犬')], 3);

    expect(paragraphs).toHaveLength(1);
    expect(paragraphs[0]?.items[1]).toEqual(unit('猫。\n犬'));
  });

  it('つなげると元の文章に戻る', () => {
    const units = ['a。\nb', unit('猫'), '。c\n', unit('犬')];

    const joined = splitParagraphs(units, 2)
      .map((p) => joinItems(p.items))
      .join('');

    expect(joined).toBe('a。\nb猫。c\n犬');
  });

  it('空の並びからは段落を作らない', () => {
    expect(splitParagraphs([])).toEqual([]);
  });

  it('改行の無い長文も2,000文字前後のまとまりに分ける', () => {
    const sentence = 'あいうえおかきくけ。';
    const units = Array.from({ length: 5_000 }, (_, i) => (i % 2 === 0 ? sentence : unit('猫')));

    const paragraphs = splitParagraphs(units);

    expect(paragraphs.length).toBeGreaterThanOrEqual(14); // 約27,500文字
    for (const paragraph of paragraphs) {
      expect(joinItems(paragraph.items).length).toBeLessThanOrEqual(2_000);
    }
  });
});
