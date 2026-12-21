// 流用元: oulipo-s-7@b2c3771 web/tests/unit/components/layout.test.tsx
import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import { describe, expect, it } from 'vitest';

import { Panel } from '../../../src/components/Panel';
import { SiteHeader } from '../../../src/components/SiteHeader';
import { Wordmark } from '../../../src/components/Wordmark';

describe('Wordmark', () => {
  it('「Littérature définitionnelle」の絵は「定義文学メーカー」と読み上げる', () => {
    render(<Wordmark />);

    // 2行を別の text 要素に置くため、文字はつながって見える
    expect(screen.getByRole('img', { name: '定義文学メーカー' })).toHaveTextContent(
      'Littératuredéfinitionnelle',
    );
  });
});

describe('SiteHeader', () => {
  function renderAt(path: string, isPageHeading = path === '/') {
    render(
      <MemoryRouter initialEntries={[path]}>
        <SiteHeader isPageHeading={isPageHeading} />
      </MemoryRouter>,
    );
  }

  it('変換画面では帯の文字が h1「定義文学メーカー」で、変換画面へのリンクになる', () => {
    renderAt('/');

    const heading = screen.getByRole('heading', { level: 1, name: '定義文学メーカー' });
    expect(within(heading).getByRole('link')).toHaveAttribute('href', '/');
  });

  it('ほかのページでは帯の文字を見出しにしない(ページ名を h1 にするため)', () => {
    renderAt('/about');

    expect(screen.queryByRole('heading', { level: 1 })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: '定義文学メーカー' })).toHaveAttribute('href', '/');
  });

  it('メニューに変換画面・このアプリについて・API を置き、今のページに印を付ける', () => {
    renderAt('/about');

    const nav = screen.getByRole('navigation', { name: 'ページ' });
    expect(within(nav).getByRole('link', { name: '変換する' })).toHaveAttribute('href', '/');
    expect(within(nav).getByRole('link', { name: 'このアプリについて' })).toHaveAttribute(
      'aria-current',
      'page',
    );
    expect(within(nav).getByRole('link', { name: 'API' })).toHaveAttribute('href', '/api/docs');
  });

  it('アプリの一言の説明を表示する', () => {
    renderAt('/');

    expect(
      screen.getByText(/文章の語を辞書の定義文に置き換え、それを繰り返す/),
    ).toBeInTheDocument();
  });
});

describe('Panel', () => {
  it('見出しを名前にした section で、中身と右上に置くものを表示する', () => {
    render(
      <Panel title="深さ1" tone="replaced" actions={<button type="button">コピー</button>}>
        <p>本文</p>
      </Panel>,
    );

    const region = screen.getByRole('region', { name: '深さ1' });
    expect(within(region).getByRole('heading', { level: 2, name: '深さ1' })).toBeInTheDocument();
    expect(within(region).getByRole('button', { name: 'コピー' })).toBeInTheDocument();
    expect(within(region).getByText('本文')).toBeInTheDocument();
  });

  it('置き場所の class を足せる', () => {
    render(
      <Panel title="原文" tone="original" className="extra">
        <p>本文</p>
      </Panel>,
    );

    expect(screen.getByRole('region', { name: '原文' })).toHaveClass('extra');
  });
});
