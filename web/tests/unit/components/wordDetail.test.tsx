// 流用元: oulipo-s-7@b2c3771 web/tests/unit/components/wordDetail.test.tsx
import { createRef } from 'react';
import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import { LineagePanel } from '../../../src/components/LineagePanel';
import { WordDetail } from '../../../src/components/WordDetail';
import type { LineageItem } from '../../../src/stages/buildLineage';

const CAT = { type: 'word', wordIndex: 0, text: '猫', pos: 'n', status: 'replaced' } as const;
const ANIMAL = { ...CAT, text: '動物', origin: 0 } as const;

const LINEAGE: LineageItem[] = [
  { kind: 'word', depth: 0, segment: CAT },
  { kind: 'definition', depth: 1, representativeLemma: 'ネコ', text: 'ネコ科の動物' },
  { kind: 'word', depth: 1, segment: ANIMAL },
  { kind: 'carried', depth: 2 },
  { kind: 'word', depth: 2, segment: { ...ANIMAL, carriedFrom: 1 } },
];

describe('LineagePanel', () => {
  it('原文の語から順に、各段の語・代表語つきの定義文・引き継ぎを並べる', () => {
    render(<LineagePanel items={LINEAGE} />);

    const steps = within(screen.getByRole('region', { name: '系譜' })).getAllByRole('listitem');
    expect(steps.map((step) => step.textContent)).toEqual([
      '猫(原文)',
      '定義文(ネコ)ネコ科の動物(深さ1)',
      '動物(深さ1)',
      '置き換えずに深さ2へ引き継ぎ',
      '動物(深さ2)',
    ]);
  });

  it('代表語が無ければ「定義文」とだけ書く', () => {
    render(
      <LineagePanel
        items={[{ kind: 'definition', depth: 1, representativeLemma: undefined, text: '定義' }]}
      />,
    );

    expect(screen.getByRole('listitem')).toHaveTextContent('定義文定義(深さ1)');
  });
});

describe('WordDetail', () => {
  function renderDetail(lineage: LineageItem[] = LINEAGE, description = '元の語: 猫') {
    const onClose = vi.fn();
    const headingRef = createRef<HTMLHeadingElement>();
    render(
      <WordDetail
        title="選んだまとまり: ネコ科の動物"
        description={description}
        lineage={lineage}
        headingRef={headingRef}
        onClose={onClose}
      />,
    );
    return { onClose, headingRef };
  }

  it('見出し・説明・系譜を出し、見出しにフォーカスを移せる', () => {
    const { headingRef } = renderDetail();

    const region = screen.getByRole('region', { name: '選んだまとまり: ネコ科の動物' });
    expect(within(region).getByText('元の語: 猫')).toBeInTheDocument();
    expect(within(region).getByRole('region', { name: '系譜' })).toBeInTheDocument();
    expect(headingRef.current).toHaveAttribute('tabindex', '-1');
  });

  it('説明と系譜が空なら出さない', () => {
    renderDetail([], '');

    expect(screen.queryByRole('region', { name: '系譜' })).not.toBeInTheDocument();
    expect(screen.queryByRole('paragraph')).not.toBeInTheDocument();
  });

  it('閉じるボタンと、面の中の Esc で閉じる', async () => {
    const user = userEvent.setup();
    const { onClose } = renderDetail();

    await user.click(screen.getByRole('button', { name: '閉じる' }));
    expect(onClose).toHaveBeenCalledTimes(1);

    await user.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledTimes(2);
  });
});
