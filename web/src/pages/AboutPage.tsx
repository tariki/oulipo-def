import { SiteHeader } from '../components/SiteHeader';
import styles from './TransformPage.module.css';

/**
 * このアプリについて(機能設計書「『このアプリについて』の構成」)。
 * 中身(定義文学の説明、出典とライセンス、利用規約、プライバシーポリシーなど)は、次の作業で書く。
 */
export function AboutPage() {
  return (
    <div>
      <SiteHeader isPageHeading={false} />
      <main className={styles.main}>
        <h1>このアプリについて</h1>
        <p>このページは準備中です。</p>
        <p>
          日本語WordNet 1.1(© 2009-2011 NICT、© 2012-2020 Francis Bond ほか)、SudachiDict(© Works
          Applications Co., Ltd.、Apache License 2.0)を使用しています。
        </p>
      </main>
    </div>
  );
}
