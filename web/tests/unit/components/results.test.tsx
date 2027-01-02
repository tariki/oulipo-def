// 流用元: oulipo-s-7@b2c3771 web/tests/unit/components/results.test.tsx
import { act, fireEvent, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { TransformResponse, WordSegment, WordStatus } from '../../../src/api/types';
import { CopyButton } from '../../../src/components/CopyButton';
import { DefinitionChunk, chunkLabelOf } from '../../../src/components/DefinitionChunk';
import { Legend } from '../../../src/components/Legend';
import { SkipLink } from '../../../src/components/SkipLink';
import { StageCompareView } from '../../../src/components/StageCompareView';
import { StageTabs } from '../../../src/components/StageTabs';
import { WordToken } from '../../../src/components/WordToken';
import { transformResponse } from '../support/fakeApi';

/** 深さ0「猫と名前と早さと物。」、深さ1「ネコ科の動物と人や物を呼ぶための言葉と早さと物。」。 */
const TEXT = '猫と名前と早さと物。';

function word(status: WordStatus, text = '猫'): WordSegment {
  return { type: 'word', wordIndex: 0, text, pos: 'n', lemma: text, status };
}

/** ツールチップ(role="tooltip")を除いた文字(画面に見える本文)。 */
function bodyTextOf(element: HTMLElement): string {
  const copy = element.cloneNode(true) as HTMLElement;
  copy.querySelectorAll('[role="tooltip"], h2').forEach((note) => {
    note.remove();
  });
  return copy.textContent;
}

function renderView(result: TransformResponse, depth = 1, isSelectable = true) {
  return render(
    <StageCompareView
      id="result"
      result={result}
      depth={depth}
      isStale={!isSelectable}
      isSelectable={isSelectable}
    />,
  );
}

describe('WordToken', () => {
  it.each([
    ['replaced', '猫、定義文に置き換え', null],
    ['cannot_inflect', '猫、置き換えなし、活用を合わせられない', '×'],
    ['no_usable_sense', '猫、置き換えなし、使える語義が無い', '・'],
    ['excluded', '猫、置き換えない指定', null],
  ] as const)('%s は「%s」と読み上げるボタン(印: %s)', (status, label, mark) => {
    render(<WordToken segment={word(status)} isSelectable />);

    const button = screen.getByRole('button', { name: label });
    expect(button).toHaveAttribute('data-word-index', '0');
    if (mark === null) {
      expect(button).toHaveTextContent(/^猫$/);
    } else {
      // 印は読み上げない(意味は読み上げ名で伝える)
      expect(within(button).getByText(mark)).toHaveAttribute('aria-hidden', 'true');
    }
  });

  it.each(['not_in_dictionary', 'unexpanded'] as const)('%s はボタンにしない', (status) => {
    render(<WordToken segment={word(status)} isSelectable />);

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
    expect(screen.getByText('猫')).toHaveAttribute('data-word-index', '0');
  });

  it('古い結果の語は選べない', () => {
    render(<WordToken segment={word('replaced')} isSelectable={false} />);

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
  });

  it('ツールチップに出す説明を data-description に持つ', () => {
    render(<WordToken segment={word('cannot_inflect')} isSelectable />);

    expect(screen.getByRole('button')).toHaveAttribute(
      'data-description',
      '置き換えなし: 定義文の末尾を、この語の活用形に合わせられません',
    );
  });
});

describe('DefinitionChunk', () => {
  const original = word('replaced', '走る');

  it('「(まとまりの全文)、元の語は〇〇」と読み上げ、元の語をツールチップの説明に持つ', () => {
    const chunk = { origin: 0, text: 'あ'.repeat(25) };
    render(<DefinitionChunk chunk={chunk} originalWord={original} isSelectable />);

    // role="button" の子は読み上げられないため、全文を名前に入れる(長い定義文も読めるように)
    const button = screen.getByRole('button', { name: `${'あ'.repeat(25)}、元の語は走る` });
    expect(button).toHaveAttribute('data-origin', '0');
    expect(button).toHaveAttribute('data-description', '元の語: 走る');
  });

  it('見出し語が無ければ、元の語は語の表記を使う', () => {
    expect(chunkLabelOf({ origin: 0, text: '速く進む' }, original)).toBe('速く進む、元の語は走る');
    const surface: WordSegment = {
      type: 'word',
      wordIndex: 0,
      text: '走っ',
      pos: 'v',
      status: 'replaced',
    };
    expect(chunkLabelOf({ origin: 0, text: '速く' }, surface)).toBe('速く、元の語は走っ');
  });

  it('古い結果のまとまりはボタンにしない', () => {
    render(
      <DefinitionChunk
        chunk={{ origin: 3, text: '速く' }}
        originalWord={original}
        isSelectable={false}
      />,
    );

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
    expect(screen.getByText('速く')).toHaveAttribute('data-origin', '3');
  });
});

describe('StageCompareView', () => {
  it('深さ1と原文を並べ、まとまりと前の段の語を表示する', () => {
    renderView(transformResponse(TEXT, 2));

    const current = screen.getByRole('region', { name: '深さ1' });
    const previous = screen.getByRole('region', { name: '原文' });
    expect(bodyTextOf(current)).toBe('ネコ科の動物と人や物を呼ぶための言葉と早さと物。');
    expect(within(current).getByRole('button', { name: 'ネコ科の動物、元の語は猫' })).toBeVisible();
    // 引き継いだ語は装飾しない(ボタンにしない)
    expect(within(current).getAllByRole('button')).toHaveLength(2);
    // 置き換えなかった理由の印(×・)は飾り(読み上げない)
    expect(bodyTextOf(previous)).toBe('猫と名前と早さ×と物・。');
    expect(within(previous).getByRole('button', { name: '猫、定義文に置き換え' })).toBeVisible();
  });

  it('深さ2では、深さ2と深さ1だけを描画する(ほかの段は DOM に置かない)', () => {
    renderView(transformResponse(TEXT, 2), 2);

    expect(screen.getByRole('region', { name: '深さ2' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: '深さ1' })).toBeInTheDocument();
    expect(screen.queryByText(TEXT)).not.toBeInTheDocument();
  });

  it('まとまりにカーソルを合わせると、元の語を出し、前の段の元の語を強調する。離すと戻す', () => {
    renderView(transformResponse(TEXT, 2));
    const chunk = screen.getByRole('button', { name: 'ネコ科の動物、元の語は猫' });
    const original = screen.getByRole('button', { name: '猫、定義文に置き換え' });

    fireEvent.pointerOver(chunk);
    expect(screen.getByRole('tooltip')).toHaveTextContent('元の語: 猫');
    expect(chunk).toHaveAccessibleDescription('元の語: 猫');
    expect(original.className).toMatch(/linked/);
    expect(screen.getByRole('button', { name: /^名前、/ }).className).not.toMatch(/linked/);

    // 別のまとまりへ移ると、強調も移る
    fireEvent.pointerOver(screen.getByRole('button', { name: /元の語は名前$/ }));
    expect(original.className).not.toMatch(/linked/);
    expect(screen.getByRole('button', { name: /^名前、/ }).className).toMatch(/linked/);

    fireEvent.pointerLeave(screen.getByRole('region', { name: '変換の結果' }));
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /^名前、/ }).className).not.toMatch(/linked/);
  });

  it('ツールチップの上にポインターを載せても閉じない(WCAG 1.4.13)', () => {
    renderView(transformResponse(TEXT, 2));
    fireEvent.pointerOver(screen.getByRole('button', { name: 'ネコ科の動物、元の語は猫' }));

    fireEvent.pointerOver(screen.getByRole('tooltip'));

    expect(screen.getByRole('tooltip')).toHaveTextContent('元の語: 猫');
  });

  it('画面の大きさが変わったら閉じる(位置がずれるため)', () => {
    renderView(transformResponse(TEXT, 2));
    fireEvent.pointerOver(screen.getByRole('button', { name: 'ネコ科の動物、元の語は猫' }));

    fireEvent(window, new Event('resize'));

    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });

  it('段のタブが切り替える領域(tabpanel)を、選んでいるタブの名前で示す', () => {
    renderView(transformResponse(TEXT, 2), 2);

    const panel = screen.getByRole('tabpanel');
    expect(panel).toHaveAttribute('id', 'result-stage');
    expect(panel).toHaveAttribute('aria-labelledby', 'result-tab-2');
  });

  it('語・まとまり以外にカーソルが移ったら閉じる', () => {
    renderView(transformResponse(TEXT, 2));
    fireEvent.pointerOver(screen.getByRole('button', { name: 'ネコ科の動物、元の語は猫' }));

    fireEvent.pointerOver(screen.getByRole('heading', { name: '原文' }));

    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
  });

  it('前の段の置き換えた語にフォーカスすると、状態の説明を出し、表示中の段のまとまりを強調する', () => {
    renderView(transformResponse(TEXT, 2));
    const chunk = screen.getByRole('button', { name: /元の語は名前$/ });

    act(() => {
      screen.getByRole('button', { name: '名前、定義文に置き換え' }).focus();
    });

    expect(screen.getByRole('tooltip')).toHaveTextContent('定義文に置き換え');
    expect(chunk.className).toMatch(/linked/);
  });

  it('フォーカスのある要素の説明は、ポインターが離れても残し、フォーカスが外れたら閉じる', () => {
    render(
      <>
        <button type="button">ほか</button>
        <StageCompareView
          id="result"
          result={transformResponse(TEXT, 2)}
          depth={1}
          isStale={false}
          isSelectable
        />
      </>,
    );
    const chunk = screen.getByRole('button', { name: 'ネコ科の動物、元の語は猫' });
    act(() => {
      chunk.focus();
    });

    fireEvent.pointerLeave(screen.getByRole('region', { name: '変換の結果' }));
    expect(screen.getByRole('tooltip')).toBeInTheDocument();

    act(() => {
      screen.getByRole('button', { name: 'ほか' }).focus();
    });
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    expect(chunk).not.toHaveAttribute('aria-describedby');
  });

  it('Esc で閉じ、ポインターが同じ要素の上にある間は出し直さない。タップ・Enter で出し直す', async () => {
    const user = userEvent.setup();
    renderView(transformResponse(TEXT, 2));
    const chunk = screen.getByRole('button', { name: 'ネコ科の動物、元の語は猫' });
    act(() => {
      chunk.focus();
    });

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();
    fireEvent.pointerOver(chunk);
    expect(screen.queryByRole('tooltip')).not.toBeInTheDocument();

    await user.keyboard('{Enter}');
    expect(screen.getByRole('tooltip')).toBeInTheDocument();
    await user.keyboard('{Escape}');
    fireEvent.click(chunk);
    expect(screen.getByRole('tooltip')).toBeInTheDocument();
  });

  it('まとまり・前の段の語をクリック・Enter・Space で選ぶと、onSelect に選んだものを渡す', async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();
    render(
      <StageCompareView
        id="result"
        result={transformResponse(TEXT, 2)}
        depth={2}
        isStale={false}
        isSelectable
        onSelect={onSelect}
      />,
    );
    const chunk = screen.getByRole('button', { name: /^生きて動く生き物、/ });
    const previousWord = screen.getByRole('button', { name: '動物、定義文に置き換え' });

    await user.click(chunk);
    act(() => {
      previousWord.focus();
    });
    await user.keyboard('{Enter}');
    await user.keyboard(' ');

    expect(onSelect.mock.calls).toEqual([
      [{ kind: 'chunk', depth: 2, origin: Number(previousWord.dataset.wordIndex) }],
      [{ kind: 'word', depth: 1, wordIndex: Number(previousWord.dataset.wordIndex) }],
      [{ kind: 'word', depth: 1, wordIndex: Number(previousWord.dataset.wordIndex) }],
    ]);
  });

  it('各パネルは Tab では最初の要素に入り、左右の矢印キーで移る', async () => {
    const user = userEvent.setup();
    renderView(transformResponse(TEXT, 2));
    const current = screen.getByRole('region', { name: '深さ1' });
    const [first, second] = within(current).getAllByRole('button');

    expect(first).toHaveAttribute('tabindex', '0');
    expect(second).toHaveAttribute('tabindex', '-1');
    act(() => {
      first?.focus();
    });
    await user.keyboard('{ArrowRight}');
    expect(second).toHaveFocus();
    expect(second).toHaveAttribute('tabindex', '0');
    expect(first).toHaveAttribute('tabindex', '-1');
    // 端より先へは移らない
    await user.keyboard('{ArrowRight}');
    expect(second).toHaveFocus();
    await user.keyboard('{ArrowLeft}');
    expect(first).toHaveFocus();
    // 前の段のパネルにも、Tab で入れる要素が1つある
    const previous = screen.getByRole('region', { name: '原文' });
    expect(
      within(previous)
        .getAllByRole('button')
        .filter((b) => b.tabIndex === 0),
    ).toHaveLength(1);
  });

  it('新しい結果・別の段では段落を作り直し、同じ結果では作り直さない', () => {
    const first = transformResponse(TEXT, 2);
    const { rerender } = renderView(first);
    const name = 'ネコ科の動物、元の語は猫';
    const before = screen.getByRole('button', { name });

    rerender(
      <StageCompareView id="result" result={first} depth={1} isStale={false} isSelectable />,
    );
    expect(screen.getByRole('button', { name })).toBe(before);

    rerender(
      <StageCompareView
        id="result"
        result={transformResponse(TEXT, 2)}
        depth={1}
        isStale={false}
        isSelectable
      />,
    );
    expect(screen.getByRole('button', { name })).not.toBe(before);
  });

  it('要素にフォーカスがあるまま結果が差し替わったら、新しい結果の同じ位置の要素へ戻す', () => {
    const { rerender } = renderView(transformResponse(TEXT, 2));
    act(() => {
      screen.getByRole('button', { name: /元の語は名前$/ }).focus();
    });

    rerender(
      <StageCompareView
        id="result"
        result={transformResponse(TEXT, 2)}
        depth={1}
        isStale={false}
        isSelectable
      />,
    );

    const chunk = screen.getByRole('button', { name: /元の語は名前$/ });
    expect(chunk).toHaveFocus();
    expect(chunk).toHaveAttribute('tabindex', '0');
  });

  it('利用者がほかの要素へフォーカスを移していたら、結果が差し替わっても戻さない', () => {
    const { rerender } = render(
      <>
        <button type="button">ほか</button>
        <StageCompareView
          id="result"
          result={transformResponse(TEXT, 2)}
          depth={1}
          isStale={false}
          isSelectable
        />
      </>,
    );
    act(() => {
      screen.getByRole('button', { name: /元の語は名前$/ }).focus();
    });
    act(() => {
      screen.getByRole('button', { name: 'ほか' }).focus();
    });

    rerender(
      <>
        <button type="button">ほか</button>
        <StageCompareView
          id="result"
          result={transformResponse(TEXT, 2)}
          depth={1}
          isStale={false}
          isSelectable
        />
      </>,
    );

    expect(screen.getByRole('button', { name: 'ほか' })).toHaveFocus();
  });

  it('古い結果は薄く表示し、選べない', () => {
    renderView(transformResponse(TEXT, 2), 1, false);

    expect(screen.queryByRole('button')).not.toBeInTheDocument();
    expect(screen.getByRole('region', { name: '変換の結果' }).className).toMatch(/stale/);
  });

  it('表示する段が無ければ何も描かない', () => {
    const { container } = renderView(transformResponse(TEXT, 1), 2);

    expect(container).toBeEmptyDOMElement();
  });
});

