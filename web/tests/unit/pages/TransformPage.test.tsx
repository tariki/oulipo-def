// 流用元: oulipo-s-7@b2c3771 web/tests/unit/pages/TransformPage.test.tsx
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { ApiError } from '../../../src/api/ApiError';
import { ApiClientProvider } from '../../../src/hooks/apiClientContext';
import { errorMessage, firstStageTooLongMessage } from '../../../src/pages/messages';
import { TransformPage } from '../../../src/pages/TransformPage';
import { CAT_SECOND_SENSE } from '../../support/fakeTransform';
import { type FakeApi, createFakeApi, transformResponse } from '../support/fakeApi';

function renderPage(api: FakeApi = createFakeApi()) {
  render(
    <ApiClientProvider client={api.client}>
      <MemoryRouter>
        <TransformPage />
      </MemoryRouter>
    </ApiClientProvider>,
  );
  return api;
}

const TEXT = '猫と名前。';

async function transformText(user: ReturnType<typeof userEvent.setup>, text = TEXT) {
  await user.type(screen.getByLabelText('文章'), text);
  await user.click(screen.getByRole('button', { name: '変換する' }));
}

function events(api: FakeApi) {
  return api.postEvent.mock.calls.map((call) => call[0]);
}

describe('TransformPage', () => {
  it('文章を変換して深さ1と原文を表示し、解析のイベントを送る', async () => {
    const user = userEvent.setup();
    const api = renderPage();

    await transformText(user);

    expect(
      await screen.findByRole('button', { name: 'ネコ科の動物、元の語は猫' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('region', { name: '原文' })).toBeInTheDocument();
    expect(api.transform).toHaveBeenCalledWith({ text: TEXT, depth: 3 });
    await waitFor(() => {
      expect(events(api)).toHaveLength(3);
    });
    expect(events(api)[0]).toEqual({
      event: 'page_view',
      pageViewId: expect.stringMatching(/^[0-9a-f]{16}$/) as unknown,
    });
    expect(events(api)[1]).toEqual({
      event: 'transform',
      pageViewId: events(api)[0]?.pageViewId,
      transformSeq: 1,
      depth: 3,
      charsBucket: 'le100',
      success: true,
      reachedDepth: 3,
      wordCount: 2,
      excludedCount: 0,
      replacedCount: 2,
      cannotInflectCount: 0,
      inflectableCount: 0,
    });
    expect(events(api)[2]).toMatchObject({ event: 'stage_view', transformSeq: 1, depth: 1 });
    // 本文や語はイベントに入れない
    expect(JSON.stringify(events(api))).not.toContain('猫');
  });

  it('段のタブで切り替えると、サーバーに問い合わせずに表示し、stage_view を送る', async () => {
    const user = userEvent.setup();
    const api = renderPage();
    await transformText(user);
    await screen.findByRole('tab', { name: /^深さ1 · / });

    await user.click(screen.getByRole('tab', { name: /^深さ3 · / }));

    expect(screen.getByRole('region', { name: '深さ3' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: '深さ2' })).toBeInTheDocument();
    expect(api.transform).toHaveBeenCalledTimes(1);
    await waitFor(() => {
      expect(events(api).at(-1)).toMatchObject({ event: 'stage_view', depth: 3 });
    });
  });

  it('変換の完了を読み上げる', async () => {
    const user = userEvent.setup();
    renderPage();

    await transformText(user);

    expect(
      await screen.findByText(
        '変換しました。深さ3まで作りました。原文の語2個のうち2個を置き換えました',
      ),
    ).toBeInTheDocument();
  });

  it('表示中の段の文章をコピーし、深さつきのコピーのイベントを送る', async () => {
    const user = userEvent.setup();
    const writeText = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue();
    const api = renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('tab', { name: /^深さ2 · / }));

    await user.click(screen.getByRole('button', { name: 'コピー' }));

    expect(writeText).toHaveBeenCalledWith(transformResponse(TEXT, 3).stages[2]?.text);
    await waitFor(() => {
      expect(api.postEvent).toHaveBeenLastCalledWith(
        expect.objectContaining({ event: 'copy', transformSeq: 1, depth: 2 }),
      );
    });
  });

  it('空・上限超過・深さが範囲外なら変換できず、空のときは理由を出す', async () => {
    const user = userEvent.setup();
    renderPage();
    const button = screen.getByRole('button', { name: '変換する' });
    expect(button).toBeDisabled();
    expect(button).toHaveAccessibleDescription('文章を入力してください');

    await user.type(screen.getByLabelText('文章'), '猫');
    await waitFor(() => {
      expect(button).toBeEnabled();
    });
    expect(screen.queryByText('文章を入力してください')).not.toBeInTheDocument();
    await user.clear(screen.getByLabelText('深さ'));
    await user.type(screen.getByLabelText('深さ'), '6');
    expect(button).toBeDisabled();
    await user.clear(screen.getByLabelText('深さ'));
    await user.type(screen.getByLabelText('深さ'), '5');
    expect(button).toBeEnabled();

    fireEvent.change(screen.getByLabelText('文章'), { target: { value: 'あ'.repeat(2_001) } });
    expect(button).toBeDisabled();
    expect(
      screen.getByText('文章は2,000文字以内で入力してください(現在: 2,001文字)'),
    ).toBeVisible();
  });

  it('深さを変えて変換し直しても、入力した文章は残る', async () => {
    const user = userEvent.setup();
    const api = renderPage();
    await transformText(user);
    await screen.findByRole('tab', { name: /^深さ3 · / });

    await user.clear(screen.getByLabelText('深さ'));
    await user.type(screen.getByLabelText('深さ'), '5');
    await user.click(screen.getByRole('button', { name: '変換する' }));

    expect(await screen.findByRole('tab', { name: /^深さ5 · / })).toBeInTheDocument();
    expect(screen.getByLabelText('文章')).toHaveValue(TEXT);
    expect(api.transform).toHaveBeenLastCalledWith({ text: TEXT, depth: 5 });
    // 新しい結果では深さ1に戻す
    expect(screen.getByRole('tab', { name: /^深さ1 · / })).toHaveAttribute('aria-selected', 'true');
  });

  it('打ち切りがあれば、タブの後ろに作らなかった深さを表示する', async () => {
    const user = userEvent.setup();
    const api = createFakeApi();
    api.transform.mockImplementation((request) =>
      Promise.resolve(transformResponse(request.text, request.depth, { maxStageChars: 10 })),
    );
    renderPage(api);

    await transformText(user, '猫');

    expect(await screen.findByText('深さ2は10字を超えるため作っていません')).toBeInTheDocument();
    // 深さ1「ネコ科の動物」(6字)は作り、深さ2(12字)で打ち切る
    expect(screen.getAllByRole('tab')).toHaveLength(1);
  });

  it('深さ1で打ち切ったら、文章を短くするよう知らせる', async () => {
    const user = userEvent.setup();
    const api = createFakeApi();
    api.transform.mockImplementation((request) =>
      Promise.resolve(transformResponse(request.text, request.depth, { maxStageChars: 1 })),
    );
    renderPage(api);

    await transformText(user, '猫');

    expect((await screen.findAllByText(firstStageTooLongMessage(1))).length).toBeGreaterThan(0);
    expect(screen.queryByRole('tab')).not.toBeInTheDocument();
  });

  it('置き換えられる語が無ければ、その旨を表示する', async () => {
    const user = userEvent.setup();
    renderPage();

    await transformText(user, 'ネコ科と語。');

    expect(await screen.findByText('置き換えられる語がありませんでした')).toBeInTheDocument();
    const previous = screen.getByRole('region', { name: '原文' });
    expect(within(previous).queryByRole('button')).not.toBeInTheDocument();
  });

  it('失敗したらエラーを表示し、入力を残す。失敗のイベントを送る', async () => {
    const user = userEvent.setup();
    const api = createFakeApi();
    api.transform.mockRejectedValue(new ApiError('NETWORK_ERROR'));
    renderPage(api);

    await transformText(user, '猫');

    expect(await screen.findByRole('alert')).toHaveTextContent('通信に失敗しました');
    expect(screen.getByLabelText('文章')).toHaveValue('猫');
    await waitFor(() => {
      expect(api.postEvent).toHaveBeenLastCalledWith(
        expect.objectContaining({ event: 'transform', success: false, errorCode: 'NETWORK_ERROR' }),
      );
    });
  });

  it('結果の表示中に文章を編集したら、古い結果を薄く表示して知らせる', async () => {
    const user = userEvent.setup();
    renderPage();
    await transformText(user);
    await screen.findByRole('button', { name: 'ネコ科の動物、元の語は猫' });

    await user.type(screen.getByLabelText('文章'), '!');

    expect(
      screen.getAllByText('文章が変わりました。変換し直すと結果が更新されます').length,
    ).toBeGreaterThan(0);
    expect(
      screen.queryByRole('button', { name: 'ネコ科の動物、元の語は猫' }),
    ).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'コピー' })).not.toBeInTheDocument();
  });

  it('スキップリンクは、結果があるときだけ出す', async () => {
    const user = userEvent.setup();
    renderPage();
    expect(screen.queryByRole('link', { name: '結果へ移動' })).not.toBeInTheDocument();

    await transformText(user);

    expect(await screen.findByRole('link', { name: '結果へ移動' })).toHaveAttribute(
      'href',
      '#result',
    );
  });

  it('結果を描画できなければ、画面を消さずに失敗を知らせる', async () => {
    const user = userEvent.setup();
    const api = createFakeApi();
    const broken = transformResponse(TEXT, 3);
    // 型の上では起きない形(ApiClient の確認をすり抜けた崩れた応答)
    (broken.stages[1] as unknown as { segments: unknown }).segments = [
      { type: 'word', text: 'x', origin: 0 },
      null,
    ];
    api.transform.mockResolvedValue(broken);
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    renderPage(api);

    await transformText(user);

    expect(await screen.findByRole('alert')).toHaveTextContent('変換に失敗しました');
    expect(screen.getByLabelText('文章')).toHaveValue(TEXT);
  });

  it('[P1: F5] まとまりを選ぶと系譜の面を開いて見出しにフォーカスし、Esc で閉じて元に戻る', async () => {
    const user = userEvent.setup();
    renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('tab', { name: /^深さ2 · / }));

    const chunk = screen.getByRole('button', { name: '生きて動く生き物、元の語は動物' });
    await user.click(chunk);

    const detail = screen.getByRole('region', { name: '選んだまとまり: 生きて動く生き物' });
    expect(within(detail).getByRole('heading', { level: 2 })).toHaveFocus();
    expect(within(detail).getByText('元の語: 動物')).toBeInTheDocument();
    expect(
      within(within(detail).getByRole('region', { name: '系譜' }))
        .getAllByRole('listitem')
        .map((item) => item.textContent),
    ).toEqual([
      '猫(原文)',
      '定義文(猫)ネコ科の動物(深さ1)',
      '動物(深さ1)',
      '定義文(動物)生きて動く生き物(深さ2)',
    ]);

    await user.keyboard('{Escape}');
    expect(screen.queryByRole('region', { name: /^選んだまとまり/ })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: '生きて動く生き物、元の語は動物' })).toHaveFocus();
  });

  it('[P1: F5] 前の段の語を選ぶと、その語の系譜と状態の説明を出す。閉じるで元に戻る', async () => {
    const user = userEvent.setup();
    renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('tab', { name: /^深さ2 · / }));

    await user.click(screen.getByRole('button', { name: '動物、定義文に置き換え' }));

    const detail = screen.getByRole('region', { name: '選んだ語: 動物' });
    expect(within(detail).getByText('定義文に置き換え')).toBeInTheDocument();
    expect(within(detail).getAllByRole('listitem')).toHaveLength(3);
    await user.click(within(detail).getByRole('button', { name: '閉じる' }));
    expect(screen.getByRole('button', { name: '動物、定義文に置き換え' })).toHaveFocus();
  });

  it('[P1: F5] 段を切り替える・本文を編集する・変換に失敗すると、面を閉じる', async () => {
    const user = userEvent.setup();
    const api = renderPage();
    await transformText(user);
    const openDetail = async () => {
      await user.click(await screen.findByRole('button', { name: 'ネコ科の動物、元の語は猫' }));
      expect(screen.getByRole('region', { name: /^選んだまとまり/ })).toBeInTheDocument();
    };

    await openDetail();
    await user.click(screen.getByRole('tab', { name: /^深さ2 · / }));
    expect(screen.queryByRole('region', { name: /^選んだまとまり/ })).not.toBeInTheDocument();

    await user.click(screen.getByRole('tab', { name: /^深さ1 · / }));
    await openDetail();
    api.transform.mockRejectedValueOnce(new ApiError('NETWORK_ERROR'));
    await user.click(screen.getByRole('button', { name: '変換する' }));
    expect(await screen.findByRole('alert')).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: /^選んだまとまり/ })).not.toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: '変換する' }));
    await openDetail();
    await user.type(screen.getByLabelText('文章'), '!');
    expect(screen.queryByRole('region', { name: /^選んだまとまり/ })).not.toBeInTheDocument();
  });

  it('[P1: F5] 辞書の版が変わった結果が届いたら面を閉じ、後の結果でも開き直さない', async () => {
    const user = userEvent.setup();
    const api = renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('button', { name: 'ネコ科の動物、元の語は猫' }));
    expect(screen.getByRole('region', { name: /^選んだまとまり/ })).toBeInTheDocument();

    const newer = transformResponse(TEXT, 3);
    newer.meta.dictionaryVersion = '2027.01.0';
    api.transform.mockResolvedValueOnce(newer);
    await user.click(screen.getByRole('button', { name: '変換する' }));
    await waitFor(() => {
      expect(screen.queryByRole('region', { name: /^選んだまとまり/ })).not.toBeInTheDocument();
    });

    // 元の版の結果に戻っても、選んだものは忘れている
    await user.click(screen.getByRole('button', { name: '変換する' }));
    expect(await screen.findByRole('tab', { name: /^深さ3 · / })).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: /^選んだまとまり/ })).not.toBeInTheDocument();
  });

  it('[P1: F5] 同じ文章で深さを変えて変換し直しても、選んだものの面を保つ', async () => {
    const user = userEvent.setup();
    renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('button', { name: 'ネコ科の動物、元の語は猫' }));

    await user.clear(screen.getByLabelText('深さ'));
    await user.type(screen.getByLabelText('深さ'), '5');
    await user.click(screen.getByRole('button', { name: '変換する' }));

    expect(await screen.findByRole('tab', { name: /^深さ5 · / })).toBeInTheDocument();
    expect(
      screen.getByRole('region', { name: '選んだまとまり: ネコ科の動物' }),
    ).toBeInTheDocument();
  });

  it('[P1: F6] まとまりの元の語を置き換えない指定にすると、表示していた段のまま変換し直し、指定を外せる', async () => {
    const user = userEvent.setup();
    const api = renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('tab', { name: /^深さ2 · / }));
    await user.click(screen.getByRole('button', { name: '生きて動く生き物、元の語は動物' }));
    const eventsBefore = events(api).length;

    await user.click(screen.getByRole('button', { name: 'この見出し語は置き換えない' }));

    expect(api.transform).toHaveBeenLastCalledWith({
      text: TEXT,
      depth: 3,
      excludedLemmas: [{ lemma: '動物', pos: 'n' }],
    });
    // 表示していた深さ2のまま。まとまりが無くなったため、前の段の語(除外した)の面にする
    const detail = await screen.findByRole('region', { name: '選んだ語: 動物' });
    expect(screen.getByRole('tab', { name: /^深さ2 · / })).toHaveAttribute('aria-selected', 'true');
    expect(within(detail).getByText('置き換えない指定')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: '動物、置き換えない指定' })).toBeInTheDocument();
    // 新しい transform を送り、保った深さの stage_view は送らない
    await waitFor(() => {
      expect(
        events(api)
          .slice(eventsBefore)
          .map((e) => e.event),
      ).toEqual(['transform']);
    });
    expect(events(api).at(-1)).toMatchObject({ transformSeq: 2, excludedCount: 0 });

    await user.click(within(detail).getByRole('button', { name: '置き換える(指定を外す)' }));
    expect(api.transform).toHaveBeenLastCalledWith({ text: TEXT, depth: 3 });
    expect(
      await screen.findByRole('region', { name: '選んだまとまり: 生きて動く生き物' }),
    ).toBeInTheDocument();
  });

  it('[P1: F6] 深さの入力が正しくない間は、指定を変えて変換し直さない', async () => {
    const user = userEvent.setup();
    const api = renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('button', { name: '猫、定義文に置き換え' }));

    await user.clear(screen.getByLabelText('深さ'));
    await user.click(screen.getByRole('button', { name: 'この見出し語は置き換えない' }));

    expect(api.transform).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: 'この見出し語は置き換えない' })).toHaveAttribute(
      'aria-disabled',
      'true',
    );
  });

  it('[P1: F6] 指定は深さを変えて変換し直しても保ち、本文を編集したら消す', async () => {
    const user = userEvent.setup();
    const api = renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('button', { name: '猫、定義文に置き換え' }));
    await user.click(screen.getByRole('button', { name: 'この見出し語は置き換えない' }));
    await screen.findByRole('button', { name: '猫、置き換えない指定' });

    await user.clear(screen.getByLabelText('深さ'));
    await user.type(screen.getByLabelText('深さ'), '2');
    await user.click(screen.getByRole('button', { name: '変換する' }));
    expect(api.transform).toHaveBeenLastCalledWith({
      text: TEXT,
      depth: 2,
      excludedLemmas: [{ lemma: '猫', pos: 'n' }],
    });

    await user.type(screen.getByLabelText('文章'), '!');
    await user.click(screen.getByRole('button', { name: '変換する' }));
    expect(api.transform).toHaveBeenLastCalledWith({ text: `${TEXT}!`, depth: 2 });
  });

  it('[P1: F7] 置き換えた語の語義を選び直すと、次の段から変わり、深さを変えても保つ', async () => {
    const user = userEvent.setup();
    const api = renderPage();
    await transformText(user);
    await user.click(await screen.findByRole('button', { name: 'ネコ科の動物、元の語は猫' }));

    const detail = screen.getByRole('region', { name: '選んだまとまり: ネコ科の動物' });
    const group = await within(detail).findByRole('group', { name: '語義を選び直す' });
    expect(within(group).getByRole('radio', { name: '猫ネコ科の動物' })).toBeChecked();
    await user.click(
      within(group).getByRole('radio', {
        name: '猫三味線を弾く芸者自動では選ばれない語義(選べば使えます)',
      }),
    );

    expect(api.transform).toHaveBeenLastCalledWith({
      text: TEXT,
      depth: 3,
      senseOverrides: [{ lemma: '猫', pos: 'n', synsetId: CAT_SECOND_SENSE }],
    });
    // 深さ0(原文)は変わらず、深さ1の猫の定義文が変わる。面は新しいまとまりのまま開いている
    expect(
      await screen.findByRole('region', { name: '選んだまとまり: 三味線を弾く芸者' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: /^猫三味線を弾く芸者/ })).toBeChecked();
    expect(api.getSenses).toHaveBeenCalledTimes(1);

    await user.clear(screen.getByLabelText('深さ'));
    await user.type(screen.getByLabelText('深さ'), '2');
    await user.click(screen.getByRole('button', { name: '変換する' }));
    expect(api.transform).toHaveBeenLastCalledWith(
      expect.objectContaining({
        depth: 2,
        senseOverrides: [{ lemma: '猫', pos: 'n', synsetId: CAT_SECOND_SENSE }],
      }),
    );
  });

  it('[P1: F7] 置き換えない指定をした語には語義の一覧を出さない。一覧を取れなければ理由を出し、取り直せる', async () => {
    const user = userEvent.setup();
    const api = createFakeApi();
    api.getSenses.mockRejectedValueOnce(new ApiError('NETWORK_ERROR'));
    renderPage(api);
    await transformText(user);
    await user.click(await screen.findByRole('button', { name: '猫、定義文に置き換え' }));

    expect(
      await screen.findByText('通信に失敗しました。もう一度お試しください'),
    ).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'もう一度読み込む' }));
    expect(await screen.findByRole('group', { name: '語義を選び直す' })).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'この見出し語は置き換えない' }));
    await screen.findByRole('button', { name: '置き換える(指定を外す)' });
    expect(screen.queryByRole('group', { name: '語義を選び直す' })).not.toBeInTheDocument();
  });

  it('準備中は知らせ、押した変換を保持する', async () => {
    const user = userEvent.setup();
    const api = createFakeApi();
    api.getMeta.mockRejectedValue(new ApiError('SERVICE_STARTING', { retryAfterSeconds: 1 }));
    renderPage(api);

    expect((await screen.findAllByText(/準備中です/)).length).toBeGreaterThan(0);
    await transformText(user, '猫');

    expect(screen.getByRole('button', { name: '準備ができ次第変換します' })).toBeInTheDocument();
    expect(api.transform).not.toHaveBeenCalled();
  });
});

describe('errorMessage', () => {
  it.each([
    [new ApiError('SERVICE_STARTING'), 'サーバーの準備に時間がかかっています'],
    [new ApiError('RATE_LIMITED', { retryAfterSeconds: 12 }), '12秒後にもう一度お試しください'],
    [new ApiError('RATE_LIMITED'), 'しばらくしてからもう一度お試しください'],
    [new ApiError('INVALID_DEPTH', { message: '深さは1〜5の整数で' }), '深さは1〜5の整数で'],
    [new ApiError('INTERNAL_ERROR', { message: '内部の情報' }), '変換に失敗しました'],
    [new ApiError('UNEXPECTED_RESPONSE'), '変換に失敗しました'],
  ])('%s → %s', (error, expected) => {
    expect(errorMessage(error)).toContain(expected);
  });
});
