// 流用元: oulipo-s-7@b2c3771 web/tests/unit/pages/AboutPage.test.tsx
import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

import { AboutPage } from '../../../src/pages/AboutPage';

describe('AboutPage', () => {
  it('8つの節と、各節への目次がある', () => {
    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    const ids = [
      'about',
      'notes',
      'report',
      'credits',
      'dictionary-history',
      'api-terms',
      'privacy',
      's7',
    ];
    for (const id of ids) {
      expect(container.querySelector(`#${id}`)).not.toBeNull();
    }
    expect(screen.getAllByRole('heading', { level: 2 })).toHaveLength(8);
    const toc = screen.getByRole('navigation', { name: '目次' });
    expect(
      within(toc)
        .getAllByRole('link')
        .map((link) => link.getAttribute('href')),
    ).toEqual(ids.map((id) => `#${id}`));
    expect(document.title).toBe('このアプリについて - 定義文学メーカー');
  });

  it('ライセンスの全文と更新履歴を表示する', () => {
    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    expect(screen.getByText('日本語WordNet 1.1')).toBeInTheDocument();
    expect(screen.getByText(/Japanese WordNet/)).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { level: 3, name: '2026.12.0(2026-12-14)' }),
    ).toBeInTheDocument();
    expect(container.querySelector('#dictionary-history')).toHaveTextContent('初版');
    // ライセンス全文はキーボードでもスクロールできる
    expect(
      screen.getByRole('region', { name: '日本語WordNet 1.1のライセンス全文', hidden: true }),
    ).toHaveAttribute('tabindex', '0');
    expect(screen.getByRole('link', { name: 'GitHubのIssue' })).toHaveAttribute(
      'href',
      expect.stringContaining('template=excluded-word-report.yml') as string,
    );
  });

  it('ソースコードがMITライセンスであることと、GitHubへのリンクを表示する', () => {
    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    expect(container.querySelector('#credits')).toHaveTextContent(
      'このアプリのソースコードは、MITライセンスでGitHubに公開しています。',
    );
    expect(screen.getByRole('link', { name: 'GitHub' })).toHaveAttribute(
      'href',
      'https://github.com/tariki/oulipo-def',
    );
  });

  it('プライバシーポリシーに、ホスティング先が残すアクセスの記録と保存期間を書く', () => {
    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    const privacy = container.querySelector('#privacy');
    expect(privacy).toHaveTextContent('Google Cloud(Cloud Run)で動いています');
    expect(privacy).toHaveTextContent('接続元IPアドレス');
    // 保存期間は docs/architecture.md「ログの保持」の120日
    expect(privacy).toHaveTextContent('最長120日間保存します');
  });

  it('プライバシーポリシーに、保存しないものと、匿名の解析で送る項目を書く', () => {
    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    const privacy = container.querySelector('#privacy');
    expect(privacy).toHaveTextContent('入力した文章と変換の結果は、サーバーに保存しません');
    expect(privacy).toHaveTextContent('文章や語は送りません');
    // 機能設計書の AnalyticsEvent の項目(pageViewId・transformSeq・depth・reachedDepth・
    // charsBucket・語の数・success・errorCode)
    for (const item of [
      'ランダムな番号',
      '変換の通し番号',
      '作れた深さ',
      '文字数の区分',
      '原文の語の数',
      '成功したか',
      'エラーの種類',
      'Cookieも使いません',
    ]) {
      expect(privacy).toHaveTextContent(item);
    }
  });

  it('APIの利用規約に、API仕様書へのリンクと出典の表示のお願いを書く', () => {
    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    const terms = container.querySelector<HTMLElement>('#api-terms');
    expect(within(terms ?? document.body).getByRole('link', { name: 'API仕様書' })).toHaveAttribute(
      'href',
      '/api/docs',
    );
    expect(terms).toHaveTextContent('出典(応答の attribution)を表示してください');
    expect(terms).toHaveTextContent('利用制限');
  });

  it('定義文学の説明に、非公式であることと、このアプリの規則を書く', () => {
    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    const about = container.querySelector('#about');
    expect(about).toHaveTextContent('Littérature définitionnelle');
    expect(about).toHaveTextContent('ウリポとは関係がありません');
    expect(about).toHaveTextContent('名詞・動詞・形容詞');
    expect(about).toHaveTextContent('先頭の文だけを使います');
    expect(about).toHaveTextContent('100,000文字を超えたら');
  });

  it('結果を公開するときの出典のお願いと、S+7メーカーへのリンクを載せる', () => {
    const { container } = render(
      <MemoryRouter>
        <AboutPage />
      </MemoryRouter>,
    );

    expect(container.querySelector('#credits')).toHaveTextContent(
      '結果を公開する場合は、日本語WordNetとSudachiDictの出典も記載してください',
    );
    const s7 = container.querySelector<HTMLElement>('#s7');
    expect(within(s7 ?? document.body).getByRole('link', { name: 'S+7メーカー' })).toHaveAttribute(
      'href',
      expect.stringMatching(/^https:\/\/s7-maker-/) as string,
    );
  });
});