describe('StageTabs', () => {
  const result = transformResponse(TEXT, 3);

  function renderTabs(depth: number, onSelect = vi.fn(), truncation = result.meta.truncation) {
    render(
      <StageTabs
        stages={result.stages}
        depth={depth}
        truncation={truncation}
        panelId="result"
        onSelect={onSelect}
      />,
    );
    return onSelect;
  }

  it('深さ1〜最も深い段のタブを、深さと文字数つきで並べる', () => {
    renderTabs(2);

    const tabs = screen.getAllByRole('tab');
    expect(tabs.map((tab) => tab.textContent)).toEqual(
      result.stages.slice(1).map((s) => `${String(s.depth)} · ${String(s.charCount)}字`),
    );
    expect(tabs[0]).toHaveAccessibleName(`深さ${tabs[0]?.textContent ?? ''}`);
    expect(screen.getByRole('tab', { name: /^深さ2 · / })).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('tab', { name: /^深さ2 · / })).toHaveAttribute('id', 'result-tab-2');
    expect(screen.getByRole('tab', { name: /^深さ2 · / })).toHaveAttribute(
      'aria-controls',
      'result-stage',
    );
    expect(screen.getByRole('tab', { name: /^深さ2 · / })).toHaveAttribute('tabindex', '0');
    expect(screen.getByRole('tab', { name: /^深さ1 · / })).toHaveAttribute('tabindex', '-1');
    expect(screen.getByRole('tablist', { name: '段' })).toBeInTheDocument();
  });

  it('クリックで選ぶ', async () => {
    const onSelect = renderTabs(1);

    await userEvent.click(screen.getByRole('tab', { name: /^深さ3 · / }));

    expect(onSelect).toHaveBeenCalledWith(3);
  });

  it.each([
    ['{ArrowRight}', 2, 3],
    ['{ArrowRight}', 3, 3],
    ['{ArrowLeft}', 2, 1],
    ['{ArrowLeft}', 1, 1],
    ['{Home}', 3, 1],
    ['{End}', 1, 3],
  ])('%s で深さ%iから深さ%iを選ぶ', async (key, from, to) => {
    const user = userEvent.setup();
    const onSelect = renderTabs(from);
    act(() => {
      screen.getByRole('tab', { selected: true }).focus();
    });

    await user.keyboard(key);

    expect(onSelect).toHaveBeenCalledWith(to);
    expect(screen.getByRole('tab', { name: new RegExp(`^深さ${String(to)} · `) })).toHaveFocus();
  });

  it('ほかのキーでは選ばない', async () => {
    const user = userEvent.setup();
    const onSelect = renderTabs(1);
    act(() => {
      screen.getByRole('tab', { selected: true }).focus();
    });

    await user.keyboard('a');

    expect(onSelect).not.toHaveBeenCalled();
  });

  it('打ち切りがあれば、作らなかった深さと理由を表示する', () => {
    renderTabs(1, vi.fn(), { depth: 4, reason: 'stage_too_long', maxStageChars: 100_000 });

    expect(screen.getByText('深さ4は100,000字を超えるため作っていません')).toBeInTheDocument();
  });
});

