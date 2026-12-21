// 流用元: oulipo-s-7@b2c3771 web/src/components/ResultView.tsx
import { type ReactNode, type RefObject, useEffect, useId, useMemo, useRef, useState } from 'react';

import type { TransformResponse } from '../api/types';
import type { LineageTarget } from '../stages/buildLineage';
import { groupChunks, previousItems, wordsByIndex } from '../stages/groupChunks';
import { splitParagraphs } from '../stages/splitParagraphs';
import { Panel } from './Panel';
import { ParagraphView } from './ParagraphView';
import styles from './StageCompareView.module.css';
import { TOKEN_SELECTOR } from './TokenButton';
import tokenStyles from './WordToken.module.css';

interface StageCompareViewProps {
  id: string;
  result: TransformResponse;
  /** 表示中の段の深さ(1以上、作れた最も深い段以下)。 */
  depth: number;
  /** 直前の結果か(変換し直している間、文章を編集した後)。薄く表示する。 */
  isStale: boolean;
  /**
   * 語・まとまりを選べるか(文章を編集した後の古い結果では選べなくする)。変換し直している間は
   * 選べるままにし、ボタンから作り直さない(数万個を作り直さないため)。
   */
  isSelectable: boolean;
  /** 表示中の段の見出しの横に置くもの(コピーのボタン)。 */
  actions?: ReactNode;
  /** [P1] まとまり・語を選んだ(クリック・タップ・Enter・Space)。選んだ語の面を開く。 */
  onSelect?: (target: LineageTarget) => void;
}

/** 表示中のツールチップ(結果の領域の中の位置)。 */
interface Tooltip {
  text: string;
  top: number;
  left: number;
}

const LINKED = tokenStyles.linked ?? 'linked';
/** ツールチップの最大幅(CSS の .tooltip の max-width と同じ)。 */
const TOOLTIP_MAX_WIDTH_REM = 16;

function rootFontSize(): number {
  return parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
}

/**
 * 結果ごとの通し番号(段落の key に使う)。新しい結果では、段落を作り直す。
 * WebKit は content-visibility: auto の段落の中身を書き換えただけでは描き直さないことがあり、
 * 変換し直した結果が空に見えたため(S+7で確認)。結果のオブジェクトごとに番号を振る。
 */
const generations = new WeakMap<TransformResponse, number>();
let nextGeneration = 0;
function generationOf(result: TransformResponse): number {
  let generation = generations.get(result);
  if (generation === undefined) {
    generation = nextGeneration;
    nextGeneration += 1;
    generations.set(result, generation);
  }
  return generation;
}

/** 段のタブの id と、タブが切り替える領域の id(StageTabs と共有する)。 */
export function tabIdOf(resultId: string, depth: number): string {
  return `${resultId}-tab-${String(depth)}`;
}

export function tabPanelIdOf(resultId: string): string {
  return `${resultId}-stage`;
}

function tokenOf(target: EventTarget | null): HTMLElement | null {
  return target instanceof Element ? target.closest<HTMLElement>(TOKEN_SELECTOR) : null;
}

/**
 * パネルの中を、Tabキーでは1回で入り、中では左右の矢印キーで移れるようにする
 * (ロービングタブインデックス)。最初の要素だけを Tab で入れるようにし、段落を作り直して
 * フォーカスのあった要素が消えた(フォーカスが body に落ちた)ときは、同じ位置の要素へ戻す。
 */
