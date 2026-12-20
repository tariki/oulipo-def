// 流用元: oulipo-s-7@b2c3771 web/tests/unit/components/inputs.test.tsx
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { describe, expect, it, vi } from 'vitest';

import { DepthInput, isValidDepth, parseDepth } from '../../../src/components/DepthInput';
import { StatusBanner } from '../../../src/components/StatusBanner';
import { TextInput } from '../../../src/components/TextInput';
import { TransformButton } from '../../../src/components/TransformButton';

describe('TextInput', () => {
  it('文字数をコードポイントで数えて表示する', () => {
    render(<TextInput value="猫🐈" maxChars={10} onChange={vi.fn()} />);

    expect(screen.getByLabelText('文章')).toHaveValue('猫🐈');
    expect(screen.getByText('2 / 10')).toBeInTheDocument();
  });

  it('上限を超えたら知らせる', () => {
    render(<TextInput value={'あ'.repeat(11)} maxChars={10} onChange={vi.fn()} />);

    expect(screen.getByLabelText('文章')).toHaveAttribute('aria-invalid', 'true');
    expect(
      screen.getByText('文章は10文字以内で入力してください(現在: 11文字)'),
    ).toBeInTheDocument();
  });

  it('入力を返す', async () => {
    const onChange = vi.fn();
    render(<TextInput value="" maxChars={10} onChange={onChange} />);

    await userEvent.type(screen.getByLabelText('文章'), '猫');

    expect(onChange).toHaveBeenCalledWith('猫');
  });
});

describe('DepthInput', () => {
  it.each([
    [3, true],
    [1, true],
    [5, true],
    [0, false],
    [6, false],
    [2.5, false],
    [Number.NaN, false],
  ])('%s が有効か: %s', (depth, expected) => {
    expect(isValidDepth(depth, 1, 5)).toBe(expected);
  });

  it.each([
    ['3', 3],
    ['３', 3],
    [' 4 ', 4],
    ['', Number.NaN],
    ['2.5', 2.5],
  ])('「%s」を %s にする(全角数字は半角に直す)', (raw, expected) => {
    expect(parseDepth(raw)).toBe(expected);
  });

  it('範囲外なら知らせる', () => {
    render(<DepthInput value={6} min={1} max={5} onChange={vi.fn()} />);

    expect(screen.getByRole('alert')).toHaveTextContent('深さは1〜5の整数で指定してください');
    expect(screen.getByLabelText('深さ')).toHaveAttribute('aria-invalid', 'true');
  });

  it('空にしたら NaN を返し、全角数字も半角に直して返す。入力した文字はそのまま見せる', async () => {
    const onChange = vi.fn();
    function Harness() {
      const [depth, setDepth] = useState(3);
      return (
        <DepthInput
          value={depth}
          min={1}
          max={5}
          onChange={(value) => {
            onChange(value);
            setDepth(value);
          }}
        />
      );
    }
    render(<Harness />);
    const input = screen.getByLabelText('深さ');

    await userEvent.clear(input);
    expect(onChange).toHaveBeenLastCalledWith(Number.NaN);
    await userEvent.type(input, '４');
    expect(onChange).toHaveBeenLastCalledWith(4);
    expect(input).toHaveValue('４');
  });

  it('外から値が変わったら表示を合わせる', () => {
    const { rerender } = render(<DepthInput value={3} min={1} max={5} onChange={vi.fn()} />);

    rerender(<DepthInput value={5} min={1} max={5} onChange={vi.fn()} />);

    expect(screen.getByLabelText('深さ')).toHaveValue('5');
  });
});

describe('TransformButton', () => {
  it.each([
    [{ isWaiting: false, isSlow: false }, '変換する'],
    [{ isWaiting: true, isSlow: false }, '準備ができ次第変換します'],
    [{ isWaiting: false, isSlow: true }, '変換中…'],
  ])('%o のときの表示は %s', (props, label) => {
    render(<TransformButton isDisabled={false} isBusy={false} onClick={vi.fn()} {...props} />);

    expect(screen.getByRole('button')).toHaveTextContent(label);
  });

  it('押せない理由の要素を aria-describedby で結ぶ', () => {
    render(
      <TransformButton
        isDisabled
        isBusy={false}
        isWaiting={false}
        isSlow={false}
        describedBy="reason"
        onClick={vi.fn()}
      />,
    );

    expect(screen.getByRole('button')).toHaveAttribute('aria-describedby', 'reason');
  });

  it('押せないときは押しても呼ばない', async () => {
    const onClick = vi.fn();
    render(
      <TransformButton
        isDisabled
        isBusy={false}
        isWaiting={false}
        isSlow={false}
        onClick={onClick}
      />,
    );

    await userEvent.click(screen.getByRole('button'));

    expect(onClick).not.toHaveBeenCalled();
  });
});

describe('StatusBanner', () => {
  it('エラーは alert で読み上げ、それ以外は表示だけ(読み上げは画面の領域が行う)', () => {
    render(
      <>
        <StatusBanner tone="error" message="失敗" />
        <StatusBanner tone="notice" message="準備中" />
      </>,
    );

    expect(screen.getByRole('alert')).toHaveTextContent('失敗');
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    expect(screen.getByText('準備中')).toBeInTheDocument();
  });
});

describe('TransformButton(変換中)', () => {
  it('変換中は aria-disabled にし、押しても呼ばない(フォーカスを失わない)', async () => {
    const onClick = vi.fn();
    render(
      <TransformButton
        isDisabled={false}
        isBusy
        isWaiting={false}
        isSlow={false}
        onClick={onClick}
      />,
    );
    const button = screen.getByRole('button');

    await userEvent.click(button);

    expect(button).toBeEnabled();
    expect(button).toHaveAttribute('aria-disabled', 'true');
    expect(onClick).not.toHaveBeenCalled();
  });
});
