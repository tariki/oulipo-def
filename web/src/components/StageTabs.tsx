import { type KeyboardEvent, useRef } from 'react';

import type { Stage, Truncation } from '../api/types';
import { tabIdOf, tabPanelIdOf } from './StageCompareView';
import styles from './StageTabs.module.css';

interface StageTabsProps {
  /** 全段(深さ0を含む)。タブは深さ1から作れた最も深い段まで。 */
  stages: readonly Stage[];
  /** 表示中の段の深さ。 */
  depth: number;
  truncation: Truncation | null;
  /** 結果の領域の id(StageCompareView の id。タブと領域の id をここから作る)。 */
  panelId: string;
  onSelect: (depth: number) => void;
}

/** タブの表示「2 · 336字」。 */
function tabTextOf(stage: Stage): string {
  return `${String(stage.depth)} · ${stage.charCount.toLocaleString('ja-JP')}字`;
}

/** 打ち切りの表示「深さ4は100,000字を超えるため作っていません」。 */
export function truncationMessageOf(truncation: Truncation): string {
  return `深さ${String(truncation.depth)}は${truncation.maxStageChars.toLocaleString('ja-JP')}字を超えるため作っていません`;
}

/**
 * 段の切り替え(F4。WAI-ARIA のタブ)。Tab キーでは選んでいるタブに1回で入り、左右の矢印キーで
 * 隣へ、Home・End で端へ移って選ぶ。段を切り替えても、サーバーには問い合わせない。
 */
export function StageTabs({ stages, depth, truncation, panelId, onSelect }: StageTabsProps) {
  const tabs = stages.slice(1);
  const list = useRef<HTMLDivElement>(null);

  const handleKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    const last = tabs.length;
    let next: number;
    switch (event.key) {
      case 'ArrowRight':
        next = Math.min(depth + 1, last);
        break;
      case 'ArrowLeft':
        next = Math.max(depth - 1, 1);
        break;
      case 'Home':
        next = 1;
        break;
      case 'End':
        next = last;
        break;
      default:
        return;
    }
    event.preventDefault();
    onSelect(next);
    list.current?.querySelector<HTMLElement>(`[data-depth="${String(next)}"]`)?.focus();
  };

  return (
    <div className={styles.tabs}>
      <span className={styles.label} id={`${panelId}-tabs-label`}>
        段
      </span>
      <div
        ref={list}
        role="tablist"
        aria-labelledby={`${panelId}-tabs-label`}
        className={styles.list}
      >
        {tabs.map((stage) => {
          const isSelected = stage.depth === depth;
          return (
            <button
              key={stage.depth}
              type="button"
              role="tab"
              className={isSelected ? styles.selected : styles.tab}
              aria-selected={isSelected}
              id={tabIdOf(panelId, stage.depth)}
              aria-controls={tabPanelIdOf(panelId)}
              // 読み上げでは先頭に「深さ」を足す(見える文字を名前に含めたまま。WCAG 2.5.3)
              aria-label={`深さ${tabTextOf(stage)}`}
              tabIndex={isSelected ? 0 : -1}
              data-depth={stage.depth}
              onClick={() => {
                onSelect(stage.depth);
              }}
              onKeyDown={handleKeyDown}
            >
              {tabTextOf(stage)}
            </button>
          );
        })}
      </div>
      {truncation !== null && tabs.length > 0 && (
        <p className={styles.truncation}>{truncationMessageOf(truncation)}</p>
      )}
    </div>
  );
}