function useRovingTokens(container: RefObject<HTMLDivElement | null>, deps: unknown[]) {
  const lastFocused = useRef<number | null>(null);
  useEffect(() => {
    const element = container.current;
    if (element === null) {
      return;
    }
    const handleFocusIn = (event: FocusEvent) => {
      const token = tokenOf(event.target);
      if (token !== null) {
        lastFocused.current = Array.from(element.querySelectorAll(TOKEN_SELECTOR)).indexOf(token);
      }
    };
    // ほかの要素へ移ったら忘れる(要素が消えて body に落ちたときは relatedTarget が無いため覚えたまま)
    const handleFocusOut = (event: FocusEvent) => {
      if (event.relatedTarget instanceof Node && !element.contains(event.relatedTarget)) {
        lastFocused.current = null;
      }
    };
    element.addEventListener('focusin', handleFocusIn);
    element.addEventListener('focusout', handleFocusOut);
    return () => {
      element.removeEventListener('focusin', handleFocusIn);
      element.removeEventListener('focusout', handleFocusOut);
    };
  }, [container]);

  useEffect(() => {
    const tokens = Array.from(
      container.current?.querySelectorAll<HTMLElement>(TOKEN_SELECTOR) ?? [],
    );
    const previous = lastFocused.current;
    const restored =
      previous !== null && document.activeElement === document.body ? tokens[previous] : undefined;
    const entry = restored ?? tokens[0];
    tokens.forEach((token) => {
      token.tabIndex = token === entry ? 0 : -1;
    });
    if (restored !== undefined) {
      restored.focus({ preventScroll: true });
    }
    // deps は呼び出し側が渡す(段落を作り直したとき)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
}

/** 矢印キーで同じパネルの前後の要素へ移る。段落を描き直さずに済むよう、tabIndex は DOM を直接切り替える。 */
function moveFocus(token: HTMLElement, step: number): boolean {
  const container = token.closest('[data-roving]');
  if (container === null) {
    return false;
  }
  const tokens = Array.from(container.querySelectorAll<HTMLElement>(TOKEN_SELECTOR));
  const next = tokens[tokens.indexOf(token) + step];
  if (next === undefined) {
    return false;
  }
  token.tabIndex = -1;
  next.tabIndex = 0;
  next.focus();
  return true;
}

/**
 * 前の段と表示中の段を、それぞれ色の面に並べて表示する(F4。PCは左右、スマートフォンは表示中の段が先)。
 * 描画するのはこの2つの段だけ。語・まとまりの操作は、結果の領域でまとめて受ける:
 *
 * - ホバー・フォーカス・タップで、ツールチップ(結果に1つだけ置く)に説明を出し、相手のパネルの
 *   対応する要素のクラスを切り替えて強調する(まとまり ↔ 前の段の元の語)
 * - Esc でツールチップを閉じる(ホバーで出ている表示も、ポインターが離れるまで消す。WCAG 1.4.13)
 * - 左右の矢印キーで、同じパネルの前後の要素へ移る
 */
export function StageCompareView({
  id,
  result,
  depth,
  isStale,
  isSelectable,
  actions,
  onSelect,
}: StageCompareViewProps) {
  const current = result.stages[depth];
  const previous = result.stages[depth - 1];
  const currentParagraphs = useMemo(
    () => splitParagraphs(groupChunks(current?.segments ?? [])),
    [current],
  );
  const previousParagraphs = useMemo(
    () => splitParagraphs(previousItems(previous?.segments ?? [])),
    [previous],
  );
  const previousWords = useMemo(() => wordsByIndex(previous?.segments ?? []), [previous]);
  const generation = generationOf(result);
  const sectionRef = useRef<HTMLElement>(null);
  const currentRef = useRef<HTMLDivElement>(null);
  const previousRef = useRef<HTMLDivElement>(null);
  const tooltipId = useId();
  const tooltipRef = useRef<HTMLDivElement>(null);
  const [tooltip, setTooltip] = useState<Tooltip | null>(null);
  // 選ぶ操作の通知先(イベントを付け直さないよう ref から読む)。どちらの段の要素かは depth から決める
  const selectListener = useRef(onSelect);
  const depthRef = useRef(depth);
  useEffect(() => {
    selectListener.current = onSelect;
    depthRef.current = depth;
  }, [onSelect, depth]);
  useRovingTokens(currentRef, [currentParagraphs, isSelectable]);
  useRovingTokens(previousRef, [previousParagraphs, isSelectable]);

  useEffect(() => {
    const section = sectionRef.current;
    if (section === null) {
      return;
    }
    // ツールチップを出している要素、強調表示している要素、Esc で消した要素
    let active: HTMLElement | null = null;
    let linked: Element[] = [];
    let dismissed: HTMLElement | null = null;

    const close = () => {
      active?.removeAttribute('aria-describedby');
      active = null;
      linked.forEach((element) => {
        element.classList.remove(LINKED);
      });
      linked = [];
      setTooltip(null);
    };
    const open = (token: HTMLElement) => {
      if (token === active) {
        return;
      }
      close();
      active = token;
      token.setAttribute('aria-describedby', tooltipId);
      const { origin, wordIndex } = token.dataset;
      if (origin !== undefined) {
        // まとまり → 前の段の元の語
        linked = Array.from(
          previousRef.current?.querySelectorAll(`[data-word-index="${origin}"]`) ?? [],
        );
      } else if (wordIndex !== undefined) {
        // 前の段の置き換えた語 → 表示中の段のまとまり
        linked = Array.from(
          currentRef.current?.querySelectorAll(`[data-origin="${wordIndex}"]`) ?? [],
        );
      }
      linked.forEach((element) => {
        element.classList.add(LINKED);
      });
      // 要素の最初の行の下に出す(まとまりは行をまたぐため)。右端では、領域からはみ出さないよう
      // ツールチップの最大幅の分だけ左に寄せる
      const box = section.getBoundingClientRect();
      const line = token.getClientRects()[0] ?? token.getBoundingClientRect();
      const maxWidth = Math.min(TOOLTIP_MAX_WIDTH_REM * rootFontSize(), box.width);
      setTooltip({
        text: token.dataset.description ?? '',
        top: line.bottom - box.top,
        left: Math.max(0, Math.min(line.left - box.left, box.width - maxWidth)),
      });
    };

    const handlePointerOver = (event: PointerEvent) => {
      // ツールチップの上にポインターを載せても閉じない(WCAG 1.4.13)
      if (event.target instanceof Node && tooltipRef.current?.contains(event.target) === true) {
        return;
      }
      const token = tokenOf(event.target);
      if (token !== dismissed) {
        dismissed = null;
      }
      if (token === null) {
        // フォーカスのある要素のツールチップは、ポインターが離れても残す
        if (active !== null && active !== document.activeElement) {
          close();
        }
      } else if (token !== dismissed) {
        open(token);
      }
    };
    const handlePointerLeave = () => {
      dismissed = null;
      if (active !== null && active !== document.activeElement) {
        close();
      }
    };
    const handleFocusIn = (event: FocusEvent) => {
      const token = tokenOf(event.target);
      if (token === null) {
        close();
      } else {
        dismissed = null;
        open(token);
      }
    };
    const handleFocusOut = (event: FocusEvent) => {
      if (tokenOf(event.relatedTarget) === null) {
        close();
      }
    };
    const select = (token: HTMLElement) => {
      const { origin, wordIndex } = token.dataset;
      const shown = depthRef.current;
      if (origin !== undefined) {
        selectListener.current?.({ kind: 'chunk', depth: shown, origin: Number(origin) });
      } else if (wordIndex !== undefined) {
        selectListener.current?.({ kind: 'word', depth: shown - 1, wordIndex: Number(wordIndex) });
      }
    };
    const handleClick = (event: MouseEvent) => {
      // タップでも出す(閉じるのは Esc とフォーカスが外れたとき)。選んだ語の面も開く
      const token = tokenOf(event.target);
      if (token !== null) {
        dismissed = null;
        open(token);
        select(token);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      const token = tokenOf(event.target);
      if (token === null) {
        return;
      }
      if (event.key === 'Escape') {
        close();
        dismissed = token;
      } else if (event.key === 'Enter' || event.key === ' ') {
        // button 要素と同じく Enter・Space で押す(Space でページを送らない)
        event.preventDefault();
        dismissed = null;
        open(token);
        select(token);
      } else if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
        if (moveFocus(token, event.key === 'ArrowRight' ? 1 : -1)) {
          event.preventDefault();
        }
      }
    };

    section.addEventListener('pointerover', handlePointerOver);
    section.addEventListener('pointerleave', handlePointerLeave);
    section.addEventListener('focusin', handleFocusIn);
    section.addEventListener('focusout', handleFocusOut);
    section.addEventListener('click', handleClick);
    section.addEventListener('keydown', handleKeyDown);
    const detach = () => {
      section.removeEventListener('pointerover', handlePointerOver);
      section.removeEventListener('pointerleave', handlePointerLeave);
      section.removeEventListener('focusin', handleFocusIn);
      section.removeEventListener('focusout', handleFocusOut);
      section.removeEventListener('click', handleClick);
      section.removeEventListener('keydown', handleKeyDown);
      close();
    };
    // 段や結果が変わったら閉じる(作り直した要素には強調表示が付いていない)。古い結果になって
    // 選べなくなったときと、画面の大きさが変わって位置がずれたときも閉じる
    window.addEventListener('resize', close);
    return () => {
      window.removeEventListener('resize', close);
      detach();
    };
  }, [tooltipId, currentParagraphs, previousParagraphs, isSelectable]);

  if (current === undefined || previous === undefined) {
    return null;
  }
  const key = (index: number) => `${String(generation)}-${String(depth)}-${String(index)}`;
  return (
    <section
      ref={sectionRef}
      id={id}
      className={isStale ? styles.stale : styles.result}
      aria-label="変換の結果"
      tabIndex={-1}
    >
      {/* 段のタブ(StageTabs)が切り替える領域。region の名前(変換の結果)とは別に、選んでいる
          タブを名前にする */}
      <div
        id={tabPanelIdOf(id)}
        role="tabpanel"
        aria-labelledby={tabIdOf(id, depth)}
        className={styles.panels}
      >
        <Panel
          title={`深さ${String(depth)}`}
          tone="replaced"
          actions={actions}
          className={styles.current}
        >
          <div ref={currentRef} className={styles.text} data-roving="">
            {currentParagraphs.map((paragraph) => (
              <ParagraphView
                key={key(paragraph.index)}
                side="current"
                paragraph={paragraph}
                previousWords={previousWords}
                isSelectable={isSelectable}
              />
            ))}
          </div>
        </Panel>
        <Panel
          title={depth === 1 ? '原文' : `深さ${String(depth - 1)}`}
          tone="original"
          className={styles.previous}
        >
          <div ref={previousRef} className={styles.text} data-roving="">
            {previousParagraphs.map((paragraph) => (
              <ParagraphView
                key={key(paragraph.index)}
                side="previous"
                paragraph={paragraph}
                isSelectable={isSelectable}
              />
            ))}
          </div>
        </Panel>
      </div>
      {/* ツールチップは結果に1つだけ置き、内容と位置を差し替える(常に DOM に置き、空なら隠す) */}
      <div
        ref={tooltipRef}
        id={tooltipId}
        role="tooltip"
        className={styles.tooltip}
        hidden={tooltip === null}
        style={tooltip === null ? undefined : { top: tooltip.top, left: tooltip.left }}
      >
        {tooltip?.text}
      </div>
    </section>
  );
}
