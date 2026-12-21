// 流用元: oulipo-s-7@b2c3771 web/src/components/RoutePanel.tsx(置換経路の面を、系譜に置き換えた)
import type { LineageItem } from '../stages/buildLineage';
import styles from './LineagePanel.module.css';

interface LineagePanelProps {
  items: readonly LineageItem[];
}

function depthLabelOf(depth: number): string {
  return depth === 0 ? '原文' : `深さ${String(depth)}`;
}

/**
 * 系譜(PRDのF5)。原文の語から、選んだものまでの各段の語と、語を置き換えた定義文(選んだ語義の
 * 代表的な見出し語つき)を、上から順に並べる(機能設計書「選んだ語の面」)。
 */
export function LineagePanel({ items }: LineagePanelProps) {
  return (
    <section className={styles.lineage} aria-labelledby="lineage-heading">
      <h3 id="lineage-heading" className={styles.heading}>
        系譜
      </h3>
      <ol className={styles.steps}>
        {items.map((item, i) => {
          // 系譜の中で位置は変わらないため、添字を key にしてよい
          switch (item.kind) {
            case 'word':
              return (
                <li key={i} className={styles.word}>
                  <span className={styles.text}>{item.segment.text}</span>
                  <span className={styles.depth}>({depthLabelOf(item.depth)})</span>
                </li>
              );
            case 'definition':
              return (
                <li key={i} className={styles.definition}>
                  <span className={styles.kind}>
                    定義文
                    {item.representativeLemma === undefined ? '' : `(${item.representativeLemma})`}
                  </span>
                  <span className={styles.text}>{item.text}</span>
                  <span className={styles.depth}>({depthLabelOf(item.depth)})</span>
                </li>
              );
            case 'carried':
              return (
                <li key={i} className={styles.carried}>
                  置き換えずに{depthLabelOf(item.depth)}へ引き継ぎ
                </li>
              );
          }
        })}
      </ol>
    </section>
  );
}
