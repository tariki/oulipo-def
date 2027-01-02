# 機能設計書 (Functional Design Document)

> 対象: `docs/product-requirements.md`(2026-12-13 時点の改訂版。再承認待ち)
> P0(F1〜F4、F8)を中心に設計し、P1(F5〜F7)は後から足せるようにAPIの項目と状態の値を先に用意する。
> S+7メーカー(https://github.com/tariki/oulipo-s-7。以下「S+7」)の機能設計書の仕組みを引き継ぐ部分も、この文書だけで分かるように省略せずに書く。S+7と同じ部分には「(S+7と同じ)」と添え、違う部分はその理由を書く。参照するS+7の版は基準のコミット `b2c37713f7a3ada15c78136a299a11d69f1ab5c4` のもの(下記「S+7から引き継ぐ仕様」)。
> 2026-12-13: S+7と同じ部分を省略せずに書くように改めた(APIレイヤーの各ルーター、ミドルウェアと処理の順番、利用制限の判定の規則、ErrorHandler、名詞の抽出、語義の選択、画面の部品、画面遷移、API設計の共通事項、互換性、API仕様書、エラーの形式、UI、アクセス解析とログの形式、コールドスタート時の画面、テスト)。
> 2026-12-13: 機能設計書のレビュー(3.8/5)とPRDの再レビューを反映した。深さ1での打ち切り、名詞の位置の末尾の語の活用形、形容詞・形状詞の「て」「で」の中止(`adj_te`)、補った「だ」の持ち方、Sudachiの名前との対応表、末尾が助動詞の定義文、空の定義文、語の抽出の順、S+7から引き継ぐ仕様の一覧、辞書のJSONの形式、読み込みと整合性の検査の分担、利用制限の細部、イベントの項目の形式、入力の検証の順、集計の定義、テストの追加。
> 2026-12-12: PRDのレビューの中・低優先度の指摘に合わせ、語義の一覧を `POST /api/v1/senses`(見出し語を本文で送る)にし、語義の一覧の利用制限の枠(60回/分)、段の切り替えの測り方、拡大表示、`transform` イベントの数え方を追記した。
> 2026-12-12: PRDのレビューを受けた改訂に合わせ、`WordSegment.representativeLemma`、`TransformEvent.inflectableCount`、`ConjClass` の値、サ変動詞で動詞の語義が無い場合の扱い(`not_in_dictionary`)、本文の上限(1MB)、生成した文字数の数え方、置き換える語が無い場合の表示を更新した。
> 活用の合わせ方は、2026-12-12にSudachiPy(SudachiDict core)と日本語WordNet 1.1で試作し、S+7の標準の文章3本で確かめた結果をもとにしている(「アルゴリズム設計」の各節の「試作での確認」)。
> 2026-12-14: 本物のSudachiで、濁った「だ」(「読んだ」の「だ」)の辞書形が「た」ではなく「だ」であることを確かめた。`MorphInfo.dictionary_form` の説明、付け替えた「だ」の `morph`、形状詞の後ろの助動詞「だ」の見分け方(活用型 `助動詞-ダ` で見る)を直した。形状詞の後ろの「に」の活用形 `連用形-ニ` を「Sudachiの名前との対応」の表に足した。`DictionaryMeta.lemma_count_by_pos` の型を `Mapping` にした
> 2026-12-14: 語の抽出の実装で、複合動詞が辞書に無い場合の扱い、空白を「直後」に含めること、形状詞の後ろの「じゃ」(`連用形-融合`)と「だろう」(意志推量形)の扱いを明記した

## S+7から引き継ぐ仕様

この文書で「(S+7と同じ)」と添えた仕様の出どころは、基準のコミット(`b2c3771`)のS+7の `docs/functional-design.md` の該当の節。中身はこの文書の各節に省略せずに書いた。下の表は、出どころの一覧と要点。

| 項目 | S+7の節 | 要点 |
|------|---------|------|
| 名詞の抽出 | 「1. 名詞抽出と最長一致」 | モードAで区切る。普通名詞・固有名詞・数詞・接頭辞・名詞的接尾辞が続く範囲を候補区間とし、左から最大8形態素の最長一致で辞書の見出し語にまとめる。2形態素以上は普通名詞か名詞的接尾辞を1つ以上含むときだけ1語にする。1形態素の普通名詞は、形式名詞の除外リスト(ひらがなの表記のみ。こと、もの、ところ、わけ、はず、ため、よう、とき、うち、ほう、まま、つもり、ほか、たび、ぶん、くせ、ころ、さ)に無ければ、辞書に無くても語にする |
| 見出し語の引き当て(名詞) | 同上「ステップ4」 | 表記 → NFKCで正規化した表記 → 正規化表記(1形態素のときだけ)の順 |
| 語義のスコアと順位 | 「3. 語義の選択」 | 概念ごとに、`wnjpn.db` の英語の語義(`lang = 'eng'`)の `freq` を合計した値。頻度が無ければ0。スコアの大きい順、同じなら概念IDの文字列の小さい順 |
| 利用制限 | 「RateLimiter」 | 直近60秒間のスライディングウィンドウ。429にしたリクエストは回数に数えない。`Retry-After` は枠の中で最も古い記録が60秒の外に出るまでの秒数(切り上げ、最小1)。接続元のキーはIPv4はアドレス、IPv6は先頭64ビット。キーは最大10,000個(最も長く使われていないものから捨てる) |
| ミドルウェアの順番 | 「ミドルウェアと処理の順番」 | 下記「ミドルウェアと処理の順番」のとおり |
| イベントの受け付け | 「POST /api/v1/events」 | 成功は204(本文なし)。決まった項目以外は捨てる。形式が違えば400 `INVALID_REQUEST`。IPアドレスとUser-Agentは記録しない |
| 選んだ語の面 | 「選んだ語の面」 | 語を選ぶと面が開き、フォーカスを面に移す。Escと閉じるボタンで閉じ、フォーカスを元の語に戻す。変換し直しても同じ見出し語を選んだままにする |

S+7でこれらの仕様を直した場合は、こちらに取り込むかを確かめる(PRDのリスク11)。

## システム構成図

変換処理はすべてサーバー側の1か所にまとめ、Web画面も公開Web APIを使う(S+7と同じ)。
辞書データは実行時に作らず、ビルド時に日本語WordNetとSudachiから「変換用辞書」を作っておく。S+7との大きな違いは、**定義文をビルド時に形態素解析しておく**ことで、実行時は入力文を1回解析するだけで、2段目以降は解析済みの定義文を差し込むだけで作れる。

```mermaid
graph TB
    subgraph Client[クライアント]
        Browser[Web画面<br/>React + Vite]
        External[外部の利用者<br/>ボット・他サービス]
    end

    subgraph Server[サーバー: FastAPI]
        API[APIレイヤー<br/>ルーティング・入力検証・利用制限]
        Service[サービスレイヤー<br/>語の抽出・語義の選択・活用の合わせ・段の展開]
        Repo[データレイヤー<br/>変換用辞書の読み込み]
        Sudachi[SudachiPy + SudachiDict]
    end

    DictDB[(変換用辞書<br/>deflit-dict.sqlite)]

    subgraph Build[ビルド時: 辞書ビルダー]
        Builder[DictionaryBuilder]
        WNJ[(日本語WordNet<br/>wnjpn.db)]
    end

    Browser -->|POST /api/v1/transform| API
    External -->|POST /api/v1/transform| API
    API --> Service
    Service -->|入力文だけ解析| Sudachi
    Service --> Repo
    Repo --> DictDB
    WNJ --> Builder
    Sudachi -.定義文の解析.-> Builder
    Builder --> DictDB
```

## 技術スタック

S+7と同じ構成を使う(PRDの設計判断の記録 #10)。詳細な選定理由とバージョンは `docs/architecture.md` で定義する。

| 分類 | 技術 | 選定理由 |
|------|------|----------|
| API | Python + FastAPI | S+7の仕組み(ミドルウェア、エラー応答、OpenAPIの仕様書)をそのまま使える |
| 形態素解析 | SudachiPy + SudachiDict | 活用型・活用形・辞書形・正規化表記が取れ、活用の合わせに使える。S+7で実績がある |
| 辞書 | 日本語WordNet 1.1(`wnjpn.db`) | 日本語の見出し語を持つ名詞・動詞・形容詞の概念は、すべて日本語の定義文を持つ(計測済み) |
| 変換用辞書の保存形式 | SQLite | ビルド時に作り、コンテナイメージに同梱して読み取り専用で使う(S+7と同じ) |
| 画面 | TypeScript + React + Vite | S+7の画面の部品と色の変数を流用する |
| ホスティング | Cloud Run(S+7とは別のサービス。`docs/architecture.md`「インフラとデプロイ」) | 使われていないときの費用がほぼかからない |

## データモデル定義

データは2種類に分かれる(S+7と同じ)。

1. **変換用辞書**: ビルド時に作る読み取り専用のデータ。サーバーが起動時にメモリへ読み込む
2. **変換のリクエストとレスポンス**: 実行時に作られ、保存しない(入力文はサーバーに残さない)

### 用語の対応

| PRDの言葉 | この設計での名前 |
|-----------|------------------|
| 段 | Stage(`depth` が深さ) |
| 置換対象の語 | Word(語)。名詞・動詞・形容詞の候補 |
| 定義文 | Definition。概念(Synset)ごとに、ビルド時に解析した Token の列として持つ |
| 定義文のまとまり | 同じ `origin` を持つ区切りの連なり(「変換リクエストとレスポンス」) |

### 変換用辞書のエンティティ

Pythonの型で示す(実装では `dataclass` を使う)。

#### エンティティ: Lemma(見出し語)

日本語WordNetの日本語の見出し語1つと品詞の組に当たる。同じ表記でも品詞が違えば別のLemmaにする(例: 名詞の「関与」と動詞の「関与」)。語義が複数あっても、表記と品詞が同じなら1つにまとめる。

```python
WordPos = Literal['n', 'v', 'a']   # 名詞・動詞・形容詞(日本語WordNetの品詞記号)

@dataclass(frozen=True)
class Lemma:
    id: int             # 見出し語の番号(0始まり)。(pos, surface)のコードポイント順に振る
    surface: str        # 表記(例: "図書館"、"消える"、"美しい"、"立派")
    pos: WordPos
```

**制約**:
- `(surface, pos)` は一意
- 動詞の見出し語は辞書形(終止形)で持つ(日本語WordNetがそうなっている)。「関与」のように「する」を付けない形の動詞の見出し語は、サ変動詞の照合に使う(「1. 語の抽出」ステップ3)
- 形容詞の見出し語は、形容詞(「美しい」)、形状詞の語幹(「立派」)、名詞、句が混ざる(`docs/ideas/initial-requirements.md`)。照合に使えるのは形容詞と形状詞の形のものだけだが、選別はせずにすべて持つ(照合しなければ使われないだけ)
- 置換先から除外する語のリストに載っている見出し語も、Lemmaには含める。リストは定義文の側で使う(下記Sense)

#### エンティティ: Synset(概念)

```python
@dataclass(frozen=True)
class Synset:
    id: str                         # 日本語WordNetの概念ID(例: "02121620-n")。末尾は n・v・a(形容詞の衛星 s は wnjpn.db に無いことを確認済み)
    pos: WordPos
    definition: str                 # 表示用の定義文(先頭の文。末尾の「。」と括弧書きを除いたもの)
    body: tuple[Token, ...]         # definitionを解析したもののうち、末尾の活用する語(ending)を除いた部分
    ending: Ending | None           # 末尾の語。活用の合わせに使う(「4. 活用の合わせ」)
    representative_lemma: str       # その概念の日本語の見出し語のうち、Lemma.idが最小の語の表記(系譜・語義の一覧の表示用)。番号はコードポイント順のため、かな書き(「ネコ」)が漢字(「猫」)より先になることがある。決定性を優先して、この選び方にする
```

**制約**:
- 日本語の見出し語を持つ名詞・動詞・形容詞の概念だけを持つ(S+7と違い、上位語の関係は使わない)
- `definition` は、`wnjpn.db` の `synset_def` の日本語(`lang = 'jpn'`)のうち、`sid = 0` の文(PRDのF2「先頭の文だけを使う」。日本語の定義文を持つ名詞・動詞・形容詞の概念は、すべて `sid = 0` の文を持つことを確認済み)。同じ `sid` に複数の版があれば最も短い版(同じ長さなら文字コード順で先)を使う(S+7のWordNetReaderと同じ)
- `definition` の末尾の「。」と、末尾の括弧書き(`（…）`・`(…)`)は除く(例: 「振り返る（一定期間、一連の出来事）」→「振り返る」)。括弧書きを残すと、末尾が活用する語にならず、活用を合わせられないため
- `body` と `ending` をこの順につなげると、`definition` を解析した結果に戻る
- `definition` が空になった概念(括弧書きだけの定義文など)は、`body` を空の列、`ending` をNULLにし、その概念の語義は `auto_selectable` を偽にする(「5. 定義文の事前解析」)

#### 値の型: Token(解析済みの語の1単位)

定義文の解析結果と、実行時の段の中身の両方で使う。1つのTokenは、置換対象の語(Word)か、それ以外の文字列(テキスト)のどちらか。

```python
@dataclass(frozen=True)
class Token:
    surface: str                    # 文章中の表記(活用した形)
    word: WordInfo | None           # 置換対象の語の候補ならその情報。テキストならNone
    morph: MorphInfo                # 後ろの語の活用を決めるための品詞の情報(「4. 活用の合わせ」で前後の語を見るため)

@dataclass(frozen=True)
class WordInfo:
    pos: WordPos                    # 名詞・動詞・形容詞のどれとして扱うか
    lemma_id: int | None            # 引き当てた見出し語。辞書に無ければNone
    form: Form | None               # 動詞・形容詞の活用形(「4. 活用の合わせ」)。名詞はNone
    conj: ConjClass | None          # 動詞・形容詞の活用の種類。名詞はNone
    base: str | None                # 活用の基になる辞書形(例: "消える")。名詞はNone
    copula: Token | None            # 形状詞のときだけ、後ろの「だ」「な」「に」などの助動詞(1つの語として扱う)。定義文の末尾に補った「だ」も、末尾が形状詞ならここに持つ

ConjClass = Literal[
    'godan', 'ichidan', 'sahen', 'kahen',   # 動詞(五段・一段(上一段・下一段)・サ変・カ変)
    'adjective',                             # 形容詞
    'adjectival_noun',                       # 形状詞 + 「だ」(copulaの活用で形を決める)
]

@dataclass(frozen=True)
class MorphInfo:
    pos1: str                       # Sudachiの品詞の大分類(例: "助動詞"、"助詞"、"名詞")
    dictionary_form: str            # Sudachiの辞書形(例: "た"、"れる")。濁った「だ」(「読んだ」)の辞書形は「だ」で、判定詞の「だ」と同じになる。両者は conj_type(「助動詞-タ」と「助動詞-ダ」)で区別する(2026-12-14に本物のSudachiで確認)
    conj_type: str                  # Sudachiの活用型(例: "助動詞-タ"、"下一段-サ行")。活用しない語は "*"
```

- 付け替えた語(「4. 活用の合わせ」ステップ4)と補った「だ」のTokenの `morph` は、その語をSudachiで解析したときと同じ値にする(例: 付け替えた「だ」は `pos1 = "助動詞"`、`dictionary_form = "だ"`、`conj_type = "助動詞-タ"`)

- テキストのTokenは形態素1つに当たる(後ろの語を見るため、まとめない)。レスポンスでは、同じ由来のテキストのTokenをつなげて1つの区切りにする(「6. 段の展開」)

#### 値の型: Ending(定義文の末尾の語)

```python
EndingClass = Literal[
    'godan', 'ichidan', 'sahen', 'kahen',   # 動詞(または同じ活用をする助動詞「れる」「せる」など)
    'adjective',                             # 形容詞、助動詞「ない」(形容詞型)
    'past',                                  # 助動詞「た」
    'copula',                                # 助動詞「だ」
    'nominal',                               # 名詞・形状詞で終わる(「だ」を補って活用させる)
    'other',                                 # 助詞などで終わる(活用を合わせられない)
]

@dataclass(frozen=True)
class Ending:
    token: Token                    # 末尾の語(辞書形の表記で持つ)
    ending_class: EndingClass
    godan_row: str | None           # 五段の行(例: "カ"、"ガ"、"ワア")。godanのときだけ
```

#### エンティティ: Sense(語義)

```python
@dataclass(frozen=True)
class Sense:
    lemma_id: int
    synset_id: str
    score: int              # その概念の英語の語義(lang = 'eng')の freq の合計。頻度が無い概念は0(S+7と同じ計算)
    rank: int               # 同じLemmaの語義の中での順位(0が最もよく使われる語義)
    auto_selectable: bool   # 自動で選んでよい語義か(定義文に置換先から除外する語を含まない)
```

**制約**:
- `rank` はスコアの大きい順、同じなら概念IDの小さい順(S+7と同じ)。`auto_selectable` は順位に影響しない
- `auto_selectable` は、`Synset.definition` に、置換先から除外する語のリストのいずれかの語が文字列として含まれていれば偽(PRDのF2)。部分一致で判定するため、関係の無い語義が外れることがあるが、安全側に倒す

#### エンティティ: DictionaryMeta(辞書のメタ情報)

S+7の `DictionaryMeta` から読みの項目(`gojuon_lemma_count`)を除き、品詞ごとの見出し語の数と、`body`・`ending` の形式の版を加えたもの。

```python
@dataclass(frozen=True)
class DictionaryMeta:
    dictionary_version: str     # 変換用辞書のバージョン(例: "2026.12.0")
    wordnet_version: str        # "wnjpn-1.1"
    sudachidict_version: str    # 例: "core-20261015"
    built_at: str               # 辞書のバージョンを決めた日(ISO 8601。例: "2026-12-20")。ビルドの決定性のため実行時刻は使わない(S+7と同じ)
    format_version: int         # body・endingのJSONの形式の版(最初は1)
    lemma_count: int            # 見出し語の数
    lemma_count_by_pos: Mapping[WordPos, int]
    synset_count: int
```

### ER図

```mermaid
erDiagram
    LEMMA ||--|{ SENSE : has
    SYNSET ||--|{ SENSE : has

    LEMMA {
        int id PK
        string surface
        string pos
    }
    SYNSET {
        string id PK
        string pos
        string definition
        string body "Tokenの列(JSON)"
        string ending "Ending(JSON、NULL可)"
        string representative_lemma
    }
    SENSE {
        int lemma_id PK,FK
        string synset_id PK,FK
        int score
        int rank
        bool auto_selectable
    }
```

- 定義文の中の語(`body` の各Tokenの `lemma_id`)は、`LEMMA` を参照する。JSONの中の参照のため、外部キーではなく、ビルド時の整合性の検査で確かめる(「DictionaryRepository」)

#### `body`・`ending` のJSONの形式

ビルダーとサーバーの取り決め。キーは短い名前にして辞書を小さくする。項目の値がNoneのキーは書かない。

```json
// body: Tokenの配列
[
  {"s": "急速", "m": ["名詞", "急速", "*"], "w": {"p": "n", "l": 1234}},
  {"s": "に", "m": ["助詞", "に", "*"]},
  {"s": "減少し", "m": ["動詞", "する", "サ行変格"],
   "w": {"p": "v", "l": 5678, "f": "continuative", "c": "sahen", "b": "減少する"}}
]
// ending: Ending(NULL可)
{"t": {"s": "消える", "m": ["動詞", "消える", "下一段-ア行"],
       "w": {"p": "v", "l": 4321, "c": "ichidan", "b": "消える"}},
 "e": "ichidan"}
```

| キー | 意味 |
|------|------|
| `s` | `Token.surface` |
| `m` | `MorphInfo` の `[pos1, dictionary_form, conj_type]` |
| `w` | `WordInfo`(テキストのTokenには無い)。`p` = pos、`l` = lemma_id(辞書に無ければ無い)、`f` = form、`c` = conj、`b` = base、`k` = copula(Tokenと同じ形) |
| `t`・`e`・`g` | `Ending` の token・ending_class・godan_row |

- Form・ConjClass・EndingClassは、型の文字列の値をそのまま書く
- 形式を変えたら辞書のバージョンを上げる。サーバーは読み込み時に `meta` の `format_version`(この形式の版。最初は `1`)を確かめ、知らない版なら起動を止める
- `meta` の `lemma_count_by_pos` は、JSONの文字列(キーを並べ替え、空白を入れない `{"a":8533,"n":65788,"v":15437}` の形。数は本物の日本語WordNetの見出し語の数。2026-12-19に確認)で入れる

### 変換用辞書のテーブル定義

DDLは辞書ビルダーとサーバーで共有する(置き場所は `docs/repository-structure.md`)。

```sql
CREATE TABLE lemma (
  id       INTEGER PRIMARY KEY,
  surface  TEXT NOT NULL,
  pos      TEXT NOT NULL CHECK (pos IN ('n', 'v', 'a')),
  UNIQUE (surface, pos)
);
CREATE TABLE synset (
  id                    TEXT PRIMARY KEY,
  pos                   TEXT NOT NULL CHECK (pos IN ('n', 'v', 'a')),
  definition            TEXT NOT NULL,
  body                  TEXT NOT NULL,   -- Tokenの列のJSON
  ending                TEXT,            -- EndingのJSON。末尾の語が無い定義文(空になった場合)はNULL
  representative_lemma  TEXT NOT NULL
);
CREATE TABLE sense (
  lemma_id         INTEGER NOT NULL REFERENCES lemma(id),
  synset_id        TEXT NOT NULL REFERENCES synset(id),
  score            INTEGER NOT NULL,
  rank             INTEGER NOT NULL,
  auto_selectable  INTEGER NOT NULL CHECK (auto_selectable IN (0, 1)),
  PRIMARY KEY (lemma_id, synset_id)
);
-- キーと値の組。DictionaryMetaの各項目と、license_wordnet(日本語WordNetのライセンス全文)
CREATE TABLE meta (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
```

### 変換リクエストとレスポンス(APIの型)

画面側もこの型を使う。TypeScriptで示す(サーバー側はPydanticで同じ形を定義する)。

```typescript
interface TransformRequest {
  text: string;                         // 1〜2,000文字(Unicodeのコードポイント数で数える)
  depth?: number;                       // 1〜5の整数。省略時は3
  excludedLemmas?: LemmaKey[];          // [P1: F6] 置き換えない見出し語。最大200個
  senseOverrides?: SenseOverride[];     // [P1: F7] 見出し語ごとに使う概念。最大200個
}

interface LemmaKey {
  lemma: string;                        // 見出し語の表記(WordSegment.lemma)
  pos: WordPos;
}

interface SenseOverride extends LemmaKey {
  synsetId: string;
}

type WordPos = 'n' | 'v' | 'a';

interface TransformResponse {
  stages: Stage[];                      // 深さ0(原文)から、作れた最も深い段まで。長さは reachedDepth + 1
  meta: TransformMeta;
}

interface Stage {
  depth: number;                        // 0が原文
  text: string;                         // この段の文章(segmentsのtextを順につなげたもの)
  charCount: number;                    // textのコードポイント数
  segments: Segment[];                  // この段の文章を区切ったもの。順につなげるとtextになる
}

type Segment = TextSegment | WordSegment;

interface TextSegment {
  type: 'text';
  text: string;                         // 空文字にはならない
  origin?: number;                      // 前の段のどの語(wordIndex)の定義文から来たか。前の段から引き継いだ文字列なら無い
}

interface WordSegment {
  type: 'word';
  wordIndex: number;                    // この段の中の語の通し番号(0始まり)
  text: string;                         // この段での表記(活用した形)
  pos: WordPos;
  lemma?: string;                       // 引き当てた見出し語。not_in_dictionaryのときは無い
  status: WordStatus;                   // この語が、次の段でどうなったか
  synsetId?: string;                    // 次の段で使った語義の概念ID。statusがreplacedのときだけ
  representativeLemma?: string;         // synsetIdの概念の代表語(系譜の表示用。F5)。statusがreplacedのときだけ
  origin?: number;                      // 前の段のどの語の定義文から来たか(TextSegmentと同じ)
  carriedFrom?: number;                 // 前の段で置き換わらずに引き継がれた語なら、前の段でのwordIndex
}

type WordStatus =
  | 'replaced'          // 次の段で定義文に置き換えた
  | 'not_in_dictionary' // 辞書に無いので置き換えなかった
  | 'cannot_inflect'    // 定義文の末尾を、この語の活用形に合わせられないので置き換えなかった
  | 'no_usable_sense'   // 自動で選べる語義が無い(すべての語義の定義文が置換先から除外する語を含む)
  | 'excluded'          // [P1: F6] 利用者が置き換えない指定をした
  | 'unexpanded';       // 最も深い段の語。次の段を作っていない

interface TransformMeta {
  depth: number;                        // 指定された深さ
  reachedDepth: number;                 // 作れた最も深い段の深さ(打ち切りが無ければdepthと同じ)
  truncation: Truncation | null;        // 打ち切りの情報。無ければnull
  firstStage: StageCounts;              // 深さ0→1の置き換えの集計(KPIの品質指標に使う)
  ignoredExcludedLemmas: LemmaKey[];    // [P1: F6] 使わなかった指定(辞書に無い見出し語)
  ignoredSenseOverrides: SenseOverride[]; // [P1: F7] 使わなかった指定(その見出し語の語義でない)
  dictionaryVersion: string;
  attribution: string;                  // 辞書データの出典とライセンス表示
}

interface Truncation {
  depth: number;                        // 作らなかった最初の段の深さ(reachedDepth + 1)
  reason: 'stage_too_long';             // 1段の上限(100,000文字)を超えた
  maxStageChars: number;                // 100000
}

interface StageCounts {
  wordCount: number;                    // 深さ0のWordSegmentの数
  excludedCount: number;                // そのうちexcluded
  replacedCount: number;                // そのうちreplaced
  cannotInflectCount: number;           // そのうちcannot_inflect
  inflectableCount: number;             // そのうち動詞・形容詞で、excluded・not_in_dictionary・no_usable_sense以外のもの(活用の判定まで進んだ語。合わせ損ない率の分母)
}

// POST /api/v1/senses([P1: F7])
interface SenseListRequest {
  lemma: string;                        // 1〜100文字
  pos: WordPos;
}

interface SenseListResponse {
  lemma: string;
  pos: WordPos;
  senses: SenseItem[];                  // rankの順
}

interface SenseItem {
  synsetId: string;
  rank: number;
  definition: string;
  lemmas: string[];                     // その概念の日本語の見出し語(Lemma.idの順)
  autoSelectable: boolean;              // 自動では選ばれない語義ならfalse(PRDのF7)
}

// GET /api/v1/meta
interface MetaResponse {
  dictionaryVersion: string;
  limits: {
    maxChars: number;                   // 2000
    depthMin: number;                   // 1
    depthMax: number;                   // 5
    depthDefault: number;               // 3
    maxStageChars: number;              // 100000
    maxExcludedLemmas: number;          // 200
    maxSenseOverrides: number;          // 200
    transformRequestsPerMinute: number; // 変換の枠
    senseRequestsPerMinute: number;     // 語義の一覧の枠
    auxiliaryRequestsPerMinute: number; // 画面の補助の枠
    generatedCharsPerMinute: number;    // 生成した文字数の枠
  };
  attribution: string;
}

// POST /api/v1/events(画面専用の解析用)
type AnalyticsEvent = PageViewEvent | TransformEvent | StageViewEvent | CopyEvent;

interface PageViewEvent { event: 'page_view'; pageViewId: string; }   // pageViewIdは16桁の16進数(S+7と同じ)

interface TransformEvent {
  event: 'transform';
  pageViewId: string;
  transformSeq: number;                 // 1〜10,000の整数。ページ表示の中の通し番号
  depth: number;                        // 1〜5
  charsBucket: 'le100' | 'le500' | 'le2000';
  success: boolean;
  reachedDepth?: number;                // 成功時のみ。0〜5
  wordCount?: number;                   // 成功時のみ。meta.firstStageの値
  excludedCount?: number;
  replacedCount?: number;
  cannotInflectCount?: number;
  inflectableCount?: number;            // 成功時のみ。合わせ損ない率の分母
  errorCode?: ErrorCode | 'NETWORK_ERROR'; // 失敗時のみ
}

interface StageViewEvent { event: 'stage_view'; pageViewId: string; transformSeq: number; depth: number; }  // depthは1〜5

interface CopyEvent { event: 'copy'; pageViewId: string; transformSeq: number; depth: number; }  // depthは1〜5(表示中の段)

// 件数の項目は0〜100,000の整数。範囲外・形式違いは400 INVALID_REQUEST。決まった項目以外は捨てる。成功は204(S+7と同じ)

type ErrorCode =
  | 'TEXT_EMPTY' | 'TEXT_TOO_LONG' | 'INVALID_DEPTH' | 'INVALID_REQUEST'
  | 'PAYLOAD_TOO_LARGE' | 'RATE_LIMITED' | 'LEMMA_NOT_FOUND' | 'SERVICE_STARTING' | 'INTERNAL_ERROR';
```

**設計上のポイント**:
- **位置ではなく区切りで返す**(S+7と同じ): 文字の位置の数値は返さない。PythonとJavaScriptで文字の数え方がずれるため
- **段ごとの対応は `origin` と `carriedFrom` で表す**: 深さkの区切りの `origin` は、深さk−1の `wordIndex`。同じ `origin` を持つ連続した区切りが「定義文のまとまり」(PRDのF4)になる。画面はこれだけで、表示中の段のまとまりと前の段の語を結び付けられる
- **系譜(F5)は画面で組み立てる**: 深さkの区切りから `origin`(定義文から来た)か `carriedFrom`(引き継がれた)を辿ると、深さk−1の語に行き着く。これを深さ0まで繰り返す。APIの追加は要らない
- **対応の不変条件**: 深さ1以上の語の区切りは、`origin` と `carriedFrom` のどちらか一方だけを必ず持つ。テキストの区切りは `origin` を持つか、何も持たない(前の段から引き継いだ文字列)。深さ0の区切りはどちらも持たない
- **`status` は「次の段でどうなったか」**: 深さ0の語の `status` が、深さ1を作るときの扱い。前の段のパネルでのハイライトにそのまま使う。最も深い段の語は `unexpanded`
- **除外と語義の指定は見出し語単位**(PRDの設計判断の記録 #8): S+7の `nounIndex` ではなく、表記と品詞の組で指す。そのため、文章を少し編集しても指定が意味を保つ。画面は、本文を編集したときと `dictionaryVersion` が変わったときに指定を消す(PRDの「同じ入力文の間のみ」)

## コンポーネント設計

### APIレイヤー

S+7のAPIレイヤーの構成(ルーター、ミドルウェアと処理の順番、ErrorHandler、HealthRouter)を引き継ぐ。

#### TransformRouter

**責務**: `POST /api/v1/transform` を受け付け、入力を検証してTransformServiceに渡す。結果をレスポンスの型に変換して返す

```python
@router.post("/api/v1/transform", response_model=TransformResponse)
def transform(req: TransformRequest) -> TransformResponse: ...
```

**依存関係**: TransformService、RateLimiter(生成した文字数の枠)

- 変換の同時実行は1プロセスあたり2つまで(`TransformService` のセマフォ)。空きを10秒待っても空かなければ429で返す(「エラーの分類」)

#### SenseRouter([P1: F7])

**責務**: 見出し語と品詞から語義の一覧を返す。見出し語はURLのクエリではなく**リクエストの本文**で受け取る(S+7の `GET ?lemma=...` から変える)。見出し語は入力文から取り出した語で、URLはホスティング先のアクセスログに残るため(PRDの「セキュリティとプライバシー」)。本文で送れば、見出し語に `/` や `?` が含まれても壊れない点も同じく満たせる

```python
@router.post("/api/v1/senses", response_model=SenseListResponse)
def list_senses(req: SenseListRequest) -> SenseListResponse: ...
```

- 結果を変えない読み出しだが、本文を使うため `POST` にする。画面は同じ見出し語の一覧を覚えて取り直さない(`useSenses`。S+7と同じ)ため、HTTPのキャッシュが効かないことは問題にならない

**依存関係**: SenseService

#### MetaRouter

**責務**: 辞書のバージョン、入力の上限、利用制限の値、出典とライセンス表示を返す。画面の準備中の確認と「このアプリについて」もこれを使う(S+7と同じ)

```python
@router.get("/api/v1/meta", response_model=MetaResponse)
def get_meta() -> MetaResponse: ...
```

**依存関係**: MetaService

#### EventsRouter

**責務**: 匿名のアクセス解析のイベント(`POST /api/v1/events`)を検証し、構造化ログに1行出して204を返す。辞書を使わない(S+7と同じ)。このアプリでは `stage_view` を加える

#### HealthRouter

**責務**: 起動確認の経路。どちらもAPI仕様書には載せず、`/api/` の外に置く(利用制限・StartupGate・リクエストログの対象にしない)。S+7と同じ

- `GET /healthz`: HTTPが応答できれば200(`{"status": "ok"}`)。辞書の読み込み中も200
- `GET /readyz`: 変換用辞書の読み込みが終わっていれば200(`{"status": "ready"}`)、終わる前は503(`{"status": "starting"}`)。Cloud Runの起動確認(startup probe)に使う。起動確認が通るまでの間にCPUが十分に割り当てられるため、辞書の読み込みをその間に済ませる(`docs/architecture.md`「コールドスタート対策」)

#### ErrorHandler

**責務**: すべてのエラーを「エラーレスポンスの形式」にそろえる。FastAPI標準の入力検証エラー(422)も400に変換する(S+7と同じ)

- FastAPIは、本文をJSONとして読めない(文字コードが不正など)ときに400の `HTTPException` を投げる。これも `INVALID_REQUEST` にそろえる。存在しないパスの404・405はFastAPIの既定(`{"detail": ...}`)のまま返す(エラーコードの一覧に無いため)
- `WordSegment` の `lemma`・`synsetId`・`representativeLemma`・`origin`・`carriedFrom`、`TextSegment` の `origin` は、値があるときだけ入れる(応答は `response_model_exclude_unset=True` か、同じ結果になるJSONの生成。`docs/architecture.md`「予算の内訳」)

#### ミドルウェアと処理の順番

リクエストは、次の順に処理する(外側から内側へ。S+7と同じ順番)。どの段階で返した応答にも、1のCORSヘッダーと2のセキュリティヘッダーが付く。`/api/v1/*` では、どの段階で返しても4のリクエストログが出る。ただし、プリフライト(`OPTIONS`)は1のCORSが応答するため、2のヘッダーは付かず、リクエストログも出ない(本文を持たない応答で、利用制限でも数えない)。

1. **CORS**: すべての応答にCORSヘッダーを付け、プリフライト(`OPTIONS`)に応答する(「API設計」の共通事項)
2. **SecurityHeaders**: CSPなどのヘッダーと、パスごとの `Cache-Control` を付ける(`docs/architecture.md`「HTTPヘッダー」)
3. **GZip**: 1KB以上の応答を圧縮する
4. **RequestLogging**: `/api/v1/*` の呼び出しごとに `kind = request` のログを1行出す(「ログの形式」)。内側で決まった `errorCode` を受け取って含める
5. **BodySizeLimit**: 本文が1MBを超えたら413(`PAYLOAD_TOO_LARGE`)。`Content-Length` があれば本文を読む前に判定し、無い場合(chunked)は読みながら数えて1MBを超えた時点で打ち切る
6. **StartupGate**: 辞書の読み込み中は、`/api/v1/events` を除く `/api/v1/*` に503(`SERVICE_STARTING`、`Retry-After: 1`)を返す
7. **RateLimiter(回数)**: 回数の枠を超えたら429(`RATE_LIMITED`)
8. **InternalError**: 想定外の例外を500(`INTERNAL_ERROR`)にする
9. **入力検証**(Pydantic): 400
10. **RateLimiter(生成した文字数)**: `POST /api/v1/transform` だけ。枠の中の合計が上限以上なら429。入力検証の後に行うため、ミドルウェアではなくルーターの依存関数で判定する
11. **ルーターとサービス**。変換が成功したら、その回の生成した文字数を10の枠に記録する

- **S+7との違い**: S+7の10は「入力の `text` の文字数」で判定する。このアプリでは、入力が小さくても出力が数百倍になるため、**生成した文字数**で数える。生成した文字数は変換の前には分からないため、判定は「これまでの合計」で行い、記録は変換の後に行う(下記RateLimiter)

実装の注意(`server/src/deflit/app.py`。S+7と同じ):
- ミドルウェアはStarletteの `BaseHTTPMiddleware` ではなく、素のASGIミドルウェアで書く。段階の間の受け渡しは `scope["state"]`(`request.state` と同じ辞書)で行う(`error_code`、変換の `transform_log`、接続元の `rate_limit_key`)
- 8の `InternalErrorMiddleware` を7と9の間に置くのは、Starletteの `ServerErrorMiddleware` が最も外側にあり、そこで作った500にはCORSヘッダーもリクエストログも付かないため
- RequestLoggingは、応答の最後の本文を送る直前に1行出す(送った後だと、利用者が応答を受け取った後にログが出て、順番がずれる)
- 画面の静的ファイルは、ルーターに当たらなかったパスだけを受け持つ(`/` にマウントする)。`/api/` で始まるパスは静的配信に回さない

#### RateLimiter

**責務**: 接続元ごとに「1分あたりの回数」と「1分あたりの生成した文字数」を数え、超えたら429を返す。回数は3つの枠に分けて数える。画面を普通に使うだけで変換の上限に近づかないようにするため(PRDの「セキュリティとプライバシー」)。枠は次のとおり(値は `docs/architecture.md`「利用制限」で決めた。実装時に測り直す)。

| 枠 | 対象 | 上限 |
|----|------|------|
| 変換 | `/api/v1/transform` | 30回/分 |
| 語義の一覧 | `/api/v1/senses` | 60回/分(語義を見比べるだけで変換の枠を使い切らないように分ける。PRDの「セキュリティとプライバシー」) |
| 画面の補助 | `/api/v1/meta`、`/api/v1/events` | 120回/分 |
| 生成した文字数 | `/api/v1/transform` で作った段(深さ1以上)の文字数の合計。打ち切った段を作りかけた分(捨てた分)も含む | 1,000,000文字/分 |

- **生成した文字数**: 変換が成功した後に、その回の合計(返した段の `charCount` の合計 + 打ち切った段で捨てるまでに作った文字数)を記録する。捨てた分も数えるのは、処理の負荷を表すため。打ち切った段の分は、超えた時点までに作った文字数(100,001文字以上)。次の変換の受付時に、枠の中の合計が上限以上なら429にする(1回の変換で上限を超えることは許す。1回の最大は、理論上は約500,000文字(深さ1〜4が各100,000文字で、深さ5を作りかけた場合)で、上限より小さい。標準の文章では最大で約20万文字。`docs/architecture.md`「利用制限」)
- 生成した文字数で429にしたときの `Retry-After` は、枠の中の合計が上限を下回るまで古い記録が出ていく秒数(切り上げ、最小1)。429にした変換は処理しないため、生成した文字数には何も加えない。回数の枠では1回として数える(下記「判定の規則」)

**判定の規則**(生成した文字数のほかはS+7と同じ):
- 直近60秒間のスライディングウィンドウで数える(接続元ごとに、受け付けた時刻と、変換なら生成した文字数の列を持つ)
- **回数**: 枠の中の受け付けた回数が上限に達していたら429。429にしたリクエストは数えない
- 生成した文字数で429にしたリクエストも、回数の枠ではすでに1回として数えている(7で受け付けた後のため。S+7の文字数の枠と同じ)
- **`Retry-After`**: 回数の場合は、枠の中で最も古い記録が60秒の外に出るまでの秒数(切り上げ、最小1)
- **接続元のキー**: IPv4はアドレスそのもの、IPv6は先頭64ビット(/64)。接続元の取り方は `docs/architecture.md`「利用制限」(`DEFLIT_TRUSTED_PROXY_HOPS`)
- **メモリの上限**: キーは最大10,000個。超えたら最も長く使われていないキーを捨てる。60秒より古い記録は、そのキーにアクセスしたときと、1分ごとの掃除で捨てる
- 接続元IPアドレスは直近1分間の分だけメモリに持ち、古いものは捨てる。ログには出さない

**依存関係**: 各コンテナのメモリ(外部ストアは使わない。最大台数3台と組み合わせる。`docs/architecture.md`「利用制限」)

### サービスレイヤー

#### TransformService

**責務**: 変換全体の流れをまとめる。入力文から深さ0の段を作り(WordExtractor)、指定の深さまで段を展開し(StageExpander)、レスポンスの区切りを組み立てる(「6. 段の展開」「7. レスポンスの組み立て」)

```python
class TransformService:
    def __init__(self, extractor: WordExtractor, expander: StageExpander,
                 repository: DictionaryRepository,   # 区切りの見出し語の表記と、辞書のバージョン(2026-12-20に変更)
                 max_concurrency: int = 2, wait_seconds: float = 10.0) -> None: ...
    def transform(self, text: str, depth: int,
                  excluded: frozenset[int] = frozenset(),       # 除外する lemma_id
                  sense_overrides: Mapping[int, str] | None = None  # lemma_id → 概念ID
                  ) -> TransformResult: ...
    def view(self, result: TransformResult) -> TransformView: ...  # 区切りの列と firstStage(「7.」。response_builder で組み立てる)
    # TransformView・StageView・TextSegment・WordSegment・StageCounts は services/response_builder.py と
    # transform_service.py の dataclass(上の「APIの型」と同じ項目を snake_case で持つ)。APIの型(Pydantic)はこれから作る
    # 同時実行のセマフォの範囲は transform だけ。view は区切りを並べ直すだけで軽いため、セマフォの外で呼んでよい
    @property
    def dictionary_version(self) -> str: ...
```

- 見出し語の指定(表記と品詞)から `lemma_id` への変換と、使えない指定の振り分けはルーターの手前のサービス(`RequestResolver.resolve_excluded`・`resolve_overrides`。`services/request_resolver.py`)で行う(「8. 除外と語義の指定の検証」)。`RequestResolver`・`SenseService` は `TransformService` と同じ変換用辞書を使うため、`composition.build_app_services` が1回だけ読み込んですべてを作る(2026-12-21)

#### WordExtractor

**責務**: 文章を形態素解析し、置換対象の語の候補(名詞・動詞・形容詞)を見つけて見出し語を引き当て、Tokenの列にする(F1)。**辞書ビルダーが定義文を解析するときにも同じものを使う**(入力文と定義文で語の見つけ方をそろえるため)

```python
class WordExtractor:
    def extract(self, text: str) -> tuple[Token, ...]: ...
```

**依存関係**: Tokenizer(Sudachi)、LemmaIndex(表記と品詞から見出し語を引く)

#### SenseSelector

**責務**: 見出し語の語義の中から使う1つを選ぶ。上書き指定(F7)がその見出し語の語義であれば優先する。上書きが無ければ、`auto_selectable` な語義のうち `rank` が最小のもの。1つも無ければNone(`no_usable_sense`)

```python
class SenseSelector:
    def select(self, lemma_id: int, override: str | None = None) -> str | None: ...  # 概念ID
```

#### Inflector

**責務**: 定義文の末尾の語(Ending)を、置き換える語の活用形(Form)に合わせて活用させる。後ろの助動詞・助詞の付け替え(「た」と「だ」など)も返す(「4. 活用の合わせ」)

```python
@dataclass(frozen=True)
class Inflection:
    tokens: tuple[Token, ...]       # 活用させた末尾の語(「だ」「ように」「て」を足した場合は複数)
    next_token: Token | None        # 付け替えた後ろの語。付け替えが無ければNone
    drop_next: bool = False         # 後ろの語を除く(「ば」「て」。2026-12-20に追加)

class Inflector:
    def inflect(self, ending: Ending | None, target: WordInfo,
                next_token: Token | None,
                previous: Token | None = None    # 定義文の body の最後の Token(「だ」の連体形を名詞の後ろで「の」にする。2026-12-20に追加)
                ) -> Inflection | None: ...  # 合わせられなければNone
```

#### StageExpander

**責務**: ある段のTokenの列から、次の段のTokenの列を作る(「6. 段の展開」)。語ごとに、語義を選び、定義文を取り出し、末尾を活用させて差し込む。各語の `status` を決める

```python
class StageExpander:
    def expand(self, stage: StageTokens, excluded: frozenset[int],
               sense_overrides: Mapping[int, str]) -> ExpansionResult: ...
```

**依存関係**: DictionaryRepository、SenseSelector、Inflector

#### SenseService([P1: F7])

**責務**: 見出し語の表記と品詞から語義の一覧(順位、定義文、その概念の日本語の見出し語、自動で選べるか)を作る。見出し語が無ければ `LemmaNotFoundError`(APIレイヤーが404 `LEMMA_NOT_FOUND` にする)。S+7のSenseServiceに、品詞と `autoSelectable` を加えたもの

#### MetaService

**責務**: 辞書のメタ情報、入力の上限、利用制限の値、出典とライセンス表示をまとめる(S+7と同じ)

#### 形式名詞の除外リスト(`formal_nouns.py`)

**責務**: 形式名詞の除外リスト(「1. 語の抽出」ステップ2)の**唯一の正**。この設計書と `docs/glossary.md` の一覧は写しで、食い違ったらこのファイルが正しい(S+7と同じ)

### データレイヤー

#### DictionaryRepository

**責務**:
- 起動時に変換用辞書(SQLite)を一度だけ読み込み、メモリ上の辞書(dict)に展開する(S+7と同じ)。`synset.body`・`ending` は、概念を初めて引いたときにTokenの列に直して覚える(読み込み時にすべて直すと約13秒かかるため。`docs/architecture.md`「コールドスタート対策」の計測。2026-12-20に決定)
- 実行時の検索はすべてメモリ上で行う(1回あたりO(1)。S+7と同じ)。ファイルが無ければ `FileNotFoundError`
- **整合性の検査の分担**: 中身の検査(語義の参照先があること、すべての見出し語と概念に語義があること、語義の `rank` が見出し語ごとに0から重ならずに続くこと、`body`・`ending` の中の `lemma_id` が存在すること、JSONが形式どおりであること(値がNoneのキーを `null` で書いたもの、godan以外の `g` も不正)、`meta` の件数がテーブルと合い、ライセンス文があること)は、辞書ビルダーが書き出した後に行い、不備があればビルドを失敗させる。起動時は、`format_version`、メタ情報の項目、テーブルの件数が `meta` の値と合うことだけを確かめ、不備があれば `DictionaryIntegrityError` で起動を止める(起動を短くするため)

```python
class DictionaryRepository:
    @classmethod
    def load(cls, path: Path) -> "DictionaryRepository": ...   # 起動時に1回だけ呼ぶ
    def find_lemma(self, surface: str, pos: WordPos) -> Lemma | None: ...
    def lemma(self, lemma_id: int) -> Lemma: ...
    def senses_of(self, lemma_id: int) -> tuple[Sense, ...]: ...        # rankの順
    def synset(self, synset_id: str) -> Synset: ...                    # 無い・形式に合わなければ DictionaryIntegrityError
    def lemmas_of_synset(self, synset_id: str) -> tuple[Lemma, ...]: ...  # Lemma.idの順
    def wordnet_license(self) -> str: ...
    def meta(self) -> DictionaryMeta: ...
```

### 辞書ビルダー(ビルド時のみ)

#### DictionaryBuilder

**責務**: 日本語WordNetとSudachiから変換用辞書を作る。実行時のサーバーには含めない(S+7と同じ)

```python
@dataclass(frozen=True)
class BuildReport:
    meta: DictionaryMeta
    excluded_list_size: int                 # 置換先から除外する語のリストの語数
    non_auto_selectable_sense_count: int    # 自動で選ばない語義の数
    no_usable_sense_lemma_count: int        # 自動で選べる語義が1つも無い見出し語の数
    no_usable_sense_lemma_ratio: float      # その割合。1%を超えたらビルドを失敗させる(PRDの公開の前提条件)
    empty_definition_count: int             # 括弧書きを除いて空になった定義文の数
    ending_class_counts: dict[WordPos, dict[EndingClass, int]]  # 品詞ごとの定義文の末尾の種類の数
    parenthetical_removed_count: int        # 末尾の括弧書きを除いた定義文の数

class DictionaryBuilder:
    def build(self, wordnet_db: Path, excluded_lemmas: Path, output: Path) -> BuildReport: ...
```

内部で以下を順に行う。

| 処理 | 内容 |
|------|------|
| WordNetReader | `wnjpn.db` から日本語の名詞・動詞・形容詞の見出し語、概念、`sid = 0` の日本語の定義文、英語の語義頻度を読む。同じ `sid` に複数の版があるときは、最も短い版(同じ長さなら文字コード順で先)を使う。S+7のWordNetReaderを品詞を広げて流用する(S+7は全ての `sid` をつなぐが、このアプリは `sid = 0` だけを使い、上位語の関係は読まない) |
| LemmaIndexer | 見出し語に `id` を `(pos, surface)` のコードポイント順で振る |
| SenseRanker | 語義ごとのスコア(英語の語義の `freq` の合計)を計算し、スコアの大きい順、同じなら概念IDの文字列の小さい順に順位を付ける(S+7と同じ) |
| ExcludedLemmaFilter | 置換先から除外する語のリスト(`data/excluded-lemmas.txt`)を読み、語義ごとに `auto_selectable` を決める。リストのファイルが無い、または1語も無い場合はビルドを失敗させる(PRDのF2) |
| DefinitionAnalyzer | 定義文の末尾の「。」と括弧書きを除き、WordExtractorで解析して `body` と `ending` に分ける(「5. 定義文の事前解析」) |

- コマンド(`python -m deflitbuilder build`)は、`BuildReport` を `data/reports/build-report.json` に書く(S+7と同じ)。キーは snake_case で並べ替え、毎回変わる値は入れない
- 置換率と合わせ損ない率は辞書ビルダーでは計らない(変換処理が必要なため)。下の「品質の報告」で計る(S+7と同じ)

#### 品質の報告(QualityReporter)

**責務**: 作った変換用辞書で、標準の文章3本(`data/standard-texts/`。S+7と同じ作品の冒頭から2,000文字以内。入力の上限に収めるため)を深さ3で変換し、`data/reports/quality-report.json` に書く(PRDの「辞書の品質の基準」)

```python
class QualityReporter:
    def report(self, dictionary: Path, texts_dir: Path) -> QualityReport: ...
```

- コマンド: `python -m deflitbuilder quality --dictionary data/build/deflit-dict.sqlite --texts data/standard-texts --output data/reports/quality-report.json --baseline data/reports/quality-baseline.json`(パスは省ける。S+7と同じ形)
- 標準の文章は、冒頭の `#` で始まる行(出典)と、その直後の空行を除いて読む(`read_standard_text`。スナップショットと性能のテストも同じ関数を使う。S+7と同じ)
- 報告は文章ごと(名前の順)に並べる。率は百分率で小数2桁。キーは `build-report.json` と同じく snake_case で並べ替える。毎回変わる値は入れない(S+7と同じ)
- 変換処理は、サーバーと同じ組み立て(`deflit.composition`)で作った `TransformService` で動かす。辞書ビルダーの中で `deflit.composition` を使ってよいのはこのモジュールだけ。定義文の解析(`DefinitionAnalyzer` など)は、辞書ビルダーと共有するモジュールだけを使う(`docs/repository-structure.md`「server/src/deflitbuilder/」の依存関係の表)
- 基準値は `data/reports/quality-baseline.json` に置き、手で更新する。更新してよい場合と手順は開発ガイドライン「品質の基準値の更新」(専用のプルリクエストでだけ更新する)

- 文章ごとに、深さ1の置換率(`replaced ÷ (wordCount − excludedCount)`)、活用の合わせ損ない率(`cannot_inflect ÷ inflectableCount`)、品詞ごとの内訳、深さごとの文字数
  - 報告の項目(2026-12-20に実装): `dictionary_version`・`depth`・`texts[]`。各文章は `name`・`chars`・`stage_chars`(深さ0〜作れた段)・`truncated_depth`・`first_stage`(`word_count`・`excluded_count`・`replaced_count`・`cannot_inflect_count`・`inflectable_count`・`replaced_rate`・`cannot_inflect_rate`)・`later_stages`(深さ1→2、2→3の同じ項目)・`by_pos`(`n`・`v`・`a` ごとの `word_count`・`replaced_count`・`cannot_inflect_count`・`replaced_rate`)
  - 基準値の形は `{"texts": {"<名前>": {"replaced_rate": 率, "cannot_inflect_rate": 率}}}`(深さ1の2つの率)。基準値に無い文章・項目は比べない
- 参考として、深さ1→2、2→3の置換率と合わせ損ない率も出す(基準値との比較はしない。PRDの「辞書の品質の基準」)
- 基準値(`data/reports/quality-baseline.json`)と比べ、置換率が5ポイント以上下がった値、合わせ損ない率が5ポイント以上上がった値を警告のログで出す(失敗にはしない)

### 画面(React)

S+7の部品を流用し、段の切り替えに関わる部品を足す。

| コンポーネント | 責務 | S+7との関係 |
|----------------|------|-------------|
| `TransformPage` | 変換画面全体。下のフックと部品をつなぎ、解析のイベントを送る | 流用して変更 |
| `useServerReadiness` | 準備中の確認(`checking`・`starting`)、`meta` の再試行、20秒の上限(「コールドスタート時の画面」)。再試行の仕組みはReactに依存しない `ReadinessPoller` に置き、状態が変わるたびに通知する | そのまま流用 |
| `useTransform` | 画面の状態(`TransformState`)、保持した変換操作とその破棄、503後の再試行、除外と語義の指定(見出し語単位)。`useServerReadiness` を内側で使い、準備の状態が変わった通知で、保持した操作を実行する | 流用して変更 |
| `useStageSelection` | 表示中の段の深さ。新しい結果が届いたら深さ1に戻す。`stage_view` の送信(変換ごと・深さごとに1回) | 新規 |
| `SiteHeader`・`Wordmark` | 全ページに共通の見出しの帯(「Littérature définitionnelle」の `Wordmark`、メニュー、アプリの一言の説明)。`Wordmark` は変換画面でだけ `h1` にする | 流用して文字を変更 |
| `Panel` | 色の面。PCでは左端に縦書きの見出し、スマートフォンでは横書きの見出しを上に置く | そのまま流用 |
| `SkipLink` | 結果へのスキップリンク | そのまま流用 |
| `StatusBanner` | 「準備中です」、時間切れ、エラーの表示 | そのまま流用 |
| `CopyButton` | 表示中の段の文章をクリップボードへコピー。コピーの解析イベントは `onCopy` を受けた `TransformPage` が送る | そのまま流用 |
| `TextInput` | 入力欄と文字数カウンター(上限2,000)。上限超過時のメッセージ | 流用して上限を変更 |
| `DepthInput` | 深さの入力(1〜5)。範囲外なら変換ボタンを押せなくする | S+7の `NInput` を流用して変更 |
| `TransformButton` | 変換の実行。処理中は押せなくする。準備中は「準備ができ次第変換します」 | そのまま流用 |
| `StageTabs` | 段の切り替え(深さ1〜作れた最も深い段)。各段の文字数と、打ち切りの表示 | 新規 |
| `StageCompareView` | 前の段と表示中の段を、それぞれ `Panel` に並べて表示 | S+7の `ResultView` を変更 |
| `ParagraphView` | 段落1つ。`memo` し、2,000文字を超える段落は分けて描画する | そのまま流用 |
| `DefinitionChunk` | 表示中の段の、定義文のまとまり1つ。ハイライトとツールチップ(元の語) | 新規 |
| `WordToken` | 前の段の語1つ。状態ごとの表示 | S+7の `NounToken` を変更 |
| `Legend` | 語の表示(下線と印)の凡例 | 流用して変更 |
| `WordDetail` | [P1] 選んだ語・まとまりの面。系譜(F5)、置き換えない指定(F6)、語義の選び直し(F7) | 流用して変更 |
| `LineagePanel` | [P1: F5] 系譜 | S+7の `RoutePanel` を置き換え |
| `SensePicker` | [P1: F7] 語義の選び直し(`WordSegment.lemma` と品詞で語義の一覧を取る) | 流用して変更 |
| `useSenses` | [P1: F7] 語義の一覧の取得。辞書の版と見出し語(表記と品詞)ごとに覚え、同じ語を選び直しても取り直さない。失敗は覚えない | 流用して品詞を加える |
| `AboutPage` | このアプリについて | 流用して内容を変更 |
| `ApiClient` | `/api/v1/*` の呼び出しとエラーの変換。すべてのリクエストに `X-Deflit-Client: web` を付ける。画面(`pages/`)は `api/` を直接取り込めないため、`hooks/apiClientContext.tsx` のContextから受け取る(テストで偽物に差し替える) | 流用してヘッダー名を変更 |

## アルゴリズム設計

### 1. 語の抽出(F1、WordExtractor)

**目的**: 文章から置換対象の語(名詞・動詞・形容詞)の候補を見つけ、見出し語を引き当てる

#### 規則を当てはめる順

形態素の列を先頭から順に見て、各位置で次の順に試し、最初に当たったものを使う(当たった形態素は次の位置で使わない)。

1. 名詞の最長一致(ステップ2)。ただし、まとめた名詞の最後の形態素が「名詞,普通名詞,サ変可能」で、直後が動詞「する」なら、名詞ではなくサ変動詞の候補にする(ステップ3)
2. 複合動詞の最長一致(ステップ3)
3. 形状詞 + 助動詞「だ」(ステップ4)
4. 単独の動詞・形容詞(ステップ3・4)
5. どれにも当たらなければテキスト

#### ステップ1: 形態素解析

- Sudachiの**モードA**(最も細かい単位)で区切る。細かく区切ってから最長一致でつなげるほうが、辞書にある複合語を拾いやすいため(S+7と同じ)
- 入力は2,000文字までなので、S+7の「長文の分割」は使わない(UTF-8で最大約8KBで、Sudachiの上限の約49KBに収まる)。定義文も短いため同じ

#### ステップ2: 名詞

S+7の「名詞抽出と最長一致」をそのまま使う。照合する見出し語は品詞が `n` のもの。

**形態素の分類**: 各形態素を、品詞(Sudachiの品詞体系)で次のとおり分ける。

| 品詞 | 候補区間に入るか | 1形態素で名詞になるか |
|------|------------------|----------------------|
| 名詞,普通名詞,*(一般、サ変可能、形状詞可能、副詞可能、助数詞可能) | 入る | なる(形式名詞を除く) |
| 名詞,固有名詞,* | 入る | ならない |
| 名詞,数詞 | 入る | ならない |
| 接頭辞 | 入る | ならない |
| 接尾辞,名詞的,* | 入る | ならない |
| 代名詞 | 入らない | ならない |
| 上記以外(助詞、動詞、形容詞、接尾辞の名詞的以外、記号、空白など) | 入らない | ならない |

**形式名詞**: 1形態素の普通名詞のうち、**表記(`surface`)が形式名詞の除外リストと完全に一致するもの**は名詞にしない。読みや正規化表記では照合しない。Sudachiの品詞では形式名詞を区別できないため、リストで持つ。

```
こと、もの、ところ、わけ、はず、ため、よう、とき、うち、ほう、まま、つもり、ほか、たび、ぶん、くせ、ころ、さ
```

- リストはひらがなの表記だけを持つ。漢字の表記(「事」「物」「所」「時」など)は、実質的な意味で使われることが多いため置換対象にする(例: 「物を運ぶ」の「物」)
- 正は `server/src/deflit/services/formal_nouns.py`。上の一覧と `docs/glossary.md` は写し。変えたら辞書のバージョンを上げる

**最長一致によるまとめ**: 「候補区間に入る」形態素が連続する範囲を**候補区間**とし、区間ごとに左から最長一致でまとめる。

```python
MAX_MERGE_MORPHEMES = 8

def merge_longest(run: list[Morpheme], index: LemmaIndex) -> list[Noun | Morpheme]:
    """候補区間を、辞書との最長一致で名詞にまとめる。名詞にならない形態素はそのまま返す(呼び出し側でテキストに戻す)。"""
    nouns, i = [], 0
    while i < len(run):
        matched = None
        # 先頭から最大8形態素までの連結を、長い方から試す
        for j in range(min(len(run), i + MAX_MERGE_MORPHEMES), i + 1, -1):
            part = run[i:j]
            lemma = lookup(part, index, pos='n')
            if lemma is not None and any(is_common_noun_or_suffix(m) for m in part):
                matched = Noun(morphemes=part, lemma=lemma)
                break
        if matched is None and is_single_noun(run[i]):   # 普通名詞で、形式名詞でない
            matched = Noun(morphemes=run[i:i + 1], lemma=lookup(run[i:i + 1], index, pos='n'))
        if matched is not None:
            nouns.append(matched)
            i += len(matched.morphemes)
        else:
            nouns.append(run[i])   # 名詞にならない形態素(固有名詞、数詞、接頭辞、接尾辞、形式名詞)
            i += 1
    return nouns
```

- **2形態素以上の連結**は、辞書にあり、かつ普通名詞か名詞的接尾辞の形態素を1つ以上含むときだけ1語にする。数詞・固有名詞・接頭辞を含んでいてもよい(例: 「三角形」= 三(数詞)+角形(接尾辞)、「アメリカ人」)
- **1形態素**は、普通名詞で形式名詞でなければ、辞書に無くても名詞として扱う(`not_in_dictionary` として表示するため)。単独の固有名詞・数詞・接頭辞・接尾辞(「館」「者」など)は名詞にしない
- 1回に試すのは、先頭から最大8形態素まで(`MAX_MERGE_MORPHEMES`)。区間をあらかじめ8個ずつに切ることはしないため、区間がどれだけ長くても、境界をまたぐ辞書語を取りこぼさない。1区間の計算量は「形態素数 × 8」に抑えられる
- 固有名詞を含む複合語が辞書にあれば置き換わる(例: 日本語WordNetに「東京湾」があれば1語として置き換える)。単独の固有名詞は置き換えない(PRDのF1)
- 最後の形態素がサ変可能の名詞で、直後が動詞「する」なら、名詞ではなくサ変動詞の候補にする(「規則を当てはめる順」。このアプリで追加)

**例**(S+7で実測したSudachiの区切り):

| 入力 | 区切り | 結果 |
|------|--------|------|
| 図書館司書 | 図書 / 館(接尾辞) / 司書 | 「図書館」が辞書にあれば「図書館」+「司書」 |
| 科学者 | 科学 / 者(接尾辞) | 「科学者」 |
| ネコ科 | ネコ / 科(接尾辞) | 「ネコ科」 |
| 三角形 | 三(数詞) / 角形(接尾辞) | 「三角形」 |
| 子供たち | 子供 / たち(接尾辞) | 「子供たち」が辞書に無ければ「子供」(「たち」はテキストとして残る) |

**見出し語の引き当て(`lookup`)**: 形態素の並びから見出し語を探す順番は次のとおり。最初に見つかったものを使う。

1. 表記をつなげたもの(`surface`)
2. 1をUnicodeのNFKCで正規化したもの(全角英数字など。例: 「ＤＮＡ」→「DNA」)。1と同じなら省く
3. Sudachiの正規化表記(`normalized_form`。例: 「子ども」→「子供」)をつなげたもの。1形態素の場合のみ

- 見つからなければ `lemma_id` をNoneにし、`not_in_dictionary` とする
- 引き当てた見出し語の `id` を `WordInfo.lemma_id` に持たせ、段の展開では表記から引き直さない(正規化表記で見つけた語も確実に置き換えるため)
- 引き当てた見出し語の表記は、レスポンスの `WordSegment.lemma` に入れる。F7の語義の一覧はこの値で引く(元の語「子ども」でも「子供」の語義が出る)

#### ステップ3: 動詞

| 形態素 | 扱い |
|--------|------|
| 動詞(非自立可能を除く) | 動詞の候補 |
| 動詞,非自立可能(「する」「ある」「なる」「いる」「くる」「みる」など) | テキスト(置換対象にしない) |
| 名詞,普通名詞,サ変可能 + 直後の動詞「する」(活用形は問わない) | サ変動詞の候補。2つを1つの語にする(例: 「関与 / し / た」→ 語「関与し」+ テキスト「た」) |

- **複合動詞の最長一致**: 連用形の動詞に動詞が続く並び(例: 「這い / 出す」)は、最大4形態素まで長い方から、前の形態素の表記 + 最後の形態素の辞書形を、品詞 `v` の見出し語と照合する(例: 「這い出す」)。見つかれば1つの語にする。見つからなければ、先頭の動詞だけを単独の動詞の候補にし、次の形態素から改めて規則を当てはめる(続く動詞が非自立可能(Sudachiでは「出す」「始める」なども非自立可能)ならテキストになる)。並びを伸ばす条件は、直前の形態素が連用形で、次の形態素が動詞であること(先頭の動詞は非自立可能でないもの)
- **見出し語の引き当て**: 次の順で、品詞 `v` の見出し語を探す。最初に見つかったものを使う
  1. 辞書形(`dictionary_form`)
  2. 正規化表記の辞書形(`normalized_form`。例: 「はいる」→「入る」、「おもう」→「思う」、「喰べる」→「食べる」)
- **サ変動詞の引き当て**: 名詞の表記(「関与」)と、それに「する」を付けた表記(「関与する」)の順に、品詞 `v` の見出し語を探す。見つからなければ、「関与し」を品詞 `v`・見出し語なしの語の候補として残し、`not_in_dictionary` にする(PRDのF1。名詞の定義文に「する」を付けると文が崩れるため、名詞としては置き換えない。状態の無い文字列にしないのは、置換率の分母に入れ、画面で理由を見分けられるようにするため)。このとき「関与」は名詞の候補にしない
- 見出し語が見つからない動詞も、語の候補として残し `not_in_dictionary` にする(画面で見分けるため)

> **試作での確認**: 標準の文章3本で、非自立可能を除く動詞は約800個。辞書形だけで引くと228個が見つからず、その多くは「はいる」「かく」「おもう」のようなかな書きだった。正規化表記で引けば大半を拾える見込み(実装時に計測する)

#### ステップ4: 形容詞

| 形態素 | 扱い |
|--------|------|
| 形容詞(非自立可能を除く) | 形容詞の候補。辞書形で品詞 `a` の見出し語と照合する |
| 形容詞,非自立可能(「美しくない」の「ない」など) | テキスト |
| 形状詞(助動詞語幹を除く) + 直後の助動詞「だ」(「だ」「な」「に」「で」「だっ」「なら」など、活用型(`conj_type`)が `助動詞-ダ` のもの。辞書形は濁った「だ」(「読んだ」の「だ」)も「だ」になるため使わない) | 形容詞の候補。形状詞と助動詞を1つの語にし、助動詞を `WordInfo.copula` に持つ。形状詞の表記で品詞 `a` の見出し語と照合する |
| 形状詞,助動詞語幹(「よう」「そう」) | テキスト |
| 直後に「だ」が続かない形状詞(「立派さ」「立派です」など) | テキスト |

- 「です」(`助動詞-デス`)が続く形状詞は、意図して候補にしない。活用の表を「だ」の系列だけにするため。丁寧体の文では形容詞の置換率が下がるため、「このアプリについて」に書く

- 見出し語の引き当ての順は動詞と同じ(辞書形、正規化表記)

#### ステップ5: 活用形の記録

動詞・形容詞の候補には、活用の合わせで使う活用形(Form)と活用の種類を記録する(「4. 活用の合わせ」ステップ1)。

- 規則の中の「直後」「続く」は、隣の形態素そのものを指す。空白・改行の形態素も飛ばさない(例: 「勉強 する」はサ変動詞にならず、名詞「勉強」とテキストになる。「静か\nだ」の「静か」は形容詞の候補にならない)。日本語の文ではまれで、飛ばすと語の表記と区切りの対応が複雑になるため

### 2. 語義の選択(F2、SenseSelector)

S+7の「語義の選択」と同じ規則で順位を付ける。

- **スコア**: 概念ごとに、`wnjpn.db` の英語の語義(`lang = 'eng'`)の頻度(`freq`)を合計した値。英語の頻度が無い概念のスコアは0
- **順位**: スコアの大きい順。同じなら概念IDの文字列の小さい順(ビルド時に決める)
- 順位0の語義を既定で使う。F7で上書きされ、それがその見出し語の語義であれば、上書きされた概念を使う。語義でなければ上書きを使わず、`ignoredSenseOverrides` に入れる(「8. 除外と語義の指定の検証」)

このアプリでは、次の2点を加える。

1. `auto_selectable` が偽の語義は、自動では選ばない。順位の最も小さい `auto_selectable` な語義を使う。1つも無ければ置き換えず `no_usable_sense` にする
2. 上書き指定(F7)は、`auto_selectable` が偽の語義でも使う(PRDのF7「利用者が意図して選ぶ場合は妨げない」)

> 動詞・形容詞で語義頻度がどれだけ使えるかは、アーキテクチャ設計で計測する(PRDのリスク3)

### 3. 名詞の置き換え

名詞は、選んだ概念の `body` と `ending` をそのままつなげて差し込む。`ending` は活用させず辞書形のまま使う(名詞の位置には、定義文の末尾がどんな語でもそのまま入る)。

- 名詞の定義文は名詞で終わることが多く(例: 「…ネコ科の哺乳類」)、そのまま文に収まる
- `ending` が動詞・形容詞の語(名詞の定義文の約5%)のとき、差し込んだ末尾の語の `form` は、元の名詞の直後の語から「4. 活用の合わせ」ステップ1の規則で決め直す(辞書形のまま入るため、多くは `terminal` か `attributive` になる)。決められなければ `unsupported` にする(次の段で `cannot_inflect` になる)。`conj`・`base` は `ending` のものを使う
  - 辞書形の活用形の名前は、直後の語が名詞・代名詞・接尾辞なら `連体形-一般`、それ以外(段の終わりを含む)なら `終止形-一般` として `form_classifier` に渡す(2026-12-20に明記)
- `ending` がNULLの定義文は、`body` だけを差し込む
- 定義文が空の語義(`body` が空で `ending` がNULL。自動では選ばれず、上書き指定(F7)でだけ選ばれる)は、差し込むものが無いため置き換えず、`no_usable_sense` にする(名詞・動詞・形容詞とも。語が跡形もなく消えると、画面のハイライトと系譜で置き換え先が無くなるため。2026-12-20に追加)

### 4. 活用の合わせ(F2、Inflector)

**目的**: 動詞・形容詞を定義文に置き換えるとき、定義文の末尾の語を、元の語の活用形に合わせる

#### ステップ1: 元の語の活用形(Form)を決める

元の語のSudachiの活用形と、**直後の語**から、次の活用形のどれかに決める。

| Form | 決め方 | 例 |
|------|--------|-----|
| `terminal`(終止) | 終止形。直後が句点・文末・助詞「と」「が」「から」「けれど」「か」など | 消える。 |
| `attributive`(連体) | 連体形。直後が名詞など | 消える音 |
| `continuative`(連用・中止) | 連用形-一般で、直後が「た」「て」以外(読点、「ます」「たい」「ながら」など) | 消え、/ 消えます |
| `te_ta`(て・た) | 動詞の連用形(音便を含む)、形容詞の `連用形-促音便` で、直後が助動詞「た」か助詞「て」「たり」(濁ったものを含む) | 消えた / 読んだ / 書いて / 美しかった |
| `negative`(打ち消し) | 未然形で、直後が「ない」「ぬ」「ず」 | 消えない / 知らぬ |
| `passive_causative`(受け身・使役) | 未然形で、直後が「れる」「られる」「せる」「させる」 | 読まれる / 食べさせる |
| `conditional`(仮定) | 仮定形(直後が「ば」) | 消えれば |
| `volitional`(意志) | 意志推量形 | 消えよう |
| `adverbial`(副詞的) | 形容詞の連用形-一般(「く」)、形状詞 + 「に」で、直後が「ない」「て」「は」以外 | 早く起きる / 立派に育つ |
| `adj_te`(形容詞のて・中止) | 形容詞の連用形-一般 + 助詞「て」、形状詞 + 「で」で、直後が「ない」「は」以外 | 早くて / 静かで、 |
| `adj_negative`(形容詞の打ち消し) | 形容詞の連用形-一般 + 「ない」「は」、形状詞 + 「で」+「ない」「は」 | 早くない / 立派ではない |
| `unsupported` | 上のどれにも当たらない(命令形、形容詞の語幹 + 「さ」「そう」など) | 消えろ / 早さ |

- 一段動詞は未然形と連用形の表記が同じため、Sudachiの活用形ではなく直後の語で決める(例: 「食べさせ」は連用形と付くことがあるが、直後が「させる」なので `passive_causative`)
- 形状詞の語は、`copula` の活用形で決める(「な」→ `attributive`、「だ」→ `terminal`、「だっ」+「た」→ `te_ta`、「に」→ `adverbial`、「で」→ `adj_te` か `adj_negative`(直後で決める)、「なら」→ `conditional`、「だろう」(1形態素の意志推量形)→ `volitional`、「じゃ」→ `unsupported`)
- `adj_te` は、置き換えた結果が「て」「で」まで含む形になる(ステップ3)。元の語が形容詞なら、後ろの助詞「て」を除く(ステップ4)

#### ステップ2: 定義文の末尾の種類(EndingClass)を決める(ビルド時)

末尾の形態素の品詞と活用型で決める(「5. 定義文の事前解析」)。

| EndingClass | 末尾の形態素 |
|-------------|--------------|
| `godan`・`ichidan`・`sahen`・`kahen` | 動詞、活用する接尾辞(「めく」など)。または助動詞「れる」「られる」「せる」「させる」(一段と同じ活用) |
| `adjective` | 形容詞、形容詞の活用をする接尾辞(「やすい」「っぽい」)。または助動詞「ない」「たい」(形容詞と同じ活用) |
| `past` | 助動詞「た」 |
| `copula` | 助動詞「だ」 |
| `nominal` | 名詞・形状詞・活用しない接尾辞(例: 「…さま」「…状態」「…者」「…性」。接尾辞で終わる定義文は本物で約4,000件。2026-12-20に追加) |
| `other` | 助詞・その他 |

#### Sudachiの名前との対応

ステップ1・2の判定は、Sudachiの活用型(`part_of_speech()[4]`)と活用形(`[5]`)の名前で行う。下の表は `services/sudachi_names.py` に1か所で持つ(辞書ビルダーと共有する)。名前はSudachiDict coreの固定した版のもの(2026-12-12に確認)。版を上げるときは、この表のすべての行を本物のSudachiのテストで確かめる(PRDのリスク10)。

| Sudachiの活用型 | ConjClass・EndingClass |
|-----------------|------------------------|
| `五段-X行`(例: `五段-カ行`、`五段-ワア行`) | `godan`。`godan_row` = X(「カ」「ガ」「サ」「タ」「ナ」「バ」「マ」「ラ」「ワア」)。辞書形が「行く」「逝く」なら促音便の例外 |
| `上一段-X行`・`下一段-X行` | `ichidan` |
| `サ行変格` | `sahen` |
| `カ行変格` | `kahen` |
| `形容詞` | `adjective` |
| `下一段-サ行`の助動詞(「せる」「させる」)、`助動詞-レル`(「れる」「られる」) | `ichidan`(EndingClassのみ) |
| `助動詞-ナイ`・`助動詞-タイ` | `adjective`(EndingClassのみ) |
| `助動詞-タ` | `past`(EndingClassのみ) |
| `助動詞-ダ` | `copula`(EndingClassのみ。形状詞の `copula` の判定にも使う) |
| 品詞が `接尾辞` で活用型が `*`(「者」「性」) | `nominal`(EndingClassのみ。活用する接尾辞は、上の動詞・形容詞の行で決める) |
| 上記以外(`助動詞-マス`・`助動詞-デス`・`助動詞-ヌ`・`助動詞-ラシイ`・文語の活用型など) | `other`(定義文の末尾なら合わせられない。元の語の活用型なら、その語は候補にしない) |

| Sudachiの活用形 | Formの判定(ステップ1。直後の語と合わせて決める) |
|-----------------|-----------------------------------------------|
| `終止形-一般` | `terminal` |
| `連体形-一般` | `attributive` |
| `連用形-一般` | 動詞は `continuative` か `te_ta`。形容詞は `adverbial`・`adj_te`・`adj_negative`。形状詞の `copula`(「で」)も同じ |
| `連用形-イ音便`・`連用形-促音便`・`連用形-撥音便` | `te_ta`(撥音便とガ行のイ音便は、後ろの「た」「て」が濁る) |
| `未然形-一般`・`未然形-サ`・`未然形-セ` | `negative` か `passive_causative`(直後で決める) |
| `連用形-ニ` | `adverbial`(形状詞の `copula` の「に」。「立派に」) |
| `仮定形-一般` | `conditional` |
| `意志推量形` | `volitional` |
| 上記以外(`命令形`、`語幹-一般`、`連用形-ウ音便`、`連用形-融合`(形状詞の後ろの「じゃ」。「静かじゃない」)など) | `unsupported` |

> **試作での確認**: 動詞の定義文の末尾は、動詞(五段・サ変・一段・上一段・カ変)が約87%、「せる」「れる」などの助動詞が約11%、名詞・助詞などが残り。形容詞の定義文は、動詞・「れる」「ない」「た」「だ」などの活用する語が約70%、名詞が約24%

#### ステップ3: 末尾を活用させる

Form と EndingClass の組で、末尾の語の形を決める。「不可」の組は合わせられない(`cannot_inflect`)。

| Form \ EndingClass | 動詞型(godan等) | adjective | past | copula | nominal(「だ」を補う) |
|---|---|---|---|---|---|
| `terminal` | 終止形 | 終止形(〜い) | た | だ | 〜だ |
| `attributive` | 連体形 | 連体形(〜い) | た | な | 〜の |
| `continuative` | 連用形 | 連用形(〜く) | 不可 | で | 〜で |
| `te_ta` | 連用形(音便) | 〜かっ | 不可 | だっ | 〜だっ |
| `adj_te` | 連用形(音便) +「て」(濁る行は「で」) | 〜くて | 不可 | で | 〜で |
| `negative` | 未然形 | 〜く | 不可 | で(+「は」は元の文のまま) | 〜で |
| `passive_causative` | 未然形(サ変は「さ」) | 不可 | 不可 | 不可 | 不可 |
| `conditional` | 仮定形 | 〜けれ | たら(「ば」を除く) | なら(「ば」を除く) | 〜なら(「ば」を除く) |
| `volitional` | 意志推量形 | 不可 | 不可 | 不可 | 不可 |
| `adverbial` | 連体形 +「ように」 | 連用形(〜く) | 不可 | に | 〜に |
| `adj_negative` | 未然形(後ろの「ない」はそのまま) | 〜く | 不可 | で | 〜で |
| `unsupported` | 不可 | 不可 | 不可 | 不可 | 不可 |

- 動詞の元の語に `nominal` の定義文は使わない(不可)。名詞で終わる動詞の定義文は、多くが末尾の括弧書きか並列の名詞で、「だ」を補っても文にならないため。`nominal` は形容詞の元の語にだけ使う
- 「`negative` × 動詞型」で、元の直後が「ぬ」「ず」のときのサ変の未然形は「せ」(「せぬ」)、それ以外は「し」
- 「`conditional`」で `past`・`copula`・`nominal` に置き換える場合、元の文の「ば」は不要になるため、後ろの語の付け替え(ステップ4)で除く
- `other` の定義文は、どのFormでも不可
- 判定詞「だ」の `attributive` は、直前(定義文の body の最後)が名詞・接尾辞・代名詞なら「の」(「…の一種だ」→「…の一種の」。「ようだ」→「ような」は「な」のまま)
- 後ろの語のために合わせられない組(2026-12-20に追加): 元の後ろが「ぬ」「ず」の `negative` を、動詞型以外(形容詞・判定詞・`nominal`)で置き換える(「美しくぬ」になる)。元の後ろが「は」の `adj_negative`(「早くは」)を、動詞型で置き換える(「書かは」になる)
- 活用表で作れない語は合わせられない(2026-12-20に追加): 「ある」の未然形(打ち消しは「ない」で、「あらない」にならない)、ウ音便の「問う」「乞う」とかなの「ゆく」の音便、「ずる」で終わるサ変(「投ずる」)。「いい」は「よい」として活用させる(「よく」「よかっ」)

**活用表**: 動詞型と形容詞型の活用は、活用の種類(五段の行、一段、サ変、カ変、形容詞)ごとの語尾の表で作る。五段の音便は行で決まる(カ行はイ音便、ガ行はイ音便で濁る、ナ・バ・マ行は撥音便で濁る、サ行は音便なし、タ・ラ・ワア行は促音便。「行く」は例外で促音便)

#### ステップ4: 後ろの語の付け替え

末尾の語を変えると、元の文の直後の語を変えなければならない場合がある。直後の語は元の段のテキストのTokenなので、次の段ではそれを付け替えたTokenに置き換える。

| 条件 | 付け替え | 例 |
|------|----------|-----|
| `te_ta` で、新しい末尾が濁る(ガ行のイ音便、ナ・バ・マ行の撥音便)が元は濁らない | 「た」→「だ」、「て」→「で」、「たり」→「だり」 | 消えた → 読んだ |
| `te_ta` で、新しい末尾が濁らないが元は濁る | 「だ」→「た」、「で」→「て」、「だり」→「たり」 | 読んだ → 話した |
| `passive_causative` で、新しい末尾が五段・サ変 | 「られる」→「れる」、「させる」→「せる」 | 食べられる → 話される |
| `passive_causative` で、新しい末尾が一段・カ変 | 「れる」→「られる」、「せる」→「させる」 | 読まれる → 食べられる |
| `conditional` で、新しい末尾が `past`・`copula`・`nominal` | 「ば」を除く | 消えれば → …したら |
| `adj_te` で、元の語が形容詞(後ろに助詞「て」がある) | 「て」を除く(新しい末尾が「て」「で」まで含むため) | 早くて → …急いで |
| `negative`・`adj_negative` で、後ろの「ない」の品詞が新しい末尾と合わない | 動詞型の後ろは助動詞の「ない」、形容詞・判定詞の後ろは形容詞の「ない」の `morph` にする(表記は同じ。本物のSudachiの解析と同じ。2026-12-20に追加) | 早くない → 書かない |

- 付け替えた語は、次の段ではテキストのToken(`origin` 無し)として扱う

#### ステップ5: 次の段での扱い

- 活用させた末尾の語が置換対象の語(動詞・形容詞)なら、次の段でも語の候補になる。その `form` は、作った語形のSudachiの活用形の名前と直後の語から、ステップ1と同じ規則(`form_classifier`)で決める(次の段で再び解析しないため。ステップ3で使ったFormをそのまま使うと、「消えるように」の「消える」が `adverbial` になり、次の段で「ように」が重なる。2026-12-20に明記)
- 「だ」を補った場合、補った「だ」の活用形はテキストのTokenにする(入力文の名詞 + 「だ」と同じ扱い)。名詞・接尾辞の後ろの「の」「に」は助詞、それ以外(「だ」「で」「だっ」「なら」、形状詞の後ろの「な」「に」)は判定詞の `morph` にする(本物のSudachiの解析と同じ)。末尾が形状詞のテキスト(後ろに「だ」が無いため語にならなかったもの。本物で14件)も、補った「だ」と合わせて語にはしない(見出し語を引き直す必要があり、件数が少ないため。2026-12-20に変更)。末尾が形状詞の語(定義文が「…が立派だ」で終わる。`copula` を持つ)なら、`copula` を活用させて語の中に入れ、次の段でも語の候補になる

> **試作での確認**: 標準の文章3本で、辞書で引けた動詞(約580個)のうち約96%で末尾を合わせられた。合わせられなかったのは、定義文が名詞で終わるもの(約3%)と、連用形の中止に助動詞「た」で終わる定義文が来たものなど。形容詞は、試作では「だ」を補う処理を入れておらず、定義文が名詞で終わるもの(約50%)と副詞的な用法(約13%)の多くが合わせられなかった。この節の `nominal` と `adverbial` の規則で改善する見込み(実装時に計測し、合わせ損ない率の基準値にする)

### 5. 定義文の事前解析(ビルド時、DefinitionAnalyzer)

**目的**: 実行時に定義文を解析しなくて済むように、ビルド時に解析しておく

1. `sid = 0` の日本語の定義文を取り出す(同じ `sid` に複数の版があれば最も短い版)
2. 末尾の「。」と空白を除く(読点「、」とコロン「：」「:」も除く。本物で26件。除かないと末尾の語を活用させられない)。次に、末尾の括弧書き(末尾の `）`・`)` に対応する `（`・`(` から後ろ。入れ子を含み、全角と半角は区別しない。対応する開き括弧が無ければ除かない)を除く(1回だけ)。除いた後にも末尾の「。」などを除く(2026-12-20に実装に合わせて明記)
3. WordExtractorで解析し、Tokenの列にする(語の候補と見出し語の引き当てを含む)
4. 最後の Token を `ending` にし、残りを `body` にする。語は複数の形態素からなる1つの Token のため、最後の形態素が語の一部(複合語やサ変動詞の「する」、形状詞の後ろの「だ」)なら、語全体が `ending` になる。手順2で除けない記号(`）`・`』`・`＊` など)で終わる定義文(本物で77件。ほとんどが名詞)は、その記号が `ending` になり `other`(活用を合わせられない)になる(記号を飛ばして手前の語を `ending` にすると、記号が `ending` の後ろに残り、`body` と `ending` をつなげても解析結果に戻らないため。2026-12-20に変更)
   - `ending` の Token は辞書形の表記にする(語は `base`、活用する助動詞などは Sudachi の辞書形、形状詞の語は後ろの「だ」の系列を辞書形の「だ」に)。語の `form` は持たない(置き換えるときに決める)。濁った過去の「だ」(「済んだ」)の辞書形は「だ」のままで、`past` は活用型(`助動詞-タ`)で決まる
   - 最後の形態素が助動詞(「怒らせる」の「せる」、「消えない」の「ない」など。動詞の定義文の約11%)なら、助動詞だけを `ending` にする。直前の動詞・形容詞(「怒ら」)は `body` の末尾に語として残す。その語の `form` は、入力文と同じく直後の語(助動詞)で決まる(「怒ら」は `passive_causative`)。次の段でその語を置き換えたときは、「4. 活用の合わせ」ステップ4の付け替えで後ろの助動詞(活用させた `ending`)を直す
   - 括弧書きを除いた結果、定義文が空になった場合は、`body` を空、`ending` をNULLにし、その概念の語義を `auto_selectable` を偽にする。件数をビルドの報告(`empty_definition_count`)に出す
5. `ending` のEndingClassと、godanなら行を決める(`services/ending_classifier.py`。形状詞の語は後ろの「だ」の系列の活用型で決めるため、「…が立派だ」は `copula`)

- 解析は辞書のバージョンを固定したSudachiで行うため、同じ入力からは同じ結果になる(ビルドの決定性)
- 定義文の中の語の候補も、入力文と同じ規則で決まる。そのため、定義文の中の動詞・形容詞も、次の段で活用を合わせて置き換えられる

### 6. 段の展開(F3、StageExpander)

**目的**: 深さk−1の段のTokenの列から、深さkの段のTokenの列を作る

#### 中間の型

```python
@dataclass(frozen=True)
class StageToken:
    token: Token
    origin: int | None          # 前の段のどの語(word_index)の定義文から来たか
    carried_from: int | None    # 前の段から置き換わらずに引き継いだ語なら、前の段でのword_index

@dataclass(frozen=True)
class StageTokens:
    depth: int
    tokens: tuple[StageToken, ...]
    char_count: int

@dataclass(frozen=True)
class WordOutcome:
    status: WordStatus
    synset_id: str | None               # replacedのときだけ
    representative_lemma: str | None    # replacedのときだけ

@dataclass(frozen=True)
class ExpansionResult:
    outcomes: tuple[WordOutcome, ...]   # 元の段の語ごと(word_indexの順)の、次の段での扱い
    next_stage: StageTokens | None      # 作った次の段。打ち切ったらNone
    generated_chars: int                # 作った文字数(打ち切った場合は、超えた時点までに作った分)

@dataclass(frozen=True)
class TransformResult:
    stages: tuple[StageTokens, ...]                 # 深さ0から作れた最も深い段まで
    outcomes: tuple[tuple[WordOutcome, ...], ...]   # 段ごとの語の扱い。最も深い段はすべてunexpanded
    truncation: Truncation | None
    generated_chars: int                            # 利用制限の「生成した文字数」に記録する値
```

- `StageTokens` は作った後に書き換えない。語の扱いは、展開の結果(`ExpansionResult.outcomes`)として別に返す

- 語(`token.word` がNoneでないもの)には、段の中で先頭から0始まりの `word_index` を振る

#### 手順

1. 深さ0: WordExtractorで入力文をTokenの列にする。すべて `origin = None`、`carried_from = None`
2. 深さkを、深さk−1の各Tokenについて先頭から順に作る
   - **テキスト**: そのまま引き継ぐ(`origin` は引き継がず None)。ただし、直前の語の置き換えで付け替えが決まっていれば(「4. 活用の合わせ」ステップ4)、付け替えたTokenにする。「ば」を除く場合は引き継がない
   - **語**: 次の順に判定し、最初に当たったものを `status` にする
     1. 除外の指定(F6)がある → `excluded`。語をそのまま引き継ぐ(`carried_from` を付ける)
     2. 見出し語が無い → `not_in_dictionary`。そのまま引き継ぐ
     3. 語義を選ぶ(「2. 語義の選択」)。選べない → `no_usable_sense`。そのまま引き継ぐ
     4. 名詞なら定義文をそのまま、動詞・形容詞なら活用を合わせて(「4. 活用の合わせ」)差し込む。合わせられない → `cannot_inflect`。そのまま引き継ぐ
     5. 差し込んだ → `replaced`。差し込んだTokenはすべて `origin` = その語の `word_index`
3. 深さkの文字数(コードポイント数)が100,000を超えたら、深さkを捨てて打ち切る(`Truncation`)。それより深い段も作らない。文字数は作りながら数え、超えた時点で作るのをやめる
4. 指定の深さに達するか、打ち切るまで2〜3を繰り返す。返す最も深い段(打ち切った場合は、捨てた段の1つ前)の語の `status` はすべて `unexpanded`
5. ある段で置き換えた語が1つも無くても、指定の深さまで作り続ける(各段は同じ文章になる。処理は軽い)

**深さ1で打ち切った場合**: 深さ1が100,000文字を超えると、深さ0だけを返す(`reachedDepth = 0`、`truncation.depth = 1`)。

- 深さ0の語はすべて `unexpanded` にする。`meta.firstStage` はすべて0にする(置換率などの集計に影響しないように)
- 画面は段のタブを出さず、原文の面と「深さ1は100,000字を超えるため作っていません。文章を短くしてお試しください」を表示する
- 画面の `transform` イベントは成功として送る(`reachedDepth: 0`。段の切り替え率の分母には入らず、打ち切り率には入る)

**決定性**: 入力文の解析(固定のSudachi)と、辞書の引き当て・語義の選択・活用の合わせはすべて決まった規則なので、同じ入力・同じ設定・同じ辞書バージョンなら同じ結果になる。

**計算量**: 2段目以降は形態素解析をせず、Tokenの列を差し替えるだけ。1段の文字数の上限が100,000文字なので、1段あたりのToken数は数万個に収まる(アーキテクチャ設計で処理時間を測る)。

### 7. レスポンスの組み立て(TransformService)

1. 各段について、Tokenの列を区切りの列にする
   - 語のToken → `WordSegment`(`text` は表記。形状詞の語は形状詞 + `copula` の表記をつなげたもの)
   - 連続するテキストのTokenで、`origin` が同じもの → 1つの `TextSegment`
2. 段の `text` は区切りの `text` を順につなげたもの。深さ0の `text` は入力文と一致する(テストで確かめる)
3. `meta.firstStage` は深さ0の語の `status` から数える

### 8. 除外と語義の指定の検証([P1] F6・F7)

形式の誤りは400で断り、内容が辞書に合わないものは無視して `meta` で知らせる(S+7と同じ考え方)。文章を編集した後の古い指定や、辞書バージョンの更新で、変換全体が失敗しないようにするため。

| 入力 | 扱い |
|------|------|
| `excludedLemmas`・`senseOverrides` が配列でない、要素の形式が違う(`lemma` が1〜100文字の文字列でない、`pos` が `n`・`v`・`a` 以外、`synsetId` が `^[0-9]{8}-[nva]$` でない)、200個を超える | 400 `INVALID_REQUEST` |
| 指定の見出し語が辞書に無い | 使わず `ignored*` に入れる |
| `senseOverrides` の概念が、その見出し語の語義でない | 使わず `ignoredSenseOverrides` に入れる |
| 同じ見出し語への重複した指定 | 除外は1つとして扱う。語義の指定は、配列で後のものを使う |
| 除外した見出し語への語義の指定 | 除外が優先される。`ignoredSenseOverrides` には入れない |

- 同じ見出し語への語義の指定が重なったとき、「後のものを使う」は使える指定の中で後のもの。使えない指定(その見出し語の語義でない概念)は、前に使える指定があっても `ignoredSenseOverrides` に入れ、前の指定を使う(2026-12-21)。画面は見出し語ごとに1つしか送らない
- 画面では、除外を指定しても同じ見出し語の語義の指定は消さない(除外が優先されるため結果は変わらない)。除外を外すと、前に選び直した語義で変換し直す(2026-12-21)

## ユースケース図

### ユースケース1: 文章を変換して段を見比べる(Web画面)

```mermaid
sequenceDiagram
    participant U as 利用者
    participant W as Web画面
    participant A as API
    participant S as TransformService
    participant D as 変換用辞書(メモリ)

    U->>W: 文章を貼り付け、深さを選んで「変換」
    W->>A: POST /api/v1/transform {text, depth}
    A->>S: transform(text, depth)
    S->>S: 入力文を形態素解析(深さ0)
    loop 深さ1〜depth
        S->>D: 語義・定義文(解析済み)を引く
        S->>S: 活用を合わせて差し込む
    end
    S-->>A: 全段の結果
    A-->>W: TransformResponse
    W-->>U: 深さ1と原文を並べて表示
    U->>W: 段のタブで深さ2を選ぶ
    W-->>U: 深さ2と深さ1を並べて表示(サーバーに問い合わせない)
    U->>W: 定義文のまとまりにカーソルを合わせる
    W-->>U: 前の段の元の語をハイライト
    U->>W: 「コピー」
    W-->>U: 表示中の段の文章をクリップボードへ
```

### ユースケース2: 外部からAPIを呼ぶ(F8)

ユースケース1と同じ流れ(画面と同じ `POST /api/v1/transform` を、`X-Deflit-Client` ヘッダーなしで呼ぶ)。違いは次のとおり(S+7と同じ)。

- 画面での文字数・深さの確認が無いため、上限を超えた入力はサーバー側の入力検証で弾く(2,000文字超は400 `TEXT_TOO_LONG`、深さが不正なら400 `INVALID_DEPTH`、本文が1MB超は413 `PAYLOAD_TOO_LARGE`)
- 他のサイトのブラウザからの呼び出しに備え、CORSのプリフライト(`OPTIONS`)に応答する。429・503の `Retry-After` も他のサイトのJavaScriptから読める(「API設計」の共通事項)
- 503(起動中)を受けたら `Retry-After` の秒数後に再試行してもらう(API仕様書に書く)

### ユースケース3: 変換用辞書を作る(ビルド時)

```mermaid
sequenceDiagram
    participant Dev as 開発者・CI
    participant B as DictionaryBuilder
    participant WN as wnjpn.db
    participant SU as Sudachi
    participant Out as deflit-dict.sqlite

    Dev->>B: python -m deflitbuilder build
    B->>WN: 名詞・動詞・形容詞の見出し語・概念・定義文・英語の頻度を読む
    B->>B: 見出し語に番号を振り、語義に順位を付ける
    B->>B: 除外リストで語義のauto_selectableを決める(リストが無ければ失敗)
    B->>SU: 定義文を解析(WordExtractor)
    B->>B: bodyとendingに分ける
    B->>Out: テーブルを書く
    B-->>Dev: build-report.json
```

## 画面遷移図

`TransformState`(`docs/glossary.md`)の状態と1対1に対応する。S+7の画面遷移をそのまま使い、結果表示の中に段の切り替えを加える。

```mermaid
stateDiagram-v2
    [*] --> 確認中: 画面を開く(GET /api/v1/meta)
    確認中 --> 入力待ち: metaが成功(保持した操作なし)
    確認中 --> 変換中: metaが成功(保持した操作を実行)
    確認中 --> 準備中: metaが503
    確認中 --> 失敗: metaが通信の失敗など
    準備中 --> 入力待ち: 準備完了(保持した操作なし)
    準備中 --> 変換中: 準備完了(保持した操作を実行)
    準備中 --> 失敗: 20秒たっても準備できない
    入力待ち --> 入力待ち: 文章を編集(文字数を表示)
    入力待ち --> 変換中: 「変換」を押す
    変換中 --> 結果表示: 成功
    変換中 --> 準備中: 503(SERVICE_STARTING)
    変換中 --> 失敗: 失敗(入力を残してエラー表示)
    失敗 --> 変換中: 「変換」を押す
    失敗 --> 入力待ち: 文章を編集
    結果表示 --> 入力待ち: 文章を編集(古い結果を薄く表示)
    state 結果表示 {
        [*] --> 深さ1を表示
        深さ1を表示 --> 深さkを表示: 段のタブを選ぶ
        深さkを表示 --> 深さkを表示: 段のタブを選ぶ
        深さkを表示 --> 語を選択中: [P1] 語・まとまりを選ぶ
        語を選択中 --> 深さkを表示: 閉じる
    }
    結果表示 --> 変換中: 深さを変えて再変換、[P1] 除外・語義を変更
```

- 状態のコード上の名前: 確認中 `checking`、準備中 `starting`、入力待ち `idle`、変換中 `loading`、結果表示 `success`、失敗 `error`(S+7と同じ)
- **確認中**: 画面を開いた直後。変換ボタンは押せるが、押した操作は準備中と同じく保持する。`meta` が成功したら、保持した操作があればそのまま変換する(S+7と同じ)
- **20秒の数え始め**: 画面を開いた時点。ただし変換のリクエストが503になって準備中に戻った場合は、その最初の503を受けた時点(「コールドスタート時の画面」。S+7と同じ)
- **準備中で保持する操作**: 変換ボタンを押した時点の入力(文章・深さ・除外・語義の指定)の写しを1件だけ持つ。待っている間に文章・深さを変えたら、保持した操作を捨ててボタンの表示を戻す。20秒たったら捨てる(S+7と同じ)
- **結果表示中に文章を編集した場合**: 古い結果は消さずに薄く表示し、「文章が変わりました。変換し直すと結果が更新されます」と出す。除外と語義の指定は消し、古い結果の語は選べなくする(S+7と同じ)
- **失敗**: 入力欄の文章は消さない。エラーの内容は「エラーハンドリング」の表のとおり
- 新しい結果が届いたら、表示する段は深さ1に戻す。ただし、[P1] 除外・語義の変更による再変換では、表示していた深さを保つ(作れた最も深い段より深ければ、最も深い段にする)

画面は3つ(URLで切り替え。S+7と同じ)。

| URL | 画面 |
|-----|------|
| `/` | 変換画面 |
| `/about` | このアプリについて(下記「『このアプリについて』の構成」) |
| `/api/docs` | API仕様書(下記「API仕様書」) |

## API設計

共通事項(S+7と同じ。ヘッダー名だけ変える):
- ベースURL: `/api/v1`
- 文字コード: UTF-8。リクエストとレスポンスは `application/json`
- 認証: なし
- CORS: Cookieは使わない
  - すべての応答に `Access-Control-Allow-Origin: *` と `Access-Control-Expose-Headers: Retry-After` を付ける。413・429・503など、ミドルウェアが返す応答にも付ける(付けないと、他のサイトのJavaScriptからは本文を読めない通信エラーに見えるため)
  - プリフライト(`OPTIONS`)には、`Access-Control-Allow-Methods: GET, POST, OPTIONS`、`Access-Control-Allow-Headers: Content-Type, X-Deflit-Client`、`Access-Control-Max-Age: 86400` で応答する。プリフライトは利用制限で数えない
- 画面からの呼び出しには `X-Deflit-Client: web` ヘッダーを付ける(KPIの集計で画面とそれ以外を分けるため。認証ではない)
- **本文の最大サイズ**: 1MB(1,048,576バイト。S+7と同じ値)
  - 根拠: `text` の最悪のケース(すべての文字を `\uXXXX` のサロゲートペアで書く)は2,000文字 × 12バイト = 24,000バイト。`excludedLemmas` と `senseOverrides` は各200個まで、1個あたり最大で約1,300バイト(見出し語100文字を `\uXXXX` のサロゲートペアで書いた場合と、項目名・概念ID)で、合わせて約520,000バイト。すべて足しても約550KBで、1MBに収まる。上限内の入力は、どう書いても413にならない(PRDのF8)
  - Pythonの `json.dumps` の既定(`ensure_ascii=True`)では、日本語は1文字6バイトになる。UTF-8のままなら `text` は最大約8KBで、どちらも上限内に収まる
  - 本文の上限は大きな入力を早く断るためのもの。文字数の上限は `TEXT_TOO_LONG`(コードポイント数)で判定する(S+7と同じ)
- **レスポンスの大きさ**: 全段を1回で返すため、最も深い段が100,000文字近いと、JSONは数MBになる。GZipで圧縮して返す(S+7と同じミドルウェア)。大きさはアーキテクチャ設計で計測する

### 入力の型の厳しさ

型の自動変換はしない(Pydanticのstrictモード。S+7と同じ)。API仕様書に載せる。

| 項目 | 受け付ける | 断る(400) |
|------|------------|-----------|
| `text` | 文字列 | 文字列以外、単独のサロゲートを含む(`INVALID_REQUEST`) |
| `depth` | JSONの整数 1〜5、省略 | `"3"`、`3.0`、`true`、範囲外(`INVALID_DEPTH`) |
| `excludedLemmas`、`senseOverrides` | 「8. 除外と語義の指定の検証」のとおり | 同左 |
| `text` が無い、`null` | - | `INVALID_REQUEST` |
| `depth` が `null` | - | `INVALID_DEPTH`(省略とは扱わない) |
| 決まった項目以外の項目 | 無視する(新しい項目を足した版の画面が古いサーバーを呼んでも動くように) | - |
| `Content-Type` が `application/json` 以外 | - | `INVALID_REQUEST` |

- 誤りが複数ある場合は、最初に見つかった1つだけを返す。順は、本文の大きさ(413)→ JSONの形式と `text` の型(`INVALID_REQUEST`)→ `depth`(`INVALID_DEPTH`)→ `text` の中身(`TEXT_EMPTY`、`TEXT_TOO_LONG`)→ 除外・語義の指定の形式(`INVALID_REQUEST`)
- 「空白類」は、Pythonの `str.isspace()` が真になる文字(半角・全角の空白、改行、タブなど)
- 単独のサロゲート(U+D800〜U+DFFF)は、JSONの `\ud800` のような書き方で送れてしまう。Sudachiやログで例外になるのを防ぐため、入力検証で断る(S+7と同じ)

### APIの互換性

P1の機能(F5〜F7)は `/api/v1` のまま追加する。そのため、互換性のある変更の範囲を次のとおり定め、API仕様書に載せる(S+7と同じ方針)。

| 変更 | 扱い | 例 |
|------|------|-----|
| レスポンスへの項目の追加 | 互換性あり(`v1` のまま) | - |
| リクエストへの省略できる項目の追加 | 互換性あり | F6の `excludedLemmas`、F7の `senseOverrides`、Post-MVPの最後の段だけを返す指定 |
| エンドポイントの追加 | 互換性あり | F7の `POST /api/v1/senses` |
| 項目の削除・名前の変更・意味の変更 | 互換性なし(`v2` で行う) | - |
| 既存のリクエストへの応答で、新しい値(`status`、`pos`、エラーコード、`Truncation.reason` など)を返すこと | 互換性なし(`v2` で行う) | 副詞の `pos`(PRDのPost-MVP) |

- `WordStatus` の値は、MVPの時点で `excluded` を含む6つすべてをAPI仕様書に載せる。`excluded` は `excludedLemmas` を指定したリクエストにだけ返すため、指定しない利用者が受け取ることは無い
- `meta.ignoredExcludedLemmas`・`meta.ignoredSenseOverrides` は、MVPの時点から常に空の配列として返す
- `Truncation.reason` の値を増やすことは互換性の無い変更として扱う
- 利用者のプログラムは、知らない項目を無視する前提とする。API仕様書に明記する
- サーバーは、リクエストの知らない項目を無視する(エラーにしない)。P1の項目を、提供前のサーバーに送っても400にならない
- 互換性のない変更は、事前にAPI仕様書で告知する。旧バージョンを提供し続ける期間は約束しない(PRDのF8)

### API仕様書(`/api/docs`)

FastAPIが生成するOpenAPIをもとに表示する。自動生成だけでは載らない文章を、次のとおり置く(S+7と同じ置き方)。

| 内容 | 置き場所 |
|------|----------|
| エンドポイント、パラメータ、レスポンス例 | OpenAPI(各エンドポイントとスキーマの説明) |
| 入力の型の厳しさ、エラーコードの一覧 | OpenAPI(全体の `description`、Markdown) |
| 利用制限(3つの回数の枠と生成した文字数)と、429の `Retry-After` に従って再試行すること | OpenAPI(全体の `description`) |
| 起動中の503と、`Retry-After` の秒数後に再試行すること | OpenAPI(全体の `description`) |
| 互換性の方針(上の表)と、知らない項目を無視すること | OpenAPI(全体の `description`) |
| 利用規約(禁止事項、無保証、予告なく利用制限を変える可能性があること) | `/about#api-terms`。`description` の冒頭からリンクする |
| 辞書データの出典とライセンス表示 | `/about#credits`。`description` からリンクし、レスポンスの `attribution` にも入れる |
| 辞書バージョンの更新履歴 | `/about#dictionary-history`。`description` からリンクする |

- `POST /api/v1/events` は「画面専用の解析用。外部からの利用は想定しない」と説明に書く
- `/healthz`・`/readyz` はAPI仕様書に載せない
- 画面と同じ見出しの帯(「Littérature définitionnelle」とメニュー)を、Swagger UI の上に付ける(`deflit/api/routers/docs.py`)。API仕様書から変換画面・「このアプリについて」へ移れるようにするため。色と形は画面の `tokens.css`・`SiteHeader` と同じにする

このアプリでは、加えて次を全体の `description` に書く。

- 段と `origin`・`carriedFrom` の読み方(定義文のまとまりと系譜の組み立て方)
- 1段の上限と打ち切り(`truncation`)
- 出力の大部分が日本語WordNetの定義文であるため、結果を公開する場合は `meta.attribution` を表示してほしいこと(PRDの「ライセンスとクレジット」)

### POST /api/v1/transform

**リクエスト**:
```json
{ "text": "吾輩は猫である。", "depth": 2 }
```

**レスポンス**(一部。定義文は例):
```json
{
  "stages": [
    {
      "depth": 0, "text": "吾輩は猫である。", "charCount": 8,
      "segments": [
        { "type": "text", "text": "吾輩は" },
        { "type": "word", "wordIndex": 0, "text": "猫", "pos": "n", "lemma": "猫", "status": "replaced", "synsetId": "02121620-n", "representativeLemma": "猫" },
        { "type": "text", "text": "である。" }
      ]
    },
    {
      "depth": 1, "text": "吾輩は通常、厚く柔らかい毛皮を持ち、…ネコ科の哺乳類である。", "charCount": 40,
      "segments": [
        { "type": "text", "text": "吾輩は" },
        { "type": "word", "wordIndex": 0, "text": "通常", "pos": "n", "lemma": "通常", "status": "replaced", "synsetId": "…", "representativeLemma": "…", "origin": 0 },
        { "type": "text", "text": "、", "origin": 0 },
        { "type": "word", "wordIndex": 1, "text": "厚く", "pos": "a", "lemma": "厚い", "status": "replaced", "synsetId": "…", "representativeLemma": "…", "origin": 0 },
        "…",
        { "type": "text", "text": "である。" }
      ]
    },
    { "depth": 2, "…": "…" }
  ],
  "meta": {
    "depth": 2, "reachedDepth": 2, "truncation": null,
    "firstStage": { "wordCount": 1, "excludedCount": 0, "replacedCount": 1, "cannotInflectCount": 0, "inflectableCount": 0 },
    "ignoredExcludedLemmas": [], "ignoredSenseOverrides": [],
    "dictionaryVersion": "2026.12.0", "attribution": "日本語WordNet 1.1(…)を使用しています。…"
  }
}
```

### POST /api/v1/senses([P1: F7])

本文は `{"lemma": "消える", "pos": "v"}`。見出し語は正規化せずに、表記のまま引く(画面は `WordSegment.lemma` をそのまま送るため)。見出し語が無ければ404 `LEMMA_NOT_FOUND`。本文の上限は変換と同じ1MB。

### GET /api/v1/meta

**レスポンス**(200。項目はS+7と同じ考え方で、このアプリの上限と枠を返す):
```json
{
  "dictionaryVersion": "2026.12.0",
  "limits": {
    "maxChars": 2000, "depthMin": 1, "depthMax": 5, "depthDefault": 3, "maxStageChars": 100000,
    "maxExcludedLemmas": 200, "maxSenseOverrides": 200,
    "transformRequestsPerMinute": 30, "senseRequestsPerMinute": 60,
    "auxiliaryRequestsPerMinute": 120, "generatedCharsPerMinute": 1000000
  },
  "attribution": "..."
}
```

### POST /api/v1/events(画面専用の解析用)

匿名のアクセス解析(下記「アクセス解析」)のイベントを受け取る。レスポンスは204(本文なし)。S+7と同じ。

```json
{ "event": "page_view", "pageViewId": "7f3a9c2e5b1d4a60" }
{ "event": "transform", "pageViewId": "7f3a9c2e5b1d4a60", "transformSeq": 2, "depth": 3,
  "charsBucket": "le500", "success": true, "reachedDepth": 3, "wordCount": 120, "excludedCount": 0,
  "replacedCount": 98, "cannotInflectCount": 4, "inflectableCount": 41 }
{ "event": "transform", "pageViewId": "7f3a9c2e5b1d4a60", "transformSeq": 3, "depth": 3,
  "charsBucket": "le100", "success": false, "errorCode": "NETWORK_ERROR" }
{ "event": "stage_view", "pageViewId": "7f3a9c2e5b1d4a60", "transformSeq": 2, "depth": 2 }
{ "event": "copy", "pageViewId": "7f3a9c2e5b1d4a60", "transformSeq": 2, "depth": 2 }
```

- 受け付けるイベントと項目は決まったものだけ(型は「変換リクエストとレスポンス」の `AnalyticsEvent`)。それ以外の項目は捨てる
- 各項目の形式も検証する(範囲は `AnalyticsEvent` の型のコメント)。`errorCode` はエラーコードの一覧にある値か `NETWORK_ERROR`。形式が違えば400 `INVALID_REQUEST`
- IPアドレス、User-Agentは記録しない
- 未認証で誰でも送れるため、集計値は目安として扱う(PRDの「測定方法」)

### エラーレスポンスの形式

形式はS+7と同じ。

```json
{
  "error": {
    "code": "TEXT_TOO_LONG",
    "message": "文章は2,000文字以内で入力してください(現在: 2,310文字)",
    "details": { "maxChars": 2000, "actualChars": 2310 }
  }
}
```

| コード | HTTP | 条件 |
|--------|------|------|
| `TEXT_EMPTY` | 400 | `text` が空、または空白類だけ |
| `TEXT_TOO_LONG` | 400 | 2,000文字を超える |
| `INVALID_DEPTH` | 400 | `depth` が1〜5のJSONの整数でない |
| `INVALID_REQUEST` | 400 | JSONの形式が不正、型が違う、単独のサロゲートを含む、除外・語義の指定の形式が不正か個数超過、語義の一覧の `lemma`・`pos` が不正、イベントの形式が違う |
| `PAYLOAD_TOO_LARGE` | 413 | 本文が1MBを超える |
| `RATE_LIMITED` | 429 | 利用制限を超えた。`Retry-After` を付ける |
| `LEMMA_NOT_FOUND` | 404 | 語義の一覧で、見出し語が辞書に無い |
| `SERVICE_STARTING` | 503 | 辞書の読み込み中。`Retry-After: 1` を付ける |
| `INTERNAL_ERROR` | 500 | 想定外のエラー |

- 打ち切り(`truncation`)はエラーではない(200で返す。PRDの信頼性要件)

## UI設計

### レイアウト

```
PC(幅768px以上)                          スマートフォン(幅768px未満)
┌─────────────────────────────────┐      ┌────────────────┐
│█ Littérature ███████  ▌変換する │      │█ Littérature ██│
│█ définitionnelle ███  ▌このアプリ│      │█ définitionnelle│
│█████████████████████  ▌API      │      │▌変換する ▌この…│
│                                 │      │▌API            │
├─────────────────────────────────┤      ├────────────────┤
│ 定義文学メーカー ― 語を辞書の… │      │ 定義文学メーカー│
├─────────────────────────────────┤      ├────────────────┤
│入│[入力欄                      ]│      │入力            │
│力│                 128 / 2,000 │      │[入力欄        ]│
│  │深さ [3]           [変換する] │      │128 / 2,000     │
├──┴──────────────────────────────┤      │深さ [3]        │
│ 凡例                            │      │[   変換する   ]│
│ 段: [1 ·78字][2 ·336字][3 ·…]  │      ├────────────────┤
├────────────────┬────────────────┤      │凡例            │
│原│…猫…         │深│…ネコ科の… │      │段: [1][2][3]   │
│文│             │さ│   [コピー] │      ├────────────────┤
│  │             │1│            │      │深さ1    [コピー]│
└────────────────┴────────────────┘      │…ネコ科の哺乳類…│
                                         ├────────────────┤
                                         │原文            │
                                         │…猫…            │
                                         └────────────────┘
```

- 見た目はS+7と同じ(PRDの「画面の見た目」)。暗い帯に「Littérature définitionnelle」を極太の大きな文字で2行に置き、入力・前の段・表示中の段をそれぞれ色の面(薄紫・黄土・黄緑。S+7の `tokens.css` の入力・原文・変換後の色)に置く。帯の文字はウェブフォントを使わず、端末の字体の極太の文字をSVGの中に置き、2行とも枠の幅いっぱいに広げて描く(S+7の「S+7」は線で描いたSVG。長い文字列のため、線で描かずに文字を置く)。読み上げ名は「定義文学メーカー」
- 面の見出しは、PCでは左端に縦書き、スマートフォンでは横書きで上に置く(S+7と同じ)
- 色は `styles/tokens.css` の変数だけを使い、組み合わせのコントラストはユニットテスト(`tests/unit/styles/contrast.test.ts`)で確かめる(S+7と同じ)
- 面の見出しは、前の段が深さ0なら「原文」、それ以外は「深さk−1」。表示中の段は「深さk」
- スマートフォンでは、表示中の段を先に表示する

### 段の切り替え(F4、StageTabs)

- 結果の上に、深さ1から作れた最も深い段までのタブを並べる(WAI-ARIAのタブの型。`role="tablist"`)。各タブに深さと文字数(「2 · 336字」)を表示する
- 打ち切りがあった場合は、最後のタブの後ろに「深さ4は100,000字を超えるため作っていません」と表示する
- 深さ0の語がすべて置き換わらず、深さ1の段が原文と同じになった場合は、結果の上に「置き換えられる語がありませんでした」と表示する(PRDのF3)。凡例で、置き換わらなかった理由の印を見られるようにする
- タブはキーボードの左右の矢印キーで移り、Home・Endで端に移る
- タブが切り替える領域は、2つのパネルを囲む `role="tabpanel"`(名前は選んでいるタブ)。その外側を「変換の結果」の領域(スキップリンクの行き先)にする
- 段を切り替えても、サーバーには問い合わせない

### 語の表示(F4)

色だけに頼らず、記号や線の種類でも区別する(WCAG 2.2 AA。S+7と同じ考え方)。

**表示中の段(深さk)の側**:

| 区切り | 表示 | 要素 | 読み上げ名 |
|--------|------|------|------------|
| 定義文のまとまり(`origin` が同じ連続した区切り) | 背景色 + 実線の下線 | `button` | 「(まとまりの全文)、元の語は猫」。ボタンの中身は読み上げられないため、全文を名前に入れる(長い定義文も読み上げで読めるように) |
| 引き継いだ文字列(`origin` 無し) | 装飾なし | テキスト | なし |

- まとまりにカーソルを合わせる・フォーカスする・タップすると、ツールチップで元の語を出し、前の段のパネルの元の語を強調表示する(PRDのF4)。強調表示は、1つの要素のクラスを切り替えるだけで行う(全体を描き直さない)

**前の段(深さk−1)の側**:

| status | 表示 | 要素 | 読み上げ名 |
|--------|------|------|------------|
| `replaced` | 背景色 + 実線の下線 | `button` | 「猫、定義文に置き換え」 |
| `cannot_inflect` | 点線の下線 + 「×」の印 | `button` | 「早さ、置き換えなし、活用を合わせられない」 |
| `no_usable_sense` | 点線の下線 + 「・」の印 | `button` | 「…、置き換えなし、使える語義が無い」 |
| `not_in_dictionary` | 点線の下線(背景色なし) | `span` | なし(凡例で説明する) |
| `excluded` | [P1] 取り消し線 | `button` | 「猫、置き換えない指定」 |

- 「×」「・」の印は `aria-hidden="true"` にし、意味は読み上げ名で伝える
- 表の「`button`」は、`role="button"` の `span` で作る。定義文のまとまりは長く、`button` 要素は行の中で折り返せない箱になるため(行をまたいで折り返せるようにする)。Enter・Spaceで押せるようにする
- ツールチップはマウスのホバーとキーボードのフォーカスの両方で出す。スマートフォンではタップで出す。Escで閉じ、ホバーで出ている表示もEscで消せる(WCAG 1.4.13。S+7と同じ)
- ツールチップは結果の領域に1つだけ置き、出す要素の下に位置と内容を差し替えて出す(`role="tooltip"`。出している要素の `aria-describedby` で結ぶ)。ホバー・フォーカス・タップ・Esc・矢印キーは、結果の領域でまとめて受ける。100,000文字の段では語とまとまりが1万個を超えるため、1つずつに状態とツールチップの要素を持たせない(S+7は名詞ごとに持つ。1つずつに持たせた試作では、スクロールで50ミリ秒を超えるLong Taskが1回の計測で20〜40回出た)。ツールチップの上にポインターを載せても閉じない(WCAG 1.4.13)。画面の大きさが変わったら閉じる
- 画面上部に、下線と印の意味の凡例を置く(S+7と同じ)
- 前の段の `replaced` の語を選ぶと、表示中の段の対応するまとまりを強調表示する(逆向きの対応)
- `cannot_inflect`・`no_usable_sense` は、語義を選び直せば置き換わることがあるため選べるようにする([P1] F7)

### 選んだ語の面([P1] F5〜F7)

面の振る舞いはS+7の「選んだ語の面」と同じ。

- 語・まとまりを選ぶ(クリック・タップ・Enter)と、結果の下に「選んだ語」の面を開き、面の見出しにフォーカスを移す。Escか「閉じる」で閉じ、選んでいた語にフォーカスを戻す
- 面は画面の下に留めない(留めると結果と選んだ語を覆うため)。選んだ語は、見出し語(表記と品詞)・深さ・辞書の版で持ち、変換し直しても同じ見出し語を選んだままにする(S+7は `nounIndex` で持つ)。具体的には、語(まとまりなら元の語)の段の深さ・番号・見出し語で持ち、新しい結果では、同じ番号の語が同じ見出し語ならその語、違えば同じ見出し語の最初の語にする(2026-12-21。F6)。まとまりを選んでいて、元の語を置き換えない指定にした(まとまりが無くなった)ときは、前の段のその語の面にする(指定を外せるように)。段を切り替えたときも閉じる(選んだ要素が表示されなくなるため)。本文を編集したとき、変換に失敗したとき、辞書の版が変わったときは閉じる
- 変換し直している間も、結果の語はボタンのまま残す(面から語にフォーカスを戻せるように)
- 語義の一覧を取れなければ理由を出し(辞書に無い、準備中、混み合っている、通信の失敗、それ以外)、「もう一度読み込む」で取り直せる。変換の結果は消さない
- 辞書の版が変わった結果が届いたら、除外と語義の指定を消し、古い指定で作った結果は使わず、指定なしで1回だけ変換し直す

面の中身は次のとおり。

| 選んだもの | 系譜(F5) | 置き換えない指定(F6) | 語義の選び直し(F7) |
|------------|------------|------------------------|----------------------|
| 表示中の段のまとまり | 深さ0の語から、このまとまりまでの各段の語と定義文 | 元の語(前の段の語)について | 元の語について |
| 前の段の語(`replaced`・`cannot_inflect`・`no_usable_sense`) | この語の系譜(深さ0まで) | 「この見出し語は置き換えない」 | 表示 |
| 前の段の語(`excluded`) | この語の系譜 | 「置き換える(指定を外す)」 | 出さない(除外が優先) |

- まとまり・語は、クリック・タップ・Enter・Spaceで選ぶ。選ぶとツールチップも出すが、フォーカスが面の見出しに移るため閉じる(S+7と同じ)
- 系譜: 「猫(原文) → 〔ネコ科の哺乳類〕 → 哺乳類(深さ1) → 〔…〕(深さ2)」のように、各段の語と、選んだ語義の代表的な見出し語・定義文を並べる。`origin` と `carriedFrom` を辿って組み立てる。代表語は `WordSegment.representativeLemma`、定義文は次の段の同じ `origin` の区切りをつなげたもの
- 指定は見出し語単位のため、面に「この指定は、すべての段の『猫』に当てはまります」と書く
- 除外の指定と語義の選び直しは、選んだらすぐ変換し直す。変換中は操作を `aria-disabled` にする。選び直した語義は、変換し直している間も選んだ状態にする(S+7と同じ)

### キーボード操作

- 段のタブは、Tabキーで1回で入り、矢印キーで移る
- 結果の各パネルは、Tabキーでは1回で入る(ロービングタブインデックス)。中では左右の矢印キーで前後の語・まとまりに移る。語が数万個あっても、Tabキーで結果を通り過ぎられるようにするため(S+7と同じ)
- 結果の領域の前に「結果へ移動」のスキップリンクを置く

### 長文の表示(パフォーマンス)

S+7の仕組みを流用する。

- 段落(改行)ごとにまとめて描画し、画面外の段落には `content-visibility: auto` を指定して描画を省く
- 1つの段落が2,000文字を超える場合は、句点の直後で区切って2,000文字以下のまとまりに分け、同じように描画を省く(改行の無い長文でも効くように)
- 新しい結果では、段落を作り直す(段落の key に結果ごとの通し番号を含める)。WebKit(Safari)は `content-visibility: auto` の段落の中身を書き換えただけでは描き直さないことがあり、変換し直した結果が空に見えたため(S+7で確認)。同じ結果で描き直すとき(語を選んだときなど)は作り直さない
- 作り直すと、ツールチップは閉じ、Tab で入る語は先頭に戻る。ただし、フォーカスのあった語が作り直しで消えた(フォーカスが body に落ちた)ときは、新しい結果の同じ位置の語にフォーカスを戻す。利用者がほかの所へフォーカスを移していたら戻さない
- 変換中は「変換中…」と表示し、ボタンを押せなくする(1秒を超えたら表示。二重送信の防止は即時)。キーボードで押した後にフォーカスを失わないよう、`disabled` ではなく `aria-disabled` にする
- 変換し直している間も、直前の結果を薄く残す(結果が消えて画面が縮み、スクロール位置が飛ぶのを防ぐ)。薄くするのは本文だけ(見出しは薄くしない)で、薄くしても文字と面のコントラストを4.5:1以上に保つ(`contrast.test.ts`)
- 状態の変化(準備中、変換の完了と置き換えた数、文章の変更)は、常にDOMにある読み上げ用の領域(`aria-live`)で伝える。エラーは `role="alert"` で伝える
- 準備の確認の失敗や20秒の時間切れの後も、「変換」を押せば変換を送る(503ならもう一度準備中に戻る)

このアプリでは、加えて次のとおりにする。

- 描画するのは、表示中の段と前の段の2つだけ。ほかの段は描画しない(DOMに置かない)
- 段を切り替えたときは、2つのパネルを作り直す。PRDの目標(0.5秒以内)は、切り替えた段の**最初の画面分**の描画が終わるまでで測る。画面外の段落は `content-visibility: auto` で描画を省き、スクロールに合わせて描画する
- 100,000文字の段を末尾までスクロールしても、50ミリ秒を超えるLong Taskが出ないようにする(PRDの非機能要件)。1つの段落の描画を2,000文字以下に分けるのはこのため。画面の性能テストは、GPUの無い環境では描画の処理で目標を超えることがあるため、250ミリ秒を超える処理だけを失敗にし、目標は公開の作業で実機のPCのChromeで測る(`docs/architecture.md`「予算の内訳」)
- 描画を省いている段落の高さ(`contain-intrinsic-size`)は、段落の文字数から見積もる(PCは1行約30文字、スマートフォンは約18文字)。1行分と見積もると、スクロールで多数の段落が一度に画面に入り、まとめて描画するため
- ブラウザの拡大(200%)で文字が切れたり重なったりしないよう、文字の大きさと間隔は `rem` で指定し、面の幅は固定しない(PRDの「授業での投影」)
- 1つの段落の中に定義文のまとまりが多数あっても、まとまりは段落の中の要素として描く(段落の分割は上のとおり句点の直後)

### 「このアプリについて」の構成

S+7の構成をもとに、このアプリの内容にする。

| 節(アンカー) | 内容 | 根拠 |
|----------------|------|------|
| 定義文学とは(`#about`) | 定義文学の説明と、このアプリの規則(置き換える品詞、先頭の文だけを使うこと、活用の合わせ方、合わせられない語は残すこと、「です」が続く形状詞は置き換えないこと、深さと1段の上限)。ウリポとは関係の無い非公式のアプリであること | PRD「主要画面」「画面の見た目」 |
| 結果について(`#notes`) | 辞書の定義文を機械的に選んだものであり、意図しない語が出る場合があること。定義文は日本語WordNetのもので、翻訳調の文が多いこと | PRDのF2「置換先から除外する語」、リスク6 |
| 不適切な語の報告(`#report`) | 報告の窓口(GitHubのIssueのテンプレート)へのリンク | PRDのF2 |
| 出典とライセンス(`#credits`) | このアプリのソースコードがMITライセンスであること(GitHubへのリンク)。日本語WordNet、SudachiDict、SudachiPyなどのクレジットとライセンス全文(`licenses/`)。出力の大部分が日本語WordNetの定義文であるため、結果を公開する場合は出典を書いてほしいこと | PRD「ライセンスとクレジット」 |
| 辞書バージョンの更新履歴(`#dictionary-history`) | 辞書のバージョンごとの日付と変更の概要(置き換えの結果が変わったこと) | `docs/architecture.md`「変換用辞書のバージョン管理」 |
| APIの利用規約(`#api-terms`) | 禁止事項、無保証、予告なく利用制限を変える可能性があること。API仕様書へのリンク | PRDのF8 |
| プライバシーポリシー(`#privacy`) | 入力文を保存しないこと、匿名のアクセス解析(収集する項目)、接続元IPアドレスの扱い、Cloud Runが自動で残すアクセスの記録の項目と保存期間 | PRD「セキュリティとプライバシー」 |
| S+7メーカー(`#s7`) | S+7メーカーへのリンク(P2の相互リンクのうち、このページからのリンクはMVPで入れる) | PRDの設計判断 #15 |

- 更新履歴は `data/dictionary-history.md` に書き、画面のビルド時に読み込む(辞書のバージョンを上げるときに追記する。S+7と同じ)

### アクセス解析(匿名)

入力文の中身は送らない。送るのはPRDの「測定方法」のイベントだけ(項目は「変換リクエストとレスポンス」の `AnalyticsEvent`)。仕組みはS+7と同じ。

- `pageViewId`: ページを開いたときに `crypto.getRandomValues` で作る64ビットのランダム値(16桁の16進数)。メモリ上だけに持ち、Cookie・`localStorage`・URLには入れない
- `transformSeq`: ページ表示の中で変換の操作ごとに1から振る番号。段の表示とコピーを、どの変換の結果かに結び付ける
- 2,000文字を超える入力では変換ボタンを押せないため、`transform` は送られない(文字数の区分に「2,000超」は無い)
- 通信の失敗は `errorCode: "NETWORK_ERROR"` として送る(送れた場合)
- 画面は `POST /api/v1/events` にイベントを送る。送信の失敗は利用者に表示せず、再送もしない(変換の操作を妨げないため)
- 件数の項目は語の個数だけで、語そのものは送らない
- `POST /api/v1/events` は辞書を使わないため、サーバーの起動中(辞書の読み込み中)も受け付ける。コールドスタート時の `page_view` と、起動待ちで失敗した `transform` も記録できる

- `stage_view` は、変換ごと・深さごとに最初に表示したときだけ送る。結果が届いて深さ1を表示したときも送る。[P1] 除外・語義の変更による再変換で表示中の深さを保った場合、その深さの `stage_view` は送らない(利用者の操作ではないため。PRDの「測定方法」)。利用者がその後に段を切り替えたときは送る
- [P1] 除外・語義の変更による再変換も、1回の操作として `transform` を送り、新しい `transformSeq` を振る
- 段の切り替え率は、`transform` の `reachedDepth` が2以上の変換を分母、そのうち深さ2以上の `stage_view` があった変換を分子にして求める(PRDの成功指標)
- 文字数の区分は、入力の上限に合わせて `le100`・`le500`・`le2000` にする
- `transform` は、利用者が変換ボタンを1回押した操作ごとに、最終的な結果で1回だけ送る。準備中の503で画面が自動で再試行した場合は、再試行の結果で成否を決める。20秒の上限で諦めた場合は `success: false`・`errorCode: 'SERVICE_STARTING'` にする(PRDの「変換エラー率」)
- コピー率は、`copy` のあった変換(`pageViewId` と `transformSeq` の組。重複を除く)の数を、成功した `transform` の数で割って求める
- 合わせ損ない率の品詞ごとの内訳は、イベントでは集計しない(品質の報告で出す。PRDの「活用の合わせ損ない率」)
- 打ち切り率は、成功した `transform` のうち `reachedDepth < depth` のものの割合。変換到達率は、`page_view` のうち成功した `transform` が1回以上あった `pageViewId` の割合

#### ログの形式

サーバーは、標準出力に1行1つのJSONでログを出す。KPIの集計はこのログだけを入力にする(S+7と同じ形式)。

| 項目 | 型 | 内容 |
|------|-----|------|
| `time` | string | ISO 8601(UTC) |
| `severity` | string | `INFO`、`WARNING`、`ERROR`(`DEFLIT_LOG_LEVEL=DEBUG` のときは `DEBUG` も) |
| `kind` | string | `request`(APIの呼び出し)、`analytics`(画面のイベント)、`app`(それ以外) |
| `message` | string | 人が読む説明。本文を含めない |

`kind = request` の行(`/api/v1/*` の呼び出しごとに1行):

| 項目 | 型 | 内容 |
|------|-----|------|
| `method`、`path` | string | クエリ文字列は含めない。存在しないAPIのパスは、利用者が自由に書けるため `/api/v1/*` に丸める |
| `status` | number | HTTPステータス |
| `durationMs` | number | 処理時間 |
| `client` | string \| null | `X-Deflit-Client` の値(`web` など)。無い、または英数字と `.`・`_`・`-` の32文字以内でなければnull(利用者が自由に書けるため) |
| `chars`、`depth`、`reachedDepth`、`generatedChars` | number | `/api/v1/transform` のみ。`chars` は入力の文字数(本文は出さない)。`generatedChars` は生成した文字数(このアプリで追加) |
| `errorCode` | string \| null | エラーのときのコード |

`kind = analytics` の行: 受け付けたイベントの項目(`AnalyticsEvent`)を `event` の下にそのまま入れる。

- IPアドレス、User-Agent、本文、見出し語は、どの行にも出さない(`/api/v1/senses` の見出し語も出さない)
- 形式は統合テストで確かめる(ログを読み、上の項目と型であること、本文と見出し語が含まれないこと)

**KPIの集計方法**(Cloud Loggingのログベースの指標で作る。公開から2週間以内に用意し、それより前はさかのぼらない):

| KPI・指標 | 集計方法 |
|-----------|----------|
| 画面からの変換実行数 | `success = true` の `transform` の数 |
| 段の切り替え率 | `success = true` で `reachedDepth ≥ 2` の `transform` のうち、同じ `pageViewId` と `transformSeq` で `depth ≥ 2` の `stage_view` があるものの割合 |
| 1ページ表示あたりの変換回数 | `success = true` の `transform` を1回以上含む `pageViewId` ごとの、`success = true` の `transform` の数の平均 |
| コピー率 | `success = true` の `transform` のうち、同じ `pageViewId` と `transformSeq` の `copy` があるものの割合 |
| Web画面以外からのAPI呼び出し | `kind = request` の `path = /api/v1/transform` のうち、`client` が `web` でなく、`status = 200` のもの。公開から3ヶ月目の1ヶ月間で数える |
| 置換率 | `success = true` の `transform` の `replacedCount` の合計 ÷ (`wordCount` − `excludedCount`)の合計 |
| 活用の合わせ損ない率 | `success = true` の `transform` の `cannotInflectCount` の合計 ÷ `inflectableCount` の合計 |
| 変換エラー率 | すべての `transform` のうち、`success = false` の割合(`errorCode` ごとの内訳つき) |
| 打ち切り率 | `success = true` の `transform` のうち、`reachedDepth < depth` の割合(`depth` ごとの内訳つき) |
| 変換到達率 | `page_view` の `pageViewId` のうち、`success = true` の `transform` があるものの割合 |

## パフォーマンス最適化

- **定義文の事前解析**: 実行時の形態素解析は入力文の1回だけ(最大2,000文字)。2段目以降はTokenの列の差し替えだけで作る
- **辞書のメモリ展開**: 起動時に全体をメモリに読み込み、実行時の引き当てはすべてO(1)(S+7と同じ)
- **打ち切りを早く判定する**: 段を作りながら文字数を数え、上限を超えた時点でやめる
- **描画する段を2つに限る**: 画面は表示中の段と前の段だけを描画する
- **応答の圧縮**: GZip(S+7と同じ)

## セキュリティ考慮事項

- **入力文を保存しない**: アプリのログには本文と見出し語を出さない。リクエストのログには文字数だけを記録する。エラー時も本文はログに含めない(「ログの形式」。S+7と同じ)
- **XSS対策**: 画面はReactの通常の描画(テキストとして挿入)だけを使い、HTMLを直接差し込む機能は使わない。定義文も、画面ではテキストとして描画する(S+7と同じ)
- **乱用対策**: 利用制限(回数と生成した文字数)、本文の最大サイズ(1MB)、除外と語義の指定の個数(各200個)、最長一致で1回に試す形態素数(名詞8、複合動詞4)、1段の上限(100,000文字)で、1回のリクエストの処理量に上限を設ける。利用制限のメモリも、キーの数(10,000個)で上限を設ける。1回の変換で作る文字数が入力の数百倍になりうるため、生成した文字数の枠を設ける(「RateLimiter」。このアプリで追加)
- **CORS**: 認証もCookieも使わないため、全送信元を許可しても情報漏えいにはつながらない(S+7と同じ)
- **不正な文字**: 単独のサロゲートを含む入力は、入力検証で断る(S+7と同じ)
- **接続元IPアドレス**: 利用制限のために直近1分間の分だけメモリに持ち、ログには出さない(S+7と同じ)

## エラーハンドリング

### エラーの分類

| エラー種別 | 処理 | ユーザーへの表示 |
|-----------|------|-----------------|
| 入力検証エラー(空・文字数超過・不正な深さ) | 画面で事前に防ぐ。APIでは400を返す | 「文章は2,000文字以内で入力してください(現在: 2,310文字)」 |
| 利用制限 | 429と `Retry-After` を返す | 「混み合っています。○秒後にもう一度お試しください」 |
| 起動中 | 503と `Retry-After: 1` を返す | 「準備中です」と表示し、画面が自動で再試行する(下記「コールドスタート時の画面」) |
| ネットワークエラー | 入力を残してエラー表示 | 「通信に失敗しました。もう一度お試しください」 |
| 想定外のエラー | 500を返し、本文を含めずにエラーを記録 | 「変換に失敗しました。時間をおいてお試しください」 |
| 変換の待ちが長い | 同時実行(2)の空きを10秒待っても空かなければ、429 `RATE_LIMITED`(`Retry-After: 5`)で返す(起動中ではないため503にはしない) | 「混み合っています。○秒後にもう一度お試しください」 |
| 1段の上限を超えた | エラーにしない。`truncation` で返す | 段のタブの後ろに、作らなかった深さと理由を表示 |
| 辞書に無い語・活用を合わせられない語・使える語義が無い語 | エラーにしない。`status` で返す | 「語の表示」の表のとおり |
| 使えない除外・語義の指定 | エラーにしない。`meta` の `ignored*` で返す | 画面はその指定を消す |

- どのエラーでも、入力欄の文章は消さない

**画面の入力のメッセージ**(`messages.ts`):

| 条件 | 表示 |
|------|------|
| 文章が空、または空白だけ | 「文章を入力してください」 |
| 2,000文字を超える | 「文章は2,000文字以内で入力してください(現在: ○文字)」 |
| 深さが空、整数でない、1〜5の範囲外 | 「深さは1〜5の整数で指定してください」 |
| 深さ1で打ち切った | 「深さ1は100,000字を超えるため作っていません。文章を短くしてお試しください」 |

- `DepthInput` は `type="number"`(`min=1`・`max=5`・`step=1`)。全角数字は半角に直して受け付ける。小数・空は上のメッセージを出して変換ボタンを押せなくする(S+7の `NInput` と同じ)

### コールドスタート時の画面

サーバーは、変換用辞書を読み込む前から画面(静的ファイル)を配信できる作りにする(`docs/architecture.md`「コールドスタート対策」)。ただしCloud Runでは、起動確認(`/readyz`)が通ってから最初のリクエストが届くため、利用者は画面が出るまで待ち、下の手順の503は通常起きない。下の手順は、手元や、起動確認を待たずにリクエストを流すホスティング先のための安全策(PRDの設計判断 #21)。S+7と同じ手順にする。

1. 画面は表示直後に `GET /api/v1/meta` を呼ぶ(確認中)。503(`SERVICE_STARTING`)なら、変換ボタンの近くに「準備中です」と表示する。入力欄は操作できる
2. 503の間は `Retry-After` の秒数ごとに `GET /api/v1/meta` を再試行する。成功したら「準備中」の表示を消す
3. 確認中・準備中に変換ボタンが押されたら、その時点の入力の写しを1件だけ保持し、準備ができ次第自動で変換する。待っている間はボタンの表示を「準備ができ次第変換します」に変える。待っている間に文章・深さを変えたら、保持した操作を捨てる
4. 画面を開いてから20秒たっても準備ができない場合は、再試行をやめ、保持した操作を捨てて「サーバーの準備に時間がかかっています。しばらくしてからもう一度お試しください」と表示する(PRDの目標は10秒以内。異常時に待たせ続けないための上限)
5. 変換のリクエスト自体が503になった場合も、準備中に戻って同じ手順で再試行する(20秒は、最初に503を受けた時点から数える)

## テスト戦略

### ユニットテスト
- **語の抽出**: 名詞(S+7のテストを流用する。複合名詞が辞書にある場合・無い場合、接尾辞・数詞を含む語(図書館、科学者、ネコ科、三角形、子供たち)、8形態素の窓を超える長い候補区間、窓の境界をまたぐ辞書語、見出し語の引き当ての順(表記、NFKC、正規化表記)、単独の固有名詞・数詞・代名詞・接尾辞が対象外になること、形式名詞は表記で判定すること)、動詞(非自立可能の除外、複合動詞の最長一致、正規化表記での引き当て、サ変動詞の照合と、動詞の語義が無いときに名詞としても置き換えないこと)、形容詞(非自立可能の除外、形状詞 + 「だ」の各形、助動詞語幹の形状詞の除外)
- **Formの判定**: 「4. 活用の合わせ」ステップ1の表のすべての行。一段動詞の未然形と連用形を直後の語で見分けること
- **活用表**: 五段の各行(カ・ガ・サ・タ・ナ・バ・マ・ラ・ワア)の全Form、「行く」の促音便、一段、サ変(未然の「し」「さ」「せ」)、カ変(漢字・かな)、形容詞、助動詞「ない」「た」「だ」「れる」「せる」
- **活用の合わせ**: ステップ3の表のすべての組(「不可」を含む)
- **後ろの語の付け替え**: ステップ4の表のすべての行
- **定義文の事前解析**: 末尾の「。」・括弧書きの除去、`body` と `ending` に分けてつなげると元に戻ること、EndingClassの判定
- **語義の選択**: スコア順、同点時の概念ID順、上書き指定、その見出し語の語義でない上書き指定(S+7と同じ)に加え、`auto_selectable` が偽の語義を飛ばすこと、すべて偽なら `no_usable_sense`、上書き指定は偽でも使うこと
- **段の展開**: `status` の判定順、`origin`・`carried_from` の振り方、打ち切り(100,000文字ちょうどは作り、超えたら作らない)、最後の段の `unexpanded`、深さ1での打ち切り(深さ0だけを返し、`firstStage` がすべて0)、名詞の位置に入った末尾の動詞の `form` の決め直し
- **Sudachiの名前との対応**: 「Sudachiの名前との対応」の表のすべての行(本物のSudachiで)
- **レスポンスの組み立て**: 深さ0の `text` が入力文と一致すること、空の区切りを作らないこと、同じ `origin` のテキストのまとめ方、`meta.firstStage` の集計
- **除外と語義の指定の検証**: 「8.」の表のすべての行
- **辞書ビルダー**: `ExcludedLemmaFilter` が無い・空のリストでビルドを失敗させること、代表語が `Lemma.id` 最小になること、ビルド時の整合性の検査(S+7と同じ考え方)
- **画面**: 色の組み合わせのコントラスト(`contrast.test.ts`。S+7と同じ)、段のタブ(矢印キー、打ち切りの表示)、まとまりと前の段の語の対応の強調表示、系譜の組み立て([P1])、`stage_view` を変換ごと・深さごとに1回だけ送ること

テスト用には、本物の日本語WordNetではなく、数十語の小さな変換用辞書(テスト用フィクスチャ)を使う(S+7と同じ)。活用のテストは、Sudachiの本物の解析結果で行う(活用型・活用形の名前に依存するため)。

### 統合テスト
- `POST /api/v1/transform` に正常な入力とエラーになる入力を送り、レスポンスの形とエラーコードを確認する
- 各段で `segments` を連結すると `text` になること、深さ0の `text` が入力文と一致すること(絵文字、改行、全角空白を含む文章で)
- `origin`・`carriedFrom` を辿ると、すべての区切りが深さ0まで行き着くこと
- 同じ入力を2回送って同じ結果になること(決定性)
- 他のオリジンを想定した `Origin` ヘッダーつきのリクエストで、429・413・503の応答にもCORSヘッダー(`Access-Control-Expose-Headers: Retry-After` を含む)が付くこと(S+7と同じ)
- 利用制限(回数、生成した文字数)で429が返ること。生成した文字数の `Retry-After` の値
- 深さ1以上の語の区切りが `origin` か `carriedFrom` のどちらか一方だけを持つこと(対応の不変条件)。同じ `origin` のテキストの区切りが連続しないこと(`docs/development-guidelines.md` 原則6)
- 標準出力のログが構造化ログだけで、各行が「ログの形式」のとおりであり、入力文と見出し語を含まないこと
- 上限内の入力をすべて `\uXXXX` で書いても413にならないこと(PRDのF8)
- `depth` の型の厳しさ(`"3"`、`3.0`、`true`、`null`)と、入力の検証の順(誤りが複数ある場合)
- 1段がちょうど100,000文字と100,001文字の境目
- 辞書ビルダーを小さな `wnjpn.db` のサンプルで動かし、件数と `body`・`ending` を確認する。同じ入力から2回ビルドして中身が一致すること。自動で選べる語義が無い見出し語が1%を超えるとビルドが失敗すること

### スナップショットテスト
- 標準の文章3本を深さ3で変換した結果を保存し、変更で結果が変わったら差分を確かめる(S+7と同じ仕組み。本物の辞書が必要)
- 比べるのは `TransformService` の結果(S+7はAPIの応答。Web APIができたら、APIの応答で比べるかを決める)。期待値は、段ごとの文字数、深さ1・2の文章の各行、深さ0の語ごとの `[表記, 見出し語, 状態]`。あわせて、コミット済みの品質の報告の数が変換の結果と一致することを確かめる

### E2Eテスト
- 文章を入力 → 変換 → 深さ1と原文の表示 → 段のタブで深さ2に切り替え → まとまりにカーソルを合わせて前の段の語が強調される → コピー
- 深さを変えて再変換し、入力が残っていること
- 打ち切りが起きる入力(モックの応答)で、打ち切りの表示が出ること
- 2,000文字を超える入力で変換ボタンが押せないこと
- スマートフォン幅(360px)で全操作ができること
- キーボードだけで、変換・段の切り替え・語の選択ができること
- `@axe-core/playwright` で、変換画面(結果の表示を含む)とこのアプリについてに、WCAG 2.2 AAの違反(コントラストを含む)が無いこと
- 変換に1秒を超える応答(モック)で、処理中の表示が出て、二重に送信できないこと
- サーバーが準備中(503を返すモック)のときに「準備中です」が表示され、準備中に押した変換が準備完了後に自動で実行されること。待っている間に文章を変えると、保持した操作が捨てられること(S+7と同じ)
- ブラウザの拡大200%相当(画面幅を半分にした状態)で、全操作ができ、文字が切れないこと
- 上のシナリオは、PC幅でChromium・WebKit、スマートフォン幅でChromiumとWebKitで動かす。Firefoxは公開前に手で確かめる(PRDの「対応ブラウザ」)

### 性能テスト

測定の条件はPRDの「上の目標の測定条件」と `docs/architecture.md`「パフォーマンス要件」のとおり(サーバーが起動済み、各20回以上で95パーセンタイル値)。

- サーバーだけの処理: 入力2,000文字・深さ5で1秒以内(CIでは2秒を超えたら失敗)
- 初回表示: LCP 2.5秒以内(Lighthouseのモバイル設定)
- PC: 入力2,000文字・深さ5(各段100,000文字以内)で3秒以内(サーバー処理と描画を合わせて)
- 段の切り替え: 100,000文字の段への切り替えで、最初の画面分の描画が0.5秒以内
- スクロール: 100,000文字の段を末尾まで自動でスクロールし、50ミリ秒を超えるLong Taskが無いこと(PlaywrightのChromiumで `PerformanceObserver` の `longtask` を集める)
- スマートフォン相当: 入力500文字・深さ3で4秒以内
- コールドスタート: 台数0の状態でページを開き(画面が出るまでの待ちを含む)、自動操作で2,000文字を入力して深さ3ですぐ変換し、結果が出るまでを5回測る。最大値が10秒以内(S+7と同じ測り方。`docs/architecture.md`「コールドスタート対策」)
- 画面の性能テストはPC幅のChromiumで、サーバーの処理をモックにし、通信を下り10Mbps・往復遅延50msとみなして待つ。サーバーの処理は `server/tests/performance/` で別に測る(S+7と同じ)
- 初めての利用者の1分以内の変換は、自動テストではなく公開前の簡易のユーザビリティテストで確かめる(PRDの「ユーザビリティ」)

## 要件との対応

| PRD | この文書の節 | 主なテスト |
|-----|--------------|------------|
| F1 | 「1. 語の抽出」 | ユニット(語の抽出、Sudachiの名前との対応) |
| F2 | 「2. 語義の選択」「3. 名詞の置き換え」「4. 活用の合わせ」「5. 定義文の事前解析」 | ユニット(活用表、合わせ、付け替え、事前解析、語義の選択)、スナップショット |
| F3 | 「6. 段の展開」 | ユニット(段の展開)、統合(打ち切りの境目) |
| F4 | 「UI設計」の「段の切り替え」「語の表示」 | ユニット(画面)、E2E |
| F5〜F7 [P1] | 「選んだ語の面」「8. 除外と語義の指定の検証」 | ユニット(検証、系譜) |
| F8 | 「API設計」「7. レスポンスの組み立て」 | 統合 |
| 非機能(性能) | 「長文の表示」「パフォーマンス最適化」 | 性能テスト |
| 非機能(アクセシビリティ・ブラウザ・拡大) | 「語の表示」「キーボード操作」「長文の表示」 | E2E |
| 非機能(セキュリティ・プライバシー) | 「セキュリティ考慮事項」「SenseRouter」 | 統合(ログ) |
| 成功指標 | 「アクセス解析(匿名)」 | ユニット(画面のイベント) |

## アーキテクチャ設計への申し送り

1. **上限値の確定**: 入力2,000文字・深さ5・1段100,000文字・利用制限(生成した文字数1,000,000文字/分)は仮置き。標準の文章で、深さごとの文字数、処理時間、レスポンスの大きさ(圧縮前後)、画面の描画時間を測って決める
2. **語義頻度の有効性**: 動詞・形容詞で、語義が複数ある語のうち頻度で1つに決まる割合を測る(PRDのリスク3)
3. **活用の合わせの品質**: 実装した活用の規則で、標準の文章3本の合わせ損ない率を品詞ごとに測り、基準値にする。形容詞の合わせ損ない率が高ければ、規則の追加を検討する
4. **変換用辞書の大きさと起動時間**: 定義文の解析結果(Tokenの列)を持つため、S+7(約34MB)より大きくなる見込み。読み込み時間とメモリを測り、コールドスタートの目標(10秒以内)に収まるかを確かめる
5. **S+7のコードの流用の方法**: 共有ライブラリにするか、コピーして独立させるかを決める(PRDの申し送り)
6. **WordExtractorの置き場所**: 辞書ビルダー(定義文の解析)とサーバー(入力文の解析)の両方で使うため、依存の向きを決める
