// 流用元: oulipo-s-7@b2c3771 web/src/pages/AboutPage.tsx
import { useEffect } from 'react';

import { parseDictionaryHistory } from '../about/parseDictionaryHistory';
import { DICTIONARY_HISTORY, LICENSE_TEXTS } from '../about/sources';
import { SiteHeader } from '../components/SiteHeader';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import styles from './AboutPage.module.css';

/** ソースコードの置き場所(MITライセンス)。 */
const REPOSITORY_URL = 'https://github.com/tariki/oulipo-def';

/** 不適切な語の報告の窓口(GitHubのIssueのテンプレート)。 */
const REPORT_URL = `${REPOSITORY_URL}/issues/new?template=excluded-word-report.yml`;

/** S+7メーカー(同じ作者の、ウリポの手法の別のアプリ)。 */
const S7_URL = 'https://s7-maker-587760694432.asia-northeast1.run.app/';

/** 目次(節のアンカーと見出し。機能設計書「『このアプリについて』の構成」の順)。 */
const SECTIONS = [
  ['about', '定義文学とは'],
  ['notes', '結果について'],
  ['report', '不適切な語の報告'],
  ['credits', '出典とライセンス'],
  ['dictionary-history', '辞書バージョンの更新履歴'],
  ['api-terms', 'APIの利用規約'],
  ['privacy', 'プライバシーポリシー'],
  ['s7', 'S+7メーカー'],
] as const;

type SectionId = (typeof SECTIONS)[number][0];

/**
 * /about#privacy のように節を指して開いたとき、その節へ移る。このページは開いたときに読み込むため、
 * ブラウザが移ろうとした時点ではまだ節が無いことがある(S+7との違い)。
 */
function useScrollToHash() {
  useEffect(() => {
    const id = decodeURIComponent(window.location.hash.slice(1));
    if (id !== '') {
      document.getElementById(id)?.scrollIntoView();
    }
  }, []);
}

function Section({ id, children }: { id: SectionId; children: React.ReactNode }) {
  const title = SECTIONS.find(([sectionId]) => sectionId === id)?.[1] ?? '';
  return (
    <section id={id} aria-labelledby={`${id}-heading`}>
      <h2 id={`${id}-heading`}>{title}</h2>
      {children}
    </section>
  );
}

/**
 * このアプリについて(機能設計書「『このアプリについて』の構成」)。
 * S+7との違い: 節の中身(定義文学と、このアプリの規則)と、S+7メーカーへのリンクの節。
 */
