# 定義文学メーカー

文章の中の語(名詞・動詞・形容詞)を、日本語WordNetの定義文に置き換えるWebアプリです。置き換えた定義文の中の語をさらに置き換え、文章が辞書の言葉で膨らんでいく様子を、段を切り替えながら見比べられます。ウリポ(OuLiPo、潜在文学工房)の手法「定義文学(Littérature définitionnelle)」を、日本語の文章で試せます。

**公開中**: https://deflit-maker-446912273769.asia-northeast1.run.app/ (Google Cloud の Cloud Run で動かしています。しばらく使われていないと、最初の表示に時間がかかります)

![変換画面。「吾輩は猫である。名前はまだ無い。」を深さ3で変換し、深さ2の段を表示している。左に深さ1、右に深さ2を並べ、深さ2の最初の定義文のまとまりを選ぶと、深さ1の元の語「通常」が強調され、「元の語: 通常」と表示される](docs/images/screenshot.png)

> ウリポとは関係の無い、個人による非公式のアプリです。

同じ作者の [S+7メーカー](https://github.com/tariki/oulipo-s-7)(文章中の名詞を、辞書でN個先の名詞に置き換える)の仕組み(辞書のビルド、語の抽出、画面の部品など)を流用しています。

## できること

- **定義文への置き換え**: 名詞・動詞・形容詞を、日本語WordNetの定義文(先頭の文)に置き換えます。動詞・形容詞は、定義文の末尾を元の語の活用形に合わせます(例: 「消えた」→「急速に減少し、消えた」)
- **深さ**: 置き換えを何回重ねるかを1〜5で選べます(既定は3)。1回の変換で、深さ1から選んだ深さまでのすべての段を作ります。1つの段が100,000文字を超えたら、その段より深い段は作りません
- **段の見比べ**: 段のタブで切り替え、前の段と表示中の段を並べて表示します。定義文のまとまりを選ぶと、前の段の元の語が強調されます
- **系譜**: まとまりや語を選ぶと、原文の語からそこに至るまでの各段の語と定義文を辿れます
- **置き換えない指定・語義の選び直し**: 見出し語ごとに、置き換えないようにしたり、別の語義(意味)の定義文に変えたりできます。指定はすべての段に当てはまります
- **Web API**: 同じ変換をプログラムから呼べます(認証なし。利用制限あり)
- 入力できる文章は2,000文字までです。入力した文章はサーバーに保存せず、ログにも残しません

## Web API

```bash
curl -X POST https://deflit-maker-446912273769.asia-northeast1.run.app/api/v1/transform \
  -H 'Content-Type: application/json' \
  -d '{"text": "猫が走った。", "depth": 2}'
```

```json
{
  "stages": [
    {
      "depth": 0,
      "text": "猫が走った。",
      "charCount": 6,
      "segments": [
        { "type": "word", "wordIndex": 0, "text": "猫", "pos": "n", "lemma": "猫", "status": "replaced", "synsetId": "02121620-n", "representativeLemma": "にゃんにゃん" },
        { "type": "text", "text": "が" },
        "…"
      ]
    },
    {
      "depth": 1,
      "text": "通常、厚く柔らかい毛皮を持ち、吠えることのできないネコ科の哺乳類：家ネコが自分の足を使って、常時地面から片足を上げ、速く動いた。",
      "charCount": 64,
      "segments": [
        { "type": "word", "wordIndex": 0, "text": "通常", "pos": "n", "lemma": "通常", "status": "replaced", "synsetId": "13942743-n", "representativeLemma": "あたり前", "origin": 0 },
        { "type": "text", "text": "、", "origin": 0 },
        "…"
      ]
    },
    "…"
  ],
  "meta": { "depth": 2, "reachedDepth": 2, "truncation": null, "firstStage": { "wordCount": 2, "replacedCount": 2, "…": "…" }, "dictionaryVersion": "2026.12.0", "attribution": "日本語WordNet 1.1(…)を使用しています。…", "…": "…" }
}
```

- 深さkの段の区切りの `origin` は、深さk−1のどの語(`wordIndex`)の定義文から来たかを表します。置き換えずに引き継いだ語は `carriedFrom` を持ちます
- 置き換えない見出し語は `excludedLemmas`、使う語義は `senseOverrides` で指定できます。語義の一覧は `POST /api/v1/senses`(本文 `{"lemma": "猫", "pos": "n"}`)で取れます
- エンドポイントの一覧、項目の意味、エラーコード、利用制限は、[API仕様書](https://deflit-maker-446912273769.asia-northeast1.run.app/api/docs)を見てください。手元のサーバー(下の「セットアップ」)では、URL を `http://localhost:8000` に読み替えます
- 結果を公開する場合は、応答の `meta.attribution`(辞書の出典)を表示してください。結果の大部分は日本語WordNetの定義文です

## セットアップ

Dev Containerで開くと、依存関係とE2Eテスト用のブラウザの導入まで自動で行います(`.devcontainer/post-create.sh`)。詳しくは[開発ガイドライン「開発環境セットアップ」](docs/development-guidelines.md#開発環境セットアップ)を見てください。

```bash
# 1. 依存関係を入れる(Dev Containerでは自動)
uv sync --directory server
npm ci --prefix web
npm run e2e:install --prefix web

# 2. 日本語WordNetを取得し、変換用辞書を作る(初回のみ。数分かかる)
scripts/fetch-wordnet.sh
scripts/build-dictionary.sh

# 3. 開発サーバーを起動する(画面: http://localhost:5173、API: http://localhost:8000)
scripts/dev.sh
```

- 手順2を省くと、サーバーは起動しますが変換はできません(テストは小さな辞書を自動で作るため、手順2は要りません)
- 環境変数は不要です(既定値で動きます)。変える場合は `.env.example` を `.env` にコピーして編集してください

### Dockerで動かす

アプリ(APIと画面)を1つのイメージにできます。ビルドの中で日本語WordNetを取得して変換用辞書を作るため、手順2は要りません。Dev ContainerにはDockerが入っていないため、Dockerのあるホスト側で実行してください。

```bash
docker build -t deflit-maker .
docker run --rm -p 8000:8000 deflit-maker   # http://localhost:8000
```

- 待ち受けるポートは環境変数 `PORT` で変えられます(Cloud Run などのホスティング先が渡す値に従います)
- 起動してから辞書を読み込み終えるまでの数秒は、変換のAPIが503を返し、画面は「準備中」を表示します
- `scripts/smoke-test-image.sh deflit-maker` で、イメージを起動して動作を確かめられます

### よく使うコマンド

| 目的 | コマンド |
|------|---------|
| プルリクエストを出す前の確認(リント、型チェック、依存の向き、テスト、ビルド、ShellCheck) | `scripts/check.sh` |
| Pythonのテスト | `uv run --directory server pytest` |
| 画面のテスト | `npm test --prefix web` |
| E2Eテスト | `npm run e2e --prefix web` |
| 本物の辞書が必要なテスト(スナップショット、性能) | `uv run --directory server pytest -m "snapshot or performance"` |
| 依存関係のライセンス一覧を作り直す | `scripts/generate-licenses.sh` |
| デプロイした版を確かめる | `scripts/check-deployment.sh <URL>` |

## 技術スタック

- サーバー: Python 3.13、FastAPI、SudachiPy(形態素解析・活用の情報)
- 辞書: 日本語WordNet 1.1から、辞書ビルダー(`server/src/deflitbuilder/`)で変換用辞書(SQLite)を作る。定義文はビルドのときに解析しておく
- 画面: TypeScript、React 19、Vite
- テスト: pytest、Vitest、Testing Library、Playwright
- 公開先: Google Cloud の Cloud Run(S+7メーカーとは別のサービス `deflit-maker`)

## ドキュメント

| ドキュメント | 内容 |
|--------------|------|
| [プロダクト要求定義書](docs/product-requirements.md) | 何を作るか、なぜ作るか |
| [機能設計書](docs/functional-design.md) | 機能、アルゴリズム、API、画面 |
| [技術仕様書](docs/architecture.md) | 技術スタック、構成、性能、セキュリティ |
| [リポジトリ構造定義書](docs/repository-structure.md) | ディレクトリとファイルの置き場所、依存の向き |
| [開発ガイドライン](docs/development-guidelines.md) | コーディング規約、Git運用、テスト、手元の確認とCI |
| [用語集](docs/glossary.md) | このプロジェクトの用語 |
| [デプロイ手順書](docs/deploy.md) | Cloud Run での公開と更新、戻し方 |

## ライセンスとクレジット

このリポジトリのソースコードと文書は、[MITライセンス](LICENSE)で公開しています。

次の辞書データとライブラリは、それぞれのライセンスに従います。MITライセンスの対象ではありません。

| データ・ソフトウェア | ライセンス |
|----------------------|------------|
| [日本語WordNet](https://bond-lab.github.io/wnja/) 1.1(© 2009-2011 NICT、© 2012-2020 Francis Bond ほか) | [日本語WordNetのライセンス](licenses/wordnet-ja.txt) |
| [SudachiDict](https://github.com/WorksApplications/SudachiDict)(© Works Applications Co., Ltd.。UniDic などを含む) | Apache License 2.0([LICENSE](licenses/sudachidict-LICENSE.txt)、[NOTICE](licenses/sudachidict-NOTICE.txt)) |
| [SudachiPy](https://github.com/WorksApplications/sudachi.rs)(© Works Applications Co., Ltd.) | Apache License 2.0([LICENSE](licenses/sudachipy-LICENSE.txt)) |
| そのほかの依存ライブラリ | [Python](licenses/generated/python.txt)、[画面(npm)](licenses/generated/web.txt) の一覧のとおり |

- 変換用辞書(`data/build/deflit-dict.sqlite`)は日本語WordNetとSudachiDictから作るため、これらのライセンスに従います。Gitには入れていません
- テストと品質の確認に使う標準の文章(`data/standard-texts/`。夏目漱石・芥川龍之介・宮沢賢治の作品の一節)は、著作権の保護期間が満了した作品を[青空文庫](https://www.aozora.gr.jp/)から取ったものです。MITライセンスの対象ではありません。出典は各ファイルの冒頭に書いています
- アプリの「このアプリについて」の画面にも、出典とライセンスの全文を載せています
