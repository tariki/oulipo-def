# 開発ガイドライン (Development Guidelines)

> 対象: `docs/product-requirements.md`、`docs/functional-design.md`、`docs/architecture.md`、`docs/repository-structure.md`、`docs/glossary.md`、`CLAUDE.md`(2026-12-13)
> サーバーと辞書ビルダーはPython、画面はTypeScript。S+7メーカー(https://github.com/tariki/oulipo-s-7。以下「S+7」)の開発ガイドラインと同じ規約を使い、このアプリに固有の規約(活用の規則、段の対応、S+7からの流用)を加える。S+7と同じ規約も、この文書だけで分かるように省略せずに書く。S+7と同じものには「(S+7と同じ)」と添える。
> 2026-12-13: 開発ガイドラインのレビュー(3.5/5)を反映。辞書のバージョンを上げなくてよい場合、品質の基準値の更新の規則、ログを出す場所(辞書ビルダー)、辞書のバージョンの上げ忘れの検出、依存の向きの契約、`check.sh` のコマンドとカバレッジ、元データの更新、Dependabotの扱い、コミットの形式、画面の検査、流用元の行、規則の検査方法の一覧を直した。
> 2026-12-13: S+7と同じ規約を省略せずに書くように改めた(Ruffの細かい設定、TypeScriptのツールと設定・命名・型・画面の責務・アクセシビリティ・エラー、シェルスクリプト、ブランチ戦略、mainの保護、プルリクエストのテンプレート、レビュー、CHANGELOG、リリース、pytestの設定、カバレッジの確かめ方)。
> 2026-12-14: 開発環境とCIの土台の実装に合わせた(辞書のバージョンの検査の手元での範囲とCIの再実行、流用元の行を書けないファイル、プルリクエストのテンプレートの参照先と `[skip-dict-version: …]` の案内)。

## 共通の原則

### 1. 決定性を壊さない

PRDの信頼性要件「同じ入力・同じ設定・同じ辞書バージョンなら、常に同じ結果を返す」は、このアプリで最も重要な性質。変換結果に関わるコード(`services/`、`deflitbuilder/`)では次を守る(S+7と同じ)。

```python
# ✅ 良い例: 並び順を明示する
senses = sorted(candidates, key=lambda s: (-s.score, s.synset_id))

# ❌ 悪い例: setの順序に頼る(実行ごとに順序が変わりうる)
senses = list({s for s in candidates})
```

- `set` を回した結果を、そのまま並び順にしない。必ず `sorted` で順序を決める
- 乱数、現在時刻、環境(ロケール、OS)によって結果が変わる処理を使わない。ビルドの報告と品質の報告にも毎回変わる値を入れない
- 文字列の比較は文字コード順(Pythonの `<`)に統一する。ロケールに依存する比較は使わない

**理由**: 結果が揺れると、`wordIndex`・`origin`・`carriedFrom` の対応(段の対応)とスナップショットテストが意味を失うため。

### 2. 入力文を残さない

入力文、定義文を差し込んだ結果、見出し語は、ログ、例外のメッセージ、エラーレスポンス、ファイルのどこにも書かない(PRDのプライバシー要件)。

**ログを出す場所は次の表のものだけ**(S+7と同じ)。それ以外の層はログを出さず、例外か戻り値で伝える。

| 出す場所 | 関数(`deflit/logging_config.py`) | 内容 |
|----------|-----------------------------------|------|
| `api/middleware/request_logging.py` | `log_request` | `kind = request` の行。`/api/v1/*` の呼び出しごとに1行(深さ、作れた深さ、入力の文字数、生成した文字数、エラーコード。本文と見出し語は含めない) |
| `api/routers/events.py` | `log_event` | `kind = analytics` の行 |
| `api/middleware/internal_error.py` | `log_error` | 500のときの `ERROR`。例外のクラス名と場所だけ |
| `app.py` | `log_error`、`log_app` | 起動、辞書の読み込みの完了と失敗 |
| `api/middleware/rate_limiter.py` | `log_app` | 接続元を取れなかったときの `WARNING` |
| `deflitbuilder/__main__.py`、`dictionary_builder.py`、`quality_report.py` | `log_app`、`log_error` | ビルドと品質の報告の開始・終了、件数、所要時間、失敗したときの例外のクラス名。見出し語と定義文は出さない(定義文は入力文ではないが、ログの規則を1つにするため) |

```python
# ✅ 良い例: 数値と識別子だけを出す
log_request(method=request.method, path=request.url.path, status=response.status_code,
            duration_ms=elapsed_ms, client=request.headers.get("x-deflit-client"),
            depth=ctx.depth, reached_depth=ctx.reached_depth, chars=ctx.chars,
            generated_chars=ctx.generated_chars, error_code=ctx.error_code)

# ❌ 悪い例
logger.info("expand %s", stage.text)                 # 段の文章を出す
raise InflectionError(f"活用できない: {word.base}")    # 例外に見出し語を入れる
```

- `services/`・`repositories/`・`adapters/`・`domain/` はログを出さない。`print` と `logging` の直接の使用はRuffで禁止する(`T20`、`TID251`。`logging_config.py` だけ例外)
- 例外のメッセージに入れてよいのは、文字数、`wordIndex`、深さ、概念IDなどの数値・識別子だけ
- 検証エラーは、Pydanticのエラーの `type` と `loc` だけでエラーコードを決める(`input`・`msg` は使わない)。Uvicornのアクセスログは止める(URLをそのまま出すため。見出し語は本文で受け取り、URLに載せない。止め方は下)
- 統合テストで、標準出力に出る行がすべて構造化ログの形式で、本文と見出し語を含まないことを確かめる
- 画面も `console.*` を使わない(ESLintの `no-console`)
- `deflit.logging_config` を取り込んでよいのは上の表のモジュールだけ。import-linterの契約(`docs/repository-structure.md` の契約 #9)で確かめる
- **例外**: `tools/analysis/` の計測スクリプトは、結果を `print` で出す(Ruffの `T201` を外してある)。標準の文章と辞書の集計値だけを出し、利用者の入力は扱わない。`scripts/` のシェルスクリプトは、進み具合を標準出力に出してよい
- Uvicornのアクセスログは、`--no-access-log` を `scripts/dev.sh` と `Dockerfile` の `CMD` の両方に付けて止める

### 3. 文字数はコードポイントで数える

上限(入力2,000文字、1段100,000文字)は、サーバー・画面ともに**Unicodeのコードポイント数**で数える(S+7と同じ)。

```typescript
// ✅ 良い例: コードポイント数(Pythonの len() と一致する)
const charCount = [...text].length;

// ❌ 悪い例: UTF-16の単位数(絵文字が2文字になる)
const charCount = text.length;
```

画面では `countChars()`(`web/src/text/countChars.ts`)の1か所にまとめる。

### 4. 用語は用語集に合わせる

- コード上の名前は `docs/glossary.md` の英語名に合わせる(例: 段 = `Stage`、深さ = `depth`、見出し語 = `Lemma`、定義文の末尾 = `Ending`、活用形 = `Form`)
- 識別子は英語、コメント・docstring・エラーメッセージ・テスト名の説明は日本語

### 5. 依存の向きを守る

依存してよい向きは `docs/repository-structure.md`「依存関係のルール」が正(契約の番号もそちらに合わせる)。どちらもCIで機械的に確かめる。

| 対象 | 要点 | 検査 |
|------|------|------|
| サーバーのレイヤー | `api/` → `services/` → `repositories/`・`adapters/tokenizer.py` → `domain/` | import-linter 契約 #1 |
| Sudachiの実装 | `adapters/sudachi_tokenizer.py` を取り込めるのは `app.py`・`composition.py`・`deflitbuilder` だけ | 契約 #2 |
| 外部のライブラリと設定 | `services/`・`repositories/`・`adapters/`・`domain/` は `fastapi`・`starlette`・`config.py`・`logging_config.py` を取り込まない | 契約 #3 |
| サーバーと辞書ビルダー | `deflit` → `deflitbuilder` は禁止。`deflitbuilder` は `deflit.api`・`app`・`config` を取り込まない | 契約 #4・#6 |
| 共有するモジュール | 辞書ビルダーと共有する6つのモジュールと `dictionary_schema.py` は、共有しないモジュール(`dictionary_repository.py`・`inflector.py` など)を取り込まない。見出し語は `LemmaIndex` で引く | 契約 #5 |
| 組み立て | `composition.py` を取り込めるのは `app.py` と `deflitbuilder/quality_report.py` だけ | 契約 #7・#8 |
| ログ | `logging_config.py` を取り込めるのは「2. 入力文を残さない」の表のモジュールだけ | 契約 #9 |
| 画面 | `pages/` → `hooks/`・`components/`。`components/` は `ApiClient`・`trackEvent`・`hooks/` を使わない | ESLintの `no-restricted-imports` |

- 例外を足すときは、先に `docs/repository-structure.md` を直し、同じプルリクエストで設定を直す。設定だけを緩めない

### 6. 段の対応を壊さない

`origin`・`carriedFrom`・`wordIndex` は、画面のハイライトと系譜(F5)の土台になる。段の展開(`stage_expander.py`)とレスポンスの組み立て(`response_builder.py`)を変えるときは、次の性質を保つ。

- 各段で、区切りの `text` を順につなげると、その段の `text` になる。深さ0の `text` は入力文と一致する
- 深さk(k≥1)の区切りの `origin`・`carriedFrom` は、深さk−1に存在する `wordIndex` を指す
- 同じ `origin` を持つ区切りは連続する(定義文のまとまりが途中で切れない)

これらは統合テストで、すべての標準の文章と小さな辞書の全段について確かめる(機能設計書「統合テスト」)。性質を変える場合は、APIの互換性の無い変更になる(「APIを変えるときの手順」)。

### 7. S+7から流用したコードの扱い

- コピーしたファイルの冒頭に、流用元を1行で書く(`architecture.md`「S+7のコードの流用」)

```python
# 流用元: oulipo-s-7@b2c3771 server/src/s7/api/middleware/startup_gate.py
```

```typescript
// 流用元: oulipo-s-7@b2c3771 web/src/components/Panel.tsx
```

```css
/* 流用元: oulipo-s-7@b2c3771 web/src/components/Panel.module.css */
```

- 書き換えが大きくなっても、この行は消さない。流用元を追えなくなるため。どれだけ変えたかは `docs/repository-structure.md`「S+7からの流用」の表の区分(「そのまま」「変えて使う」)で表し、ほぼ書き直した場合は区分を「独立」に変えて変更点に書く
- コメントを書けないファイル(`package.json`・`tsconfig*.json`・`.prettierrc` などのJSON、`sha256sum -c` の形を崩せない `data/wnjpn.db.sha256`)には書かない。流用元は `docs/repository-structure.md`「S+7からの流用」の表で追う
- S+7で不具合を直したら、流用元の行があるファイルを探し、こちらにも直すかを判断する(`grep -r "流用元: oulipo-s-7" server web`)。判断は、このリポジトリのIssueに記録する

## コーディング規約: Python(server/)

### ツールと設定

設定はすべて `server/pyproject.toml` に書く。値はS+7の設定の写しで、下の表がすべて(表に無い設定は、各ツールの既定のまま)。ツールは `uv run --directory server ...` で実行する(作業ディレクトリを `server/` にして設定を読ませるため)。

| 項目 | 設定 |
|------|------|
| 整形 | `ruff format`。行の長さ100、ダブルクォート。全角文字は幅2で数えるため、日本語のコメントは1行50文字程度で折り返す |
| リント | `ruff check`。有効にするルール: `E, F, W, I, N, UP, B, SIM, RUF, PT, S, T20, TID, D, C90, PLR` |
| 型チェック | `mypy --strict`(`src/` と `tests/`)。SudachiPyは型の定義(`.pyi`)を同梱するが `py.typed` が無いため、SudachiPyに限り `follow_untyped_imports`・`implicit_reexport` を有効にして読ませる |
| 依存関係の検査 | import-linter(`lint-imports`。上の「5. 依存の向きを守る」) |

**Ruffの細かい設定**(S+7と同じ。パスだけ変える):

| 設定 | 値 | 理由 |
|------|-----|------|
| `ignore` | `RUF001`、`RUF002`、`RUF003` | 全角の句読点(`。！？（`)や長音を、まぎらわしい文字として報告するため |
| `pydocstyle.convention` | `google` | docstringをGoogleスタイルにそろえる |
| `ignore`(追加) | `D415` | 日本語のdocstringは「。」で終えるため(Googleスタイルの設定では `D400` は対象外) |
| `ignore`(追加) | `D104` | `__init__.py` は空にする(`docs/repository-structure.md`)ため、パッケージのdocstringを求めない |
| `per-file-ignores` | `tests/**`: `S101`(`assert`)、`D`、`PLR2004`、`TID251`、`S311` | テストでは `assert` と具体的な値を使い、docstringは任意にする。ログの形式を確かめるため `logging` を直接使ってよい。性質テストはシードを固定した `random` で入力を作る |
| `per-file-ignores` | `src/deflit/logging_config.py`: `TID251` | `logging` を使ってよい唯一の場所 |
| `per-file-ignores` | `../tools/analysis/**`: `T201` | 計測スクリプトは結果を `print` で出す |
| `flake8-tidy-imports.banned-api` | `logging` | ログの経路を `logging_config.py` に限るため |
| `mccabe.max-complexity` | 10 | 関数の分岐が多すぎないように |
| `pylint.max-statements` | 30 | 下の「関数設計」の目安を機械的に見る |
| `pylint.max-args` | 5 | 下の「関数設計」。Ruffは `self` を数えないため、5で「`self` を除いて5個まで」になる(S+7で確認。このリポジトリでも `pyproject.toml` を作るときに、引数6個の関数でエラーになることを確かめる) |

- `scripts/*.py` と `tools/analysis/` は `server/` の外にあるため、上のツールの対象にならない。`scripts/check.sh` と `ci.yml` が、この2つに `ruff check`・`ruff format --check` を別に実行する(mypyのstrictは求めない。S+7と同じ)
- mypyが `tests/` の部品(`from fixtures.fake_tokenizer import ...`)を解決できるよう、`[tool.mypy]` に `mypy_path = "tests"`・`explicit_package_bases = true` を書く。Ruffのisortも `known-first-party = ["deflit", "deflitbuilder", "fixtures"]` にする

- 活用表(`conjugation_table.py`)は、表をデータとして持つ(辞書や `Mapping` の定数)。`if` の連なりで書かない。複雑さの上限に当たらず、表と機能設計書を見比べやすくするため

### 命名規則

```python
# モジュール: snake_case。クラスを持つモジュールは1クラス1モジュール(stage_expander.py)
# クラス: PascalCase、名詞(StageExpander、Inflector)
# 関数・メソッド: snake_case、動詞で始める(classify_form、inflect)
# 変数: snake_case、名詞(next_token、ending_class)
# 真偽値: is_ / has_ / should_ で始める(is_voiced、has_copula)
# 定数: UPPER_SNAKE_CASE(MAX_STAGE_CHARS、MAX_MERGE_MORPHEMES)
# 非公開: 先頭に _
```

- 機能設計書の表の値(`Form`、`EndingClass`、`WordStatus`)は `Literal` 型にし、文字列の値は機能設計書・APIと同じ綴り(`te_ta`、`cannot_inflect` など)にする

### 型ヒント

- すべての関数に引数と戻り値の型を書く(mypy strict)
- `X | None` を使う。`Optional` は使わない
- 変更可能な既定値(`def f(x: list[int] = [])`)は使わない
- 値の型は `@dataclass(frozen=True)`。TokenやStageTokenの列は `tuple` で持つ(変更されないことを型で示す)

### 入力検証とエラーコード

- 入力の検証はPydanticのstrictモードで行う(型の自動変換をしない)。上限値は `domain/limits.py` の定数を参照し、スキーマ・MetaService・画面の上限表示が同じ値を使う
- エラーコードとHTTPステータスの対応は `api/error_handlers.py` だけに書く

### 関数設計

- 1つの関数は1つのことをする。目安は30文(行ではなく文の数。Ruffの `PLR0915` が数える)・引数5個(`self` を除く)まで
- 判定と変換を純粋な関数に切り出す(Formの判定、EndingClassの判定、活用表の引き当て)。テストで表のすべての行を確かめやすくするため

```python
# ✅ 良い例: 判定は直前・直後の形態素だけを受け取る純粋な関数
def classify_form(word: WordInfo, sudachi_form: str, next_morph: MorphInfo | None) -> Form: ...

# ❌ 悪い例: 段全体とインデックスを受け取り、中で何でも見られる
def classify_form(stage: StageTokens, i: int) -> Form: ...
```

### エラーハンドリング

- サービスはHTTPを知らない例外(`domain/errors.py` の `DomainError` の派生)を投げ、APIレイヤーが変換する
- **置き換えられない語は例外にしない**。辞書に無い語、活用を合わせられない語、使える語義が無い語は、`WordStatus` で表す(機能設計書「6. 段の展開」)
- **1段の上限を超えたことも例外にしない**。`Truncation` で表す
- `Inflector.inflect` は合わせられなければ `None` を返す。例外を投げない

```python
# ✅ 良い例
inflection = inflector.inflect(synset.ending, word, next_token)
if inflection is None:
    statuses.append("cannot_inflect")

# ❌ 悪い例: 例外を握りつぶす(ほかの不具合まで隠れる)
try:
    inflection = inflector.inflect(synset.ending, word, next_token)
except Exception:
    statuses.append("cannot_inflect")
```

### docstringとコメント

- 公開する関数・クラスには日本語のdocstringを書く(Googleスタイル)
- 機能設計書の規則を実装した箇所には、その節を書く(例: `# 機能設計書「4. 活用の合わせ」ステップ4`)。表と実装を見比べやすくするため
- 「何をしているか」ではなく「なぜそうするか」をコメントに書く

### パフォーマンス

- 1語あたりの処理で、辞書を線形に探さない(すべてメモリ上の索引でO(1))
- 2段目以降で形態素解析をしない(定義文は解析済み。機能設計書「5. 定義文の事前解析」)
- 段の文字数は作りながら数え、上限を超えたらすぐやめる
- 大きなレスポンスを作るときは、Pydanticのモデルで検証し直さない(architecture.md「予算の内訳」)

### ファイルの大きさ

- 1ファイル300行を目安にする。超えたら責務で分ける

## コーディング規約: TypeScript(web/)

### ツールと設定

値はS+7の設定の写しで、下の表がすべて(表に無いルールは、各設定集(`strictTypeChecked` など)の既定のまま)。

| 項目 | 設定 |
|------|------|
| 整形 | Prettier。インデント2スペース、行の長さ100、シングルクォート、セミコロンあり |
| リント | ESLint(フラット設定)。`typescript-eslint` の `strictTypeChecked`、`eslint-plugin-react`(`react/no-danger` など)、`eslint-plugin-react-hooks`、`eslint-plugin-jsx-a11y`、`eslint-plugin-import-x`(`import-x/no-cycle`)、`no-restricted-imports`(依存の向き)、`no-console`(常にエラー)。`eslint-config-prettier` で整形のルールを外す |
| 型チェック | `tsc -b`(Viteの標準の構成はプロジェクト参照を使うため、`-b` で全体を検査する)。`strict: true`、`noUncheckedIndexedAccess: true` |

**npmのスクリプト**(`web/package.json`。S+7と同じ):

| スクリプト | 内容 |
|------------|------|
| `dev` | `vite`(開発サーバー) |
| `build` | `tsc -b && vite build` |
| `typecheck` | `tsc -b` |
| `lint` | `eslint .` |
| `format` / `format:check` | `prettier --write .` / `prettier --check .` |
| `test` | `vitest run`(1回だけ実行) |
| `test:watch` | `vitest` |
| `coverage` | `vitest run --coverage` |
| `e2e` | `playwright test` |
| `e2e:performance` | 画面の性能テストだけを、ほかと並べずに1つずつ動かす |
| `e2e:install` | `playwright install --with-deps chromium`(手元はChromiumだけ。WebKitは `main.yml` で入れる) |

- `playwright.config.ts` は、環境変数 `E2E_WEBKIT=1` のときだけWebKitのプロジェクトを加える(`main.yml` が付ける)。手元の `npm run e2e` はChromiumだけで動く。画面の性能テストは `E2E_PERFORMANCE=1`(`e2e:performance` が付ける)

### 命名規則

S+7と同じ規則。

```typescript
// 変数: camelCase、名詞
const wordSegments = segments.filter(isWordSegment);

// 関数: camelCase、動詞で始める
function groupChunks(segments: Segment[]): ChunkGroup[] { ... }  // 定義文のまとまり(用語集)

// 真偽値: is / has / should / can で始める
const isTransforming = state.status === 'loading';

// コンポーネント・型・クラス: PascalCase。インターフェースに I 接頭辞は付けない
function WordToken(props: WordTokenProps) { ... }
interface WordTokenProps { segment: WordSegment; onSelect: (wordIndex: number) => void; }

// フック: use + PascalCase
function useStageSelection(result: TransformResponse | undefined): UseStageSelectionResult { ... }

// 定数: UPPER_SNAKE_CASE。入力の上限などAPIの仕様の値は定数にせず、GET /api/v1/meta の limits を使う
const PARAGRAPH_SPLIT_CHARS = 2_000;

// イベントハンドラー: props は on〜、実装は handle〜
<CopyButton onCopy={handleCopy} />
```

- 部品のファイル名は部品名と同じPascalCase(`StageTabs.tsx`)。CSS Modulesは同じ名前の `.module.css`
- APIの型は `api/types.ts` から取り込み、自分で定義し直さない

### 型

- `any` は使わない(ESLintでエラー)。型が分からない値は `unknown` にして絞り込む(S+7と同じ)
- APIの型は `api/generated/schema.d.ts`(OpenAPIから生成)を `api/types.ts` で名前を付けて使う。手で同じ形の型を書かない(S+7と同じ)
- 状態は、取りうる組み合わせだけを表せるユニオン型にする。`isLoading` と `error` を別々の変数で持たない(S+7と同じ)
- 区切りの種類は `type` で分岐し、`switch` で網羅する(`never` で網羅を確かめる)

```typescript
// hooks/useTransform.ts: 変換画面の状態(用語集「変換画面の状態」。S+7と同じ形)
type TransformState =
  | { status: 'checking' }
  | { status: 'starting' }
  | { status: 'idle'; staleResult?: TransformResponse }
  | { status: 'loading'; previousResult?: TransformResponse }  // 変換し直している間も直前の結果を薄く残す
  | { status: 'success'; result: TransformResponse }
  | { status: 'error'; error: ApiError };
```

### 画面の責務の分け方

| 置き場所 | 持つもの | 持たないもの |
|----------|----------|--------------|
| `hooks/useServerReadiness.ts` | 準備中の確認(`GET /api/v1/meta` の再試行、20秒の上限)。結果を `checking`・`starting`・`ready`・`timedOut` で返す(S+7と同じ) | 変換の状態 |
| `hooks/useTransform.ts` | `TransformState`(`useServerReadiness` の結果を `checking`・`starting` として反映する)、保持した変換操作とその破棄、503後の再試行、除外と語義の指定(S+7と同じ) | 表示 |
| `hooks/useStageSelection.ts` | 表示中の段の深さ、`stage_view` の送信(このアプリで追加) | 段の中身の加工 |
| `pages/` | フックと部品をつなぐ。解析のイベント(`trackEvent`)を送る | APIの呼び出しの順序 |
| `components/` | 表示と操作。データはpropsで受け取り、操作はコールバックで返す | `ApiClient`、`trackEvent`、フックの呼び出し |
| `stages/` | 段の区切りを表示の形に直す純粋な関数(まとまりの作成、系譜の組み立て、段落の分割。このアプリで追加) | 状態、表示 |

- 例: コピーの `copy` イベントは、`CopyButton` の `onCopy` を受けた `TransformPage` が送る(S+7と同じ)

### Reactの規約

- 関数コンポーネントとフックだけを使う
- 状態は `useState`・`useReducer` で持つ。状態管理ライブラリは使わない(architecture.md)
- `dangerouslySetInnerHTML` は使わない(`react/no-danger` でエラー)。辞書の更新履歴も `about/parseDictionaryHistory.ts` でReactの要素にする(S+7と同じ)
- **大きな段の描画**: 段落ごとに `memo` した部品(`ParagraphView`)で描画し、深さを変えても入力欄を再描画しない。新しい結果では段落を作り直す(`key` に結果ごとの通し番号を含める。WebKitが `content-visibility: auto` の段落を描き直さないことがあるため。S+7と同じ)。まとまりと前の段の語の強調表示は、1つの要素のクラスを切り替えるだけで行い、段全体を描き直さない
- 描画するのは表示中の段と前の段だけ。ほかの段の区切りは、DOMに置かない

### アクセシビリティ

WCAG 2.2 AAを満たすため、実装時に次を守る(S+7と同じ規約に、段のタブとまとまりを加える)。

```tsx
// ✅ 良い例: 選べる語はbutton。色以外の手がかり(下線・記号)と、読み上げ用の説明を付ける
<button
  type="button"
  className={styles.replaced}
  aria-label={`${segment.text}、定義文に置き換え`}
  onClick={() => onSelect(segment.wordIndex)}
>
  {segment.text}
</button>

// ❌ 悪い例: クリックできるspan(キーボードで選べない)、色だけで区別
<span style={{ background: 'yellow' }} onClick={...}>{segment.text}</span>
```

- クリックできる要素は `button` か `a` にする。`div`・`span` に `onClick` を付けない(`jsx-a11y` で検出)
- ハイライトを色だけで示さない(背景色に加えて下線の種類と記号)。凡例(`Legend`)を出す(機能設計書「語の表示」)
- フォーカスしている要素は、2px以上の枠で見えるようにする。`outline: none` だけで消さない(機械では確かめられないため、レビューの観点に入れる)
- 押せる要素は24×24 CSSピクセル以上にする(WCAG 2.2 の 2.5.8。axeの `target-size` ルールで確かめる)
- 入力欄には `label` を付ける。文字数の上限超過と準備中の表示は `aria-live` で読み上げる
- 色のコントラストは4.5:1以上(大きな文字は3:1以上)。色は `styles/tokens.css` の変数だけを使い、コントラストをユニットテストで確かめる
- E2Eテストで `@axe-core/playwright` を使い、主な画面(入力待ち、結果表示、エラー、このアプリについて)に違反が無いことを確かめる。タグは `wcag2a`・`wcag2aa`・`wcag21a`・`wcag21aa`・`wcag22aa` を指定し、`target-size` ルールを有効にする(既定では無効のため)
- 段のタブはWAI-ARIAのタブの型(`role="tablist"`、矢印キー、Home・End)
- 結果の領域はロービングタブインデックス。中では矢印キーで語・まとまりを移る
- 記号の印(「×」「・」)は `aria-hidden="true"` にし、意味は読み上げ名(`aria-label`)で伝える
- 状態の変化は `aria-live` の領域で、エラーは `role="alert"` で伝える

### エラーハンドリング

- `ApiClient` は、エラーレスポンスと通信の失敗を `ApiError`(`code` を持つ)に変換して投げる(S+7と同じ)
- 画面は `ApiError.code` に応じたメッセージを表示する。文言は `pages/messages.ts` で決める(機能設計書「エラーの分類」の文言)。どのエラーでも入力欄の文章を消さない
- `catch` した値を表示用の文字列にそのまま使わない(内部の情報が出るため。S+7と同じ)
- 打ち切り(`truncation`)はエラーとして扱わない

```typescript
try {
  const result = await apiClient.transform(request);
  dispatch({ type: 'succeeded', result });
} catch (error) {
  // 想定外の値も含めて ApiError に寄せ、入力は残したままエラー表示に移る
  dispatch({ type: 'failed', error: ApiError.from(error) });
}
```

## シェルスクリプト(scripts/)

S+7と同じ。

- 先頭は `#!/usr/bin/env bash` と `set -euo pipefail`
- リポジトリ直下を `ROOT="$(cd "$(dirname "$0")/.." && pwd)"` で求め、パスはすべて `$ROOT` から組み立てる。どこから実行しても同じ動きにする
- `uv run --directory server` の中ではパスの基準が `server/` になる。ファイルを渡すときは `"$ROOT/data/build/deflit-dict.sqlite"` のように絶対パスにする
- ShellCheckの警告が無い状態にする(`scripts/check.sh` で、`scripts/*.sh` と `.devcontainer/*.sh` に実行する)

## APIを変えるときの手順

APIは公開する(PRDのF8)ため、互換性のある変更だけを `/api/v1` で行う。互換性の範囲は機能設計書「APIの互換性」が正。

| 変更 | 扱い |
|------|------|
| レスポンスへの項目の追加、省略できるリクエスト項目の追加、エンドポイントの追加 | `v1` のまま行ってよい |
| 項目の削除・名前の変更・意味の変更(`origin`・`carriedFrom` の意味を含む) | `v2` で行う |
| 既存のリクエストへの応答で、新しい値(`WordStatus`、`pos`、`Truncation.reason`、エラーコード)を返す | `v2` で行う |

1. 機能設計書の「API設計」と型を先に直す。新しい用語があれば用語集も直す
2. `api/schemas/` を直す。エラーコードを足すなら `domain/errors.py` と `error_handlers.py` も直す
3. `scripts/generate-api-types.sh` を実行し、`web/src/api/generated/schema.d.ts` をコミットする
4. 統合テストに、新しい入出力とエラーの場合を足す
5. プルリクエストに、上の表のどれに当たるかを書く

ミドルウェアの処理の順番(機能設計書「ミドルウェアと処理の順番」)を変える場合も、先に機能設計書と用語集を直し、`app.py` の登録順と統合テストを合わせる(S+7と同じ)。

## Git運用ルール

作業の進め方の全体(ステアリングファイルによる計画 → 実装 → 検証)は `CLAUDE.md` の「スペック駆動開発の基本原則」に従う。ここでは、その中のブランチとプルリクエストの決まりを書く。

### ブランチ戦略(GitHub Flow)

S+7と同じ。

```
main(常に動く状態。`deploy.yml` を作った後は、マージするとデプロイされる。それまでは `docs/deploy.md` の手順で手作業でデプロイする)
  ├── feature/stage-expander
  ├── fix/rate-limit-header
  └── docs/glossary-update
```

| ブランチ | 用途 |
|----------|------|
| `main` | 本番。直接コミットしない。マージは必ずプルリクエストから |
| `feature/[内容]` | 機能の追加 |
| `fix/[内容]` | 不具合の修正 |
| `refactor/[内容]`、`docs/[内容]`、`chore/[内容]` | それぞれの種類の変更 |
| `dict/[内容]` | 変換用辞書のバージョンが上がる変更(「変換用辞書を変えるときの手順」) |

**Git Flow(`develop` ブランチ)を使わない理由**(S+7と同じ):
- architecture.mdで「mainへのマージでデプロイ」と決めており、リリースの準備期間を設ける必要が無い
- 開発者が少なく、並行するリリースの管理が要らない

**マージ方針**: squash merge。プルリクエスト1つが `main` のコミット1つになり、**プルリクエストのタイトルがコミットの件名になる**。タイトルは下のコミットメッセージの形式で書き、CIで形式を確かめる(`pr-title.yml`)

### mainの保護(GitHubの設定)

S+7と同じ。

| 設定 | 値 |
|------|-----|
| プルリクエストを必須にする | はい(直接のpushと強制pushは禁止) |
| 必須のステータスチェック | `ci.yml` と `pr-title.yml` のすべてのジョブ |
| マージの方式 | squash mergeだけを許す |
| 必要な承認の数 | 開発者が1人のうちは0(CIが通れば自分でマージしてよい)。2人以上になったら1 |
| マージ前にブランチを最新にする | はい |
| マージ後にブランチを自動で削除する | はい(リモートのブランチだけ。ローカルのブランチは手で消す) |

- マージ後の `ci.yml`・`main.yml`・`dictionary.yml`・`docker.yml` のどれかが失敗したら、原因を調べる前に、まずそのプルリクエストを `git revert` するプルリクエストを出して `main` を戻す。性能テストの失敗で、同じ実行を再実行して通るなら(速さのばらつき)、戻さずに記録を残す

### コミットメッセージ

Conventional Commitsに従う。件名は日本語で、50文字程度まで(`pr-title.yml` が確かめるのは72文字まで)。

```
<type>(<scope>): <件名>

<本文: 何を・なぜ変えたか>

<フッター: Closes #12 など>
```

| type | 用途 |
|------|------|
| `feat` | 機能の追加 |
| `fix` | 不具合の修正 |
| `perf` | 性能の改善 |
| `refactor` | 動作を変えない整理 |
| `test` | テストの追加・修正 |
| `docs` | ドキュメント |
| `build` | 依存関係、Dockerfile |
| `ci` | GitHub Actions |
| `chore` | その他 |

| scope | 対象 |
|-------|------|
| `api` | `deflit/api/`、`deflit/app.py`、`deflit/config.py`、`deflit/logging_config.py` |
| `service` | `deflit/services/`、`deflit/domain/` |
| `repo` | `deflit/repositories/`、`deflit/adapters/` |
| `builder` | `deflitbuilder/` |
| `dict` | 変換用辞書の内容や変換結果が変わる変更(辞書のバージョンを上げる) |
| `web` | `web/` |
| `infra` | `deploy/`、`Dockerfile`、`.dockerignore`、`.devcontainer/` |
| `scripts` | `scripts/`、`tools/analysis/` |

- scopeは任意。`docs`・`ci`・`chore` のtypeでは付けない(`docs/`、`.github/`、`licenses/`、`data/` の変更はscopeなし)
- 変換結果が変わる変更は、変えたファイルの場所に関わらずscopeを `dict` にする(`dict/` ブランチと対応させる)。`service` などは結果が変わらない変更に使う
- `pr-title.yml` は次の正規表現で確かめる

```
^(feat|fix|perf|refactor|test|docs|build|ci|chore)(\((api|service|repo|builder|dict|web|infra|scripts)\))?: .{1,72}$
```

**例**:
```
feat(service): 動詞の定義文の末尾を元の語の活用形に合わせる

機能設計書「4. 活用の合わせ」のステップ1〜3を実装した。
五段の音便に合わせて、後ろの「た」「て」の濁りも付け替える(ステップ4)。

Closes #21
```

### 手元で確かめることとCI

S+7と同じ分担。

| 確かめること | 手元(`scripts/check.sh`) | プルリクエスト | mainへのマージ |
|--------------|:------------------------:|:-----------------------:|:--------------------------:|
| Python: `ruff check`、`ruff format --check`、`mypy`、`lint-imports` | ○ | ○ | ○ |
| Python: `pytest`(ユニット・統合・本物のSudachi)とカバレッジ | ○ | ○ | ○ |
| 画面: lint、整形、型チェック、テスト(カバレッジ)、ビルド | ○ | ○ | ○ |
| ShellCheck | ○ | ○ | ○ |
| `pip-audit`、`npm audit` | - | ○ | ○ |
| APIの型とライセンス一覧を作り直して差分が無いこと | - | ○ | ○ |
| プルリクエストのタイトルの形式 | - | ○ | - |
| 本物の辞書のビルド、報告の一致(`scripts/check-reports.sh`)、スナップショット、性能(サーバー) | - | 辞書に関わるファイルを変えたときだけ(`dictionary.yml`) | ○(`dictionary.yml`) |
| E2E(画面の性能を含む) | - | - | ○(`main.yml`) |
| コンテナのビルドと起動の確認 | - | イメージに関わるファイルを変えたときだけ(`docker.yml`) | ○(`docker.yml`) |
| デプロイ | - | - | 別のワークフロー `deploy.yml`(公開後の作業で作る。それまでは `docs/deploy.md` の手順で手作業) |

**`scripts/check.sh` が実行するコマンド**(この順で実行し、最初に失敗したところで止める。`set -euo pipefail`。`ci.yml` も同じコマンドを同じ順で、ジョブに分けて実行する):

1. `uv run --directory server ruff check .` と `ruff format --check .`
2. `uv run --directory server ruff check ../tools/analysis ../scripts` と `ruff format --check ../tools/analysis ../scripts`
3. `uv run --directory server mypy`
4. `uv run --directory server lint-imports`
5. `uv run --directory server pytest --cov --cov-report= --cov-fail-under=80`
6. `uv run --directory server coverage report --include='src/deflit/services/*' --fail-under=90`(`src/deflit/domain/*`・`src/deflitbuilder/*` も同じ)
7. `scripts/check-dictionary-version.sh`(下の「辞書のバージョンの上げ忘れの検出」)
8. `npm --prefix web run lint`、`format:check`、`typecheck`
9. `npm --prefix web run coverage`
10. `npm --prefix web run build`
11. `shellcheck scripts/*.sh .devcontainer/*.sh`

- `check.sh` の先頭に「`docs/development-guidelines.md` の一覧と同じ順」と書く。順を変えるときは、この一覧も同じプルリクエストで直す

- 上の表の「プルリクエスト」と「mainへのマージ」の列の○は、特に書いていなければ `ci.yml` で行う(`ci.yml` はプルリクエストとmainへのマージの両方で動く)。E2Eは `main.yml`、本物の辞書を使う確認は `dictionary.yml`、イメージの確認は `docker.yml`(architecture.md「CI/CD」)

- **辞書に関わるファイル**: `server/src/deflitbuilder/**`、`server/src/deflit/` の `services/`・`repositories/`・`adapters/`・`domain/`・`api/`・`composition.py`・`app.py`・`config.py`、`server/pyproject.toml`、`server/uv.lock`、`server/tests/snapshot/**`・`performance/**`、`data/excluded-lemmas.txt`、`data/wnjpn.db.sha256`、`data/standard-texts/**`、`data/reports/**`、`licenses/wordnet-ja.txt`、辞書のスクリプト(`scripts/fetch-wordnet.sh`・`build-dictionary.sh`・`check-reports.sh`)、`server/tests/conftest.py`、`.github/workflows/dictionary.yml`。これらを変えたプルリクエストでは、`dictionary.yml` が `paths` の条件で、辞書のビルド、報告の一致、スナップショット、性能(サーバー)を実行する。辞書の更新忘れと結果の変化をマージ前に見つけるため。パスで絞るため、ルールセットの必須チェックには入れない(S+7と同じ)
- 依存関係を変えたら `scripts/generate-licenses.sh`、APIを変えたら `scripts/generate-api-types.sh` を手元で実行し、結果をコミットする(CIは作り直して差分を確かめるだけ。S+7と同じ)
- **DependabotのPR**: ライセンス一覧(`licenses/generated/`)を作り直せないため、`ci.yml` の `generated` のジョブで落ちることがある。その場合は、開発者がPRのブランチをチェックアウトして `scripts/generate-licenses.sh` を実行し、追加のコミットを積む。`uv.lock` を変えるPRは `dictionary.yml` も動く(辞書に関わるファイルのため)。報告やスナップショットに差分が出たら、結果が変わる更新として「変換用辞書を変えるときの手順」に回す

### プルリクエスト

**作成前のチェック**:
- [ ] `scripts/check.sh` が通る
- [ ] APIを変えた場合: `scripts/generate-api-types.sh` の結果をコミットした
- [ ] 依存関係を変えた場合: `scripts/generate-licenses.sh` の結果をコミットした
- [ ] 辞書に関わるファイルを変えた場合: 「変換用辞書を変えるときの手順」を済ませた(または、結果が変わらないことをスナップショットと品質の報告で確かめた)
- [ ] 設計を変えた場合: `docs/` を同じプルリクエストで直した

**大きさの目安**: 変更は300行以内、ファイル10個以内(生成ファイル、スナップショット、S+7からそのままコピーしたファイルは数えない)

**テンプレート**(`.github/pull_request_template.md`。S+7と同じ項目に、段の対応と品質の基準値の確認を加える):

```markdown
## 何を変えたか
[簡潔な説明。ステアリングファイルの要点(要求と設計の判断)もここに書く。.steering/ はGit管理外のため]

## なぜ変えたか
[背景]

## 確認したこと
- [ ] ユニットテスト / 統合テストを追加・更新した
- [ ] 画面を変えた場合: PC幅とスマートフォン幅(360px)、キーボード操作、ブラウザの拡大200%で確かめた
- [ ] 性能に効く変更の場合: tests/performance/ の結果を下に書いた
- [ ] 段の展開・レスポンスの組み立てを変えた場合: 開発ガイドライン「6. 段の対応を壊さない」の性質のテストが通る

## 変換結果への影響
- [ ] 変換結果は変わらない(辞書のバージョンを上げる条件のファイルを変えた場合は、この下に [skip-dict-version: 理由] を書く)
- [ ] 変換結果が変わる → 辞書のバージョンを上げ、build-report.json・quality-report.json・スナップショット・dictionary-history.md を更新し、差分を下に書いた
- [ ] 品質の基準値と比べ、置換率が5ポイント以上下がった・合わせ損ない率が5ポイント以上上がった文章があれば、理由を下に書いた

## ドキュメントと生成物
- [ ] docs/ の更新は不要 / 更新した(ファイル名: )
- [ ] 依存関係を追加した場合: ライセンス(開発ガイドライン「依存関係の更新」の許可リスト)を確かめ、licenses/generated/ を作り直した
- [ ] APIを変えた場合: 互換性の扱い(開発ガイドライン「APIを変えるときの手順」の表)を書いた
- [ ] CHANGELOG: `CHANGELOG.md` の「未リリース」に書いた / 利用者に見えない変更のため書かない(開発ガイドライン「CHANGELOG」)

## レビューしてほしい点
[特に見てほしい箇所]
```

### レビュー

**観点**:

| 観点 | 確認すること |
|------|-------------|
| 機能 | PRD・機能設計書の受け入れ条件を満たすか。境界(深さ1/5、2,000文字、1段100,000文字ちょうど、空の入力) |
| テスト | 変更に対応するテストがあるか。活用の表を変えたら、表の行のテストがあるか |
| 決定性 | 並び順が明示されているか。`set` や環境に依存していないか |
| 段の対応 | 「6. 段の対応を壊さない」の性質を保っているか |
| プライバシー | 本文・見出し語がログ・例外・エラーレスポンスに出ていないか |
| 依存の向き | 「5. 依存の向きを守る」に従っているか |
| APIの互換性 | `v1` のまま行ってよい変更か |
| ドキュメント | 設計を変えた場合、`docs/` を直しているか |
| アクセシビリティ | キーボードで操作できるか、色以外の手がかりがあるか、フォーカスの枠が見えるか |
| 性能 | 1語あたりの処理に線形探索や形態素解析が無いか |

**進め方**: レビューを頼まれたら、2営業日以内に最初のコメントを返す(開発者が2人以上になってから適用する。S+7と同じ)

**コメントの優先度**: `[必須]`(直さないとマージしない)、`[推奨]`、`[提案]`、`[質問]` を先頭に付ける(S+7と同じ)

```markdown
✅ [必須] 「させる」の付け替えで、カ変の「来る」が一段と同じ扱いになっていません。
   機能設計書「4. 活用の合わせ」ステップ4の表では、一段・カ変は「させる」です。

❌ ここ間違ってます。
```

### CHANGELOG

S+7と同じ。

- プルリクエストのたびに、`CHANGELOG.md` の `## [未リリース]` の節へ書き足す(リリースのときにまとめて書かずに済むように)。形は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/)
- **書く変更**: 利用者(画面・Web API・Docker のイメージを使う人)に見える変更、変換結果が変わる変更(辞書のバージョンを上げたとき)、ライセンスや運用の約束(API の互換性の方針など)の変更
- **書かなくてよい変更**: テスト・CI・リファクタリング・開発用のドキュメントの整理など、利用者に見えない変更。Dependabot の依存関係の更新も、利用者に見える影響が無ければ書かない(脆弱性の修正は「セキュリティ」に書く)
- **書き方**: 「追加」「変更」「修正」「削除」「セキュリティ」の見出し(`###`)の下に1行ずつ、利用者に分かる言葉で書き、末尾にプルリクエストの番号を付ける(例: `(#23)`。番号はプルリクエストを作ってから足す)。見出しは使うものだけ置く
- プルリクエストのテンプレートの「CHANGELOG」の項目で、書いたか、書かない理由を示す

### リリース

S+7と同じ。

- **版の付け方**: セマンティック バージョニング。0.x の間は、機能の追加でマイナー(0.1.0 → 0.2.0)、不具合の修正だけならパッチを上げる。変換用辞書のバージョン(`YYYY.MM.patch`)と Web API のバージョン(`/api/v1`)は別に管理する
- **手順**:
  1. `chore/release-v[版]` ブランチで、`CHANGELOG.md` の `## [未リリース]` を `## [版] - 日付` に変え、その上に新しい空の `## [未リリース]` を置く。末尾の比較のリンクも直す(`[未リリース]` は新しい版から `HEAD`、新しい版は前の版から新しい版)。あわせて版を上げる(`web/package.json`・`web/package-lock.json`・`server/pyproject.toml`・`server/uv.lock`。`npm install --package-lock-only` と `uv lock --directory server` で作り直す)
  2. プルリクエストを出し、マージする
  3. マージ後に `main` で動いたワークフローがすべて通ったことを確かめてから、マージのコミットに注釈付きのタグ `v[版]` を付けてプッシュする
  4. `gh release create v[版] --verify-tag` で GitHub の Release を作る。本文は `CHANGELOG.md` のその版の節
- リリースは公開(デプロイ)とは別。デプロイは `docs/deploy.md` の手順で行う(`deploy.yml` を作った後は自動)

## テスト戦略

網羅すべき項目は機能設計書「テスト戦略」とarchitecture.md「テスト戦略」が正。ここでは道具と書き方を決める。

### テストの種類と目標

| 種類 | ツール | 対象 | 目標 |
|------|--------|------|------|
| ユニット(Python) | pytest | 語の抽出、Formの判定、EndingClassの判定、活用表、活用の合わせ、後ろの語の付け替え、語義の選択、段の展開、レスポンスの組み立て、指定の検証、利用制限、辞書ビルダーの各処理 | 下の「カバレッジ」 |
| 本物のSudachi | pytest(マーカー `sudachi`) | 活用表とFormの判定(本物の活用型・活用形の名前)、語の抽出の品詞 | SudachiPy・SudachiDictを上げるときに必ず通す |
| ユニット(画面) | Vitest + Testing Library | `components/`、`hooks/`、`api/`、`stages/`、`text/` | 下の「カバレッジ」 |
| 統合 | pytest + `TestClient` | APIの入出力、エラーコード、利用制限、段の対応の性質、決定性、小さな辞書のビルド | 機能設計書「統合テスト」の全項目 |
| スナップショット | pytest(マーカー `snapshot`) | 本物の辞書で標準の文章3本を深さ3で変換 | 差分が出たらレビューで判断 |
| E2E | Playwright | 機能設計書「E2Eテスト」のシナリオ(PC幅のChromium・WebKit、スマートフォン幅360px) | すべて通る |
| 性能 | pytest(マーカー `performance`)、Playwright | architecture.md「レスポンスタイム」 | 目標を満たす |

**カバレッジ**:
- 対象はプルリクエストのCIで動くテスト(`snapshot`・`performance` を除く。S+7と同じ)
- 指標は**行カバレッジ**(分岐は数えない)
- Python: `pytest-cov` を使う。全体80%以上(`--cov-fail-under=80`)。加えて `deflit/services/`・`deflit/domain/`・`deflitbuilder/` はそれぞれ90%以上を、`coverage report --include=... --fail-under=90` で別に確かめる(コマンドは上の「`scripts/check.sh` が実行するコマンド」。architecture.md「テスト戦略」)
- `server/pyproject.toml` の設定:

```toml
[tool.coverage.run]
source = ["deflit", "deflitbuilder"]
branch = false

[tool.coverage.report]
skip_empty = true
```

- 画面: `@vitest/coverage-v8` の `thresholds` で `lines: 80`(S+7と同じ)。`include` は `src/**`、`exclude` は `src/api/generated/**`・`src/main.tsx`

### pytestの設定

`server/pyproject.toml` に次を書く。S+7と同じ形で、マーカー `sudachi` の意味(このアプリでは活用の名前を確かめる)を変える。

```toml
[tool.pytest.ini_options]
addopts = ["--import-mode=importlib", "--strict-markers", "-m", "not snapshot and not performance"]
pythonpath = ["tests"]
markers = [
  "sudachi: 本物のSudachiを使う(SudachiDict-coreがあれば動く。普段のテストで動かす)",
  "snapshot: 本物の変換用辞書が必要",
  "performance: 本物の変換用辞書が必要。時間を測る",
]
```

- 何も付けずに `pytest` を実行すると、本物の変換用辞書が要らないテストだけが動く。`-m "snapshot or performance"` を付けると、`addopts` の `-m` より後に書いたほうが使われ、辞書が要るテストだけが動く(S+7と同じ)
- `tests/` 以下に `__init__.py` を置かない。テスト用の部品は `pythonpath` を使って `from fixtures.fake_tokenizer import FakeTokenizer` のように取り込む(S+7と同じ)
- 本物の変換用辞書が要るテストは、辞書のファイルが無ければ失敗させる(気付かずに飛ばさないため。S+7と同じ)

### テストの書き方

**Python**: 関数名は `test_[対象]_[条件]_[期待結果]`。Given-When-Thenをコメントで区切る。

```python
def test_inflect_godan_ba_te_ta_revoices_following_ta(inflector: Inflector) -> None:
    """撥音便で濁る五段動詞に置き換えると、後ろの「た」を「だ」にする。"""
    # Given: 元の語は「消えた」の「消え」(te_ta)、定義文の末尾は「呼ぶ」(五段・バ行)
    target = word_info(base="消える", form="te_ta", conj="ichidan")
    ending = ending_of("呼ぶ", ending_class="godan", godan_row="バ")

    # When
    result = inflector.inflect(ending, target, next_token=text_token("た", "助動詞", "た"))

    # Then
    assert result is not None
    assert [t.surface for t in result.tokens] == ["呼ん"]
    assert result.next_token is not None and result.next_token.surface == "だ"
```

- 機能設計書の表(Formの判定、EndingClass、活用の合わせの組、後ろの語の付け替え、指定の検証)は、`pytest.mark.parametrize` で**表のすべての行**を並べる。表を変えたら、テストの行も同じプルリクエストで変える
- 形式名詞の一覧は、`formal_nouns.py` と、写しである機能設計書・用語集の一覧が一致することをテストで確かめる(S+7と同じ)

**TypeScript**: `describe` に対象、`it` に日本語で「条件 → 期待結果」を書く。

```typescript
describe('groupChunks', () => {
  it('同じoriginの連続した区切りを1つのまとまりにする', () => {
    const chunks = groupChunks([text('吾輩は'), word(0, '通常', 0), text('、', 0), text('である。')]);
    expect(chunks.map((c) => c.origin)).toEqual([undefined, 0, undefined]);
  });
});
```

### テスト用の辞書とモック

- ユニット・統合テストは、`tests/fixtures/wnjpn_sample.sql` から作る小さな辞書(数十語。名詞・動詞・形容詞)を使う。`conftest.py` がセッションごとに1回ビルドする
- 小さな辞書のビルドでは、定義文の解析に本物のSudachiを使う(活用の情報が要るため)。定義文は、解析結果が分かりやすい短い文にする
- 語の抽出・段の展開のうち、Sudachiの解析結果に依存しない部分のテストは `FakeTokenizer` を使ってよい
- サービスのテストでは、リポジトリをモックにせず小さな辞書を使う
- 画面のテストでは `ApiClient` をモックにする

### スナップショットの更新

- 期待値は `server/tests/snapshot/expected/[テキスト名].json`。要点だけを書く(段ごとの文字数と、深さ1・2の文章の各行、深さ0の語ごとの `[表記, 見出し語, 状態]`)
- 更新は `uv run --directory server pytest -m snapshot --update-snapshots`(`--update-snapshots` は `tests/conftest.py` の `pytest_addoption` で足す独自のオプション。S+7と同じ)。更新したら差分を読み、意図した変化かをプルリクエストに書く

## 変換用辞書を変えるときの手順

変換結果が変わるファイル・データの一覧は `docs/repository-structure.md`「辞書のバージョンを上げる条件」を正とする(語の抽出の規則、活用の規則、段の展開とレスポンス、語義の選び方、定義文の加工、元データの読み込みと番号、辞書の形式、除外リスト、元データとSudachiの版)。どれかを変えるときは、`dict/[内容]` ブランチで、下の手順で行う。

**辞書のバージョンを上げなくてよい場合**: 上の一覧のファイルを変えても、変換結果を変えない整理(リファクタリング、コメント、型の付け方など)なら、バージョンを上げなくてよい。次の両方を満たすことを、プルリクエストを出す開発者が確かめ、「変換結果への影響」に「変わらない」と書く。

- `dictionary.yml` の報告の一致とスナップショットに差分が無い(手元では `scripts/build-dictionary.sh` と `pytest -m snapshot` で確かめる)
- 品質の報告(`quality-report.json`)に差分が無い

この場合は `dict/` ではなく、普通のブランチ(`refactor/[内容]` など)とscope(`service` など)を使う。下の「上げ忘れの検出」を通すため、プルリクエストの本文に `[skip-dict-version: 理由]` を書く。

**手順**:

1. `dict/[内容]` ブランチを作る
2. 変更を入れ、`deflitbuilder/version.py` の `DICTIONARY_VERSION` を上げる(`YYYY.MM.patch`。同じ月ならpatchを1つ上げ、月が変わったら `0`)。`BUILT_AT` もその日の日付にする
3. 付随するファイルを直す
   - SudachiPy・SudachiDict: `uv.lock`・`licenses/`。本物のSudachiのテスト(`sudachi` マーカー)を通す
   - 日本語WordNet(元データ): `scripts/fetch-wordnet.sh` のURL、`data/wnjpn.db.sha256`、`licenses/wordnet-ja.txt`(ライセンスの変更の有無)、`dictionary.yml` のキャッシュのキー。概念IDや見出し語の番号が変わりうるため、テスト用の辞書(`wnjpn_sample.sql`)の概念IDも確かめる
   - 形式名詞: 機能設計書と用語集の一覧
   - 活用の規則: 機能設計書「4. 活用の合わせ」の表
4. `scripts/build-dictionary.sh` で辞書を作り直し、`data/reports/build-report.json` と `quality-report.json` を更新する
5. スナップショットを更新し、差分が意図どおりかを確かめる
6. 品質の報告を基準値(`quality-baseline.json`)と比べる。標準の文章3本のどれかで、**深さ1の置換率が5ポイント以上下がった、または活用の合わせ損ない率が5ポイント以上上がった**ら、プルリクエストに理由を書く(PRDの「辞書の品質の基準」)。比べる相手は直前の版ではなく基準値。このプルリクエストでは基準値のファイルを変えない
7. `data/dictionary-history.md` に、新しいバージョンの見出し(`## [バージョン]([日付])`)と、変わった内容の箇条書きを書く
8. プルリクエストの「変換結果への影響」に差分の要約を書く

### 品質の基準値の更新

基準値は、活用の規則を実装した後に最初に測った値にする(PRDの設計判断 #20)。基準値を書き換えると5ポイントの比較を避けられてしまうため、次の規則で扱う。

- **最初の基準値**: 活用の規則を実装したプルリクエストの次に、専用のプルリクエスト(`dict/baseline-initial`)で `quality-baseline.json` をコミットする
- **更新してよい場合**: 次の2つだけ
  1. 品質が下がることを承知で仕様を変えた場合(例: 不適切な語を除くために、除外リストに語を足した)。仕様を変えたプルリクエストをマージした後に行う
  2. 標準の文章を差し替えた場合
- **更新のしかた**: 専用のプルリクエスト(`dict/baseline-[内容]`)で行い、基準値のファイルだけを変える。更新の理由と、前後の値を `data/dictionary-history.md` に書く
- **基準値の作り方**: コミット済みの `quality-report.json` の各文章の `first_stage` の2つの率から作る(`deflitbuilder.quality_report.baseline_from` と同じ形)。例: `jq '{texts: (.texts | map({(.name): (.first_stage | {replaced_rate, cannot_inflect_rate})}) | add)}' data/reports/quality-report.json > data/reports/quality-baseline.json`。`quality` のコマンドは、基準値があるのに1本も比べられなければ警告を出す(キー名の誤りなどで比較が黙って無効になるのを防ぐ)
- 普通の `dict/` のプルリクエストでは、基準値のファイルを変えない(`check-dictionary-version.sh` が、`dict/baseline-` 以外のブランチで基準値のファイルを変えていたら失敗させる)

### 辞書のバージョンの上げ忘れの検出

`scripts/check-dictionary-version.sh` が、`check.sh` と `ci.yml` で次を確かめる。

- `git diff --name-only origin/main...HEAD` が、`docs/repository-structure.md`「辞書のバージョンを上げる条件」のファイル・データに触れているのに、`deflitbuilder/version.py` が変わっていなければ失敗する。プルリクエストの本文(CIでは `GITHUB_EVENT_PATH` から読む)か、手元では環境変数 `SKIP_DICT_VERSION` に `[skip-dict-version: 理由]` があれば通す
- 手元(`GITHUB_ACTIONS` が無いとき)では、まだコミットしていない変更と新しいファイルも含めて見る。CIはコミット済みの差分だけを見る
- CIは、実行のきっかけになったときのプルリクエストの本文を読む(本文の編集では `ci.yml` を動かさず、再実行でも古い本文が使われる)。本文に `[skip-dict-version: 理由]` を足したら、コミットを積んで(空のコミットでもよい)プッシュし直す
- 基準(`origin/main`)が無いときは、注意を出して検査を飛ばす
- スクリプトの振る舞いは `server/tests/scripts/test_check_dictionary_version.py` が一時的なGitのリポジトリで確かめる
- 条件のファイルの一覧は、スクリプトの中の配列で持つ。`docs/repository-structure.md` の表を変えたら、同じプルリクエストでこの配列も直す
- あわせて、`build-report.json` に SudachiPy・SudachiDict-core の版と `wnjpn.db` のSHA-256を書く(`sudachipy_version`・`meta.sudachidict_version`・`wordnet_sha256`)。「`version.py` が同じなのにこれらが変わったら失敗する」は、次の2つで満たす(スナップショットに現れない変化を見つけるため。2026-12-20に実装)
  - `check-dictionary-version.sh` が、`server/uv.lock` のSudachiの版と `data/wnjpn.db.sha256` の変更を、辞書のバージョンを上げる条件として見る
  - `dictionary.yml` の `check-reports.sh` が、作り直した `build-report.json` がコミット済みのものと違えば失敗する(手元とCIで版が食い違った場合も見つかる)

### S+7の除外リストの取り込み

基準のコミットより後にS+7の `data/excluded-lemmas.txt` が変わったら、取り込むかをこのリポジトリのIssueで判断する(月に1度、S+7の変更を確かめる)。取り込む場合は上の手順で行う。

## 依存関係の更新

S+7と同じ方針。

- Dependabotで週1回(`uv`・`npm`・`docker`・`github-actions`)。公開から14日たった版だけを提案させる(`cooldown`)。メジャーバージョンの更新は1つずつ判断する
- SudachiPy、SudachiDict-coreはDependabotの対象から外し、「変換用辞書を変えるときの手順」で更新する。**活用の規則がSudachiの活用型・活用形の名前に依存する**ため、本物のSudachiのテストと品質の報告を必ず確かめる
- 脆弱性の検査: Pythonは `pip-audit --strict`(実行時の依存関係)、画面は `npm audit --omit=dev --audit-level=high`
- 依存関係を足すときは、ライセンスが許可リスト(MIT、BSD-2/3-Clause、Apache-2.0、ISC、0BSD、PSF-2.0、Python-2.0、CC0-1.0、Unlicense。MPL-2.0は改変しない場合だけ)にあることを確かめる。GPL系・ライセンスの書かれていないものは使わない

## 開発環境セットアップ

### 必要なツール

| ツール | バージョン | 入れ方 |
|--------|-----------|--------|
| Python | 3.13 | Dev Container |
| uv | Dev Containerのfeatureが入れる版(固定しない。依存関係は `uv.lock` で固定するため、uv本体の版は結果に影響しない) | Dev Container |
| Node.js | 24 LTS | Dev Container |
| Playwrightのブラウザ | `web/package-lock.json` に合わせる | `npm run e2e:install --prefix web` |

### セットアップ手順

```bash
# 1. Dev Containerでリポジトリを開く(post-create.sh が依存関係とブラウザを入れる)

# 2. 依存関係を入れる(Dev Containerでは自動。CIでは uv sync --locked と npm ci)
uv sync --directory server
npm ci --prefix web
npm run e2e:install --prefix web

# 3. 日本語WordNetを取得し、変換用辞書を作る(初回のみ。数分かかる)
scripts/fetch-wordnet.sh
scripts/build-dictionary.sh

# 4. 開発サーバーを起動する(画面: http://localhost:5173、API: http://localhost:8000)
scripts/dev.sh
```

- 手順3を省くと、サーバーは起動するが変換はできない(テストは小さな辞書を自動で作るため、手順3は要らない)
- 環境変数は不要(既定値で動く)。変える場合は `.env.example` を `.env` にコピーして編集する
- `.gitignore` は、辞書データ(`data/source/`・`data/build/`)、`.steering/`、`.env` などを除外する(`docs/repository-structure.md`「除外設定」)。`wnjpn.db` と変換用辞書はコミットしない

### よく使うコマンド

| 目的 | コマンド |
|------|---------|
| プルリクエストを出す前の確認 | `scripts/check.sh` |
| Pythonのテスト | `uv run --directory server pytest` |
| 画面のテスト | `npm test --prefix web` |
| E2Eテスト | `npm run e2e --prefix web` |
| 本物の辞書が必要なテスト | `uv run --directory server pytest -m "snapshot or performance"` |
| 段ごとの文字数と活用の合わせ損ない率の計測 | `uv run --directory server python ../tools/analysis/measure_stage_growth.py` など |

## 規則の検査方法の一覧

この文書の規則を、どこで確かめるかの一覧。「人のレビュー」のものは、「レビュー」の観点で見る。

| 規則 | 検査の手段 | 設定の場所 |
|------|------------|------------|
| 整形 | Ruff、Prettier | `server/pyproject.toml`、`web/.prettierrc` |
| リント(命名の大文字・小文字、`Optional`、可変の既定値、`any`、`console`、`dangerouslySetInnerHTML`) | Ruff、ESLint | 同上、`web/eslint.config.js` |
| 型 | mypy strict、`tsc -b` | `server/pyproject.toml`、`web/tsconfig*.json` |
| 依存の向き(契約 #1〜#9) | import-linter、ESLintの `no-restricted-imports` | `server/pyproject.toml`、`web/eslint.config.js` |
| `print`・`logging` の禁止 | Ruffの `T20`・`TID251` | `server/pyproject.toml` |
| アクセシビリティの基本(要素、ラベル、コントラスト、押せる大きさ) | `jsx-a11y`、axe(E2E)、`contrast.test.ts` | `web/eslint.config.js`、`web/tests/` |
| カバレッジ | `pytest-cov`、`@vitest/coverage-v8` | `server/pyproject.toml`、`web/vitest.config.ts` |
| プルリクエストのタイトル | `pr-title.yml` | `.github/workflows/` |
| 辞書のバージョンの上げ忘れ、基準値の更新 | `check-dictionary-version.sh`、`dictionary.yml` | `scripts/`、`.github/workflows/` |
| 生成物の更新忘れ(APIの型、ライセンス一覧、報告) | `ci.yml` の `generated`、`check-reports.sh` | `.github/workflows/`、`scripts/` |
| 決定性、段の対応、ログに本文が出ないこと、形式名詞の一覧の一致 | 統合テスト、ユニットテスト | `server/tests/` |
| 「なぜ」のコメント、関数の責務、ファイル300行・プルリクエスト300行、`frozen` の `dataclass`・`tuple`・`Literal`、`set` の順序への依存、フォーカスの枠、命名の品詞(動詞で始めるなど)、`docs/` の更新漏れ、レビューの返信の期限 | 人のレビュー | 「レビュー」の観点 |

