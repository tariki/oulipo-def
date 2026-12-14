import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { App } from '../../src/App';

describe('App', () => {
  it('アプリ名を見出しとして出す', () => {
    render(<App />);
    expect(screen.getByRole('heading', { level: 1, name: '定義文学メーカー' })).toBeInTheDocument();
  });
});
