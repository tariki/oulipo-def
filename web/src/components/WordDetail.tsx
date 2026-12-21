// 流用元: oulipo-s-7@b2c3771 web/src/components/WordDetail.tsx
import { type Ref, useEffect, useRef } from 'react';

import type { LineageItem } from '../stages/buildLineage';
import { LineagePanel } from './LineagePanel';
import styles from './WordDetail.module.css';

interface WordDetailProps {
  /** 面の見出し(「選んだ語: 猫」「選んだまとまり: ネコ科の動物」)。 */
  title: string;
  /** 選んだものの説明(元の語、置き換えなかった理由など)。 */
  description: string;
  lineage: readonly LineageItem[];
  /** 面を開いたときにフォーカスを移す見出し。 */
  headingRef: Ref<HTMLHeadingElement>;
  onClose: () => void;
}

/**
 * 選んだ語の面([P1] F5〜F7)。いまは系譜(F5)を置く。置き換えない指定(F6)と語義の選び直し(F7)は、
 * それぞれの作業で足す。結果の下に置く。面の中の Esc で閉じる(フォーカスは画面が元の要素に戻す)。
 * S+7との違い: 置換経路の代わりに系譜。見出しと説明は画面が作って渡す。
 */
export function WordDetail({ title, description, lineage, headingRef, onClose }: WordDetailProps) {
  const sectionRef = useRef<HTMLElement>(null);
  // 面の中で Esc を押したら閉じる(面の中のどの部品にフォーカスがあっても)
  useEffect(() => {
    const section = sectionRef.current;
    if (section === null) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        onClose();
      }
    };
    section.addEventListener('keydown', handleKeyDown);
    return () => {
      section.removeEventListener('keydown', handleKeyDown);
    };
  }, [onClose]);
  return (
    <section className={styles.detail} aria-labelledby="word-detail-heading" ref={sectionRef}>
      <div className={styles.header}>
        <h2 id="word-detail-heading" className={styles.heading} ref={headingRef} tabIndex={-1}>
          {title}
        </h2>
        <button type="button" className={styles.close} onClick={onClose}>
          閉じる
        </button>
      </div>
      {description !== '' && <p className={styles.description}>{description}</p>}
      {lineage.length > 0 && <LineagePanel items={lineage} />}
    </section>
  );
}
