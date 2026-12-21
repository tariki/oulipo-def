# リポジトリ構造定義書 (Repository Structure Document)

> 対象: `docs/product-requirements.md`、`docs/functional-design.md`、`docs/architecture.md`、`docs/development-guidelines.md`、`docs/glossary.md`(2026-12-13)
> S+7メーカー(https://github.com/tariki/oulipo-s-7。以下「S+7」)と同じ構造にし、パッケージ名などを置き換える(`docs/architecture.md`「名前の対応」)。1つのリポジトリに、サーバー(Python)、辞書ビルダー(Python)、画面(TypeScript)を置く。S+7と同じ部分も、この文書だけで分かるように省略せずに書く。S+7と同じものには「(S+7と同じ)」と添える。
> 2026-12-13: リポジトリ構造定義書のレビュー(3.5/5)を反映。辞書ビルダーと共有するモジュールの定義、組み立て専用のモジュール(`composition.py`)、辞書のバージョンを上げる条件の一覧(この文書を正にする)、S+7からの流用の表、import-linterの契約、ワークフローの対象、`.gitignore`(実ファイルに合わせた)、画面の構成の漏れを直した。
> 2026-12-13: S+7と同じ部分を省略せずに書くように改めた(画面の `api/`・`about/` など、`licenses/`、`scripts/` の一覧と実行の決まり、`deploy/` と `.github/`、Dockerfileのステージ、設定ファイル、命名規則、循環依存、`.devcontainer/`、`.gitignore`、`.dockerignore`、ツールの除外)。
> 2026-12-14: 開発環境とCIの土台の実装に合わせた(`server/tests/scripts/`、`tools/analysis/.gitkeep`、import-linterの契約を足す時期)。
> 2026-12-14: ドメインの型とSudachiのアダプタの実装に合わせ、契約 #2 に `deflit.domain`・`deflit.adapters.tokenizer` と `sudachipy` を加えた。
> 2026-12-14: 語の抽出の実装に合わせ、`tests/fixtures/lemma_index.py` と契約 #5 の今の範囲を書いた。
> 2026-12-20: 辞書ビルダーの読み込み・書き出しと定義文の事前解析の実装に合わせた(契約 #5 を2つに分けた、契約 #3・#9 の `logging_config`、辞書ビルダーの依存の表のログと `__main__.py` の Sudachi、除外リストの流用の区分)。

## プロジェクト構造

```
oulipo-def/
├── server/                    # Python: APIサーバーと辞書ビルダー(uvの1プロジェクト)
│   ├── pyproject.toml         # 依存関係と、Ruff・mypy・pytest・import-linterの設定
│   ├── uv.lock
│   ├── src/
│   │   ├── deflit/            # 実行時のサーバー(コンテナに入る)
│   │   └── deflitbuilder/     # 辞書ビルダー(コンテナに入らない)
│   └── tests/                 # Pythonのテスト
├── web/                       # TypeScript: 画面(ビルドして静的ファイルにする)
│   ├── package.json
│   ├── package-lock.json
│   ├── src/
│   └── tests/                 # 画面のユニットテストとE2Eテスト
├── data/                      # 辞書の元データ・ビルド結果・報告・標準の文章・除外リスト
├── licenses/                  # 辞書・ライブラリのライセンス文
├── scripts/                   # 開発・ビルド用のスクリプト
├── tools/
│   └── analysis/              # 計測スクリプト(architecture.md「設計前の検証結果」)
├── deploy/                    # Cloud Runの設定(最初の公開の作業で作る)
├── .github/                   # GitHub Actions、Dependabot、テンプレート
├── .devcontainer/             # 開発環境(Dev Container)
├── docs/                      # 永続ドキュメント
├── .steering/                 # 作業単位のドキュメント(Git管理外)
├── .claude/                   # Claude Codeの設定
├── Dockerfile                 # マルチステージビルド(画面・辞書・実行用)
├── .dockerignore
├── .env.example               # 環境変数の見本(既定値で動くため任意)
├── .gitignore
├── CLAUDE.md
├── CHANGELOG.md               # 版ごとの変更履歴
├── LICENSE                    # このアプリのライセンス(MIT)
└── README.md                  # 概要、公開URL、APIの例、セットアップ手順、ライセンスとクレジット
```

**`server/` と `web/` に分ける理由**(S+7と同じ): 言語ごとに依存関係の管理とツールが独立する。サーバーと辞書ビルダーは、語の抽出と辞書の形式を共有するため同じPythonプロジェクトに置き、パッケージを分けて実行用のイメージに辞書ビルダーを入れない。

## ディレクトリ詳細

### server/src/deflit/ (実行時のサーバー)

アーキテクチャ設計書のレイヤー構造をそのままディレクトリにする。S+7の対応するファイル(`server/src/s7/` 以下)からコピーするものは、下の「S+7からの流用」の表に一覧する。「(共有)」と付けたモジュールは辞書ビルダーと共有する(下記「辞書ビルダーと共有するモジュール」)。

```
server/src/deflit/
├── __init__.py
├── app.py                         # FastAPIアプリの組み立て(ミドルウェアの登録順、ルーター・静的ファイルの登録、辞書の読み込みのスレッド)。CORS・GZipはStarletteのミドルウェアをここで登録する(ファイルは作らない)
├── composition.py                 # 変換処理の部品の組み立て(DictionaryRepository、SudachiTokenizer、WordExtractor、StageExpander、TransformServiceを作る関数)。app.py・品質の報告・tools/analysis/ が同じ組み立てを使うため
├── config.py                      # 環境変数(DEFLIT_*)から読む設定
├── logging_config.py              # 構造化ログの設定と、本文を除外するログ出力関数
├── api/                           # APIレイヤー
│   ├── routers/
│   │   ├── transform.py           # POST /api/v1/transform
│   │   ├── senses.py              # POST /api/v1/senses(見出し語は本文で送る)[P1: F7]
│   │   ├── meta.py                # GET /api/v1/meta
│   │   ├── events.py              # POST /api/v1/events(解析用)
│   │   ├── docs.py                # GET /api/docs(Swagger UIに画面と同じ見出しの帯を付ける)
│   │   └── health.py              # GET /healthz、GET /readyz
│   ├── schemas/                   # Pydanticのリクエスト・レスポンスの型(キー名はcamelCase)
│   │   ├── base.py
│   │   ├── transform.py
│   │   ├── senses.py
│   │   ├── meta.py
│   │   ├── events.py
│   │   └── errors.py
│   ├── middleware/
│   │   ├── security_headers.py
│   │   ├── request_logging.py
│   │   ├── body_size_limit.py     # 1MBを超える本文を413で断る
│   │   ├── startup_gate.py
│   │   ├── internal_error.py
│   │   └── rate_limiter.py        # 回数はミドルウェア、生成した文字数は変換の後に加える
│   ├── static_files.py
│   ├── openapi_description.py     # API仕様書の全体の説明(段とorigin・carriedFromの読み方、打ち切りを含む)
│   ├── error_handlers.py          # エラーコードとHTTPステータスの対応(唯一の場所)
│   └── dependencies.py            # ルーターの依存関数(生成した文字数の枠の判定など)
├── services/                      # サービスレイヤー
│   ├── transform_service.py       # TransformService(同時実行を2つに制限するセマフォを持つ)
│   ├── word_extractor.py          # WordExtractor(名詞・動詞・形容詞の抽出と引き当て)(共有)
│   ├── noun_matcher.py            # 名詞の最長一致と引き当て(S+7のNounExtractorの中身。WordExtractorが使う)(共有)
│   ├── formal_nouns.py            # 形式名詞の除外リスト(唯一の正)(共有)
│   ├── form_classifier.py         # 元の語の活用形(Form)の判定(機能設計書「4.」ステップ1)(共有)
│   ├── ending_classifier.py       # 定義文の末尾の種類(EndingClass)の判定(ステップ2)(共有)
│   ├── sudachi_names.py           # Sudachiの活用型・活用形の名前とConjClass・EndingClass・Formの判定材料の対応表(機能設計書「Sudachiの名前との対応」)(共有)
│   ├── conjugation_table.py       # 活用表(五段の行・一段・サ変・カ変・形容詞・助動詞の語尾)
│   ├── inflector.py               # Inflector、Inflection(ステップ3・4)
│   ├── sense_selector.py          # SenseSelector
│   ├── stage_expander.py          # StageExpander(段の展開)
│   ├── response_builder.py        # Tokenの列からレスポンスの区切りを組み立てる関数(機能設計書「7.」)
│   ├── request_resolver.py        # 除外・語義の指定(表記と品詞)をlemma_idに直し、使えない指定を振り分ける [P1]
│   ├── sense_service.py           # SenseService [P1: F7]
│   └── meta_service.py            # MetaService
├── repositories/                  # データレイヤー
│   ├── dictionary_repository.py   # DictionaryRepository(LemmaIndexを実装する)
│   └── dictionary_schema.py       # 変換用辞書のテーブル定義と、Tokenの列のJSONの読み書き(共有)
├── adapters/                      # 外部ライブラリの境界
│   ├── tokenizer.py               # Tokenizerインターフェース(Protocol)
│   └── sudachi_tokenizer.py       # Sudachiによる実装(活用型・活用形・正規化表記も返す)
└── domain/                        # レイヤーをまたいで使う型(他に依存しない)
    ├── dictionary.py              # Lemma, Synset, Sense, Ending, EndingClass, DictionaryMeta, LemmaIndex(Protocol)
    ├── text.py                    # Morpheme(形態素。Tokenizerが返す)
    ├── token.py                   # Token, WordInfo, MorphInfo, WordPos, Form, ConjClass
    ├── limits.py                  # 入力の上限(2,000文字、深さ1〜5、1段100,000文字)と利用制限の値
    ├── transform.py               # WordStatus, StageToken, StageTokens, WordOutcome, ExpansionResult, Truncation, TransformResult
    └── errors.py                  # DomainErrorとその派生(LemmaNotFoundError、DictionaryIntegrityError など)
```

- 各ディレクトリの `__init__.py` は空にする(S+7と同じ。辞書ビルダーが必要なモジュールだけを取り込めるように)
- 活用に関わる処理は、判定(`form_classifier.py`・`ending_classifier.py`)、表(`conjugation_table.py`)、合わせ(`inflector.py`)に分ける。表の各行をテストしやすくするため

#### api/

**役割**: HTTPの入出力、入力検証、利用制限、エラー形式の統一、ログ、静的ファイルの配信

**命名規則**(S+7と同じ): ルーターはURLの資源名、スキーマは対応するルーターと同じファイル名

**依存関係**:
- 依存可能: `services/`、`domain/`、`config.py`、`logging_config.py`
- 依存禁止: `repositories/`、`adapters/`、`composition.py`(部品は `app.py` から受け取る)
- 辞書を引く処理(除外・語義の指定を `lemma_id` に直す `request_resolver.py` など)は、`services/` の関数として呼ぶ。`api/` から `repositories/` を直接使わない

#### services/

**役割**: 変換のロジック(機能設計書のアルゴリズム)

**命名規則**(S+7と同じ): クラスを持つモジュールは1クラス1モジュールで、クラス名のsnake_case。関数や定数だけのモジュールは内容を表す名詞のsnake_case

**依存関係**:
- 依存可能: `domain/`、`repositories/`、`adapters/tokenizer.py`(インターフェースのみ)
- 依存禁止: `api/`、FastAPI・Starlette、`adapters/sudachi_tokenizer.py`、`config.py`、`logging_config.py`
- 辞書ビルダーと共有するモジュール(下記)は、より狭い規則に従う

#### 辞書ビルダーと共有するモジュール

定義文の解析を入力文と同じ規則で行うため、辞書ビルダーは次のモジュールを使う(architecture.md「辞書ビルダー」)。ツリーで「(共有)」と付けたもの。

| モジュール | 依存してよい先 |
|------------|----------------|
| `services/word_extractor.py`、`noun_matcher.py`、`formal_nouns.py`、`form_classifier.py`、`ending_classifier.py`、`sudachi_names.py` | `domain/`、`adapters/tokenizer.py`(インターフェース)、この表の中のモジュール同士 |
| `repositories/dictionary_schema.py` | `domain/` |

- 見出し語の引き当ては `domain.dictionary.LemmaIndex` だけを使い、`repositories/dictionary_repository.py` に依存しない
- `conjugation_table.py`・`inflector.py` は共有しない(実行時の活用にだけ使う。`ending_classifier.py` が五段の行を決めるときは `sudachi_names.py` を使う)
- 共有するモジュールを変えると、辞書の中身(解析済みの定義文)と実行時の結果の両方が変わる。辞書のバージョンを上げる(下記「辞書のバージョンを上げる条件」)

#### repositories/

**役割**: 変換用辞書の読み込みと検索。`dictionary_schema.py` はDDLとTokenの列のJSONの形を持ち、辞書ビルダーと共有する

**依存関係**: 依存可能は `domain/` だけ

#### adapters/

**役割**: Sudachiを `Tokenizer` インターフェースで包む。Sudachiの `Tokenizer` はスレッドごとに作る(S+7と同じ)

**依存関係**: 依存可能は `domain/` とSudachiPy

#### domain/

**役割**: レイヤーをまたいで使う値の型と定数。他のレイヤーに依存しない

#### composition.py

**役割**: 変換処理の部品を組み立てる関数(`build_transform_service(dictionary_path)`。Web API 用には、変換用辞書を1回だけ読み込んで変換処理と `RequestResolver` を作る `build_app_services`)。`app.py`、辞書ビルダーの品質の報告、`tools/analysis/` の計測スクリプトが同じ組み立てを使い、同時実行数や辞書のバージョンの渡し方がずれないようにする(このアプリで追加。S+7は `app.py` と品質の報告で別に組み立てていた)

**依存関係**: `services/`、`repositories/`、`adapters/`(`sudachi_tokenizer.py` を含む)、`domain/`。`api/`・`config.py` には依存しない(パスなどは引数で受け取る)

### server/src/deflitbuilder/ (辞書ビルダー)

```
server/src/deflitbuilder/
├── __init__.py
├── __main__.py                # コマンドの入口: python -m deflitbuilder build ... / python -m deflitbuilder quality ...
├── version.py                 # DICTIONARY_VERSION(例: "2026.12.0")と BUILT_AT(そのバージョンを決めた日。DictionaryMeta.built_at。実行時刻は使わない)
├── dictionary_builder.py      # DictionaryBuilder(下の処理を順に呼ぶ)
├── wordnet_reader.py          # WordNetReader(名詞・動詞・形容詞、sid=0の定義文)
├── lemma_indexer.py           # LemmaIndexer(見出し語に番号を振る。ビルド中のLemmaIndexを実装する)
├── sense_ranker.py            # SenseRanker
├── excluded_lemma_filter.py   # ExcludedLemmaFilter(語義のauto_selectableを決める)
├── definition_analyzer.py     # DefinitionAnalyzer(定義文の加工、解析、bodyとendingへの分割)
├── dictionary_writer.py       # deflit-dict.sqliteへの書き込み
├── build_report.py            # ビルドの報告
├── quality_report.py          # 品質の報告(QualityReporter)と、標準の文章を読む read_standard_text(スナップショット・性能のテストも使う)。S+7と同じファイル名にする(クラス名のsnake_caseの規則の例外。コマンド名 quality と合わせるため)
└── errors.py                  # BuildError
```

**依存関係**:

| 辞書ビルダーのモジュール | 依存してよい `deflit` のモジュール |
|--------------------------|-----------------------------------|
| すべて | `deflit.domain`。ログの `deflit.logging_config` は `__main__.py`・`dictionary_builder.py`・`quality_report.py` だけ(開発ガイドライン「2. 入力文を残さない」の表) |
| `dictionary_builder.py`、`definition_analyzer.py`、`lemma_indexer.py` | 上に加えて、辞書ビルダーと共有するモジュール(`deflit.services` の6つと `deflit.repositories.dictionary_schema`)、`deflit.adapters`(`sudachi_tokenizer.py` を含む) |
| `dictionary_writer.py` | 上に加えて、`deflit.repositories.dictionary_schema` |
| `quality_report.py` | 上に加えて、`deflit.composition`(変換処理を動かすため。`deflit.services`・`deflit.repositories` の個々のモジュールは直接取り込まず、組み立てた `TransformService` を使う) |

- 依存禁止: `deflit.api`、`deflit.app`、`deflit.config`。また **`deflit` から `deflitbuilder` への依存は禁止**
- `__main__.py` は、コマンドの引数を読んで `dictionary_builder.py`・`quality_report.py` を呼ぶだけにする。定義文の解析に使う `SudachiTokenizer` を作るため、`deflit.adapters`(`sudachi_tokenizer.py` を含む)も取り込んでよい

### 辞書のバージョンを上げる条件

変換結果が変わるファイルの一覧。**この表を正とする**(architecture.md「変換用辞書のバージョン管理」と開発ガイドライン「変換用辞書を変えるときの手順」はここを参照する)。どれかを変えたら `deflitbuilder/version.py` の `DICTIONARY_VERSION` と `BUILT_AT` を更新する。

| 区分 | ファイル・データ |
|------|------------------|
| 語の抽出の規則 | `deflit/services/word_extractor.py`、`noun_matcher.py`、`formal_nouns.py` |
| 活用の規則 | `deflit/services/form_classifier.py`、`ending_classifier.py`、`sudachi_names.py`、`conjugation_table.py`、`inflector.py` |
| 段の展開とレスポンス | `deflit/services/stage_expander.py`、`response_builder.py` |
| 語義の選び方 | `deflit/services/sense_selector.py`、`deflitbuilder/sense_ranker.py`、`excluded_lemma_filter.py` |
| 定義文の加工 | `deflitbuilder/definition_analyzer.py` |
| 元データの読み込みと番号 | `deflitbuilder/wordnet_reader.py`、`lemma_indexer.py` |
| 辞書の形式 | `deflit/repositories/dictionary_schema.py`(テーブル定義と `body`・`ending` のJSONの形式) |
| データ | `data/excluded-lemmas.txt`、`data/wnjpn.db.sha256`(元データの版) |
| 依存関係 | SudachiPy・SudachiDict-coreの版(`server/uv.lock`) |

- `inflector.py`・`form_classifier.py`・`stage_expander.py` などは実行時にだけ使うが、変えると結果が変わるため条件に含める
- 結果を変えない整理(リファクタリング)で、スナップショットと品質の報告に差分が出なければ、バージョンを上げなくてよい(確かめ方は開発ガイドライン「辞書のバージョンを上げなくてよい場合」)

### server/tests/ (Pythonのテスト)

```
server/tests/
├── conftest.py                    # 共通のフィクスチャ(wnjpn_sample.sqlから小さな変換用辞書をセッションごとに1回ビルドする)と、スナップショットの更新のオプション --update-snapshots(pytest_addoption)
├── fixtures/
│   ├── fake_tokenizer.py          # 決まった形態素を返す偽物のTokenizer
│   ├── lemma_index.py             # 表記と品詞の一覧から作るLemmaIndex(語の抽出のテスト用)
│   ├── lexicon.py                 # 小さな辞書を使うテストのための定数(見出し語・概念IDの名前。wnjpn_sample.sqlの中身と対応させる)
│   ├── sample_wordnet.py          # wnjpn_sample.sqlからSQLiteのファイルを作る関数(S+7と同じ)
│   └── wnjpn_sample.sql           # 小さなwnjpn.db(数十語。名詞・動詞・形容詞)。ユニット・統合テストの辞書はすべてここから作る
├── unit/                          # ソースと同じ構造(unit/deflit/services/test_inflector.py など)
│   ├── deflit/
│   └── deflitbuilder/
├── sudachi/                       # 本物のSudachiを使うテスト(活用表、Formの判定、語の抽出の品詞)
├── scripts/                       # scripts/ のスクリプトのテスト(check-dictionary-version.sh を一時的なGitのリポジトリで動かす)
├── integration/
│   ├── api/                       # TestClientでのAPIのテスト
│   └── builder/                   # 小さなwnjpn.dbでの辞書ビルダーのテスト
├── snapshot/                      # 標準の文章3本を深さ3で変換した結果(本物の辞書が必要)
│   ├── expected/                  # wagahai.json、rashomon.json、chumon.json
│   └── test_snapshot.py
└── performance/                   # 性能テスト(本物の辞書が必要)
    └── test_transform_2000.py     # 入力2,000文字・深さ5のサーバーの処理
```

- テストファイル名は `test_[対象のモジュール名].py`
- テストは `deflit` と `deflitbuilder` のどのモジュールも取り込んでよい(import-linterの契約の対象外)。ただし `api/` のテストは `TestClient` を通し、`services/` を直接呼ばない
- 本物の辞書が必要なテスト(`snapshot`・`performance`)はpytestのマーカーで分け、普段のテストでは動かさない(S+7と同じ)
- `sudachi/` のテストは本物のSudachiを使うが辞書は使わないため、普段のテストで動かす(活用の規則がSudachiの名前に依存するため。architecture.md「リスクと技術的負債」#1)

### web/ (画面)

S+7の `web/` と同じ構成。S+7の `segments/` を `stages/` に変え、段の処理を置く。

```
web/
├── package.json
├── package-lock.json
├── index.html
├── vite.config.ts
├── vitest.config.ts
├── playwright.config.ts           # PC幅とスマートフォン幅360px。手元ではChromiumのプロジェクトだけ、CI(main.yml)では環境変数でWebKitのプロジェクトも動かす
├── tsconfig.json                  # プロジェクト参照(tsc -b)の親
├── tsconfig.app.json              # src/ 用
├── tsconfig.node.json             # vite.config.ts など設定ファイル用
├── tsconfig.test.json             # tests/ 用
├── eslint.config.js               # ディレクトリ間の依存のルールもここに書く
├── .prettierrc
├── public/
├── src/
│   ├── main.tsx
│   ├── App.tsx                    # ルーティング(/、/about)。ApiClientを作り、apiClientContextで渡す
│   ├── pages/
│   │   ├── TransformPage.tsx
│   │   ├── AboutPage.tsx
│   │   └── messages.ts
│   ├── hooks/
│   │   ├── apiClientContext.tsx
│   │   ├── useServerReadiness.ts  # 準備中の確認。再試行の仕組み ReadinessPoller(Reactに依存しないクラス)も同じファイルに置く(S+7と同じ)
│   │   ├── useTransform.ts
│   │   ├── useStageSelection.ts   # 表示中の段と stage_view の送信
│   │   └── useSenses.ts           # [P1: F7]
│   ├── components/                # 部品(1部品1ファイル。CSS Modulesを同じ名前で置く)
│   │   ├── SiteHeader.tsx、Wordmark.tsx、Panel.tsx、SkipLink.tsx、StatusBanner.tsx
│   │   ├── TextInput.tsx、DepthInput.tsx、TransformButton.tsx、CopyButton.tsx
│   │   ├── StageTabs.tsx、StageCompareView.tsx、ParagraphView.tsx
│   │   ├── DefinitionChunk.tsx、WordToken.tsx、TokenButton.tsx(まとまりと語の共通のボタン)、Legend.tsx
│   │   └── WordDetail.tsx、LineagePanel.tsx、SensePicker.tsx   # [P1]
│   ├── api/
│   │   ├── ApiClient.ts           # X-Deflit-Client: web を付ける
│   │   ├── ApiError.ts
│   │   ├── types.ts               # generated/ の型に名前を付けて公開する
│   │   └── generated/schema.d.ts  # OpenAPIから生成(Git管理)
│   ├── stages/                    # 段の区切りの処理(Reactに依存しない関数)
│   │   ├── groupChunks.ts         # 同じoriginの区切りを定義文のまとまりにする
│   │   ├── buildLineage.ts        # originとcarriedFromを辿って系譜を作る [P1: F5]
│   │   └── splitParagraphs.ts     # 段落と2,000文字ごとの分割(S+7の segments/ から流用)
│   ├── text/countChars.ts         # コードポイント数で数える
│   ├── about/                     # 「このアプリについて」のデータの読み込み
│   ├── analytics/trackEvent.ts
│   └── styles/
│       ├── tokens.css             # 色・間隔の変数(S+7と同じ値)
│       └── global.css
└── tests/
    ├── setup.ts
    ├── support/fakeTransform.ts   # 変換の偽物(小さな辞書の規則で段と区切りを作る)。unit と e2e の両方で使う
    ├── unit/                      # src/ と同じ構造
    └── e2e/                       # Playwright
```

#### pages/、hooks/、components/

- `pages/` は画面全体、`hooks/` は状態とAPIの呼び出し、`components/` は表示だけを受け持つ(S+7と同じ。各ファイルの責務は開発ガイドライン「画面の責務の分け方」)
- `components/` は `ApiClient`・`trackEvent`・`hooks/` を呼ばない。データはpropsで受け取り、操作はコールバックで返す
- `pages/messages.ts` に、エラーと入力のメッセージの文言を集める(機能設計書「エラーの分類」)

#### api/

- `ApiClient.ts` が `/api/v1/*` の呼び出しをまとめる。部品からは直接 `fetch` を呼ばない(S+7と同じ)
- `generated/schema.d.ts` は `scripts/generate-api-types.sh` で作り、Git管理する。手で直さない
- `types.ts` は `generated/` の型に名前を付けて公開する。ほかのディレクトリはここからだけ型を取り込む

#### about/、analytics/、text/

- `about/`: ビルド時に `licenses/` のテキストと `data/dictionary-history.md` を読み込む(`sources.ts`)。更新履歴はReactの要素に直す(`parseDictionaryHistory.ts`。HTMLとして差し込まない)(S+7と同じ)
- `analytics/trackEvent.ts`: `POST /api/v1/events` への送信。失敗しても表示せず、再送もしない(S+7と同じ)
- `text/countChars.ts`: 文字数をコードポイント数で数える唯一の場所(S+7と同じ)

#### stages/

- 段の区切りを画面の表示の形に直す関数を置く。Reactに依存せず、ユニットテストで確かめる
- S+7の `segments/` に当たる。段落と2,000文字ごとの分割(`splitParagraphs.ts`)はS+7からそのまま流用する

### data/ (辞書データと標準の文章)

```
data/
├── wnjpn.db.sha256            # 日本語WordNet 1.1のSHA-256(S+7と同じ値。Git管理)
├── excluded-lemmas.txt        # 置換先から除外する語のリスト(S+7から引き継ぐ。Git管理。1行1語、#以降はコメント)
├── dictionary-history.md      # 辞書バージョンの更新履歴(Git管理)
├── standard-texts/            # 標準の文章3本(S+7と同じ作品の冒頭から2,000文字以内。Git管理)
│   └── [テキスト名].txt
├── source/                    # wnjpn.dbのダウンロード先(中身はGit管理外。.gitkeepだけ管理する)
├── build/                     # deflit-dict.sqliteの出力先(中身はGit管理外。.gitkeepだけ管理する)
└── reports/
    ├── build-report.json      # ビルドの報告(Git管理)
    ├── quality-report.json    # 品質の報告(深さ1の置換率、活用の合わせ損ない率、深さごとの文字数。Git管理)
    └── quality-baseline.json  # 基準値(専用のプルリクエストでだけ更新する。開発ガイドライン「品質の基準値の更新」)
```

- `excluded-lemmas.txt` はS+7のリストを引き継ぐ。S+7でリストを更新したら、こちらにも反映するかを確かめる(PRDのF2「公開の前提条件」)

### licenses/ (ライセンス文)

S+7と同じ構成。

```
licenses/
├── wordnet-ja.txt             # 日本語WordNetのライセンス全文
├── sudachidict-LICENSE.txt
├── sudachidict-NOTICE.txt
├── sudachipy-LICENSE.txt
└── generated/                 # 依存ライブラリのライセンス一覧(scripts/generate-licenses.sh で生成。Git管理)
    ├── python.txt             # 実行時のPythonの依存関係
    └── web.txt                # 画面に含まれるnpmの依存関係
```

- 「このアプリについて」は、ビルド時にここのテキストと `data/dictionary-history.md` を読み込んで表示する(`web/src/about/sources.ts`)
- `generated/` はGit管理する。生成していない状態で画面のビルドやテストが失敗しないようにするため。依存関係を変えたら作り直してコミットし、CIで作り直して差分が無いことを確かめる(APIの型と同じ扱い)
- 辞書ビルダーは `wordnet-ja.txt` を変換用辞書の `meta` テーブル(`license_wordnet`)に含める

### scripts/ (開発・ビルド用のスクリプト)

S+7と同じものを置き、中で使う名前(パッケージ名、辞書のファイル名、イメージ名)を置き換える。

| ファイル | 内容 |
|----------|------|
| `fetch-wordnet.sh` | `wnjpn.db` をダウンロードし(配布元の bond-lab/wnja の v1.1 のリリース。`WORDNET_URL` で変えられる)、`data/wnjpn.db.sha256` で中身を確かめる |
| `build-dictionary.sh` | `deflitbuilder build` と `deflitbuilder quality` を実行し、`data/build/deflit-dict.sqlite` と2つの報告を作る(品質の基準値から5ポイント以上悪くなった値があれば警告を出す。失敗にはしない) |
| `check-dictionary-version.sh` | 辞書のバージョンの上げ忘れと、基準値のファイルの不正な更新を見つける(内容は開発ガイドライン「辞書のバージョンの上げ忘れの検出」)。`check.sh` と `ci.yml` で使う |
| `check-reports.sh` | 2つの報告(`build-report.json`・`quality-report.json`)を作り直し、コミット済みのものと一致するかを確かめる(CIで使う) |
| `export-openapi.py` | サーバーのOpenAPI仕様をJSONで出力する(サーバーを起動せずに) |
| `generate-api-types.sh` | `export-openapi.py` の出力から、openapi-typescript で `web/src/api/generated/schema.d.ts` を作る |
| `generate-licenses.sh` | Python(実行時の依存関係のみ)とnpm(画面に含まれる依存関係のみ)のライセンス一覧と、各パッケージのライセンスファイル(LICENSE・NOTICEなど)の全文を `licenses/generated/` に作る。中で `list-python-licenses.py`(`importlib.metadata`)と `list-npm-licenses.mjs`(`npm ls` と各パッケージの `package.json`)を使う |
| `dev.sh` | 開発時にサーバー(Uvicorn)と画面(Viteの開発サーバー)を同時に起動する |
| `check-deployment.sh` | デプロイした版をURLだけで確かめる。辞書の読み込み後の変換とスナップショットとの一致、語義の一覧、画面のCSP、`X-Forwarded-For` の先頭を偽装しても利用制限を回避できないこと |
| `smoke-test-image.sh` | Dockerのイメージを起動し、`PORT` での待ち受け、辞書の読み込み後の変換、画面のCSP、root以外での実行、要らないもの(`wnjpn.db`・Node.js・辞書ビルダー・uv)が無いこと、1GB以下を確かめる(`docker.yml` と、Dockerのあるホスト側で使う) |
| `check.sh` | リント、整形の確認、型チェック、依存の向きの検査、ユニット・統合テストとカバレッジ、画面のビルド、ShellCheckをまとめて実行する(内容は開発ガイドライン「手元で確かめることとCI」) |

| `list-python-licenses.py` | `generate-licenses.sh` から呼ぶ。実行時のPythonの依存関係のライセンスを `importlib.metadata` で集める |
| `list-npm-licenses.mjs` | `generate-licenses.sh` から呼ぶ。`npm ls` で画面に含まれる依存関係を求め、各パッケージの `package.json` からライセンスを集める(Node.jsのESモジュールのため `.mjs`) |

**命名規則**(S+7と同じ): Pythonと `.mjs` のファイルも含めてkebab-case(取り込まずにコマンドとして実行するだけのため)

- `scripts/*.py` は `server/` の外にあるため、`check.sh` が `ruff check`・`ruff format --check` を別に実行する(`tools/analysis/` と同じ扱い。mypyのstrictは求めない)

**実行の決まり**(S+7と同じ):
- どのスクリプトも、Dev Containerのリポジトリ直下から実行できるようにする
- Pythonのツールは `uv run --directory server ...` で実行する。`--directory` は作業ディレクトリを `server/` に移すため、pytest・mypy・Ruff・import-linterが `server/pyproject.toml` の設定を読む(`--project` は作業ディレクトリを変えないため使わない)
- 画面のツールは `npm --prefix web ...` で実行する

### tools/analysis/ (計測スクリプト)

- architecture.mdの「設計前の検証結果」を本物の処理で測り直すスクリプトを置く(試作のスクリプトは残していない)
- スクリプトを置くまでは `.gitkeep` だけを置く(`scripts/check.sh` の `ruff check ../tools/analysis` が、ディレクトリが無いと失敗するため)
- 置く予定: `measure_stage_growth.py`(段ごとの文字数と処理時間、レスポンスの大きさ)、`measure_inflection.py`(品詞ごとの活用の合わせ損ない率と理由の内訳)、`measure_sense_frequency.py`(品詞ごとの語義頻度の有効性)
- 実行時のサーバー・辞書ビルダーからは参照しない。`uv run --directory server python ../tools/analysis/[スクリプト名].py` で実行する
- ファイル名はsnake_case(S+7と同じ)

### deploy/ と .github/

S+7と同じ構成。CIのワークフローは実装の初期に、`deploy/` は最初の公開の作業で作る。

```
deploy/
└── cloudrun/
    ├── cloudbuild.yaml        # Cloud Buildでイメージを作る設定(BuildKitを有効にする。Dockerfileが RUN --mount を使うため)
    └── cleanup-policy.json    # Artifact Registryのクリーンアップポリシー(直近3つのイメージを残す)

.github/
├── workflows/
│   ├── ci.yml                 # プルリクエストとmainへのマージ: リント、型チェック、依存の向きの検査、ユニット・統合テスト(sudachiを含む)、脆弱性の検査、画面のビルド、APIの型とライセンス一覧の差分確認
│   ├── pr-title.yml           # プルリクエストのタイトルの形式(タイトルの編集でも動く。ci.yml を走り直させないため分ける)
│   ├── docker.yml             # Dockerのイメージのビルドと起動の確認(scripts/smoke-test-image.sh)。mainへのマージ、イメージの中身に関わるファイル(下記)を変えたプルリクエスト、手動実行のときだけ
│   ├── dictionary.yml         # 本物の辞書のビルド、報告の一致の確認、スナップショット、性能(サーバー)。mainへのマージ、辞書や変換の処理に関わるファイルを変えたプルリクエスト、手動実行のときだけ
│   └── main.yml               # mainへのマージ: E2E(画面の性能を含む。内容はarchitecture.md「CI/CD」)
├── pull_request_template.md   # 内容は開発ガイドラインの「プルリクエスト」
├── ISSUE_TEMPLATE/
│   └── excluded-word-report.yml  # 不適切な語の報告用(PRDのF2)
└── dependabot.yml             # uv・npm・Docker(ベースイメージ)・GitHub Actions。週1回、groupsでまとめる。SudachiPy・SudachiDictは対象外にする
```

- **`docker.yml` の対象のファイル**(`paths`): `Dockerfile`、`.dockerignore`、`.dockerignore` で取り込むもの(`web/**`、`licenses/**`、`data/dictionary-history.md`、`server/pyproject.toml`、`server/uv.lock`、`server/src/**`、`data/wnjpn.db.sha256`、`data/excluded-lemmas.txt`、`scripts/fetch-wordnet.sh`)、`scripts/smoke-test-image.sh`、`.github/workflows/docker.yml`
- 費用の上限はCloud Runのspend capで行うため、停止のための関数やスクリプトは置かない。設定の手順は `docs/deploy.md` に書く(architecture.md「費用の見込み」)
- コンテナのビルドとデプロイは、公開後の作業で `deploy.yml` として加える(`main.yml` の成功を条件にする。`deploy/cloudrun/cloudbuild.yaml` と `scripts/check-deployment.sh` を使う。S+7と同じ)

### Dockerfile

architecture.mdのマルチステージビルドに対応する(S+7と同じ構成)。リポジトリ直下をビルドの起点にする(`web/` と `server/` の両方を使うため)。

| ステージ | 取り込むもの | すること | 出力 |
|----------|--------------|----------|------|
| 0. `uv`(ghcr.io/astral-sh/uv) | なし | uv のバイナリを渡すだけ。ステージ2・3が `RUN --mount=from=uv` で使い、実行用イメージには入れない | なし |
| 1. `web`(node:24) | `web/`(`node_modules` を除く)、`licenses/`(`generated/` を含む)、`data/dictionary-history.md` | `npm ci`、`npm run build` | `web/dist/` |
| 2. `dictionary`(python:3.13) | `server/pyproject.toml`、`server/uv.lock`、`server/src/`、`data/wnjpn.db.sha256`、`data/excluded-lemmas.txt`、`licenses/wordnet-ja.txt`、`scripts/fetch-wordnet.sh` | `uv sync --frozen --no-dev`、`fetch-wordnet.sh`、`python -m deflitbuilder build`(品質の報告は作らない。CIの `dictionary.yml` で作る) | `deflit-dict.sqlite` |
| 3. `runtime`(python:3.13-slim) | `server/pyproject.toml`、`server/uv.lock`、`server/src/deflit/`、ステージ1・2の出力 | `uv sync --frozen --no-dev --no-install-project`(SudachiPy・SudachiDict-core・FastAPIなどの依存関係だけを入れる)。`deflit/` だけをコピーし、`PYTHONPATH` で読み込む | 実行用イメージ |

- 実行用ステージには `deflitbuilder/`、`tests/`、`wnjpn.db`、Node.js、開発用の依存関係、uv を入れない。辞書ビルダーはパッケージとして入れず、ソースもコピーしない
- 実行用ステージでは `DEFLIT_DICTIONARY_PATH`・`DEFLIT_STATIC_DIR` を `ENV` で絶対パスにする
- 各ステージはリポジトリと同じ配置(`/app/web`、`/app/server` など)にし、スクリプトや辞書ビルダーのリポジトリ直下からの相対パスがそのまま使えるようにする
- 実行ユーザーは `deflit`(UID 10001)。ファイルの持ち主は root のまま(書き込ませない)。`CMD` はシェルで `PORT` を展開し、`exec` で uvicorn を PID 1 にする(停止のシグナルを直接受けるため)
- `.dockerignore` の内容は「除外設定」の1か所にまとめる

### docs/ (ドキュメントディレクトリ)

```
docs/
├── ideas/                     # 壁打ちと計測のメモ(initial-requirements.md)
├── images/                    # README の画像(screenshot.png: 変換画面。S+7と同じ)
├── product-requirements.md
├── functional-design.md
├── architecture.md
├── repository-structure.md
├── development-guidelines.md
├── glossary.md
└── deploy.md                  # デプロイ手順書(Cloud Runへの手作業のデプロイ。費用の上限とログの保持期間の設定を含む)
```

## S+7からの流用

architecture.md「S+7のコードの流用」の方式(基準のコミット `b2c3771` からコピーし、冒頭に流用元を書く)で、次のとおり流用する。パスは、サーバーは `server/src/` から、画面は `web/src/` からの相対。S+7にも `domain/` がある。

**サーバー**:

| S+7のパス | このアプリのパス | 区分 | 変更点 |
|-----------|------------------|------|--------|
| `s7/api/middleware/security_headers.py`・`body_size_limit.py`・`startup_gate.py`・`internal_error.py` | `deflit/api/middleware/` の同じ名前 | そのまま | パッケージ名、ヘッダー名 |
| `s7/api/static_files.py`、`s7/api/routers/health.py`、`s7/api/schemas/base.py`、`s7/adapters/tokenizer.py`、`s7/services/formal_nouns.py` | 同じ名前 | そのまま | パッケージ名 |
| `s7/api/middleware/rate_limiter.py` | 同じ名前 | 変えて使う | 回数の枠を3つにし、文字数の枠を生成した文字数にする |
| `s7/api/middleware/request_logging.py`、`s7/logging_config.py` | 同じ名前 | 変えて使う | ログの項目(`depth`・`reachedDepth`・`chars`・`generatedChars`。S+7の `mode`・`n` を除く)、環境変数の接頭辞 |
| `s7/api/error_handlers.py`、`s7/api/schemas/errors.py`、`s7/domain/errors.py` | 同じ名前 | 変えて使う | エラーコード(`INVALID_DEPTH` を加え、`INVALID_MODE`・`INVALID_N` を除く)と `DomainError` の派生 |
| `s7/api/routers/events.py`、`s7/api/schemas/events.py` | 同じ名前 | 変えて使う | イベントの項目(`stage_view`、`depth`、`reachedDepth`、`inflectableCount` など) |
| `s7/api/routers/meta.py`、`s7/api/schemas/meta.py` | 同じ名前 | 変えて使う | `limits` の項目 |
| `s7/api/routers/docs.py`、`s7/api/openapi_description.py` | 同じ名前 | 変えて使う | 見出しの帯の文字(「Littérature définitionnelle」)、全体の説明(段と `origin`・`carriedFrom`、打ち切り、生成した文字数の枠) |
| `s7/api/routers/transform.py`・`senses.py`、`s7/api/schemas/transform.py`・`senses.py`、`s7/api/dependencies.py` | 同じ名前 | 変えて使う | 機能設計書の型。語義の一覧は `POST`。依存関数は生成した文字数の枠 |
| `s7/app.py`、`s7/config.py` | 同じ名前 | 変えて使う | 部品の組み立てを `composition.py` に切り出す。環境変数の接頭辞 |
| `s7/adapters/sudachi_tokenizer.py`、`s7/domain/text.py` | 同じ名前 | 変えて使う | 活用型・活用形・正規化表記を返す |
| `s7/domain/dictionary.py`、`limits.py`、`transform.py` | 同じ名前 | 変えて使う | 機能設計書の型と上限の値 |
| `s7/services/noun_extractor.py` | `deflit/services/noun_matcher.py` | 変えて使う | 名詞の最長一致と引き当てだけを切り出す(長文の分割を除く) |
| `s7/services/sense_selector.py`・`sense_service.py`・`meta_service.py`・`transform_service.py` | 同じ名前 | 変えて使う | 機能設計書のとおり |
| `s7/repositories/dictionary_repository.py`・`dictionary_schema.py` | 同じ名前 | 変えて使う | テーブル定義、Tokenの列のJSON、起動時の検査の範囲 |
| `s7builder/__main__.py`・`dictionary_builder.py`・`dictionary_writer.py`・`build_report.py`・`quality_report.py`・`version.py`・`errors.py` | `deflitbuilder/` の同じ名前 | 変えて使う | 報告の項目、品質の報告は `composition.py` を使う、`BUILT_AT` |
| `s7builder/wordnet_reader.py`・`sense_ranker.py` | 同じ名前 | 変えて使う | 品詞を広げ、`sid = 0` の文だけを読む |
| `s7builder/lemma_filter.py` | `deflitbuilder/excluded_lemma_filter.py` | 変えて使う(改名) | 見出し語を除くのではなく、定義文にリストの語を含む語義の `auto_selectable` を偽にする |

**画面**:

| S+7のパス | このアプリのパス | 区分 | 変更点 |
|-----------|------------------|------|--------|
| `hooks/useServerReadiness.ts`、`components/Panel.tsx`・`SkipLink.tsx`・`StatusBanner.tsx`・`CopyButton.tsx`・`TransformButton.tsx`・`ParagraphView.tsx`、`api/ApiError.ts`、`text/countChars.ts`、`analytics/trackEvent.ts`、`about/sources.ts`・`parseDictionaryHistory.ts`、`hooks/apiClientContext.tsx`、`styles/tokens.css`・`global.css` | 同じ名前 | そのまま | ヘッダー名 |
| `segments/splitParagraphs.ts` | `stages/splitParagraphs.ts` | そのまま(移動) | 置き場所だけ |
| `hooks/useTransform.ts`、`pages/TransformPage.tsx`・`AboutPage.tsx`・`messages.ts`、`components/SiteHeader.tsx`・`Wordmark.tsx`・`TextInput.tsx`・`Legend.tsx`・`WordDetail.tsx`・`SensePicker.tsx`、`hooks/useSenses.ts`、`api/ApiClient.ts`・`types.ts`、`App.tsx`、`main.tsx` | 同じ名前 | 変えて使う | 機能設計書「画面(React)」のとおり |
| `components/NInput.tsx`、`ResultView.tsx`、`NounToken.tsx` | `DepthInput.tsx`、`StageCompareView.tsx`、`WordToken.tsx` | 変えて使う(改名) | 同上 |

**開発環境・テスト・データ**:

| S+7のパス | 区分 | 変更点 |
|-----------|------|--------|
| `scripts/`(すべて)、`.github/`、`Dockerfile`、`.dockerignore`、`.devcontainer/post-create.sh`、`server/pyproject.toml`・`web/package.json`・`web/` 直下の設定 | 変えて使う | 名前の置き換え、import-linterの契約、Playwrightのプロジェクト |
| `server/tests/fixtures/`(`fake_tokenizer.py`・`sample_wordnet.py`)、`server/tests/conftest.py` | 変えて使う | 小さな辞書に動詞・形容詞を足す |
| `server/tests/integration/api/` のうち、本文の上限・CORS・セキュリティヘッダー・起動中の503・静的配信・ログの形式・ヘルスチェックのテスト | そのまま | パッケージ名 |
| `server/tests/` の名詞の抽出・語義の選択・利用制限・辞書ビルダーのテスト | 変えて使う | 機能設計書「テスト戦略」のとおり |
| `web/tests/unit/` の流用した部品のテスト、`web/tests/e2e/` の準備中・キーボード・スマートフォン幅のテスト | 変えて使う | 画面の変更に合わせる |
| `data/wnjpn.db.sha256`、`licenses/`(`generated/` を除く) | そのまま | - |
| `data/standard-texts/` | 変えて使う | 入力の上限(2,000文字)に収まるよう、各本を作品の冒頭から2,000文字以内(最後の文の切れ目まで)に切る。S+7のファイルは各約5,500〜5,750文字 |
| `data/excluded-lemmas.txt` | 変えて使う(語はそのまま) | 冒頭のコメント(用途の説明)だけを直した。S+7は置換先の名詞の除外、このアプリは定義文の部分一致による語義の除外に使う。語義を落としすぎないかは、ビルドの報告(自動で選べる語義が無い見出し語が1%以下)で確かめる |

**流用しない**: `s7/services/gojuon_shifter.py`・`concept_shifter.py`・`shifter.py`・`gojuon_collation.py`・`text_chunker.py`、`s7builder/reading_assigner.py`・`sibling_indexer.py`、画面の `ModeSelector`・`RoutePanel`・`segments/joinSegments.ts`、それらのテスト(S+7に固有の処理: 五十音順、概念版、読み、長文の分割)

## ファイル配置規則

### ソースファイル

| ファイル種別 | 配置先 | 命名規則 | 例 |
|------------|--------|---------|-----|
| APIのルーター | `server/src/deflit/api/routers/` | URLの資源名のsnake_case | `transform.py` |
| APIのスキーマ | `server/src/deflit/api/schemas/` | 対応するルーターと同じ | `transform.py` |
| サービス(クラス) | `server/src/deflit/services/` | クラス名のsnake_case | `stage_expander.py` |
| サービス(関数・定数) | 同上 | 内容を表す名詞のsnake_case | `conjugation_table.py` |
| ドメインの型 | `server/src/deflit/domain/` | 内容を表す名詞のsnake_case | `token.py` |
| 辞書ビルダー | `server/src/deflitbuilder/` | クラス名のsnake_case | `definition_analyzer.py` |
| 画面の部品 | `web/src/components/` | PascalCase(CSS Modulesは同名 `.module.css`) | `StageTabs.tsx` |
| 画面のフック | `web/src/hooks/` | `use` + PascalCase | `useStageSelection.ts` |
| 画面の関数 | `web/src/stages/`、`text/` など | camelCase | `groupChunks.ts` |

### テストファイル

| テスト種別 | 配置先 | 命名規則 |
|-----------|--------|---------|
| Pythonのユニットテスト | `server/tests/unit/`(ソースと同じ構造) | `test_[モジュール名].py` |
| 本物のSudachiのテスト | `server/tests/sudachi/` | `test_[対象].py` |
| Pythonの統合テスト | `server/tests/integration/` | `test_[対象].py` |
| 画面のユニットテスト | `web/tests/unit/`(`src/` と同じ構造) | `[対象].test.ts(x)` |
| E2Eテスト | `web/tests/e2e/` | `[シナリオ].spec.ts` |

### 設定ファイル

S+7と同じ置き方。

| ファイル種別 | 配置先 | 備考 |
|------------|--------|------|
| Pythonの依存関係とツール設定 | `server/pyproject.toml` | Ruff、mypy、pytest(マーカー、`--import-mode=importlib`)、import-linterの契約もここに書く。ツールは `server/` を作業ディレクトリにして実行する |
| 画面の依存関係 | `web/package.json` | |
| 画面のツール設定 | `web/` 直下 | `vite.config.ts`、`eslint.config.js` など |
| 実行時の設定 | 環境変数(`DEFLIT_` で始める。`PORT` だけは例外) | `server/src/deflit/config.py` で読む。一覧はarchitecture.md「環境変数」。見本は `.env.example`。`.env` はGit管理外 |
| ホスティング先 | `deploy/cloudrun/` | Cloud Runのサービスの設定値(台数、メモリなど)はファイルにせず、`docs/deploy.md` の `gcloud run deploy` のフラグで渡す(トラフィックなしのデプロイと切り替えを単純にするため) |

## 命名規則

S+7と同じ。

### ディレクトリ名

- **レイヤーディレクトリ**: 複数形(`routers/`、`services/`、`repositories/`、`adapters/`、`components/`、`pages/`、`hooks/`、`stages/`)
- **Pythonのパッケージ**: snake_case(Pythonのimportで使えるように、ハイフンは使わない)
- **それ以外**: kebab-case

### ファイル名

| 言語 | 対象 | 規則 | 例 |
|------|------|------|-----|
| Python | モジュール | snake_case(PEP 8) | `stage_expander.py` |
| Python | クラス | PascalCase(ファイル名ではなくクラス名) | `StageExpander` |
| Python | `scripts/` のスクリプト | kebab-case(取り込まないため) | `export-openapi.py` |
| TypeScript | Reactコンポーネント、クラス | PascalCase | `StageTabs.tsx`、`ApiClient.ts` |
| TypeScript | フック | `use` + PascalCase | `useStageSelection.ts` |
| TypeScript | 関数 | camelCase | `groupChunks.ts` |
| シェルスクリプト | - | kebab-case | `fetch-wordnet.sh` |

Pythonでクラス名とファイル名を合わせないのは、PEP 8とRuffの規約に従うため。代わりに「1クラス1モジュール、モジュール名はクラス名のsnake_case」とする。クラスを持たないモジュールは、内容を表す名詞のsnake_caseにする。

### APIの項目名

camelCase(Pydanticの `CamelModel` で変換する)。Pythonの中ではsnake_case。

## 依存関係のルール

### サーバーのレイヤー間の依存

```
app.py(組み立て。すべてに依存してよい)
  ↓            ↘
api/ ──→ config.py、logging_config.py      composition.py(部品の組み立て)
  ↓  ┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┐                        ↓
services/                ┆(api/ から domain/ への直接の依存もよい)
  ↓            ↓         ┆
repositories/  adapters/tokenizer.py(インターフェース)
  ↓            ↓         ┆
         domain/ ←┄┄┄┄┄┄┄┘
```

- 矢印の向き(上から下)にだけ依存してよい。逆向きは禁止(S+7と同じ)。点線は、間のレイヤーを飛ばしてよい依存
- `adapters/sudachi_tokenizer.py` を取り込んでよいのは `app.py`・`composition.py` と `deflitbuilder` だけ
- `deflitbuilder` → `deflit` はよい(範囲は「server/src/deflitbuilder/」の表)が、`deflit` → `deflitbuilder` は禁止

**CIでの確認**: import-linterの次の契約で機械的に確かめる(`server/pyproject.toml` の `[tool.importlinter]`。S+7と同じ形に、共有するモジュールと `composition.py` の契約を加える)。import-linterは契約で名指ししたモジュールが無いとエラーにするため、まだ無いモジュールを名指しする契約・項目は、そのモジュールを作る作業で足す(足していない契約は `pyproject.toml` のコメントに番号を書く)。

| # | 種類 | 内容 |
|---|------|------|
| 1 | layers | `deflit.api` → `deflit.services` → `deflit.repositories` → `deflit.domain` の順(`deflit.adapters` は `deflit.services` の下、`deflit.domain` の上) |
| 2 | forbidden | `deflit.api`・`deflit.services`・`deflit.repositories`・`deflit.domain`・`deflit.adapters.tokenizer` から `deflit.adapters.sudachi_tokenizer` と `sudachipy` を取り込まない(Sudachiを直接使えるのは `sudachi_tokenizer.py` だけ。S+7と同じ) |
| 3 | forbidden | `deflit.services`・`deflit.repositories`・`deflit.adapters`・`deflit.domain` から `deflit.config`・`deflit.logging_config`・`fastapi`・`starlette` を取り込まない |
| 4 | forbidden | `deflit` のどのモジュールからも `deflitbuilder` を取り込まない |
| 5 | forbidden | 辞書ビルダーと共有するモジュールから `deflit.repositories.dictionary_repository`・`deflit.services.conjugation_table`・`deflit.services.inflector`・`deflit.services.stage_expander` などの共有しないモジュールを取り込まない。`deflit.api`・`deflit.adapters.sudachi_tokenizer` も取り込まない。`pyproject.toml` では2つに分ける: 共有する `services/` のモジュールからは `deflit.repositories` 全体を禁止する(表のとおり `dictionary_schema.py` にも依存しない)。`dictionary_schema.py` からは `deflit.api`・`deflit.services`・`deflit.adapters` を禁止し、`dictionary_repository.py` は作る作業で足す |
| 6 | forbidden | `deflitbuilder` から `deflit.api`・`deflit.app`・`deflit.config` を取り込まない |
| 7 | forbidden | `deflitbuilder` の `quality_report` 以外から `deflit.composition` を取り込まない |
| 8 | forbidden | `deflit.api` から `deflit.composition` を取り込まない |
| 9 | forbidden | 開発ガイドライン「2. 入力文を残さない」の表のモジュール以外(`deflit.services`・`deflit.repositories`・`deflit.adapters`・`deflit.domain`、`deflitbuilder` の `__main__`・`dictionary_builder`・`quality_report` 以外、`deflit.api.routers` のうち `events` 以外など)から `deflit.logging_config` を取り込まない。`pyproject.toml` では `deflitbuilder` 全体を対象にし、使ってよい3つのモジュールの取り込みだけを `ignore_imports` で除く(`quality_report` は作る作業で足す) |

### 画面の依存

| ディレクトリ | 依存してよい先 |
|--------------|----------------|
| `main.tsx`、`App.tsx` | `pages/`、`hooks/apiClientContext.tsx`、`api/`(`ApiClient` を作るため)、`styles/` |
| `pages/` | `hooks/`、`components/`、`analytics/`、`about/`、`stages/`、`text/`、`api/types.ts` |
| `hooks/` | `api/`、`analytics/`、`stages/`、`text/` |
| `components/` | `components/`、`stages/`、`text/`、`api/types.ts`(型のみ) |
| `analytics/` | `api/` |
| `about/`、`stages/`、`text/` | `api/types.ts`(型のみ)。互いには依存しない |
| `api/` | `api/` の中だけ |

**CIでの確認**: ESLintの `no-restricted-imports`(S+7と同じ)

### 循環依存の禁止

S+7と同じ。

- Python: 同じレイヤー内でも循環させない。2つのサービスが互いを必要とする場合は、共通部分を別のサービスに切り出すか、`domain/` の型に依存させる
- TypeScript: ESLintの `import-x/no-cycle` で検出する
- import-linterは、契約とは別に、Pythonの循環も検出する(`deflit` の中の `independence` 契約は置かない。レイヤーの契約で十分なため)

## スケーリング戦略

### 機能の追加

- 新しいエンドポイントは、`api/routers/` と `api/schemas/` に同じ名前のファイルを足し、`services/` にサービスを足す
- Post-MVPの副詞は、`word_extractor.py` と `domain/token.py`(`WordPos`)の変更で足す。新しいファイルは要らない見込み
- 1ファイルが300行を超えたら、責務で分けることを検討する(S+7と同じ)

## 特殊ディレクトリ

### .steering/ (ステアリングファイル)

作業ごとに `.steering/[YYYYMMDD]-[タスク名]/` を作り、`requirements.md`・`design.md`・`tasklist.md` を置く。Git管理外(`.gitignore` で除外)。

### .claude/ (Claude Code設定)

スキル、コマンド、サブエージェントの定義。Git管理する。

### .devcontainer/

開発環境の定義(S+7と同じ構成)。

```
.devcontainer/
├── devcontainer.json        # features(Python 3.13・uv・Node.js 24・GitHub CLI・Claude Code)、ポート(8000・5173)、拡張機能、メモリの要件(4GB)
├── devcontainer-lock.json   # featuresの版の固定(Dev Containerが作る。Git管理)
└── post-create.sh           # 作成時に1回だけ実行: ShellCheckの導入と、Pythonと画面の依存関係、E2Eテスト用のブラウザのインストール
```

- `post-create.sh` は、`server/pyproject.toml`・`web/package-lock.json` があるときだけ依存関係を入れる(実装を始める前でも失敗しないように)。`server/` と `web/` を作った後も、このままにする(どちらかだけを作った途中の段階でも動くため)

- `wnjpn.db` からのビルドのため、Dockerに4GB以上のメモリを割り当てる(architecture.md)
- `post-create.sh` もShellCheckの対象にする(`scripts/check.sh`)

## 除外設定

### .gitignore

S+7と同じ項目。

実際の `.gitignore` の内容(このリポジトリを作ったときの項目に、S+7と同じPython・Node.jsの項目と、辞書データの除外を加えたもの)。

```gitignore
# Temporary files
tmp/

# Environment variables
.env
.env.local
.env.*.local

# Logs
logs/
*.log

# OS files
.DS_Store
Thumbs.db

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# Steering files (task management - temporary)
.steering/*
!.steering/.gitkeep

.claude/settings.local.json

# Python
.venv/
__pycache__/
.mypy_cache/
.ruff_cache/
.pytest_cache/
.coverage
.coverage.*
htmlcov/

# Node.js
node_modules/
dist/
coverage/
playwright-report/
test-results/

# 辞書データ(大きいため。報告とsha256はGit管理する)
data/source/*
data/build/*
!data/source/.gitkeep
!data/build/.gitkeep
```

- `.steering/` は中身を除外し、ディレクトリを残すための `.gitkeep` だけを管理する

- `uv.lock`、`package-lock.json`、`web/src/api/generated/schema.d.ts`、`licenses/generated/` はGit管理する

### .dockerignore

`.dockerignore` の内容はここだけで定める(S+7と同じ考え方)。まずすべてを除外し、上の「Dockerfile」の各ステージで取り込むものだけを足す(許可の一覧)。新しいファイルを足したときに、黙ってイメージに入らないようにするため。足した中から、手元で作られるものを改めて除く(`__pycache__` はサブディレクトリにもあるため `**/` を付ける)。

```
*

# 1. 画面
!web/
!licenses/
!data/dictionary-history.md

# 2. 辞書・3. 実行用
!server/pyproject.toml
!server/uv.lock
!server/src/
!data/wnjpn.db.sha256
!data/excluded-lemmas.txt
!scripts/fetch-wordnet.sh

# 足した中から、手元で作られるものを除く
web/node_modules
web/dist
web/coverage
web/playwright-report
web/test-results
**/__pycache__
**/.DS_Store
```

### ツールの除外

S+7と同じ。

| ツール | 除外対象 |
|--------|----------|
| Ruff、mypy | `.venv/`(`server/` で実行するため `tools/analysis/` と `scripts/*.py` は対象外。この2つは `scripts/check.sh` が別にRuffを実行する。mypyのstrictは `src/` と `tests/` だけに適用) |
| ESLint、Prettier | `dist/`、`node_modules/`、`src/api/generated/`、`coverage/`、`playwright-report/`、`test-results/` |
| 生成物 | `licenses/generated/` はどのツールの検査の対象にもしない |