export function AboutPage() {
  useDocumentTitle('このアプリについて');
  useScrollToHash();
  const releases = parseDictionaryHistory(DICTIONARY_HISTORY);
  return (
    <div>
      <SiteHeader isPageHeading={false} />
      <main className={styles.main}>
        <h1 className={styles.title}>このアプリについて</h1>
        <nav aria-label="目次">
          <ul className={styles.toc}>
            {SECTIONS.map(([id, title]) => (
              <li key={id}>
                <a href={`#${id}`}>{title}</a>
              </li>
            ))}
          </ul>
        </nav>

        <Section id="about">
          <p>
            定義文学({'Littérature définitionnelle'}
            )は、フランスの文学グループ「ウリポ(OuLiPo)」が考えた言葉遊びです。文章中の語を、辞書でのその語の定義文に置き換えます。置き換えた文章の語をまた定義文に置き換え、これを繰り返すと、元の短い文が辞書の言葉で埋め尽くされた長い文章に膨らんでいきます。
          </p>
          <p>
            このアプリは、日本語の文章で定義文学を試すためのものです。置き換えを何回重ねるか(深さ)を1〜5で選ぶと、深さ1から選んだ深さまでのすべての段を作ります。段を切り替えて、前の段と見比べられます。
          </p>
          <p>このアプリの規則は次のとおりです。</p>
          <ul>
            <li>
              置き換えるのは名詞・動詞・形容詞です。固有名詞・代名詞・数詞・形式名詞(「こと」「もの」など)と、補助的に使われる動詞(「する」「ある」「なる」「いる」など)は置き換えません。助詞・助動詞・句読点などは元の文章のまま残します。
            </li>
            <li>
              定義文は日本語WordNetのものを使います。語に意味(語義)がいくつもあるときは、一番よく使われる語義を選びます。定義文が複数の文からなるときは、先頭の文だけを使います。
            </li>
            <li>
              動詞・形容詞は、定義文の末尾を元の語の活用形に合わせてから置き換えます(例:
              「消えた」→「急速に減少し、消えた」)。合わせられない語は置き換えずに残します。
            </li>
            <li>
              「立派です」のように「です」が続く形容詞(形状詞)と、「ようだ」「そうだ」の「よう」「そう」は置き換えません。
            </li>
            <li>
              入力は2,000文字までです。1つの段が100,000文字を超えたら、その段より深い段は作りません(作れた段までを表示します)。
            </li>
          </ul>
          <p>このアプリは個人が作った非公式のものです。ウリポとは関係がありません。</p>
        </Section>

        <Section id="notes">
          <ul>
            <li>
              定義文は、辞書から機械的に選んだものです。意図しない語や、文脈にそぐわない意味の語が出ることがあります。
            </li>
            <li>
              日本語WordNetの定義文は英語から訳したものが多く、翻訳調で読みにくい文があります。
            </li>
            <li>
              同じ文章・同じ深さ・同じ辞書のバージョンなら、何度変換しても同じ結果になります。
            </li>
          </ul>
        </Section>

        <Section id="report">
          <p>
            一般公開の出力としてふさわしくない語(差別語・卑語など)が出た場合は、
            <a href={REPORT_URL}>GitHubのIssue</a>
            からお知らせください。確認のうえ、その語を含む定義文を自動では選ばないようにし、辞書のバージョンを上げて反映します。
          </p>
        </Section>

        <Section id="credits">
          <p>
            このアプリのソースコードは、MITライセンスで
            <a href={REPOSITORY_URL}>GitHub</a>
            に公開しています。辞書データとライブラリは、それぞれのライセンスに従います。
          </p>
          <p>
            このアプリは、日本語WordNet 1.1(© 2009-2011 NICT、© 2012-2020 Francis Bond
            ほか)の定義文、SudachiDict と SudachiPy(© Works Applications Co., Ltd.、Apache License
            2.0)などを使っています。
          </p>
          <p>
            変換の結果の大部分は、日本語WordNetの定義文そのものです。結果を公開する場合は、日本語WordNetとSudachiDictの出典も記載してください。
          </p>
          <p>ライセンスの全文は次のとおりです。</p>
          {LICENSE_TEXTS.map((license) => (
            <details key={license.title} className={styles.license}>
              <summary>{license.title}</summary>
              {/* 高さを抑えてスクロールさせるため、キーボードでもスクロールできるようにする(スクロールする
                  領域の WAI の推奨の形: 名前の付いた region に tabIndex)。jsx-a11y は region を操作できる
                  要素とみなさないため、この1か所だけ外す */}
              {/* eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex */}
              <pre role="region" tabIndex={0} aria-label={`${license.title}のライセンス全文`}>
                {license.text}
              </pre>
            </details>
          ))}
        </Section>

        <Section id="dictionary-history">
          <p>辞書のバージョンが変わると、同じ文章でも結果が変わることがあります。</p>
          {releases.map((release) => (
            // 節(region)を増やさないよう div にする(見出しの h3 で区切りが分かる)
            <div key={release.version}>
              <h3>
                {release.version}({release.date})
              </h3>
              <ul>
                {release.changes.map((change) => (
                  <li key={change}>{change}</li>
                ))}
              </ul>
            </div>
          ))}
        </Section>

        <Section id="api-terms">
          <p>
            変換のAPIは、認証なしで誰でも使えます。使い方は<a href="/api/docs">API仕様書</a>
            をご覧ください。
          </p>
          <ul>
            <li>
              利用制限(回数と、作った文字数)を超える呼び出しや、サービスの運営を妨げる使い方はしないでください。
            </li>
            <li>結果の正しさ・適切さ、サービスの継続は保証しません。</li>
            <li>
              利用制限やAPIの内容は、予告なく変えることがあります(互換性の方針はAPI仕様書に書いています)。
            </li>
            <li>結果を公開する場合は、出典(応答の attribution)を表示してください。</li>
          </ul>
        </Section>

        <Section id="privacy">
          <ul>
            <li>
              入力した文章と変換の結果は、サーバーに保存しません。ログにも残しません(文字数や深さなどの数だけを記録します)。
            </li>
            <li>
              利用状況を知るため、匿名のアクセス解析を行います。送るのは次の項目です。文章や語は送りません。
              <ul>
                <li>画面を開いた・変換した・段を表示した・コピーした、という出来事</li>
                <li>
                  ページを開くたびに作るランダムな番号と、そのページの中での変換の通し番号(どの変換の結果をコピーしたかなどを結び付けるため。端末に保存せず、Cookieも使いません)
                </li>
                <li>
                  変換の設定と結果の数:
                  深さ、作れた深さ、文字数の区分(100文字以下・500文字以下・2,000文字以下)、原文の語の数(置き換えた語・活用を合わせられなかった語などの個数)、成功したか、失敗したときのエラーの種類
                </li>
              </ul>
            </li>
            <li>
              利用制限のため、接続元IPアドレスを直近1分間だけメモリに持ちます。アプリのログには出しません。
            </li>
            <li>
              このアプリはGoogle Cloud(Cloud Run)で動いています。Google
              Cloudが、アクセスの記録(接続元IPアドレス、ブラウザの情報(User-Agent)、参照元、アクセスしたURL、日時)を自動で残します。
            </li>
            <li>
              アクセスの記録と、このアプリのログ(上のアクセス解析の項目と、呼び出しごとの文字数・深さ・処理時間など。文章や語、IPアドレスは含みません)は、最長120日間保存します。開発者が、障害の調査と、利用状況の集計に使います。
            </li>
          </ul>
        </Section>

        <Section id="s7">
          <p>
            同じ作者が、ウリポの別の手法「S+7法」(文章中の名詞を、辞書で7つ先の名詞に置き換える)を試すアプリを公開しています。
          </p>
          <p>
            <a href={S7_URL}>S+7メーカー</a>
          </p>
        </Section>
      </main>
    </div>
  );
}