describe('CopyButton', () => {
  it('表示中の段の文章をコピーし、onCopy を呼ぶ', async () => {
    const user = userEvent.setup();
    const writeText = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue();
    const onCopy = vi.fn();
    render(<CopyButton text="ネコ科の動物が走った。" onCopy={onCopy} />);

    await user.click(screen.getByRole('button', { name: 'コピー' }));

    expect(writeText).toHaveBeenCalledWith('ネコ科の動物が走った。');
    expect(onCopy).toHaveBeenCalled();
    expect(screen.getByRole('status')).toHaveTextContent('コピーしました');
  });

  it('コピーできなければ知らせ、onCopy を呼ばない', async () => {
    const user = userEvent.setup();
    vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValue(new Error('denied'));
    const onCopy = vi.fn();
    render(<CopyButton text="x" onCopy={onCopy} />);

    await user.click(screen.getByRole('button', { name: 'コピー' }));

    expect(screen.getByRole('status')).toHaveTextContent('コピーできませんでした');
    expect(onCopy).not.toHaveBeenCalled();
  });
});

describe('Legend と SkipLink', () => {
  it('凡例と、結果へのスキップリンクを表示する', () => {
    render(
      <>
        <SkipLink targetId="result" />
        <Legend />
      </>,
    );

    expect(screen.getByRole('link', { name: '結果へ移動' })).toHaveAttribute('href', '#result');
    expect(screen.getByText('辞書に無い語(点線)')).toBeInTheDocument();
    expect(screen.getByText('活用を合わせられず置き換えなかった語')).toBeInTheDocument();
  });
});
