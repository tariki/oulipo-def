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

  it('[P1: F6] 置き換えない指定を切り替える。変換中・上限では受け付けない', async () => {
    const user = userEvent.setup();
    const onToggle = vi.fn();
    const control = {
      lemma: '猫',
      isExcluded: false,
      isLimitReached: false,
      isInputInvalid: false,
      isBusy: false,
      onToggle,
    };
    const { rerender } = render(
      <WordDetail
        title="選んだ語: 猫"
        description=""
        lineage={[]}
        exclusion={control}
        headingRef={createRef()}
        onClose={vi.fn()}
      />,
    );
    const button = screen.getByRole('button', { name: 'この見出し語は置き換えない' });
    expect(button).toHaveAccessibleDescription('この指定は、すべての段の「猫」に当てはまります');

    await user.click(button);
    expect(onToggle).toHaveBeenCalledTimes(1);

    rerender(
      <WordDetail
        title="選んだ語: 猫"
        description=""
        lineage={[]}
        exclusion={{ ...control, isExcluded: true, isBusy: true }}
        headingRef={createRef()}
        onClose={vi.fn()}
      />,
    );
    const undo = screen.getByRole('button', { name: '置き換える(指定を外す)' });
    expect(undo).toHaveAttribute('aria-disabled', 'true');
    await user.click(undo);
    expect(onToggle).toHaveBeenCalledTimes(1);

    rerender(
      <WordDetail
        title="選んだ語: 猫"
        description=""
        lineage={[]}
        exclusion={{ ...control, isLimitReached: true }}
        headingRef={createRef()}
        onClose={vi.fn()}
      />,
    );
    expect(
      screen.getByRole('button', { name: 'この見出し語は置き換えない' }),
    ).toHaveAccessibleDescription('置き換えない指定は200個までです');
    await user.click(screen.getByRole('button', { name: 'この見出し語は置き換えない' }));
    expect(onToggle).toHaveBeenCalledTimes(1);

    // 入力欄が正しくない間は変えられない(いまの入力で変換し直すため)
    rerender(
      <WordDetail
        title="選んだ語: 猫"
        description=""
        lineage={[]}
        exclusion={{ ...control, isInputInvalid: true }}
        headingRef={createRef()}
        onClose={vi.fn()}
      />,
    );
    const blocked = screen.getByRole('button', { name: 'この見出し語は置き換えない' });
    expect(blocked).toHaveAttribute('aria-disabled', 'true');
    expect(blocked).toHaveAccessibleDescription('入力欄の文章か深さを直すと、指定を変えられます');
    await user.click(blocked);
    expect(onToggle).toHaveBeenCalledTimes(1);
  });

  it('[P1: F7] 語義の一覧を出し、選ぶと onSelect を呼ぶ', async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(
      <WordDetail
        title="選んだ語: 猫"
        description=""
        lineage={[]}
        senses={{
          state: {
            status: 'success',
            senses: [
              { synsetId: '1-n', rank: 0, definition: '一', lemmas: ['猫'], autoSelectable: true },
              { synsetId: '2-n', rank: 1, definition: '二', lemmas: ['猫'], autoSelectable: true },
            ],
          },
          selectedSynsetId: '1-n',
          isBusy: false,
          onSelect,
          onRetry: vi.fn(),
        }}
        headingRef={createRef()}
        onClose={vi.fn()}
      />,
    );

    await user.click(screen.getByRole('radio', { name: '猫二' }));

    expect(onSelect).toHaveBeenCalledWith('2-n');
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
